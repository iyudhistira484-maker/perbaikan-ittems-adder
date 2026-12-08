#!/usr/bin/env python3
"""Derive a TEST5 Geyser sidecar that delegates proven vanilla rows to Geyser.

This creates a separate mapping JSON only. It reuses the existing static-assets
resource pack and extension (the extension does not load this sidecar), removes
only rows authorized by the source-graph allowlist, and keeps all runtime and
Bedrock-client release gates closed.
"""
from __future__ import annotations

import argparse
import copy
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import bedrock_vanilla_delegation as vanilla  # noqa: E402
import validate_geyser_v2_mapping_candidate as geyser_mapping  # noqa: E402
from bedrock_target import encode  # noqa: E402

SOURCE_PACK = ROOT / "private-inputs/ItemsAdder-CLIENT-TEST5-26.3.zip"
ATTACHABLE_INDEX = ROOT / "reports/bedrock-attachable-index.json.gz"
BASE_MAPPING = ROOT / "deliverables/ItemsAdder-TEST5-26.3-items_v2.json"
STATIC_MAPPING = ROOT / "deliverables/ItemsAdder-TEST5-26.3-items_v2-static-assets-candidate.json"
STATIC_REPORT = ROOT / "reports/bedrock-test5-geyser-static-assets-candidate.json"
MAPPING_OUTPUT = ROOT / "deliverables/ItemsAdder-TEST5-26.3-items_v2-static-assets-native-fallback-candidate.json"
REPORT_OUTPUT = ROOT / "reports/bedrock-test5-geyser-native-fallback-candidate.json"

SOURCE_BYTES = 20_467_595
SOURCE_SHA256 = "0465dd190079ea6d9547f7edd697ed06a5d7fa8c85cbc8e8416c8f66e9f68d81"
INDEX_SHA256 = "ae112c73465a9fe1022e4898da5eecbbdc130b3f32dd795e81b532a31bea01b2"
BASE_MAPPING_SHA256 = "17baf000fdd589dcfacb0a11fef4f03b2f4f8fc825536c08262f70b394770ad4"
STATIC_MAPPING_SHA256 = "018140e2be6460b5886f0d227d81eb348c6e8fdc4203b9c68316b74bf11435ce"
STATIC_REPORT_SHA256 = "1ee644e942ffbaac06621792b1b67f57f83cdf7b0b0eb8d4c15ce14f210a8b70"
PACK_SHA256 = "2609f6086c94e98f0c4246703b1e6611be9362ae7e4c6cfff0a4e779d2d7bdc3"
EXTENSION_SHA256 = "9b39a8729b268fbd44b690f3af96c0c1fec1821200f3ab5303c87da45683e9c3"
RESULT = "BUILT_TEST5_STATIC_CANDIDATE_WITH_SOURCE_VERIFIED_VANILLA_FALLBACKS_RUNTIME_PENDING"
MAX_INDEX_COMPRESSED_BYTES = 32 * 1024 * 1024
MAX_INDEX_UNCOMPRESSED_BYTES = 512 * 1024 * 1024


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def checked_bytes(path: Path, expected_bytes: int, expected_sha256: str, label: str) -> bytes:
    path = Path(path)
    raw = path.read_bytes()
    if len(raw) != expected_bytes or sha256(raw) != expected_sha256:
        raise ValueError(f"{label} differs from the pinned TEST5 input identity")
    return raw


def load_json(path: Path, label: str) -> tuple[dict, bytes]:
    raw = Path(path).read_bytes()
    try:
        value = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"{label} is not valid JSON") from error
    if not isinstance(value, dict):
        raise ValueError(f"{label} root must be an object")
    return value, raw


def load_index(path: Path) -> tuple[dict, bytes]:
    path = Path(path)
    if path.stat().st_size > MAX_INDEX_COMPRESSED_BYTES:
        raise ValueError("Attachable index compressed input exceeds bounded size")
    raw = path.read_bytes()
    if sha256(raw) != INDEX_SHA256:
        raise ValueError("Attachable index differs from the pinned coverage identity")
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
            body = stream.read(MAX_INDEX_UNCOMPRESSED_BYTES + 1)
    except (OSError, EOFError) as error:
        raise ValueError("Attachable index gzip is corrupt") from error
    if len(body) > MAX_INDEX_UNCOMPRESSED_BYTES:
        raise ValueError("Attachable index expands beyond the bounded size")
    try:
        index = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Attachable index payload is not valid JSON") from error
    if not isinstance(index, dict) or not isinstance(index.get("contexts"), list):
        raise ValueError("Attachable index has no context inventory")
    return index, raw


