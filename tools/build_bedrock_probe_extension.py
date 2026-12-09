#!/usr/bin/env python3
"""Build a one-actor TEST5/Geyser carrier-lifecycle probe, never a full conversion.

The output is a test-only Geyser extension plus a tiny Bedrock resource pack.
The extension registers one actor, bootstraps Bukkit carrier services and
per-viewer session/world lifecycle, and exposes operator-only spawn/move/clear
commands for a supported ArmorStand carrying synthetic one-bone frames. It does
not hook a live ModelEngine instance, add a Java display translator, or contact
or modify a server. Successful builds intentionally return exit code 2 while
full-port and runtime-acceptance gates remain closed.
"""
from __future__ import annotations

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

RESULT = "BUILT_TEST5_SINGLE_ACTOR_GEYSER_RUNTIME_PROBE_NOT_FULL_PORT"
INPUT = ROOT / "private-inputs/ItemsAdder-CLIENT-TEST5-26.3.zip"
INPUT_BYTES = 20_467_595
INPUT_SHA256 = "0465dd190079ea6d9547f7edd697ed06a5d7fa8c85cbc8e8416c8f66e9f68d81"
GEYSER_COMMIT = "dad26db885a0a5ef53f244a4e1b635b5f275d7a2"
ACTOR_CONTEXT = "8afbbeee9a77f19a312ba7e02617c744"
ACTOR_IDENTIFIER = "ia_port:me4_" + ACTOR_CONTEXT
ACTOR_SOURCE_MODEL = "modelengine:chest_aqua/button"
ACTOR_SOURCE_SHA256 = "ddfa925e11c0a3493db657e9649d9ad268be2c3df746e8928721c56f492614ae"
ACTOR_DEFAULT_RGB = 10_511_680  # 0xA06540 from the complete pinned TEST5 graph
PACK_FILE = "ItemsAdder-TEST5-26.3-carrier-display-probe-v0.2.1.mcpack"
PACK_UUID = str(uuid.uuid5(uuid.NAMESPACE_URL,
    "https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/test5-carrier-display-probe-v2"))
PACK_MODULE_UUID = str(uuid.uuid5(uuid.NAMESPACE_URL,
    "https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/test5-carrier-display-probe-module-v2"))
PACK_OUTPUT = ROOT / "deliverables" / PACK_FILE
EXTENSION_OUTPUT = ROOT / "deliverables" / "ItemsAdder-TEST5-26.3-carrier-probe-v0.2.1-geyser-probe-extension.jar"
REPORT_OUTPUT = ROOT / "reports" / "bedrock-test5-geyser-carrier-probe-build-v0.2.1.json"
EXTENSION_ROOT = ROOT / "bridge/r406-geyser-extension"
EXTENSION_SOURCE = EXTENSION_ROOT / "src/main/java/org/itemsadder/port/r406/geyser/extension/Test5ProbeExtension.java"
EXTENSION_DESCRIPTOR = EXTENSION_ROOT / "src/main/resources/extension.yml"
EXTENSION_ID = "ia-port-test5-probe"
EXTENSION_NAME = "ItemsAdder-TEST-Runtime-Probe"
EXTENSION_MAIN = "org.itemsadder.port.r406.geyser.extension.Test5ProbeExtension"
EXTENSION_API = "2.11.0"
EXTENSION_VERSION = "0.2.1"
MAX_STAGE_MEMBERS = 20_000
MAX_STAGE_BYTES = 512 * 1024 * 1024


