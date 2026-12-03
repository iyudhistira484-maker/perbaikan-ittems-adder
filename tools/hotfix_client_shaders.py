#!/usr/bin/env python3
"""Temporary recovery for the reported Minecraft 1.21.11 shader reload failure.

Copy an actual generated.zip, removing ONLY the rendertype_text/rendertype_leash
core overrides (vertex, fragment and old program JSON), including declared
resource-pack overlays. Minecraft can then use its own vanilla shader pair.

This is NOT a 1.21.11 pack migration or a renderer test. Custom effects supplied
by these two shaders are disabled. Metadata, models, textures, fonts and all
other entries are preserved byte-for-byte when uncompressed. No dependencies
outside the Python 3.10+ standard library; no network access or extraction.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import zipfile
import zlib

CLIENT_VERSION = "1.21.11"
MAX_ZIP = 250 * 1024 * 1024
MAX_UNPACKED = 1024 * 1024 * 1024
MAX_ENTRY = 128 * 1024 * 1024
MAX_ENTRIES = 20000
MAX_METADATA = 1024 * 1024
CHUNK = 1024 * 1024
SHADER_ROOT = "assets/minecraft/shaders/"
TARGETS = frozenset(
    f"{SHADER_ROOT}core/{name}.{extension}"
    for name in ("rendertype_text", "rendertype_leash")
    for extension in ("vsh", "fsh", "json")
)
# These are the complete shared imports of the vanilla text/leash shader pair
# at mcmeta commit c5b876288e0df01b5cd5798434b066ab97eff88c (1.21.11-assets).
VANILLA_IMPORTS = frozenset(
    f"{SHADER_ROOT}include/{name}.glsl"
    for name in ("fog", "dynamictransforms", "projection")
)
LIMITATIONS = [
    "Temporary vanilla fallback: custom text effects and custom leash hiding are disabled.",
    "All declared overlays are included; this copy also loses these shader effects on older clients.",
    "pack.mcmeta is unchanged. This does not convert item models, equipment, fonts or atlases to 1.21.11.",
    "Other shader overrides and other active packs/mods may still cause reload failures.",
    "A real client reload and a matching upload to the external host are still required.",
    "A later /iazip can regenerate the old shaders; apply the recovery again to the new build or fix the generator.",
]


def sha_file(path):
    sha1, sha256 = hashlib.sha1(), hashlib.sha256()
    with Path(path).open("rb") as source:
        while data := source.read(CHUNK):
            sha1.update(data)
            sha256.update(data)
    return {"sha1": sha1.hexdigest(), "sha256": sha256.hexdigest()}


def safe_path(name, *, directory=False):
    value = name[:-1] if directory and name.endswith("/") else name
    if (not value or "\\" in value or ":" in value
            or any(ord(character) < 32 or ord(character) == 127 for character in value)
            or any(part in ("", ".", "..") for part in value.split("/"))):
        raise ValueError(f"Unsafe ZIP/overlay path: {name!r}")


def unique_json(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"Non-finite JSON number: {value}")


def inspect_archive(archive):
    """Plan a deliberately narrow fallback; ambiguous packs need manual review."""
    entries = archive.infolist()
    if len(entries) > MAX_ENTRIES or sum(entry.file_size for entry in entries) > MAX_UNPACKED:
        raise ValueError("ZIP exceeds the entry-count or unpacked-size safety limit")
    seen = set()
    for entry in entries:
        name = entry.filename
        safe_path(name, directory=entry.is_dir())
        if entry.orig_filename != name:
            raise ValueError(f"Truncated ZIP filename: {entry.orig_filename!r}")
        if name in seen:
            raise ValueError(f"Duplicate ZIP entry: {name}")
        seen.add(name)
        if entry.flag_bits & 1:
            raise ValueError(f"Encrypted ZIP entry: {name}")
        if entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            raise ValueError(f"Unsupported Minecraft ZIP compression: {name}")
        kind = stat.S_IFMT(entry.external_attr >> 16)
        if kind not in (0, stat.S_IFREG, stat.S_IFDIR):
            raise ValueError(f"Non-regular ZIP entry (for example a symlink): {name}")
        if entry.file_size > MAX_ENTRY:
            raise ValueError(f"ZIP entry exceeds the size safety limit: {name}")
        if entry.is_dir() and entry.file_size:
            raise ValueError(f"Directory entry contains data: {name}")
    if "pack.mcmeta" not in seen or not any(
        name.startswith("assets/") and not name.endswith("/") for name in seen
    ):
        raise ValueError("Use the actual /iazip generated.zip with pack.mcmeta and assets/ at root, NOT a SERVER-FILES ZIP")
    if archive.getinfo("pack.mcmeta").file_size > MAX_METADATA:
        raise ValueError("pack.mcmeta exceeds the metadata safety limit")
    metadata = json.loads(archive.read("pack.mcmeta"), object_pairs_hook=unique_json,
                          parse_constant=reject_constant)
    if not isinstance(metadata, dict) or not isinstance(metadata.get("pack"), dict):
        raise ValueError("pack.mcmeta must contain a pack object")
    # A filter could prevent a lower-priority vanilla resource from being used.
    # Do not silently rewrite filters or claim a reliable fallback in that case.
    filters = metadata.get("filter", {})
    if not isinstance(filters, dict) or filters.get("block", []) != []:
        raise ValueError("Resource filters need manual review before using a vanilla shader fallback")
    overlays = metadata.get("overlays", {})
    if not isinstance(overlays, dict) or not isinstance(overlays.get("entries", []), list):
        raise ValueError("Invalid overlays.entries in pack.mcmeta")
    prefixes = [""]
    for overlay in overlays.get("entries", []):
        if not isinstance(overlay, dict) or not isinstance(overlay.get("directory"), str):
            raise ValueError("Every overlay must have a directory string")
        directory = overlay["directory"]
        safe_path(directory)
        prefix = directory + "/"
        if prefix in prefixes:
            raise ValueError(f"Duplicate overlay directory: {directory}")
        prefixes.append(prefix)
    target_paths = {prefix + name for prefix in prefixes for name in TARGETS}
    removed = sorted(seen & target_paths)
    if not removed:
        raise ValueError("No targeted text/leash shader overrides found; no hotfix written. Check the actual hosted pack and other selected packs")
    shared = sorted(seen & {prefix + name for prefix in prefixes for name in VANILLA_IMPORTS})
    if shared:
        raise ValueError("Shared vanilla shader imports are also overridden; manual review required: " + ", ".join(shared))
    remaining_shaders = sorted(
        name for name in seen - set(removed) if not name.endswith("/")
        and any(name.startswith(prefix + SHADER_ROOT) for prefix in prefixes)
    )
    return entries, metadata, prefixes[1:], removed, remaining_shaders


def copy_member(archive, entry, output=None):
    """Read even removed files to check CRC, hashing uncompressed member bytes."""
    digest = hashlib.sha256()
    size = 0
    with archive.open(entry) as source:
        while data := source.read(CHUNK):
            size += len(data)
            if size > MAX_ENTRY or size > entry.file_size:
                raise ValueError(f"Unexpected expanded size for {entry.filename}")
            digest.update(data)
            if output is not None:
                output.write(data)
    if size != entry.file_size:
        raise ValueError(f"Truncated ZIP member: {entry.filename}")
    return digest.hexdigest()


def publish_new(source, destination):
    """Exclusive creation: never overwrite an existing file, including a symlink."""
    created = False
    try:
        with Path(source).open("rb") as reader, Path(destination).open("xb") as writer:
            created = True
            shutil.copyfileobj(reader, writer, CHUNK)
    except BaseException:
        if created:
            Path(destination).unlink(missing_ok=True)
        raise


def hotfix_pack(source, output):
    source, output = Path(source), Path(output)
    receipt = output.with_name(output.name + ".report.json")
    if source.resolve() in (output.resolve(), receipt.resolve()):
        raise ValueError("Input and output must be different; the original pack is the rollback copy")
    for destination in (output, receipt):
        if destination.exists() or destination.is_symlink():
            raise ValueError(f"Refusing to overwrite {destination}; choose a new output name")
    if not source.is_file():
        raise ValueError(f"Input is not a file: {source}")
    if source.stat().st_size > MAX_ZIP:
        raise ValueError("Input ZIP exceeds the 250 MiB safety limit")
    original_hashes = sha_file(source)
    with zipfile.ZipFile(source) as original:
        entries, metadata, overlays, removed, other_shaders = inspect_archive(original)
        removed_set = set(removed)
        missing_families = sorted({"rendertype_text", "rendertype_leash"}
                                  - {Path(name).stem for name in removed})
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".shader-hotfix-", dir=output.parent) as temporary:
            temporary = Path(temporary)
            staged_zip = temporary / "patched.zip"
            staged_receipt = temporary / "report.json"
            preserved_hashes = {}
            removed_records = []
            with zipfile.ZipFile(staged_zip, "w") as patched:
                patched.comment = original.comment
                for entry in entries:
                    if entry.filename in removed_set:
                        removed_records.append({"path": entry.filename, "bytes": entry.file_size,
                                                "sha256": copy_member(original, entry)})
                    else:
                        with patched.open(copy.copy(entry), "w") as writer:
                            preserved_hashes[entry.filename] = copy_member(original, entry, writer)
            if staged_zip.stat().st_size > MAX_ZIP:
                raise ValueError("Output ZIP exceeds the 250 MiB safety limit")
            # Check every surviving entry after writing, not just the ZIP header.
            with zipfile.ZipFile(staged_zip) as patched:
                if patched.namelist() != [entry.filename for entry in entries if entry.filename not in removed_set]:
                    raise ValueError("Output member list differs from the planned hotfix")
                for entry in patched.infolist():
                    if copy_member(patched, entry) != preserved_hashes[entry.filename]:
                        raise ValueError(f"Output changed a preserved member: {entry.filename}")
            if sha_file(source) != original_hashes:
                raise ValueError("Input changed during patching; copy a finished /iazip build and retry")
            report = {
                "operation": "temporary_vanilla_text_and_leash_shader_fallback",
                "reported_client": CLIENT_VERSION,
                "input": {"path": str(source), **original_hashes},
                "output": {"path": str(output), **sha_file(staged_zip)},
                "removed": sorted(removed_records, key=lambda item: item["path"]),
                "overlay_directories_in_scope": [prefix[:-1] for prefix in overlays],
                "target_shader_families_not_found": missing_families,
                "remaining_minecraft_shader_files": other_shaders,
                "pack_metadata_unchanged": True,
                "original_pack_metadata": metadata["pack"],
                "preserved_entries": len(preserved_hashes),
                "preserved_member_bytes_verified": True,
                "zip_crc_checked": True,
                "minecraft_client_tested": False,
                "full_1_21_11_compatibility_certified": False,
                "missing_artwork_repaired": False,
                "limitations": LIMITATIONS,
            }
            staged_receipt.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            publish_new(staged_zip, output)
            try:
                publish_new(staged_receipt, receipt)
            except BaseException:
                output.unlink(missing_ok=True)
                raise
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Actual generated.zip, not a server-files bundle")
    parser.add_argument("--output", type=Path, required=True, help="New ZIP filename; never overwritten")
    args = parser.parse_args(argv)
    try:
        report = hotfix_pack(args.input, args.output)
    except (OSError, ValueError, RuntimeError, NotImplementedError, zipfile.BadZipFile, zlib.error) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {args.output}; original pack unchanged.")
    for item in report["removed"]:
        print(f"  Removed override: {item['path']}")
    print(f"Verified {report['preserved_entries']} preserved entries; SHA256 {report['output']['sha256']}")
    print(f"Report: {args.output}.report.json")
    if report["target_shader_families_not_found"]:
        print("WARNING: Not found in this ZIP: " + ", ".join(report["target_shader_families_not_found"])
              + ". Another selected pack/mod or a different hosted ZIP may supply the failing override.")
    if report["remaining_minecraft_shader_files"]:
        print("WARNING: Other Minecraft shader files remain; see report before assuming reload will pass.")
    print("TEMPORARY FALLBACK ONLY: custom shader effects are disabled; 1.21.11 compatibility is NOT certified.")
    print("Test the new ZIP in a clean client, then upload these exact bytes to the external host.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