def _verified_zip(path: Path, expected_sha256: str, label: str) -> tuple[zipfile.ZipFile, list[str]]:
    if sha256_file(path) != expected_sha256:
        raise ValueError(f"{label} archive hash differs from its pinned static-candidate report")
    archive = zipfile.ZipFile(path)
    names = archive.namelist()
    if len(names) != len(set(names)):
        archive.close()
        raise ValueError(f"{label} archive has duplicate paths")
    if archive.testzip() is not None:
        archive.close()
        raise ValueError(f"{label} archive failed CRC verification")
    return archive, names


def _verify_static_candidate(source_bytes: bytes, base_mapping_bytes: bytes,
                             static_mapping_bytes: bytes, static_report: dict,
                             static_report_bytes: bytes) -> tuple[dict, Path, Path]:
    if sha256(static_report_bytes) != STATIC_REPORT_SHA256:
        raise ValueError("Static-assets build report differs from the reviewed source report")
    if static_report.get("result") != "BUILT_TEST5_STATIC_ASSET_CANDIDATE_NOT_FULL_RUNTIME_PORT":
        raise ValueError("Input static-assets report does not describe the reviewed candidate")
    if (static_report.get("input", {}).get("bytes") != len(source_bytes)
            or static_report.get("input", {}).get("sha256") != sha256(source_bytes)):
        raise ValueError("Static-assets candidate was not built from the pinned TEST5 source archive")
    if static_report.get("base_geyser_mapping", {}).get("sha256") != sha256(base_mapping_bytes):
        raise ValueError("Static-assets report base mapping hash differs")
    mapping_file = static_report.get("geyser_mapping_file", {})
    if (mapping_file.get("file") != STATIC_MAPPING.name
            or mapping_file.get("bytes") != len(static_mapping_bytes)
            or mapping_file.get("sha256") != sha256(static_mapping_bytes)
            or mapping_file.get("loaded_by_extension") is not False):
        raise ValueError("Static-assets candidate mapping identity or scope differs")
    if (static_report.get("release_gate", {}).get("full_conversion_complete") is not False
            or static_report.get("release_gate", {}).get("candidate_mapping_installed_or_loaded") is not False):
        raise ValueError("Static-assets candidate report must keep live runtime gates closed")

    changes = static_report.get("geyser_mapping_changes")
    mapping_summary = static_report.get("geyser_mapping_candidate", {})
    if (not isinstance(changes, list) or len(changes) != 892
            or mapping_summary.get("total_rows_changed") != 892
            or mapping_summary.get("rows_rebound_to_static_candidate_attachables") != 877
            or mapping_summary.get("generated_icon_rows_rebound_and_icon_updated") != 15):
        raise ValueError("Static-assets candidate mapping no longer has the reviewed 877+15 changes")
    try:
        changed_keys = {(row["java_item"], row["custom_model_data"]) for row in changes}
    except (KeyError, TypeError) as error:
        raise ValueError("Static-assets mapping change ledger is malformed") from error
    if len(changed_keys) != len(changes):
        raise ValueError("Static-assets mapping change ledger duplicates an item/CMD key")

    pack_record = static_report.get("combined_pack", {})
    extension_record = static_report.get("geyser_extension", {})
    if (pack_record.get("sha256") != PACK_SHA256
            or extension_record.get("sha256") != EXTENSION_SHA256):
        raise ValueError("Static-assets pack or extension differs from the pinned candidate build")
    pack_path = ROOT / "deliverables" / pack_record.get("file", "")
    extension_path = ROOT / "deliverables" / extension_record.get("file", "")
    for path in (pack_path, extension_path):
        if path.parent != ROOT / "deliverables" or not path.is_file():
            raise ValueError("Static-assets candidate artifact path is missing or noncanonical")
    if (pack_path.stat().st_size != pack_record.get("bytes")
            or extension_path.stat().st_size != extension_record.get("bytes")):
        raise ValueError("Static-assets artifact byte count differs from the build report")
    return {"changes": changes, "changed_keys": changed_keys}, pack_path, extension_path