def sha256(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def output_paths(pack_output=PACK_OUTPUT, extension_output=EXTENSION_OUTPUT, report_output=REPORT_OUTPUT):
    pack_output = Path(pack_output)
    extension_output = Path(extension_output)
    report_output = Path(report_output)
    if pack_output.suffix != ".mcpack":
        raise ValueError("Probe resource output must end .mcpack")
    if not extension_output.name.endswith("-geyser-probe-extension.jar"):
        raise ValueError("Extension output must remain explicitly named as a Geyser probe extension")
    if report_output.suffix != ".json":
        raise ValueError("Build report must be JSON")
    if len({pack_output.resolve(), extension_output.resolve(), report_output.resolve()}) != 3:
        raise ValueError("Build output paths must be distinct")
    return {"pack": pack_output, "extension": extension_output, "report": report_output}


def _safe_pack_path(name: str) -> str:
    runtime.safe(name)
    if name.startswith("/") or name.endswith("/"):
        raise ValueError("Invalid resource-pack file path")
    return name


def _zip_bytes(entries: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, body in sorted(entries.items()):
            _safe_pack_path(name)
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, body, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return buffer.getvalue()


def _verify_single_actor_catalog() -> None:
    before, actor_index = geyser.producer.inputs()
    graph_rows = [row for row in before["source_graph"]["entries"]
                  if row.get("source_model") == ACTOR_SOURCE_MODEL
                  and row.get("context_id") == ACTOR_CONTEXT]
    actor_rows = [row for row in actor_index["actors"] if row.get("context_id") == ACTOR_CONTEXT]
    if len(graph_rows) != 1 or len(actor_rows) != 1:
        raise ValueError("Pinned TEST5 graph must contain the selected actor exactly once")
    actor = actor_rows[0]
    if (graph_rows[0].get("default_rgb") != ACTOR_DEFAULT_RGB
            or actor.get("source_model") != ACTOR_SOURCE_MODEL
            or actor.get("source_model_sha256") != ACTOR_SOURCE_SHA256
            or actor.get("native_identifier") != ACTOR_IDENTIFIER
            or actor.get("held_reasons")):
        raise ValueError("Selected actor identity, eligibility, or default RGB differs from the pinned graph")


def _validate_extension_descriptor(descriptor: bytes) -> None:
    try:
        lines = descriptor.decode("ascii").splitlines()
    except UnicodeDecodeError as error:
        raise ValueError("Geyser extension descriptor must be ASCII") from error

    fields = {}
    required_keys = {"id", "name", "main", "api", "version"}
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        key, separator, value = stripped.partition(":")
        key = key.strip()
        if separator and key in required_keys:
            if key in fields:
                raise ValueError("Geyser extension descriptor repeats a pinned field")
            fields[key] = value.strip()

    name = fields.get("name", "")
    if re.fullmatch(r"[A-Za-z_.-]+", name) is None:
        raise ValueError("Invalid Geyser extension name; must match: ^[A-Za-z_.-]+$")

    expected = {
        "id": EXTENSION_ID,
        "name": EXTENSION_NAME,
        "main": EXTENSION_MAIN,
        "api": EXTENSION_API,
        "version": EXTENSION_VERSION,
    }
    if fields != expected:
        raise ValueError("Geyser extension descriptor differs from the pinned probe contract")


def _build_stage(input_path: Path, workspace: Path) -> tuple[Path, Path, dict, dict]:
    actor_archive = workspace / "test5.actor-stage.tar.gz"
    display_archive = workspace / "test5.display-stage.tar.gz"
    env = geyser.clean_env(workspace / "empty-home")
    actor_cmd = [sys.executable, str(ROOT / "tools/bedrock_actor_bindings.py"),
                 "--input", str(input_path), "--output", str(actor_archive),
                 "--cache", str(runtime.CACHE)]
    actor_run = subprocess.run(actor_cmd, cwd=workspace, env=env, capture_output=True, timeout=1800)
    if actor_run.returncode != 2:
        raise ValueError("TEST5 actor binding stage failed or changed status:\n" +
                         (actor_run.stdout + actor_run.stderr).decode(errors="replace")[-16_000:])
    actor_report = json.loads(actor_run.stdout)
    if (actor_report.get("result") != actors.RESULT
            or actor_report.get("summary", {}).get("native_actor_definitions") != 1075
            or actor_report.get("summary", {}).get("whole_actor_holds") != 49
            or actor_report.get("release_gate", {}).get("full_conversion_complete") is not False):
        raise ValueError("TEST5 actor stage does not match its reviewed incomplete inventory")

    display_cmd = [sys.executable, str(ROOT / "tools/bedrock_display_transforms.py"),
                   "--actors", str(actor_archive), "--output", str(display_archive),
                   "--cache", str(runtime.CACHE)]
    display_run = subprocess.run(display_cmd, cwd=workspace, env=env, capture_output=True, timeout=1800)
    if display_run.returncode != 2:
        raise ValueError("TEST5 display stage failed or changed status:\n" +
                         (display_run.stdout + display_run.stderr).decode(errors="replace")[-16_000:])
    display_report = json.loads(display_run.stdout)
    if (display_report.get("result") != display.RESULT
            or display_report.get("summary", {}).get("dual_rotation_actor_definitions") != 1075
            or display_report.get("summary", {}).get("whole_actor_holds") != 49
            or display_report.get("release_gate", {}).get("full_conversion_complete") is not False):
        raise ValueError("TEST5 dual-rotation stage does not match its reviewed incomplete inventory")
    return actor_archive, display_archive, actor_report, display_report


def _read_display_stage(display_archive: Path) -> tuple[dict, dict[str, bytes]]:
    with tarfile.open(display_archive, "r:gz") as archive:
        members = archive.getmembers()
        if len(members) > MAX_STAGE_MEMBERS or sum(m.size for m in members if m.isfile()) > MAX_STAGE_BYTES:
            raise ValueError("Display stage exceeds probe-build archive limits")
        by_name = {}
        for member in members:
            path = PurePosixPath(member.name)
            if (not member.name or path.is_absolute() or path.as_posix() != member.name
                    or any(part in {"", ".", ".."} for part in member.name.split("/"))
                    or member.issym() or member.islnk() or member.isdev()
                    or not (member.isfile() or member.isdir())):
                raise ValueError("Noncanonical, linked, or non-file display-stage member refused")
            if member.name in by_name:
                raise ValueError("Duplicate display-stage member refused")
            if member.isfile():
                by_name[member.name] = member
        ledger_member = by_name.get("display-stage.json")
        if ledger_member is None or ledger_member.size > 32 * 1024 * 1024:
            raise ValueError("Pinned display-stage ledger is missing or oversized")
        stream = archive.extractfile(ledger_member)
        if stream is None:
            raise ValueError("Display-stage ledger cannot be read")
        ledger = json.loads(stream.read(ledger_member.size + 1))
        artifacts = ledger.get("artifacts_excluding_this_ledger")
        if not isinstance(artifacts, dict):
            raise ValueError("Display stage lacks its artifact hash ledger")

        actor_rows = [row for row in ledger.get("actors", []) if row.get("context_id") == ACTOR_CONTEXT]
        if len(actor_rows) != 1:
            raise ValueError("Pinned single probe actor is missing or duplicated")
        actor = actor_rows[0]
        if (actor.get("native_identifier") != ACTOR_IDENTIFIER
                or actor.get("source_model") != ACTOR_SOURCE_MODEL
                or actor.get("source_model_sha256") != ACTOR_SOURCE_SHA256
                or actor.get("held_reasons")
                or actor.get("native_client_tested") is not False
                or actor.get("source_visible_faces") != 6
                or set(actor.get("files", {})) != {"controllers", "entity", "geometry"}):
            raise ValueError("Probe actor provenance or native stage eligibility changed")

        required_paths = {}
        for kind, row in actor["files"].items():
            required_paths[row["path"]] = row
        required_paths["resource_pack/animations/ia_port/displays/pose.animation.json"] = None
        required_paths["resource_pack/materials/ia_actor.material"] = None
        entity_path = actor["files"]["entity"]["path"]
        entity_body = _read_verified_stage_file(archive, by_name, artifacts, entity_path,
                                                actor["files"]["entity"])
        entity_json = json.loads(entity_body)
        description = entity_json["minecraft:client_entity"]["description"]
        if description.get("identifier") != ACTOR_IDENTIFIER:
            raise ValueError("Probe entity JSON identifier differs")
        texture_values = description.get("textures")
        if not isinstance(texture_values, dict) or not texture_values:
            raise ValueError("Probe actor has no bound source texture")
        texture_files = []
        for relative in texture_values.values():
            if not isinstance(relative, str):
                raise ValueError("Probe actor texture path is not a string")
            texture_path = PurePosixPath(relative)
            if texture_path.is_absolute() or any(part in {"", ".", ".."} for part in texture_path.parts):
                raise ValueError("Probe texture path escapes the Bedrock pack")
            texture_file = "resource_pack/" + texture_path.as_posix()
            if not texture_file.endswith(".png"):
                texture_file += ".png"
            texture_files.append(texture_file)
        if len(set(texture_files)) != 1:
            raise ValueError("Probe pack is expected to exercise exactly one TEST5 source texture")
        required_paths[texture_files[0]] = None

        payloads = {}
        for stage_path, record in required_paths.items():
            body = _read_verified_stage_file(archive, by_name, artifacts, stage_path, record)
            relative = stage_path.removeprefix("resource_pack/")
            _safe_pack_path(relative)
            if relative in payloads:
                raise ValueError("Duplicate path after removing internal resource_pack prefix")
            payloads[relative] = body
        expected_pack_paths = {
            "animations/ia_port/displays/pose.animation.json",
            "materials/ia_actor.material",
            actor["files"]["controllers"]["path"].removeprefix("resource_pack/"),
            actor["files"]["entity"]["path"].removeprefix("resource_pack/"),
            actor["files"]["geometry"]["path"].removeprefix("resource_pack/"),
            texture_files[0].removeprefix("resource_pack/"),
        }
        if set(payloads) != expected_pack_paths:
            raise ValueError("Probe pack inventory is not the exact reviewed single-actor resource set")
        return {"ledger": ledger, "actor": actor, "entity": entity_json,
                "source_texture_stage_path": texture_files[0], "payloads": payloads}, payloads


def _read_verified_stage_file(archive, by_name, artifacts, stage_path: str, record) -> bytes:
    runtime.safe(stage_path)
    member = by_name.get(stage_path)
    expected = artifacts.get(stage_path)
    if member is None or expected is None:
        raise ValueError("Required probe resource is absent from the pinned display stage: " + stage_path)
    if record is not None:
        if expected != {"bytes": record.get("bytes"), "sha256": record.get("sha256")}:
            raise ValueError("Actor resource record disagrees with the display-stage hash ledger")
    if member.size != expected.get("bytes"):
        raise ValueError("Probe stage member length differs from its hash ledger")
    stream = archive.extractfile(member)
    if stream is None:
        raise ValueError("Probe stage member cannot be read")
    body = stream.read(member.size + 1)
    if len(body) != member.size or sha256(body) != expected.get("sha256"):
        raise ValueError("Probe stage member bytes differ from the pinned stage ledger")
    return body


def _resource_pack(probe_data: dict) -> tuple[bytes, dict]:
    manifest = {
        "format_version": 2,
        "header": {
            "name": "ItemsAdder TEST5 Actor Display Probe - NOT FULL",
            "description": "One TEST5 ModelEngine actor only. Runtime probe; not a complete resource pack or ModelEngine bridge.",
            "uuid": PACK_UUID,
            "version": [1, 0, 0],
            "min_engine_version": [1, 21, 0],
        },
        "modules": [{
            "type": "resources",
            "description": "One-actor TEST5 runtime probe only",
            "uuid": PACK_MODULE_UUID,
            "version": [1, 0, 0],
        }],
    }
    entries = dict(probe_data["payloads"])
    entries["manifest.json"] = encode(manifest)
    raw = _zip_bytes(entries)
    with zipfile.ZipFile(io.BytesIO(raw)) as check:
        if check.testzip() is not None or len(check.namelist()) != len(entries):
            raise ValueError("Generated probe mcpack failed CRC or entry-count verification")
        if set(check.namelist()) != set(entries):
            raise ValueError("Generated probe mcpack inventory differs")
        loaded_manifest = json.loads(check.read("manifest.json"))
        if loaded_manifest["header"]["uuid"] != PACK_UUID:
            raise ValueError("Probe pack manifest UUID differs")
        for name in check.namelist():
            if name.endswith(".json"):
                json.loads(check.read(name))
    report = {
        "file": PACK_FILE,
        "bytes": len(raw),
        "sha256": sha256(raw),
        "uuid": PACK_UUID,
        "module_uuid": PACK_MODULE_UUID,
        "entry_count": len(entries),
        "entries": {name: {"bytes": len(body), "sha256": sha256(body)}
                    for name, body in sorted(entries.items())},
        "scope": "One TEST5 source actor (modelengine:chest_aqua/button) and its original generated resources only; not a full pack.",
        "manifest_min_engine_version": [1, 21, 0],
    }
    return raw, report


def _compile_extension(workspace: Path, support_library: Path, pack_report: dict) -> tuple[bytes, dict]:
    toolchain = runtime.verify_toolchain()
    dependencies = runtime.unpack_sources(workspace / "geyser-sources")
    generated = workspace / "geyser-generated"
    runtime.generate_templates(dependencies, generated)
    roots = runtime.source_roots(dependencies, generated)
    if any(not root.is_dir() for root in roots):
        raise ValueError("Pinned Geyser API compile source root is missing")
    api_files = (sorted(roots[0].rglob("*.java"))
                 + sorted(roots[2].rglob("*.java"))
                 + sorted(generated.rglob("*.java"))
                 + sorted((dependencies / "CloudburstMC/Math/immutable/src/main/java").rglob("*.java")))
    if len(api_files) < 250:
        raise ValueError("Pinned Geyser API source inventory is incomplete")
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
    source_hashes = {path.relative_to(ROOT).as_posix(): digest(path.read_bytes())
                     for path in extension_sources + [EXTENSION_DESCRIPTOR]}
    extension_classes = workspace / "extension-classes"
    spigot_api = geyser.producer.checked_sdks()[0]
    classpath = os.pathsep.join(map(str, [api_classes, support_library, spigot_api, toolchain["annotation"]]))
    compile_command = [toolchain["java"], "-Xmx512m", "-jar", toolchain["compiler"],
                       "-source", "17", "-target", "17", "-encoding", "UTF-8",
                       "-proc:none", "-nowarn", "-d", extension_classes,
                       "-classpath", classpath, *extension_sources]
    extension_log = geyser.clean_run(compile_command, workspace, 180)
    if source_hashes != {path.relative_to(ROOT).as_posix(): digest(path.read_bytes())
                         for path in extension_sources + [EXTENSION_DESCRIPTOR]}:
        raise ValueError("Probe extension source changed during compilation")

    with zipfile.ZipFile(support_library) as support:
        support_classes = {}
        for name in support.namelist():
            if not name.endswith(".class"):
                continue
            allowed = (
                name.startswith("org/itemsadder/port/display/DisplayPose")
                or name == "org/itemsadder/port/display/DisplayProperties.class"
                or name.startswith("org/itemsadder/port/r406/R406DisplayCatalog")
                or name == "org/itemsadder/port/r406/GeneratedR406Catalog.class"
                or name.startswith("org/itemsadder/port/r406/R406Java1201Targets")
                or name.startswith("org/itemsadder/port/r406/R406FrameQueue")
                or name.startswith("org/itemsadder/port/r406/RenderSnapshot")
                or name.startswith("org/itemsadder/port/r406/ViewerLifecycle")
                or name.startswith("org/itemsadder/port/r406/geyser/R406GeyserBridge")
                or name.startswith("org/itemsadder/port/r406/geyser/R406GeyserSnapshotTransport")
                or name.startswith("org/itemsadder/port/r406/geyser/R406BukkitArmorStandCarrierFactory")
            )
            if allowed:
                body = support.read(name)
                if not body.startswith(b"\xca\xfe\xba\xbe") or int.from_bytes(body[6:8], "big") != 61:
                    raise ValueError("Probe support library contains unexpected bytecode")
                support_classes[name] = body
        required = {
            "org/itemsadder/port/display/DisplayPose.class",
            "org/itemsadder/port/display/DisplayProperties.class",
            "org/itemsadder/port/r406/R406DisplayCatalog.class",
            "org/itemsadder/port/r406/GeneratedR406Catalog.class",
            "org/itemsadder/port/r406/R406Java1201Targets.class",
            "org/itemsadder/port/r406/R406FrameQueue.class",
            "org/itemsadder/port/r406/RenderSnapshot.class",
            "org/itemsadder/port/r406/ViewerLifecycle.class",
            "org/itemsadder/port/r406/geyser/R406GeyserBridge.class",
            "org/itemsadder/port/r406/geyser/R406GeyserSnapshotTransport.class",
            "org/itemsadder/port/r406/geyser/R406BukkitArmorStandCarrierFactory.class",
        }
        if not required.issubset(support_classes):
            raise ValueError("Probe support class closure is incomplete")

    entries = dict(support_classes)
    extension_class_count = 0
    for path in sorted(extension_classes.rglob("*.class")):
        name = path.relative_to(extension_classes).as_posix()
        body = path.read_bytes()
        if (not name.startswith("org/itemsadder/port/r406/geyser/extension/")
                or not body.startswith(b"\xca\xfe\xba\xbe")
                or int.from_bytes(body[6:8], "big") != 61):
            raise ValueError("Only project-owned Java 17 extension classes may be packaged")
        if name in entries:
            raise ValueError("Probe extension class-path collision")
        entries[name] = body
        extension_class_count += 1
    if extension_class_count < 2:
        raise ValueError("Expected the extension main class and its private probe state class")

    descriptor = EXTENSION_DESCRIPTOR.read_bytes()
    _validate_extension_descriptor(descriptor)
    properties = (
        f"pack.file={pack_report['file']}\n"
        f"pack.uuid={pack_report['uuid']}\n"
        f"pack.sha256={pack_report['sha256']}\n"
        f"pack.bytes={pack_report['bytes']}\n"
        f"actor.identifier={ACTOR_IDENTIFIER}\n"
        f"actor.context_id={ACTOR_CONTEXT}\n"
        f"actor.source_model={ACTOR_SOURCE_MODEL}\n"
        f"actor.source_sha256={ACTOR_SOURCE_SHA256}\n"
        f"actor.default_rgb={ACTOR_DEFAULT_RGB}\n"
    ).encode("ascii")
    extension_contract = {
        "schema": 1,
        "result": RESULT,
        "geyser_source_commit": GEYSER_COMMIT,
        "extension_id": EXTENSION_ID,
        "extension_name": EXTENSION_NAME,
        "extension_version": EXTENSION_VERSION,
        "minimum_api": EXTENSION_API,
        "actor": {
            "identifier": ACTOR_IDENTIFIER,
            "context_id": ACTOR_CONTEXT,
            "source_model": ACTOR_SOURCE_MODEL,
            "source_model_sha256": ACTOR_SOURCE_SHA256,
            "default_rgb": ACTOR_DEFAULT_RGB,
            "count": 1,
        },
        "carrier": {
            "java_type": "minecraft:armor_stand",
            "created_only_after_operator_probe_command": True,
            "real_bukkit_entity_and_pre_spawn_route": True,
            "predeclared_route_consumed_by_server_spawn_event": True,
            "per_viewer_session_disconnect_and_world_change_lifecycle": True,
            "movement_yaw_and_single_bone_pose_probe": True,
            "frame_source": "synthetic single-bone test frames; no live ModelEngine renderer",
            "automatic_java_item_display_translation": False,
            "ModelEngine_instance_producer": False,
        },
        "pack": pack_report,
        "gates": {
            "full_conversion_complete": False,
            "full_test5_pack": False,
            "bukkit_carrier_lifecycle_bootstrapped_in_probe_extension": True,
            "per_viewer_session_and_world_lifecycle_bootstrapped_in_probe_extension": True,
            "synthetic_carrier_frame_not_live_modelengine": True,
            "installed_geyser_binary_tested": False,
            "bedrock_client_tested": False,
            "modelengine_runtime_connected": False,
            "itemsadder_model_factory_wired": False,
            "java_item_display_translator_added": False,
            "server_modified_by_build": False,
        },
    }
    entries["extension.yml"] = descriptor
    entries["META-INF/MANIFEST.MF"] = (
        b"Manifest-Version: 1.0\r\n"
        b"Implementation-Title: TEST5 one-actor Geyser runtime probe (not full port)\r\n"
        + f"Implementation-Version: {EXTENSION_VERSION}\r\n\r\n".encode("ascii")
    )
    entries["META-INF/ia-port-test5-probe.properties"] = properties
    entries["META-INF/ia-port-test5-probe-contract.json"] = encode(extension_contract)
    entries["NOT-FULL-PORT.txt"] = (
        b"Test-only Geyser extension candidate. Registers one TEST5 actor, bootstraps per-viewer session/world lifecycle, "
        b"and exposes an operator-only real Bukkit ArmorStand carrier probe with synthetic single-bone frames. "
        b"It does not wire live ModelEngine instances, add a Java item_display translator, convert full item/armor/UI/effect/font/audio systems, "
        b"or include installed Geyser/Bedrock runtime acceptance.\n"
    )
    for name, body in entries.items():
        runtime.safe(name)
        if name.startswith(("org/geysermc/", "org/bukkit/", "com/ticxo/", "org/joml/")):
            raise ValueError("Host API or third-party dependency must not be packaged")
    jar_bytes = _zip_bytes(entries)
    with zipfile.ZipFile(io.BytesIO(jar_bytes)) as check:
        if check.testzip() is not None or set(check.namelist()) != set(entries):
            raise ValueError("Generated extension JAR inventory or CRC differs")
        if any(name.startswith(("org/geysermc/", "org/bukkit/", "com/ticxo/", "org/joml/"))
               for name in check.namelist()):
            raise ValueError("Extension archive contains a host or third-party package")
    report = {
        "geyser_api_source_files": len(api_files),
        "geyser_api_reference_classes": sum(path.suffix == ".class" for path in api_classes.rglob("*.class")),
        "geyser_api_compile_log_sha256": digest(api_log),
        "extension_compile_log_sha256": digest(extension_log),
        "extension_source_hashes": source_hashes,
        "extension_class_count": extension_class_count,
        "project_support_class_count": len(support_classes),
        "project_class_release": 17,
        "host_api_classes_packaged": False,
        "owner_or_modelengine_classes_packaged": False,
        "installed_geyser_binary_used": False,
    }
    return jar_bytes, report, extension_contract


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
                    raise OSError("Short write while publishing a probe artifact")
                target.flush()
        for path, device, inode in owned:
            current = path.lstat()
            if path.is_symlink() or (current.st_dev, current.st_ino) != (device, inode):
                raise ValueError("Probe output was replaced during fresh-only publication")
    except BaseException:
        for path, device, inode in owned:
            try:
                current = path.lstat()
                if not path.is_symlink() and (current.st_dev, current.st_ino) == (device, inode):
                    path.unlink()
            except FileNotFoundError:
                pass
        raise


def build(input_path=INPUT, pack_output=PACK_OUTPUT, extension_output=EXTENSION_OUTPUT,
          report_output=REPORT_OUTPUT) -> dict:
    outputs = output_paths(pack_output, extension_output, report_output)
    if any(path.exists() or path.is_symlink() for path in outputs.values()):
        raise ValueError("A probe output already exists; the builder never overwrites files")
    source = runtime.checked_file(input_path, {"bytes": INPUT_BYTES, "sha256": INPUT_SHA256})
    _verify_single_actor_catalog()
    runtime.verify_toolchain()
    geyser.producer.checked_sdks()
    geyser.producer.owner_jar()

    work_root = ROOT / "build"
    work_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".test5-geyser-probe-", dir=work_root) as temp_name:
        workspace = Path(temp_name)
        actor_archive, display_archive, actor_report, display_report = _build_stage(source, workspace)
        probe_data, _ = _read_display_stage(display_archive)
        pack_bytes, pack_report = _resource_pack(probe_data)

        support_library = workspace / "TEST5.r406-geyser-library.jar"
        support_report = geyser.build(support_library)
        expected_internal = "COMPILED_PINNED_GEYSER_PUBLIC_API_16_PROPERTY_ROUTE_AND_R406_MODELENGINE_EVENT_OBSERVER_NOT_CORE_PATCH_PLUGIN_OR_FULL_PACK"
        if support_report.get("result") != expected_internal:
            raise ValueError("Pinned R4.0.6/Geyser public-API support compilation changed")
        if support_report.get("release_gate", {}).get("full_conversion_complete") is not False:
            raise ValueError("Internal Geyser support stage unexpectedly claims full conversion")

        extension_bytes, compile_report, extension_contract = _compile_extension(workspace, support_library, pack_report)
        report = {
            "schema": 1,
            "result": RESULT,
            "input": {"file": source.name, "bytes": source.stat().st_size, "sha256": sha256(source.read_bytes())},
            "pinned_source": {
                "geyser_repository": "GeyserMC/Geyser",
                "geyser_commit": GEYSER_COMMIT,
                "reported_target": "Geyser-Spigot 2.12.1-b1318 / git-master-dad26db; owner-reported, not authenticated by this build",
            },
            "test5_stages": {
                "actor_binding_result": actor_report["result"],
                "actor_binding_summary": actor_report["summary"],
                "display_sample_result": display_report["result"],
                "display_sample_summary": display_report["summary"],
                "full_conversion_complete": False,
            },
            "probe_actor": {
                "identifier": ACTOR_IDENTIFIER,
                "context_id": ACTOR_CONTEXT,
                "source_model": ACTOR_SOURCE_MODEL,
                "source_model_sha256": ACTOR_SOURCE_SHA256,
                "default_rgb": ACTOR_DEFAULT_RGB,
                "native_probe_actor_count": 1,
                "source_visible_faces": probe_data["actor"]["source_visible_faces"],
                "stage_texture_path": probe_data["source_texture_stage_path"],
                "stage_texture_sha256": sha256(probe_data["payloads"][probe_data["source_texture_stage_path"].removeprefix("resource_pack/")]),
                "pose": "operator-controlled synthetic single-bone carrier frames; no live ModelEngine frame/timing producer",
            },
            "pack": pack_report,
            "extension": {
                "file": outputs["extension"].name,
                "bytes": len(extension_bytes),
                "sha256": sha256(extension_bytes),
                "extension_id": EXTENSION_ID,
                "extension_name": EXTENSION_NAME,
                "version": EXTENSION_VERSION,
                "class_count": compile_report["extension_class_count"] + compile_report["project_support_class_count"],
                "compile": compile_report,
                "embedded_contract": extension_contract,
            },
            "support_build_self_tests": {
                "geyser_public_api_transport": support_report["geyser_public_api_compilation"]["self_test"],
                "modelengine_event_adapter": support_report["geyser_public_api_compilation"]["modelengine_event_self_test"],
                "snapshot_transport": support_report["geyser_public_api_compilation"]["snapshot_transport_self_test"],
                "bukkit_carrier_factory": support_report["geyser_public_api_compilation"]["bukkit_carrier_factory_self_test"],
                "geyser_api_subscriptions": support_report["geyser_public_api_compilation"]["geyser_api_subscription_self_test"],
            },
            "server_or_client_actions": False,
            "release_gate": {
                "full_conversion_complete": False,
                "full_test5_mcpack": False,
                "installable_probe_extension_candidate_built": True,
                "probe_bukkit_carrier_lifecycle_bootstrapped": True,
                "probe_predeclared_carrier_spawn_route_dispatched": True,
                "probe_per_viewer_join_disconnect_world_change_bootstrapped": True,
                "probe_frame_source_is_synthetic_not_modelengine": True,
                "installed_geyser_binary_tested": False,
                "bedrock_client_tested": False,
                "modelengine_instance_producer": False,
                "itemsadder_model_factory_wired": False,
                "java_item_display_translator_added": False,
                "items_armor_ui_effect_font_audio_full_registration": False,
                "server_modified": False,
                "remaining": [
                    "Run this one-actor carrier probe with the exact target Geyser binary and Bedrock client; this build compiles against pinned public sources only",
                    "At the ItemsAdder/ModelEngine host creation site, call R406ModelEngineProducer.createActiveModel with that site's actual renderer and animation factories, then call R406GeyserSnapshotTransport.acceptBatch(producer.drain()) on the serialized Bukkit owner; other/default factory paths are not intercepted",
                    "Complete every TEST5 item, armor, skill/effect, font/UI, audio, mapping, resource-pack and runtime behavior without silent drops",
                    "Resolve all 49 whole geometry holds, 1,270 regular pending contexts and 23 special occurrences",
                    "Validate visual parity, alpha/material/light/texture clock, performance, full pack import and installed Geyser/Paper runtime",
                ],
            },
        }
        report_bytes = encode(report)
        bodies = {"pack": pack_bytes, "extension": extension_bytes, "report": report_bytes}
        _publish_fresh(outputs, bodies)
    return report


def main(argv=None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=INPUT)
    parser.add_argument("--pack-output", type=Path, default=PACK_OUTPUT)
    parser.add_argument("--extension-output", type=Path, default=EXTENSION_OUTPUT)
    parser.add_argument("--report-output", type=Path, default=REPORT_OUTPUT)
    args = parser.parse_args(argv)
    try:
        report = build(args.input, args.pack_output, args.extension_output, args.report_output)
        print(json.dumps({
            "result": report["result"],
            "input_sha256": report["input"]["sha256"],
            "pack": report["pack"],
            "extension": {
                "file": report["extension"]["file"],
                "bytes": report["extension"]["bytes"],
                "sha256": report["extension"]["sha256"],
                "class_count": report["extension"]["class_count"],
            },
            "release_gate": report["release_gate"],
        }, indent=2, sort_keys=True))
        return 2
    except (OSError, ValueError, KeyError, TypeError, IndexError, tarfile.TarError,
            zipfile.BadZipFile, subprocess.SubprocessError) as error:
        print("TEST5 Geyser probe build refused: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
