#!/usr/bin/env python3
"""Build a combined TEST5 Bedrock resource-pack candidate plus Geyser actor catalog.

This merges the already-reviewed TEST5 conversion pack with 1,075 eligible
R4.0.6 dual-rotation actor assets and compiles a Geyser extension that registers
them for explicit operator previews. It does NOT install a server plugin,
translate Java item_display, connect live ModelEngine instances, activate the 49
source-held actors, or claim Bedrock visual acceptance/full conversion.

Successful builds intentionally return exit code 2 while those runtime and
source-completeness gates remain open. Outputs are fresh-only and deterministic.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tarfile
import tempfile
import uuid
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import bedrock_actor_bindings as actors  # noqa: E402
import bedrock_display_transforms as display  # noqa: E402
import bedrock_r406_geyser as geyser  # noqa: E402
import bedrock_runtime_bridge as runtime  # noqa: E402
from bedrock_target import digest, encode  # noqa: E402

RESULT = "BUILT_TEST5_BASE_PACK_PLUS_1075_ACTOR_CANDIDATE_NOT_FULL_RUNTIME_PORT"
INPUT = ROOT / "private-inputs/ItemsAdder-CLIENT-TEST5-26.3.zip"
INPUT_BYTES = 20_467_595
INPUT_SHA256 = "0465dd190079ea6d9547f7edd697ed06a5d7fa8c85cbc8e8416c8f66e9f68d81"
BASE_PACK = ROOT / "deliverables/ItemsAdder-TEST5-26.3.mcpack"
BASE_PACK_BYTES = 47_386_046
BASE_PACK_SHA256 = "ca4744ca392d43b0bb234e8c9dd11b22cf9f0b128131d3ab889156bdb92fcfe0"
BASE_MAPPING = ROOT / "deliverables/ItemsAdder-TEST5-26.3-items_v2.json"
BASE_MAPPING_SHA256 = "17baf000fdd589dcfacb0a11fef4f03b2f4f8fc825536c08262f70b394770ad4"
PACK_FILE = "ItemsAdder-TEST5-26.3-geyser-actor-candidate.mcpack"
PACK_OUTPUT = ROOT / "deliverables" / PACK_FILE
EXTENSION_FILE = "ItemsAdder-TEST5-26.3-geyser-actor-candidate-extension.jar"
EXTENSION_OUTPUT = ROOT / "deliverables" / EXTENSION_FILE
REPORT_OUTPUT = ROOT / "reports/bedrock-test5-geyser-actor-candidate.json"
EXTENSION_ROOT = ROOT / "bridge/r406-geyser-candidate-extension"
EXTENSION_SOURCE = EXTENSION_ROOT / "src/main/java/org/itemsadder/port/r406/geyser/extension/Test5ActorCatalogExtension.java"
EXTENSION_DESCRIPTOR = EXTENSION_ROOT / "src/main/resources/extension.yml"
EXTENSION_ID = "ia-port-test5-actors"
EXTENSION_NAME = "ItemsAdder-TEST-Actor-Catalog"
EXTENSION_MAIN = "org.itemsadder.port.r406.geyser.extension.Test5ActorCatalogExtension"
EXTENSION_API = "2.11.0"
EXTENSION_VERSION = "0.2.0"
GEYSER_COMMIT = "dad26db885a0a5ef53f244a4e1b635b5f275d7a2"
PACK_VERSION = (1, 58, 66)
NATIVE_ACTORS = 1075
WHOLE_HOLDS = 49
GRAPH_ENTRIES = 1135
SOURCE_PIECES = 1124
MAX_STAGE_MEMBERS = 20_000
MAX_STAGE_BYTES = 512 * 1024 * 1024
MAX_PACK_ENTRIES = 30_000
MAX_PACK_BYTES = 768 * 1024 * 1024


def sha256(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def safe_pack_path(name: str) -> str:
    runtime.safe(name)
    path = PurePosixPath(name)
    if name.startswith("/") or name.endswith("/") or "\\" in name:
        raise ValueError("Invalid resource-pack file path")
    return path.as_posix()


def zip_bytes(entries: dict[str, bytes]) -> bytes:
    if len(entries) > MAX_PACK_ENTRIES or sum(map(len, entries.values())) > MAX_PACK_BYTES:
        raise ValueError("Combined resource pack exceeds its bounded archive budget")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, body in sorted(entries.items()):
            safe_pack_path(name)
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, body, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return buffer.getvalue()


def output_paths(pack_output=PACK_OUTPUT, extension_output=EXTENSION_OUTPUT, report_output=REPORT_OUTPUT):
    outputs = {
        "pack": Path(pack_output),
        "extension": Path(extension_output),
        "report": Path(report_output),
    }
    if outputs["pack"].suffix != ".mcpack":
        raise ValueError("Combined resource-pack candidate must end .mcpack")
    if not outputs["extension"].name.endswith("-geyser-actor-candidate-extension.jar"):
        raise ValueError("Extension must be clearly named as an actor-catalog candidate")
    if outputs["report"].suffix != ".json":
        raise ValueError("Build report must be JSON")
    if len({path.resolve() for path in outputs.values()}) != 3:
        raise ValueError("Output paths must be distinct")
    return outputs


def validate_descriptor(raw: bytes) -> dict[str, str]:
    try:
        lines = raw.decode("ascii").splitlines()
    except UnicodeDecodeError as error:
        raise ValueError("Geyser extension descriptor must be ASCII") from error
    fields = {}
    required = {"id", "name", "main", "api", "version"}
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        key, separator, value = stripped.partition(":")
        key = key.strip()
        if separator and key in required:
            if key in fields:
                raise ValueError("Geyser extension descriptor repeats a required field")
            fields[key] = value.strip()
    if re.fullmatch(r"[A-Za-z_.-]+", fields.get("name", "")) is None:
        raise ValueError("Invalid Geyser extension name; it must match ^[A-Za-z_.-]+$")
    expected = {"id": EXTENSION_ID, "name": EXTENSION_NAME, "main": EXTENSION_MAIN,
                "api": EXTENSION_API, "version": EXTENSION_VERSION}
    if fields != expected:
        raise ValueError("Geyser extension descriptor differs from the reviewed actor-candidate contract")
    return fields


def _checked_input(path: Path, expected: dict) -> Path:
    return runtime.checked_file(path, expected)


def _build_stage(input_path: Path, workspace: Path) -> tuple[Path, Path, dict, dict]:
    actor_archive = workspace / "test5.actor-stage.tar.gz"
    display_archive = workspace / "test5.display-stage.tar.gz"
    env = geyser.clean_env(workspace / "empty-home")

    actor_run = subprocess.run(
        [sys.executable, str(ROOT / "tools/bedrock_actor_bindings.py"),
         "--input", str(input_path), "--output", str(actor_archive), "--cache", str(runtime.CACHE)],
        cwd=workspace, env=env, capture_output=True, timeout=1800,
    )
    if actor_run.returncode != 2:
        raise ValueError("TEST5 actor stage failed or changed gate:\n" +
                         (actor_run.stdout + actor_run.stderr).decode(errors="replace")[-16_000:])
    actor_report = json.loads(actor_run.stdout)
    if (actor_report.get("result") != actors.RESULT
            or actor_report.get("summary", {}).get("native_actor_definitions") != NATIVE_ACTORS
            or actor_report.get("summary", {}).get("whole_actor_holds") != WHOLE_HOLDS
            or actor_report.get("release_gate", {}).get("full_conversion_complete") is not False):
        raise ValueError("TEST5 actor stage no longer matches the reviewed held/eligible inventory")

    display_run = subprocess.run(
        [sys.executable, str(ROOT / "tools/bedrock_display_transforms.py"),
         "--actors", str(actor_archive), "--output", str(display_archive), "--cache", str(runtime.CACHE)],
        cwd=workspace, env=env, capture_output=True, timeout=1800,
    )
    if display_run.returncode != 2:
        raise ValueError("TEST5 dual-rotation stage failed or changed gate:\n" +
                         (display_run.stdout + display_run.stderr).decode(errors="replace")[-16_000:])
    display_report = json.loads(display_run.stdout)
    if (display_report.get("result") != display.RESULT
            or display_report.get("summary", {}).get("dual_rotation_actor_definitions") != NATIVE_ACTORS
            or display_report.get("summary", {}).get("whole_actor_holds") != WHOLE_HOLDS
            or display_report.get("release_gate", {}).get("full_conversion_complete") is not False):
        raise ValueError("TEST5 dual-rotation stage differs from the reviewed inventory")
    return actor_archive, display_archive, actor_report, display_report


def _read_stage_member(archive: tarfile.TarFile, by_name: dict, artifacts: dict,
                       stage_path: str, record: dict | None = None) -> bytes:
    runtime.safe(stage_path)
    member = by_name.get(stage_path)
    expected = artifacts.get(stage_path)
    if member is None or not isinstance(expected, dict):
        raise ValueError("Required resource is absent from the stage hash ledger: " + stage_path)
    if record is not None and expected != {"bytes": record.get("bytes"), "sha256": record.get("sha256")}:
        raise ValueError("Actor resource record disagrees with the stage artifact ledger")
    if member.size != expected.get("bytes"):
        raise ValueError("Stage member size differs from its hash ledger")
    stream = archive.extractfile(member)
    if stream is None:
        raise ValueError("Stage member cannot be read")
    body = stream.read(member.size + 1)
    if len(body) != member.size or sha256(body) != expected.get("sha256"):
        raise ValueError("Stage member bytes differ from its complete artifact hash ledger")
    return body


def read_full_display_stage(display_archive: Path) -> tuple[dict[str, bytes], dict]:
    with tarfile.open(display_archive, "r:gz") as archive:
        members = archive.getmembers()
        regular_bytes = sum(member.size for member in members if member.isfile())
        if len(members) > MAX_STAGE_MEMBERS or regular_bytes > MAX_STAGE_BYTES:
            raise ValueError("Dual-rotation stage exceeds the bounded archive inventory")
        by_name = {}
        for member in members:
            path = PurePosixPath(member.name)
            if (not member.name or path.is_absolute() or path.as_posix() != member.name
                    or any(part in {"", ".", ".."} for part in member.name.split("/"))
                    or member.issym() or member.islnk() or member.isdev()
                    or not (member.isfile() or member.isdir())):
                raise ValueError("Noncanonical, linked, or non-file actor-stage member refused")
            if member.name in by_name:
                raise ValueError("Duplicate actor-stage member refused")
            if member.isfile():
                by_name[member.name] = member

        ledger_member = by_name.get("display-stage.json")
        if ledger_member is None or ledger_member.size > 32 * 1024 * 1024:
            raise ValueError("Dual-rotation stage ledger is missing or oversized")
        stream = archive.extractfile(ledger_member)
        if stream is None:
            raise ValueError("Dual-rotation stage ledger cannot be read")
        ledger = json.loads(stream.read(ledger_member.size + 1))
        artifacts = ledger.get("artifacts_excluding_this_ledger")
        actor_rows = ledger.get("actors")
        if not isinstance(artifacts, dict) or not isinstance(actor_rows, list):
            raise ValueError("Dual-rotation stage lacks an artifact hash ledger or actor rows")
        if (len(actor_rows) != SOURCE_PIECES or len(artifacts) < 3_000
                or ledger.get("summary", {}).get("dual_rotation_actor_definitions") != NATIVE_ACTORS
                or ledger.get("summary", {}).get("whole_actor_holds") != WHOLE_HOLDS
                or ledger.get("native_contract", {}).get("property_count") != 16
                or ledger.get("release_gate", {}).get("full_conversion_complete") is not False):
            raise ValueError("Dual-rotation actor inventory/ABI/gate differs from the reviewed candidate")

        rows_by_context = {}
        eligible = held = 0
        for row in actor_rows:
            context = row.get("context_id")
            if not isinstance(context, str) or not re.fullmatch(r"[0-9a-f]{32}", context) or context in rows_by_context:
                raise ValueError("Actor context identity is invalid or duplicated")
            rows_by_context[context] = row
            holds = row.get("held_reasons")
            files = row.get("files")
            if not isinstance(holds, list) or not isinstance(files, dict):
                raise ValueError("Actor hold/file ledger is malformed")
            if holds:
                held += 1
                if row.get("native_identifier") is not None or files:
                    raise ValueError("Source-held actor cannot carry partial/native resource bindings")
            else:
                eligible += 1
                if (row.get("native_identifier") != "ia_port:me4_" + context
                        or set(files) != {"controllers", "entity", "geometry"}):
                    raise ValueError("Eligible actor lacks its exact entity/controller/geometry set")
                for kind, record in files.items():
                    if not isinstance(record, dict) or not isinstance(record.get("path"), str):
                        raise ValueError("Actor file record is malformed")
                    body = _read_stage_member(archive, by_name, artifacts, record["path"], record)
                    if kind == "entity":
                        entity_doc = json.loads(body)
                        description = entity_doc.get("minecraft:client_entity", {}).get("description", {})
                        if description.get("identifier") != row["native_identifier"]:
                            raise ValueError("Client-entity identifier does not match its native actor registration")
        if (len(rows_by_context), eligible, held) != (SOURCE_PIECES, NATIVE_ACTORS, WHOLE_HOLDS):
            raise ValueError("Complete TEST5 dual-rotation inventory is not 1,075 eligible + 49 held actors")

        payloads = {}
        source_count = 0
        for stage_path in sorted(artifacts):
            if not stage_path.startswith("resource_pack/"):
                continue
            body = _read_stage_member(archive, by_name, artifacts, stage_path)
            relative = safe_pack_path(stage_path.removeprefix("resource_pack/"))
            if relative in payloads:
                raise ValueError("Duplicate resource-pack path after stripping internal prefix")
            payloads[relative] = body
            source_count += 1
        if source_count != len(payloads) or len(payloads) < 3_000:
            raise ValueError("Resource pack asset inventory is incomplete")

    # Cross-check every runtime resource reference from all 1,075 actor entities.
    actor_entities = [row for row in actor_rows if not row["held_reasons"]]
    entity_paths = set()
    geometry_paths = set()
    controller_paths = set()
    for row in actor_entities:
        files = row["files"]
        entity_path = files["entity"]["path"].removeprefix("resource_pack/")
        geometry_path = files["geometry"]["path"].removeprefix("resource_pack/")
        controller_path = files["controllers"]["path"].removeprefix("resource_pack/")
        entity_paths.add(entity_path); geometry_paths.add(geometry_path); controller_paths.add(controller_path)
        entity_doc = json.loads(payloads[entity_path])
        description = entity_doc["minecraft:client_entity"]["description"]
        for texture_value in description.get("textures", {}).values():
            if not isinstance(texture_value, str):
                raise ValueError("Entity texture reference must be a string")
            texture_path = safe_pack_path(texture_value)
            if not texture_path.endswith(".png"):
                texture_path += ".png"
            if texture_path not in payloads:
                raise ValueError("Actor refers to a texture absent from the combined resource pack")
        for relative in description.get("geometry", {}).values():
            if not isinstance(relative, str):
                raise ValueError("Entity geometry reference must be a string")
        for relative in description.get("render_controllers", []):
            if isinstance(relative, str):
                controller_id = relative
            elif isinstance(relative, dict):
                controller_id = next(iter(relative), None)
            else:
                raise ValueError("Entity render-controller reference is malformed")
            controller_doc = json.loads(payloads[controller_path])
            if controller_id not in controller_doc.get("render_controllers", {}):
                raise ValueError("Actor refers to a controller not found in its companion file")
    if (len(entity_paths), len(geometry_paths), len(controller_paths)) != (NATIVE_ACTORS,) * 3:
        raise ValueError("Not every eligible actor has a unique entity/geometry/controller file")
    animation_path = "animations/ia_port/displays/pose.animation.json"
    material_path = "materials/ia_actor.material"
    if animation_path not in payloads:
        raise ValueError("Shared dual-rotation pose animation is missing")
    if material_path not in payloads:
        raise ValueError("Shared actor material definitions are missing")
    animation_doc = json.loads(payloads[animation_path])
    animation_ids = set(animation_doc.get("animations", {}))
    material_doc = json.loads(payloads[material_path])
    material_ids = {name.split(":", 1)[0] for name in material_doc.get("materials", {}) if ":" in name}

    for row in actor_entities:
        files = row["files"]
        entity_path = files["entity"]["path"].removeprefix("resource_pack/")
        geometry_path = files["geometry"]["path"].removeprefix("resource_pack/")
        controller_path = files["controllers"]["path"].removeprefix("resource_pack/")
        entity_doc = json.loads(payloads[entity_path])
        description = entity_doc["minecraft:client_entity"]["description"]
        geometry_doc = json.loads(payloads[geometry_path])
        geometry_ids = {item.get("description", {}).get("identifier")
                        for item in geometry_doc.get("minecraft:geometry", [])}
        if not set(description.get("geometry", {}).values()).issubset(geometry_ids):
            raise ValueError("Actor entity references a geometry identifier absent from its geometry JSON")
        animation_values = set(description.get("animations", {}).values())
        if not animation_values.issubset(animation_ids):
            raise ValueError("Actor entity references an animation absent from the shared animation JSON")
        if not {value.split(":", 1)[0] for value in description.get("materials", {}).values()}.issubset(material_ids):
            raise ValueError("Actor entity references a material absent from the shared material file")
        entity_texture_aliases = set(description.get("textures", {}))
        entity_geometry_aliases = set(description.get("geometry", {}))
        entity_material_aliases = set(description.get("materials", {}))
        controller_doc = json.loads(payloads[controller_path])
        for controller_row in description.get("render_controllers", []):
            controller_id = next(iter(controller_row), None) if isinstance(controller_row, dict) else controller_row
            controller = controller_doc.get("render_controllers", {}).get(controller_id)
            if not isinstance(controller, dict):
                raise ValueError("Actor entity references a controller absent from its companion JSON")
            geometry_alias = controller.get("geometry", "")
            if not geometry_alias.startswith("geometry.") or geometry_alias.removeprefix("geometry.") not in entity_geometry_aliases:
                raise ValueError("Actor render controller references an unknown geometry alias")
            for material_row in controller.get("materials", []):
                if not isinstance(material_row, dict):
                    raise ValueError("Actor render-controller material row is malformed")
                for value in material_row.values():
                    alias = value.removeprefix("material.") if isinstance(value, str) else ""
                    if alias not in entity_material_aliases:
                        raise ValueError("Actor render controller references an unknown material alias")
            texture_arrays = controller.get("arrays", {}).get("textures", {})
            if not isinstance(texture_arrays, dict):
                raise ValueError("Actor render-controller texture arrays are malformed")
            for array_name, array_values in texture_arrays.items():
                if (not isinstance(array_name, str) or not array_name.startswith("array.")
                        or not isinstance(array_values, list) or not array_values):
                    raise ValueError("Actor render-controller texture array is malformed")
                for array_value in array_values:
                    alias = array_value.removeprefix("texture.") if isinstance(array_value, str) else ""
                    if alias not in entity_texture_aliases:
                        raise ValueError("Actor render-controller texture array references an unknown alias")
            for value in controller.get("textures", []):
                if not isinstance(value, str):
                    raise ValueError("Actor render-controller texture reference is malformed")
                if value.startswith("array."):
                    array_name, separator, expression = value.partition("[")
                    if (not separator or not expression.endswith("]")
                            or array_name not in texture_arrays or not texture_arrays[array_name]):
                        raise ValueError("Actor render controller references an unknown texture array")
                    continue
                alias = value.removeprefix("texture.")
                if alias not in entity_texture_aliases:
                    raise ValueError("Actor render controller references an unknown texture alias")

    summary = {
        "source_item_pieces": SOURCE_PIECES,
        "native_actor_definitions": eligible,
        "whole_actor_holds": held,
        "actor_entity_files": len(entity_paths),
        "actor_geometry_files": len(geometry_paths),
        "actor_controller_files": len(controller_paths),
        "resource_pack_files": len(payloads),
        "resource_pack_uncompressed_bytes": sum(map(len, payloads.values())),
        "resource_pack_path_counts": _path_counts(payloads),
    }
    return payloads, {"summary": summary, "stage_result": ledger.get("result"),
                      "stage_reference_sha256": ledger.get("reference_sha256"),
                      "release_gate": ledger["release_gate"]}


def _path_counts(payloads: dict[str, bytes]) -> dict[str, int]:
    counts = {}
    for name in payloads:
        root = name.split("/", 1)[0]
        counts[root] = counts.get(root, 0) + 1
    return dict(sorted(counts.items()))


def validate_base_mapping(mapping_path: Path) -> dict:
    raw = _checked_input(mapping_path, {"bytes": 780_495, "sha256": BASE_MAPPING_SHA256}).read_bytes()
    mapping = json.loads(raw)
    if mapping.get("format_version") != 2 or not isinstance(mapping.get("items"), dict):
        raise ValueError("Pinned Geyser custom-item mapping has an unexpected schema")
    entries = []
    identifiers = set()
    mapping_types = {}
    for java_item, rows in mapping["items"].items():
        if not isinstance(java_item, str) or not isinstance(rows, list):
            raise ValueError("Geyser item mapping row is malformed")
        for row in rows:
            kind = row.get("type")
            bedrock_identifier = row.get("bedrock_identifier")
            if kind not in {"legacy", "definition"} or not isinstance(bedrock_identifier, str):
                raise ValueError("Unexpected custom-item mapping type")
            if bedrock_identifier in identifiers:
                raise ValueError("Duplicate custom Bedrock item identifier in pinned mapping")
            identifiers.add(bedrock_identifier)
            if kind == "legacy":
                model = row.get("custom_model_data")
                if isinstance(model, bool) or not isinstance(model, (int, float)):
                    raise ValueError("Legacy custom item lacks numeric custom_model_data")
            else:
                predicates = row.get("predicate")
                if (not isinstance(predicates, list) or not predicates
                        or row.get("predicate_strategy") not in {"and", "or"}
                        or not isinstance(row.get("model"), str)):
                    raise ValueError("Definition-style custom item lacks its reviewed predicate/model")
                thresholds = [part.get("threshold") for part in predicates
                              if isinstance(part, dict) and part.get("type") == "range_dispatch"]
                if not thresholds or any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in thresholds):
                    raise ValueError("Definition-style item has no numeric range-dispatch predicate")
            mapping_types[kind] = mapping_types.get(kind, 0) + 1
            entries.append(row)
    if len(mapping["items"]) != 30 or len(entries) != 2_350 or mapping_types != {"legacy": 2338, "definition": 12}:
        raise ValueError("Pinned Geyser mapping differs from the reviewed 30-carrier/2,350-entry mapping file")
    return {"file": mapping_path.name, "bytes": len(raw), "sha256": sha256(raw),
            "java_carriers": len(mapping["items"]), "mapped_entries": len(entries),
            "mapping_types": mapping_types,
            "type": "separate Geyser custom-item mapping; included in deliverables, not embedded into mcpack"}


def _base_pack_entries(base_path: Path) -> tuple[dict[str, bytes], dict]:
    raw = _checked_input(base_path, {"bytes": BASE_PACK_BYTES, "sha256": BASE_PACK_SHA256}).read_bytes()
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_PACK_ENTRIES or sum(info.file_size for info in infos) > MAX_PACK_BYTES:
                raise ValueError("Pinned base pack exceeds archive limits")
            entries = {}
            for info in infos:
                name = safe_pack_path(info.filename)
                if info.is_dir() or name in entries:
                    raise ValueError("Base pack has a directory/duplicate entry; refusing ambiguous merge")
                if (info.flag_bits & 0x1) != 0 or info.file_size > MAX_PACK_BYTES:
                    raise ValueError("Encrypted or oversized base resource rejected")
                unix_mode = info.external_attr >> 16
                if unix_mode and (unix_mode & 0o170000) == 0o120000:
                    raise ValueError("Symlink-like pack entry rejected")
                body = archive.read(info)
                if len(body) != info.file_size:
                    raise ValueError("Truncated base pack entry")
                entries[name] = body
            if archive.testzip() is not None:
                raise ValueError("Pinned TEST5 base pack CRC failed")
    except zipfile.BadZipFile as error:
        raise ValueError("Pinned TEST5 base pack is not a valid mcpack ZIP") from error
    if "manifest.json" not in entries or "pack_icon.png" not in entries:
        raise ValueError("Pinned TEST5 base pack lacks required manifest/icon")
    manifest = json.loads(entries["manifest.json"])
    header = manifest.get("header", {})
    modules = manifest.get("modules", [])
    expected_pack_uuid = "143730c1-c43f-5637-98e2-906090a67d1a"
    expected_module_uuid = "af87da8b-ece0-524b-9625-e7569fc1735a"
    if (header.get("uuid") != expected_pack_uuid or header.get("version") != [1, 58, 65]
            or len(modules) != 1 or modules[0].get("uuid") != expected_module_uuid
            or modules[0].get("version") != [1, 58, 65]):
        raise ValueError("TEST5 base pack manifest identity/version differs from the pinned release")
    return entries, {"bytes": len(raw), "sha256": sha256(raw), "file": base_path.name,
                     "entry_count": len(entries), "uuid": expected_pack_uuid,
                     "module_uuid": expected_module_uuid, "version": header["version"]}


def build_combined_pack(base_path: Path, payloads: dict[str, bytes]) -> tuple[bytes, dict]:
    entries, base_report = _base_pack_entries(base_path)
    collisions = []
    additions = 0
    for name, body in payloads.items():
        safe_pack_path(name)
        previous = entries.get(name)
        if previous is not None:
            if previous != body:
                raise ValueError("Refusing different-byte resource-path collision: " + name)
            collisions.append(name)
            continue
        entries[name] = body
        additions += 1

    manifest = json.loads(entries["manifest.json"])
    header = manifest["header"]
    if header.get("version") != [1, 58, 65]:
        raise ValueError("Candidate manifest base version changed during merge")
    header["version"] = list(PACK_VERSION)
    header["description"] = (header.get("description", "").rstrip()
        + "\nActor-catalog candidate: 1,075 eligible actor definitions; 49 source-held actors remain inactive; Bedrock visual acceptance pending.")
    for module in manifest["modules"]:
        module["version"] = list(PACK_VERSION)
    entries["manifest.json"] = encode(manifest)

    raw = zip_bytes(entries)
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as check:
            if check.testzip() is not None:
                raise ValueError("Combined candidate pack failed ZIP CRC verification")
            names = check.namelist()
            if len(names) != len(set(names)) or set(names) != set(entries):
                raise ValueError("Combined pack entry inventory is not exact")
            for name in names:
                if name.endswith(".json"):
                    json.loads(check.read(name))
            checked_manifest = json.loads(check.read("manifest.json"))
            if (checked_manifest["header"]["uuid"] != base_report["uuid"]
                    or checked_manifest["header"]["version"] != list(PACK_VERSION)
                    or checked_manifest["modules"][0]["version"] != list(PACK_VERSION)):
                raise ValueError("Combined pack manifest identity or bumped version differs")
            for name, old in _base_pack_entries(base_path)[0].items():
                if name == "manifest.json":
                    continue
                if sha256(check.read(name)) != sha256(old):
                    raise ValueError("Existing TEST5 resource payload changed during the merge: " + name)
    except zipfile.BadZipFile as error:
        raise ValueError("Combined actor-candidate output is not a valid mcpack") from error

    report = {
        "file": PACK_FILE,
        "bytes": len(raw),
        "sha256": sha256(raw),
        "entry_count": len(entries),
        "base": base_report,
        "header_uuid": base_report["uuid"],
        "module_uuid": base_report["module_uuid"],
        "version": list(PACK_VERSION),
        "base_payloads_preserved_except_manifest": True,
        "new_resource_entries": additions,
        "identical_path_collisions": collisions,
        "scope": "Existing TEST5 Bedrock conversion candidate plus 1,075 reviewed custom actor resources. Not full ModelEngine runtime/feature parity; 49 actors are held and no Bedrock visual acceptance is claimed.",
    }
    return raw, report


def _compile_extension(workspace: Path, support_library: Path, pack_report: dict,
                       stage_summary: dict, contract_result: str = RESULT) -> tuple[bytes, dict, dict]:
    toolchain = runtime.verify_toolchain()
    dependencies = runtime.unpack_sources(workspace / "geyser-sources")
    generated = workspace / "geyser-generated"
    runtime.generate_templates(dependencies, generated)
    roots = runtime.source_roots(dependencies, generated)
    if any(not root.is_dir() for root in roots):
        raise ValueError("Pinned Geyser API source roots are incomplete")
    api_files = (sorted(roots[0].rglob("*.java"))
                 + sorted(roots[2].rglob("*.java"))
                 + sorted(generated.rglob("*.java"))
                 + sorted((dependencies / "CloudburstMC/Math/immutable/src/main/java").rglob("*.java")))
    if len(api_files) < 250:
        raise ValueError("Pinned Geyser public API source inventory is incomplete")
    api_classes = workspace / "geyser-api-classes"
    api_command = [toolchain["java"], "-Xmx768m", "-jar", toolchain["compiler"],
                   "-source", "21", "-target", "21", "-encoding", "UTF-8", "-proc:none",
                   "-g:lines,source", "-nowarn", "-d", api_classes,
                   "-classpath", toolchain["annotation"],
                   "-sourcepath", os.pathsep.join(map(str, roots)), *api_files]
    api_log = geyser.clean_run(api_command, workspace, 240)
    math_resources = dependencies / "CloudburstMC/Math/immutable/src/main/resources"
    for path in math_resources.rglob("*"):
        if path.is_file():
            runtime.write_new(api_classes / path.relative_to(math_resources), path.read_bytes())

    extension_sources = sorted((EXTENSION_ROOT / "src/main/java").rglob("*.java"))
    if extension_sources != [EXTENSION_SOURCE] or not EXTENSION_DESCRIPTOR.is_file():
        raise ValueError("Extension source/descriptor inventory changed without review")
    descriptor = EXTENSION_DESCRIPTOR.read_bytes()
    descriptor_fields = validate_descriptor(descriptor)
    source_hashes = {path.relative_to(ROOT).as_posix(): digest(path.read_bytes())
                     for path in extension_sources + [EXTENSION_DESCRIPTOR]}
    extension_classes = workspace / "extension-classes"
    classpath = os.pathsep.join(map(str, [api_classes, support_library, toolchain["annotation"]]))
    compile_command = [toolchain["java"], "-Xmx512m", "-jar", toolchain["compiler"],
                       "-source", "17", "-target", "17", "-encoding", "UTF-8",
                       "-proc:none", "-nowarn", "-d", extension_classes,
                       "-classpath", classpath, *extension_sources]
    extension_log = geyser.clean_run(compile_command, workspace, 180)
    if source_hashes != {path.relative_to(ROOT).as_posix(): digest(path.read_bytes())
                         for path in extension_sources + [EXTENSION_DESCRIPTOR]}:
        raise ValueError("Actor-catalog extension source changed during compilation")

    entries = {}
    with zipfile.ZipFile(support_library) as support:
        for name in support.namelist():
            if not name.endswith(".class"):
                continue
            if not name.startswith("org/itemsadder/port/"):
                raise ValueError("Support library contains a non-project package")
            body = support.read(name)
            if not body.startswith(b"\xca\xfe\xba\xbe") or int.from_bytes(body[6:8], "big") != 61:
                raise ValueError("Support class bytecode differs from the reviewed Java 17 target")
            entries[name] = body
    required_classes = {
        "org/itemsadder/port/r406/GeneratedR406Catalog.class",
        "org/itemsadder/port/r406/R406DisplayCatalog.class",
        "org/itemsadder/port/r406/geyser/R406GeyserBridge.class",
        "org/itemsadder/port/display/DisplayPose.class",
        "org/itemsadder/port/display/DisplayProperties.class",
    }
    if not required_classes.issubset(entries):
        raise ValueError("Full TEST5 actor support class closure is incomplete")
    support_class_count = len(entries)

    extension_class_count = 0
    for path in sorted(extension_classes.rglob("*.class")):
        name = path.relative_to(extension_classes).as_posix()
        body = path.read_bytes()
        if (not name.startswith("org/itemsadder/port/r406/geyser/extension/")
                or not body.startswith(b"\xca\xfe\xba\xbe")
                or int.from_bytes(body[6:8], "big") != 61):
            raise ValueError("Only project-owned Java 17 actor-candidate classes may be packaged")
        if name in entries:
            raise ValueError("Extension/support class path collision")
        entries[name] = body
        extension_class_count += 1
    if extension_class_count < 2:
        raise ValueError("Expected extension main class and private catalog/probe state class")

    properties = (
        f"pack.file={pack_report['file']}\n"
        f"pack.uuid={pack_report['header_uuid']}\n"
        f"pack.sha256={pack_report['sha256']}\n"
        f"pack.bytes={pack_report['bytes']}\n"
        f"catalog.native_actors={stage_summary['native_actor_definitions']}\n"
        f"catalog.whole_holds={stage_summary['whole_actor_holds']}\n"
        f"catalog.graph_entries={GRAPH_ENTRIES}\n"
    ).encode("ascii")
    contract = {
        "schema": 1,
        "result": contract_result,
        "geyser_repository": "GeyserMC/Geyser",
        "geyser_source_commit": GEYSER_COMMIT,
        "extension": descriptor_fields,
        "resource_pack": pack_report,
        "actor_catalog": {
            "source_item_pieces": stage_summary["source_item_pieces"],
            "registered_actor_definitions": stage_summary["native_actor_definitions"],
            "whole_actor_holds": stage_summary["whole_actor_holds"],
            "source_graph_entries": GRAPH_ENTRIES,
            "properties_per_actor": 16,
            "bedrock_client_entities_are_static_resource_definitions": True,
        },
        "carrier_preview": {
            "java_type": "minecraft:armor_stand",
            "operator_command_only": True,
            "default_context_id": "8afbbeee9a77f19a312ba7e02617c744",
            "live_modelengine_producer": False,
            "automatic_java_item_display_translation": False,
            "static_identity_pose": True,
        },
        "release_gates": {
            "full_conversion_complete": False,
            "full_mcpack_candidate": True,
            "all_source_actors_supported": False,
            "runtime_modelengine_connected": False,
            "java_item_display_translator_added": False,
            "bedrock_visual_acceptance": False,
            "installed_geyser_binary_tested": False,
            "server_modified_by_build": False,
        },
    }
    entries["extension.yml"] = descriptor
    entries["META-INF/MANIFEST.MF"] = (
        b"Manifest-Version: 1.0\r\n"
        b"Implementation-Title: TEST5 actor catalog Geyser extension candidate (not full runtime port)\r\n"
        b"Implementation-Version: 0.2.0\r\n\r\n"
    )
    entries["META-INF/ia-port-test5-actor-candidate.properties"] = properties
    entries["META-INF/ia-port-test5-actor-candidate-contract.json"] = encode(contract)
    entries["NOT-FULL-PORT.txt"] = (
        b"Candidate only: registers 1,075 TEST5 actor resource definitions and offers operator previews via a supported temporary ArmorStand. "
        b"49 source-held actors are excluded. No live ModelEngine producer, no Java item_display translator, no full item/equipment/UI/effect/font/audio parity, "
        b"no installed Geyser binary test, no Bedrock visual acceptance, and no server modification.\n"
    )
    for name in entries:
        runtime.safe(name)
        if name.startswith(("org/geysermc/", "org/bukkit/", "com/ticxo/", "org/joml/")):
            raise ValueError("Host or third-party dependency classes must not be packaged")
    extension_bytes = zip_bytes(entries)
    with zipfile.ZipFile(io.BytesIO(extension_bytes)) as check:
        if check.testzip() is not None or set(check.namelist()) != set(entries):
            raise ValueError("Generated actor extension JAR failed inventory/CRC validation")
        if any(name.startswith(("org/geysermc/", "org/bukkit/", "com/ticxo/", "org/joml/"))
               for name in check.namelist()):
            raise ValueError("Geyser/Bukkit/ModelEngine/third-party classes cannot be shaded")
        if json.loads(check.read("META-INF/ia-port-test5-actor-candidate-contract.json")) != contract:
            raise ValueError("Embedded actor-candidate contract differs")
    report = {
        "geyser_api_source_files": len(api_files),
        "geyser_api_reference_classes": sum(path.suffix == ".class" for path in api_classes.rglob("*.class")),
        "geyser_api_compile_log_sha256": digest(api_log),
        "extension_compile_log_sha256": digest(extension_log),
        "extension_source_hashes": source_hashes,
        "extension_class_count": extension_class_count,
        "support_class_count": support_class_count,
        "java_bytecode_release": 17,
        "host_api_classes_packaged": False,
        "owner_or_modelengine_classes_packaged": False,
        "installed_geyser_binary_used": False,
    }
    return extension_bytes, report, contract


def _publish_fresh(outputs: dict[str, Path], bodies: dict[str, bytes]) -> None:
    owned = []
    try:
        for key, path in outputs.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as target:
                info = os.fstat(target.fileno())
                owned.append((path, info.st_dev, info.st_ino))
                written = target.write(bodies[key])
                if written != len(bodies[key]):
                    raise OSError("Short write while publishing an actor-candidate output")
                target.flush()
        for path, device, inode in owned:
            current = path.lstat()
            if path.is_symlink() or (current.st_dev, current.st_ino) != (device, inode):
                raise ValueError("Actor-candidate output was replaced during publication")
    except BaseException:
        for path, device, inode in owned:
            try:
                current = path.lstat()
                if not path.is_symlink() and (current.st_dev, current.st_ino) == (device, inode):
                    path.unlink()
            except FileNotFoundError:
                pass
        raise


def build(input_path=INPUT, base_pack_path=BASE_PACK, mapping_path=BASE_MAPPING,
          pack_output=PACK_OUTPUT, extension_output=EXTENSION_OUTPUT, report_output=REPORT_OUTPUT) -> dict:
    outputs = output_paths(pack_output, extension_output, report_output)
    if any(path.exists() or path.is_symlink() for path in outputs.values()):
        raise ValueError("An actor-candidate output already exists; builder never overwrites artifacts")
    source = _checked_input(input_path, {"bytes": INPUT_BYTES, "sha256": INPUT_SHA256})
    mapping_report = validate_base_mapping(Path(mapping_path))
    runtime.verify_toolchain()
    geyser.producer.checked_sdks()
    geyser.producer.owner_jar()

    work_root = ROOT / "build"
    work_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".test5-actor-candidate-", dir=work_root) as temp_name:
        workspace = Path(temp_name)
        actor_archive, display_archive, actor_report, display_report = _build_stage(source, workspace)
        payloads, stage_report = read_full_display_stage(display_archive)
        pack_bytes, pack_report = build_combined_pack(Path(base_pack_path), payloads)

        support_library = workspace / "TEST5.r406-geyser-library.jar"
        support_registration = workspace / "TEST5.r406-geyser-registration.json"
        support_report = geyser.build(support_library, support_registration)
        if (support_report.get("result") != "COMPILED_PINNED_GEYSER_PUBLIC_API_16_PROPERTY_ROUTE_AND_R406_MODELENGINE_EVENT_OBSERVER_NOT_CORE_PATCH_PLUGIN_OR_FULL_PACK"
                or support_report.get("release_gate", {}).get("full_conversion_complete") is not False):
            raise ValueError("Pinned R4.0.6/Geyser public-API support build changed scope or gate")

        extension_bytes, compile_report, extension_contract = _compile_extension(
            workspace, support_library, pack_report, stage_report["summary"])
        actor_catalog = json.loads(support_registration.read_text())
        if (actor_catalog.get("counts", {}).get("native_custom_entity_definitions") != NATIVE_ACTORS
                or actor_catalog.get("counts", {}).get("whole_holds") != WHOLE_HOLDS
                or actor_catalog.get("counts", {}).get("registered_during_build") != 0):
            raise ValueError("Geyser registration catalog does not match the 1,075/49 inactive-source contract")

        report = {
            "schema": 1,
            "result": RESULT,
            "input": {"file": source.name, "bytes": source.stat().st_size, "sha256": sha256(source.read_bytes())},
            "base_pack": pack_report["base"],
            "base_geyser_mapping": mapping_report,
            "actor_stage": {
                "actor_binding_result": actor_report["result"],
                "dual_rotation_result": display_report["result"],
                "reference_sha256": stage_report["stage_reference_sha256"],
                "summary": stage_report["summary"],
                "resource_paths": stage_report["summary"]["resource_pack_path_counts"],
            },
            "combined_pack": pack_report,
            "geyser_extension": {
                "file": outputs["extension"].name,
                "bytes": len(extension_bytes),
                "sha256": sha256(extension_bytes),
                "extension_id": EXTENSION_ID,
                "extension_name": EXTENSION_NAME,
                "total_class_count": compile_report["extension_class_count"] + compile_report["support_class_count"],
                "compile": compile_report,
                "embedded_contract": extension_contract,
            },
            "registration_catalog": {
                "file": support_registration.name,
                "sha256": sha256(support_registration.read_bytes()),
                "native_entity_definitions": NATIVE_ACTORS,
                "source_held_actors": WHOLE_HOLDS,
                "registered_during_build": 0,
            },
            "runtime_acceptance": {
                "command_screenshot_confirms_probe_carrier_spawn_accepted": True,
                "bedrock_visual_result_received": False,
                "dynamic_modelengine_producer_or_display_translator": False,
                "staging_server_modified_by_build": False,
            },
            "release_gate": {
                "full_conversion_complete": False,
                "combined_resource_pack_candidate_built": True,
                "geyser_custom_item_mapping_already_present": True,
                "all_source_modelengine_pieces_supported": False,
                "source_held_actor_count": WHOLE_HOLDS,
                "automatic_modelengine_runtime_bridge": False,
                "java_item_display_translator_added": False,
                "bedrock_client_visual_acceptance": False,
                "items_armor_ui_effect_font_audio_full_runtime_parity": False,
                "server_modified": False,
                "remaining": [
                    "Test pack import/content log and the custom actor probe on Bedrock 26.66; static offline JSON checks cannot certify native geometry/material/UV acceptance.",
                    "Connect actual R4.0.6 committed ModelEngine renderer frames to per-viewer Geyser carrier lifecycle; the current extension only provides explicit operator previews.",
                    "Implement/review a supported carrier strategy for live ModelEngine display output; pinned Geyser still has no Java item_display translator.",
                    "Resolve or explicitly exclude 49 held source actors and 1,270 pending item/display contexts; review remaining generated/equipment/UI/effect/font/audio systems.",
                    "Validate animation clock, alpha/material, dye/pose, inventory/held/worn/drop cases, multi-viewer lifecycle, and performance on real staging clients.",
                ],
            },
        }
        pack_report["file"] = outputs["pack"].name
        report["combined_pack"] = pack_report
        report_bytes = encode(report)
        if sha256(pack_bytes) != pack_report["sha256"]:
            raise ValueError("Combined pack hash changed before publication")
        _publish_fresh(outputs, {"pack": pack_bytes, "extension": extension_bytes, "report": report_bytes})
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=INPUT)
    parser.add_argument("--base-pack", type=Path, default=BASE_PACK)
    parser.add_argument("--mapping", type=Path, default=BASE_MAPPING)
    parser.add_argument("--pack-output", type=Path, default=PACK_OUTPUT)
    parser.add_argument("--extension-output", type=Path, default=EXTENSION_OUTPUT)
    parser.add_argument("--report-output", type=Path, default=REPORT_OUTPUT)
    args = parser.parse_args(argv)
    try:
        report = build(args.input, args.base_pack, args.mapping, args.pack_output,
                       args.extension_output, args.report_output)
        print(encode({
            "result": report["result"],
            "combined_pack": {k: report["combined_pack"][k] for k in ("file", "bytes", "sha256", "entry_count", "new_resource_entries", "version")},
            "actor_stage": report["actor_stage"]["summary"],
            "geyser_extension": {k: report["geyser_extension"][k] for k in ("file", "bytes", "sha256", "extension_id", "extension_name")},
            "release_gate": report["release_gate"],
        }).decode(), end="")
        return 2
    except (ValueError, OSError, KeyError, TypeError, zipfile.BadZipFile, tarfile.TarError,
            subprocess.SubprocessError, json.JSONDecodeError) as error:
        print("TEST5 actor-candidate build refused: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