def apply_native_fallback_omissions(base_mapping: dict, static_mapping: dict,
                                    delegation_report: dict,
                                    static_changed_keys: set[tuple[str, int]], *,
                                    expected_row_changes: int = 892,
                                    expected_icon_changes: int = 15,
                                    expected_omissions: int = 3) -> tuple[dict, dict]:
    """Drop only exact, source-ledgered base legacy rows from the candidate."""
    deletion_keys = vanilla.mapping_deletion_keys(
        delegation_report, expected_count=expected_omissions)
    overlap = deletion_keys & static_changed_keys
    if overlap:
        sample = sorted(overlap)[:3]
        raise ValueError(f"Native fallback rows overlap static rebind changes: {sample}")

    candidate = copy.deepcopy(static_mapping)
    rows_by_key = {(row["java_item"], row["custom_model_data"]): row
                   for row in delegation_report["mapping_rows_to_omit"]}
    if set(rows_by_key) != deletion_keys:
        raise ValueError("Vanilla source evidence and deletion allowlist differ")

    for key in sorted(deletion_keys):
        java_item, cmd = key
        base_rows = [row for row in base_mapping.get("items", {}).get(java_item, [])
                     if isinstance(row, dict) and row.get("type") == "legacy"
                     and type(row.get("custom_model_data")) is int
                     and row["custom_model_data"] == cmd]
        candidate_rows = [row for row in candidate.get("items", {}).get(java_item, [])
                          if isinstance(row, dict) and row.get("type") == "legacy"
                          and type(row.get("custom_model_data")) is int
                          and row["custom_model_data"] == cmd]
        ledger = rows_by_key[key]
        if len(base_rows) != 1 or len(candidate_rows) != 1:
            raise ValueError(f"Native fallback key {key} does not resolve to one base and candidate row")
        base_row = base_rows[0]
        if (sha256(encode(base_row)) != ledger.get("base_row_sha256")
                or base_row.get("bedrock_identifier") != ledger.get("base_bedrock_identifier")
                or base_row.get("components") not in (None, {})):
            raise ValueError(f"Native fallback key {key} differs from its source-ledgered base row")
        if candidate_rows[0] != base_row:
            raise ValueError(f"Native fallback key {key} was already changed in the static candidate")
        candidate["items"][java_item] = [row for row in candidate["items"][java_item]
                                          if not (isinstance(row, dict)
                                                  and row.get("type") == "legacy"
                                                  and type(row.get("custom_model_data")) is int
                                                  and row["custom_model_data"] == cmd)]

    comparison = geyser_mapping.compare_candidate_documents(
        base_mapping, candidate,
        expected_row_changes=expected_row_changes,
        expected_icon_changes=expected_icon_changes,
        expected_row_omissions=deletion_keys,
    )
    if (comparison["row_omissions"] != expected_omissions
            or comparison["row_omissions_by_type"] != {"legacy": expected_omissions}
            or comparison["preserved_row_count"] != (
                comparison["base"]["mapping_rows"] - expected_row_changes - expected_omissions)
            or comparison["candidate"]["mapping_rows"] != (
                comparison["base"]["mapping_rows"] - expected_omissions)):
        raise ValueError("Derived native-fallback sidecar differs from the reviewed row changes/omissions")
    return candidate, comparison


def _publish_fresh(outputs: dict[Path, bytes]) -> None:
    if not outputs or any(path.exists() or path.is_symlink() for path in outputs):
        raise ValueError("Native-fallback outputs must be fresh; builder never overwrites")
    temporary: dict[Path, Path] = {}
    published: list[Path] = []
    try:
        for target, body in outputs.items():
            target.parent.mkdir(parents=True, exist_ok=True)
            fd, name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
            tmp = Path(name)
            temporary[target] = tmp
            with os.fdopen(fd, "wb") as stream:
                stream.write(body)
                stream.flush()
                os.fsync(stream.fileno())
        for target, tmp in temporary.items():
            if target.exists() or target.is_symlink():
                raise ValueError("Native-fallback output appeared during publication")
            os.link(tmp, target)
            published.append(target)
        for tmp in temporary.values():
            tmp.unlink(missing_ok=True)
    except Exception:
        for target in published:
            target.unlink(missing_ok=True)
        for tmp in temporary.values():
            tmp.unlink(missing_ok=True)
        raise


