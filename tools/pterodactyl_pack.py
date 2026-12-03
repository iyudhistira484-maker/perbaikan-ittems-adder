#!/usr/bin/env python3
"""Request, run and decrypt a read-only Pterodactyl pack recovery.

Production API access is designed to run in GitHub-hosted Actions, not in this
restricted workspace. Requests committed to Git contain only an ephemeral
public key, an operation and a nonce/timestamp. API secrets stay in the protected
Actions environment. No live server or external hosting writes are implemented.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import uuid
import zipfile

from hotfix_client_shaders import hotfix_pack, unique_json
from private_pack_artifact import generate_recipient, recipient, seal, unseal
from pterodactyl_client import PanelClient, PanelConfig, PanelError

ROOT = Path(__file__).resolve().parents[1]
REQUEST_FILE = ROOT / ".github/requests/pterodactyl-pack.json"
KEY_DIRECTORY = ROOT / ".private-pack-keys"
OPERATION = "download_and_hotfix"
FIELDS = {"enabled", "operation", "request_id", "created_at", "recipient_public_key"}
BUNDLE_FILES = (
    "generated.zip", "generated-shader-hotfix.zip", "generated-shader-hotfix.zip.report.json",
    "download-report.json", "run-report.json",
)


def read_request(path, *, now=None):
    path = Path(path)
    if path.stat().st_size > 16384:
        raise ValueError("Request exceeds the safety limit")
    request = json.loads(path.read_bytes(), object_pairs_hook=unique_json)
    if (not isinstance(request, dict) or set(request) != FIELDS
            or type(request["enabled"]) is not bool or request["operation"] != OPERATION):
        raise ValueError("Only the fixed read-only download_and_hotfix request schema is allowed")
    if not request["enabled"]:
        if any(request[key] is not None for key in ("request_id", "created_at", "recipient_public_key")):
            raise ValueError("Disabled requests must not carry keys or identifiers")
        return request
    try:
        identifier = uuid.UUID(hex=request["request_id"])
        if identifier.hex != request["request_id"] or identifier.version != 4:
            raise ValueError()
        created = datetime.fromisoformat(request["created_at"])
        if created.tzinfo is None:
            raise ValueError()
        now = datetime.now(timezone.utc) if now is None else now
        if created < now - timedelta(hours=24) or created > now + timedelta(minutes=5):
            raise ValueError()
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Request must have a fresh UUID4 and timezone-aware timestamp (valid for 24 hours)") from None
    recipient(request["recipient_public_key"])
    return request


def prepare_request(path=REQUEST_FILE, key_directory=KEY_DIRECTORY):
    path, key_directory = Path(path), Path(key_directory)
    # Keep keys in a Git-ignored workspace directory, not in transient build/ or
    # .local/: a later turn may need to decrypt an artifact after those expire.
    resolved = key_directory.resolve()
    private_root = KEY_DIRECTORY
    if resolved == ROOT or ROOT in resolved.parents:
        if resolved != private_root and private_root not in resolved.parents:
            raise ValueError("Private keys inside the checkout must stay under ignored .private-pack-keys/")
    if path.parent.resolve() == resolved or path.parent.resolve() in resolved.parents:
        raise ValueError("Keep private keys outside the request directory")
    identifier = uuid.uuid4().hex
    key_path = key_directory / identifier / "private-key.pem"
    public_pem = generate_recipient(key_path)
    request = {"enabled": True, "operation": OPERATION, "request_id": identifier,
               "created_at": datetime.now(timezone.utc).isoformat(), "recipient_public_key": public_pem}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(request, indent=2) + "\n", encoding="utf-8")
    return request, key_path


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def recover(request, work, envelope, config, *, client=None):
    if not request["enabled"]:
        raise ValueError("A disabled request cannot access the panel")
    work, envelope = Path(work), Path(envelope)
    if work.exists() or work.is_symlink() or envelope.exists() or envelope.is_symlink():
        raise ValueError("Recovery work/output already exists; choose new paths")
    work.mkdir(parents=True, exist_ok=False, mode=0o700)
    input_zip, output_zip = work / "generated.zip", work / "generated-shader-hotfix.zip"
    report = {"request_id": request["request_id"], "operation": OPERATION,
              "server_files_modified": False, "hosting_updated": False,
              "minecraft_client_tested": False, "full_1_21_11_compatibility_certified": False}
    client = PanelClient(config) if client is None else client
    try:
        download = client.download(input_zip)
        write_json(work / "download-report.json", download)
    except Exception as exc:
        # Arbitrary network exception messages can include a signed link or
        # response body. Preserve only our explicitly sanitized error class.
        report.update(status="download_failed", detail=str(exc) if isinstance(exc, PanelError)
                      else "Network/download failed; sensitive exception details are not recorded")
        input_zip.unlink(missing_ok=True)
    else:
        try:
            hotfix = hotfix_pack(input_zip, output_zip)
        except Exception as exc:
            # This is local archive analysis. Details stay in the encrypted
            # diagnostic bundle, never in public Actions logs.
            report.update(status="hotfix_rejected", detail=str(exc))
        else:
            report.update(status="hotfix_created", removed_overrides=len(hotfix["removed"]),
                          needs_review=bool(hotfix["target_shader_families_not_found"]
                                            or hotfix["remaining_minecraft_shader_files"]))
    write_json(work / "run-report.json", report)
    bundle = work / "private-result.zip"
    with zipfile.ZipFile(bundle, "x", compression=zipfile.ZIP_STORED) as archive:
        for name in BUNDLE_FILES:
            member = work / name
            if member.is_symlink():
                raise ValueError("Refusing a symlink in the private result bundle")
            if member.is_file():
                archive.write(member, arcname=name)
    seal(bundle, envelope, request["recipient_public_key"], request["request_id"])
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    request_cmd = commands.add_parser("request", help="Prepare a new public request and LOCAL private key; no network")
    request_cmd.add_argument("--request-file", type=Path, default=REQUEST_FILE)
    request_cmd.add_argument("--key-directory", type=Path, default=KEY_DIRECTORY)
    check_cmd = commands.add_parser("check-request", help="Validate the request without accessing secrets or the panel")
    check_cmd.add_argument("--request-file", type=Path, default=REQUEST_FILE)
    check_cmd.add_argument("--github-output", type=Path)
    run_cmd = commands.add_parser("run", help="Read/download and hotfix on the Actions runner; never deploy")
    run_cmd.add_argument("--request-file", type=Path, default=REQUEST_FILE)
    run_cmd.add_argument("--work", type=Path, required=True)
    run_cmd.add_argument("--envelope", type=Path, required=True)
    decrypt_cmd = commands.add_parser("decrypt", help="Decrypt the downloaded artifact locally; no extraction or network")
    decrypt_cmd.add_argument("envelope", type=Path)
    decrypt_cmd.add_argument("--private-key", type=Path, required=True)
    decrypt_cmd.add_argument("--request-id", required=True)
    decrypt_cmd.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "request":
            request, key_path = prepare_request(args.request_file, args.key_directory)
            print(f"Prepared request {request['request_id']}; commit ONLY {args.request_file}.")
            print(f"Local private key: {key_path}; NEVER commit/upload this key. Keep it until artifact decryption completes.")
        elif args.command == "check-request":
            request = read_request(args.request_file)
            value = "true" if request["enabled"] else "false"
            if args.github_output:
                with args.github_output.open("a", encoding="utf-8") as output:
                    output.write("enabled=" + value + "\n")
            print("Request validated; panel access enabled: " + value)
        elif args.command == "run":
            request = read_request(args.request_file)
            if not request["enabled"]:
                raise ValueError("Panel access is disabled; prepare an explicit request first")
            config = PanelConfig.from_environ()
            report = recover(request, args.work, args.envelope, config)
            print("Recovery status: " + report["status"] + "; diagnostics are encrypted. No server/hosting writes performed.")
            return 0 if report["status"] == "hotfix_created" else 2
        elif args.command == "decrypt":
            unseal(args.envelope, args.output, args.private_key, args.request_id)
            print(f"Authenticated bundle written to {args.output}; no files extracted. Keep its contents private unless approved for sharing.")
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as exc:
        # Do not echo unknown exception messages from a credential-bearing run.
        if args.command == "run":
            print("ERROR: Recovery setup failed. Check request freshness, the four environment Secrets, TLS/origin configuration and new output paths. Secret values are not logged.", file=sys.stderr)
            if isinstance(exc, PanelError):
                print(str(exc), file=sys.stderr)
        else:
            print("ERROR: Invalid request/key/artifact or an existing output path; nothing was deployed.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