def build(source_path: Path = SOURCE_PACK,
          index_path: Path = ATTACHABLE_INDEX,
          base_mapping_path: Path = BASE_MAPPING,
          static_mapping_path: Path = STATIC_MAPPING,
          static_report_path: Path = STATIC_REPORT,
          mapping_output: Path = MAPPING_OUTPUT,
          report_output: Path = REPORT_OUTPUT) -> dict:
    source_path = Path(source_path)
    index_path = Path(index_path)
    base_mapping_path = Path(base_mapping_path)
    static_mapping_path = Path(static_mapping_path)
    static_report_path = Path(static_report_path)
    mapping_output = Path(mapping_output)
    report_output = Path(report_output)
    if (mapping_output.suffix != ".json"
            or "native-fallback-candidate" not in mapping_output.name
            or report_output.suffix != ".json"
            or "native-fallback-candidate" not in report_output.name
            or mapping_output.resolve() == report_output.resolve()):
        raise ValueError("Output names must be distinct native-fallback candidate JSON files")
    _publish_targets = {mapping_output: b"", report_output: b""}
    if any(path.exists() or path.is_symlink() for path in _publish_targets):
        raise ValueError("Native-fallback outputs must be fresh; builder never overwrites")

    source_raw = checked_bytes(source_path, SOURCE_BYTES, SOURCE_SHA256, "TEST5 source archive")
    index, index_raw = load_index(index_path)
    base_mapping_raw = checked_bytes(base_mapping_path, 780_495, BASE_MAPPING_SHA256, "Base mapping")
    static_mapping_raw = checked_bytes(static_mapping_path, static_mapping_path.stat().st_size,
                                       STATIC_MAPPING_SHA256, "Static-assets candidate mapping")
    static_report, static_report_raw = load_json(static_report_path, "Static-assets candidate report")
    base_mapping, _ = load_json(base_mapping_path, "Base mapping")
    static_mapping, _ = load_json(static_mapping_path, "Static-assets candidate mapping")
    static_ledger, pack_path, extension_path = _verify_static_candidate(
        source_raw, base_mapping_raw, static_mapping_raw, static_report, static_report_raw)

    source_archive = zipfile.ZipFile(source_path)
    source_names = source_archive.namelist()
    if len(source_names) != len(set(source_names)):
        source_archive.close()
        raise ValueError("Pinned TEST5 source archive contains duplicate paths")
    bedrock_pack, bedrock_names = _verified_zip(pack_path, PACK_SHA256, "Static-assets resource pack")
    try:
        if sha256_file(extension_path) != EXTENSION_SHA256:
            raise ValueError("Static-assets extension hash differs from the reviewed candidate build")
        with zipfile.ZipFile(extension_path) as extension_archive:
            if extension_archive.testzip() is not None:
                raise ValueError("Static-assets extension failed ZIP CRC verification")

        delegation_report = vanilla.analyze_native_vanilla_delegations(
            index["contexts"], source_names, source_archive.read,
            base_mapping, bedrock_names)
        mapping_candidate, comparison = apply_native_fallback_omissions(
            base_mapping, static_mapping, delegation_report, static_ledger["changed_keys"])
        mapping_body = encode(mapping_candidate)

        # Re-run the pinned Geyser v2 mapping validator against the exact emitted
        # bytes using a private temporary copy; the final output remains fresh.
        (ROOT / "build").mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".native-fallback-validation-", dir=ROOT / "build") as tempdir:
            temp_mapping = Path(tempdir) / mapping_output.name
            temp_mapping.write_bytes(mapping_body)
            validation = geyser_mapping.build_report(
                base_mapping_path, temp_mapping,
                expected_row_omissions=vanilla.mapping_deletion_keys(delegation_report))
        validation["candidate_mapping"]["file"] = mapping_output.name

        static_artifacts = {
            "resource_pack": {
                "file": static_report["combined_pack"]["file"],
                "bytes": static_report["combined_pack"]["bytes"],
                "sha256": sha256_file(pack_path),
                "reused_static_assets_candidate": True,
            },
            "extension": {
                "file": static_report["geyser_extension"]["file"],
                "bytes": static_report["geyser_extension"]["bytes"],
                "sha256": sha256_file(extension_path),
                "loads_this_mapping_sidecar": False,
            },
            "original_static_assets_mapping": {
                "file": static_mapping_path.name,
                "bytes": len(static_mapping_raw),
                "sha256": sha256(static_mapping_raw),
            },
            "original_static_assets_build_report": {
                "file": static_report_path.name,
                "bytes": len(static_report_raw),
                "sha256": sha256(static_report_raw),
            },
        }
        report = {
            "schema": 1,
            "result": RESULT,
            "input": {
                "source_archive": {"file": source_path.name, "bytes": len(source_raw),
                                   "sha256": sha256(source_raw)},
                "attachable_index": {"file": index_path.name, "bytes": len(index_raw),
                                     "sha256": sha256(index_raw)},
                "base_mapping": {"file": base_mapping_path.name, "bytes": len(base_mapping_raw),
                                 "sha256": sha256(base_mapping_raw)},
            },
            "reused_static_assets_candidate": static_artifacts,
            "vanilla_delegation": delegation_report,
            "geyser_mapping_candidate": {
                "file": mapping_output.name,
                "bytes": len(mapping_body),
                "sha256": sha256(mapping_body),
                "format_version": mapping_candidate["format_version"],
                "java_carriers": comparison["candidate"]["java_carriers"],
                "mapping_rows": comparison["candidate"]["mapping_rows"],
                "base_legacy_rows_rebound_to_candidate_assets": comparison["row_changes"],
                "native_vanilla_legacy_rows_omitted": comparison["row_omissions"],
                "unchanged_rows_preserved": comparison["preserved_row_count"],
                "loaded_by_extension": False,
                "candidate_mapping_installed_or_loaded": False,
            },
            "geyser_mapping_validation": validation,
            "runtime_acceptance": {
                "geyser_java_parser_executed": False,
                "candidate_mapping_loaded_by_geyser": False,
                "paper_or_itemsadder_runtime_started": False,
                "bedrock_client_visual_result_received": False,
                "live_modelengine_producer_connected": False,
                "staging_server_modified_by_build": False,
            },
            "release_gate": {
                "full_conversion_complete": False,
                "source_verified_vanilla_contexts_delegated": delegation_report["summary"]["native_vanilla_contexts_delegated"],
                "source_verified_vanilla_contexts_held": delegation_report["summary"]["native_vanilla_contexts_held"],
                "native_vanilla_rows_omitted": comparison["row_omissions"],
                "candidate_mapping_installed_or_loaded": False,
                "automatic_itemsadder_modelengine_integration": False,
                "live_geyser_acceptance": False,
                "bedrock_client_visual_acceptance": False,
                "server_modified": False,
                "remaining": [
                    "Locate and wire the real ItemsAdder host path to committed ModelEngine R4.0.6 renderer frames and a serial Geyser transport; the checked-in helper/fake-host tests do not establish this call site.",
                    "Resolve or explicitly exclude the 74 held index-wide vanilla item/block contexts (48 leather-armor contexts with equippable-component rows, one potion-content tint context, and source/mapping cases blocked by Geyser's lower-bound legacy predicates), plus the separate 15 generated-layer/GUI-adapter index contexts.",
                    "Reconcile this index-wide 75-context analysis with the equipment-stage report's separate 26 pending generated-vanilla contexts; that stage count is not overwritten by this sidecar report.",
                    "Address 49 whole-actor holds, 1,270 regular pending contexts, 23 special occurrences, and remaining items/armor/UI/effect/font/audio conversions.",
                    "Install the replacement sidecar and matching resource pack on isolated Paper/Geyser staging; verify actual Geyser parsing, Java item components, vanilla fallback, all candidate assets, and Bedrock 26.66 visual/state behavior.",
                ],
            },
            "scope_note": "This is a separately named full replacement mapping sidecar derived from the existing static-assets candidate. It reuses that candidate pack and extension; the extension does not load this JSON. It is static evidence only and is not a test-only release.",
        }
        report_body = encode(report)
        _publish_fresh({mapping_output: mapping_body, report_output: report_body})
        return report
    finally:
        bedrock_pack.close()
        source_archive.close()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pack", type=Path, default=SOURCE_PACK)
    parser.add_argument("--attachable-index", type=Path, default=ATTACHABLE_INDEX)
    parser.add_argument("--base-mapping", type=Path, default=BASE_MAPPING)
    parser.add_argument("--static-mapping", type=Path, default=STATIC_MAPPING)
    parser.add_argument("--static-report", type=Path, default=STATIC_REPORT)
    parser.add_argument("--mapping-output", type=Path, default=MAPPING_OUTPUT)
    parser.add_argument("--report-output", type=Path, default=REPORT_OUTPUT)
    args = parser.parse_args(argv)
    try:
        report = build(args.source_pack, args.attachable_index, args.base_mapping,
                       args.static_mapping, args.static_report, args.mapping_output,
                       args.report_output)
        print(encode({
            "result": report["result"],
            "mapping": report["geyser_mapping_candidate"],
            "vanilla_delegation": report["vanilla_delegation"]["summary"],
            "mapping_diff": report["geyser_mapping_validation"]["candidate_diff"],
            "release_gate": report["release_gate"],
        }).decode(), end="")
        return 2
    except (ValueError, OSError, KeyError, TypeError, IndexError, OverflowError,
            zipfile.BadZipFile, RuntimeError, json.JSONDecodeError, gzip.BadGzipFile) as error:
        print("TEST5 native-vanilla fallback candidate build refused: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
