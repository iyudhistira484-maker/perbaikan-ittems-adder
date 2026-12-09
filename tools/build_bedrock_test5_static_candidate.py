#!/usr/bin/env python3
"""Build a broader, still-unaccepted TEST5 Bedrock asset candidate.

Combines the pinned base pack, 1,075 actor resources, and the reviewed
938 attachable/icon/armor candidate stage. It emits a separate candidate
Geyser sidecar that remaps only exact, non-overlapping CMD rows to the
candidate attachables. This is not a full runtime port or native-client pass.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import re
import sys
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import bedrock_equipment as equipment  # noqa: E402
import bedrock_r406_geyser as geyser  # noqa: E402
import bedrock_runtime_bridge as runtime  # noqa: E402
import build_bedrock_test5_actor_candidate as actor  # noqa: E402
from bedrock_target import digest, encode  # noqa: E402
import validate_geyser_v2_mapping_candidate as geyser_mapping  # noqa: E402

RESULT = "BUILT_TEST5_STATIC_ASSET_CANDIDATE_NOT_FULL_RUNTIME_PORT"
PACK_FILE = "ItemsAdder-TEST5-26.3-geyser-static-assets-candidate.mcpack"
EXTENSION_FILE = "ItemsAdder-TEST5-26.3-geyser-static-assets-candidate-extension.jar"
MAPPING_FILE = "ItemsAdder-TEST5-26.3-items_v2-static-assets-candidate.json"
REPORT_FILE = "bedrock-test5-geyser-static-assets-candidate.json"
PACK_OUTPUT = ROOT / "deliverables" / PACK_FILE
EXTENSION_OUTPUT = ROOT / "deliverables" / EXTENSION_FILE
MAPPING_OUTPUT = ROOT / "deliverables" / MAPPING_FILE
REPORT_OUTPUT = ROOT / "reports" / REPORT_FILE
PACK_VERSION = (1, 58, 66)
ITEM_TEXTURE_PATH = "textures/item_texture.json"
EXPECTED_PRIOR_ATTACHABLES = 923
EXPECTED_MAPPING_CARRIERS = 30
EXPECTED_MAPPING_ROWS = 2350
EXPECTED_GENERATED_ICONS = 15
EXPECTED_SAFE_PRIOR_REBINDS = 877
EXPECTED_TOTAL_REBINDS = 892
EXPECTED_UNMAPPED_PRIOR = 46
MAX_STAGE_MEMBERS = 20_000
MAX_STAGE_BYTES = 512 * 1024 * 1024


def sha256(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def output_paths(pack_output=PACK_OUTPUT, extension_output=EXTENSION_OUTPUT,
                 mapping_output=MAPPING_OUTPUT, report_output=REPORT_OUTPUT) -> dict[str, Path]:
    result = {
        "pack": Path(pack_output),
        "extension": Path(extension_output),
        "mapping": Path(mapping_output),
        "report": Path(report_output),
    }
    if result["pack"].suffix != ".mcpack":
        raise ValueError("Static asset candidate must end .mcpack")
    if not result["extension"].name.endswith("-static-assets-candidate-extension.jar"):
        raise ValueError("Geyser extension must be clearly named as a static-assets candidate")
    if not result["mapping"].name.endswith("-items_v2-static-assets-candidate.json"):
        raise ValueError("Geyser mapping sidecar must be clearly named as a static-assets candidate")
    if result["report"].suffix != ".json":
        raise ValueError("Build report must be JSON")
    if len({path.resolve() for path in result.values()}) != len(result):
        raise ValueError("Output paths must be distinct")
    return result


def _read_stage_member(archive: tarfile.TarFile, by_name: dict[str, tarfile.TarInfo],
                       artifacts: dict, stage_path: str) -> bytes:
    runtime.safe(stage_path)
    member = by_name.get(stage_path)
    expected = artifacts.get(stage_path)
    if member is None or not isinstance(expected, dict):
        raise ValueError("Equipment asset is absent from the complete stage ledger: " + stage_path)
    if member.size != expected.get("bytes"):
        raise ValueError("Equipment stage member size differs from its ledger: " + stage_path)
    stream = archive.extractfile(member)
    if stream is None:
        raise ValueError("Equipment stage member cannot be read: " + stage_path)
    body = stream.read(member.size + 1)
    if len(body) != member.size or sha256(body) != expected.get("sha256"):
        raise ValueError("Equipment stage member hash differs from its ledger: " + stage_path)
    return body


def read_equipment_stage(stage_path: Path) -> tuple[dict[str, bytes], dict]:
    """Read only hash-ledgered regular files; never extract the internal tar."""
    with tarfile.open(stage_path, "r:gz") as archive:
        members = archive.getmembers()
        regular_bytes = sum(member.size for member in members if member.isfile())
        if len(members) > MAX_STAGE_MEMBERS or regular_bytes > MAX_STAGE_BYTES:
            raise ValueError("Equipment stage exceeds bounded archive limits")
        by_name: dict[str, tarfile.TarInfo] = {}
        for member in members:
            path = PurePosixPath(member.name)
            if (not member.name or path.is_absolute() or path.as_posix() != member.name
                    or any(part in {"", ".", ".."} for part in member.name.split("/"))
                    or member.issym() or member.islnk() or member.isdev()
                    or not (member.isfile() or member.isdir())):
                raise ValueError("Noncanonical, linked, or non-file equipment-stage member refused")
            if member.isfile():
                if member.name in by_name:
                    raise ValueError("Duplicate equipment-stage member refused")
                by_name[member.name] = member
        ledger_member = by_name.get("equipment-stage.json")
        if ledger_member is None or ledger_member.size > 32 * 1024 * 1024:
            raise ValueError("Equipment stage ledger is missing or oversized")
        stream = archive.extractfile(ledger_member)
        if stream is None:
            raise ValueError("Equipment stage ledger cannot be read")
        ledger = json.loads(stream.read(ledger_member.size + 1))
        artifacts = ledger.get("artifacts_excluding_this_ledger")
        summary = ledger.get("summary", {})
        if (ledger.get("schema") != 1 or ledger.get("result") != equipment.STAGE
                or not isinstance(artifacts, dict)
                or ledger.get("source", {}).get("sha256") != actor.INPUT_SHA256
                or ledger.get("source", {}).get("bytes") != actor.INPUT_BYTES
                or ledger.get("reference_sha256") != equipment.REFERENCES_SHA256
                or ledger.get("prior_index_sha256") != equipment.PRIOR_INDEX_SHA256
                or len(ledger.get("context_updates", [])) != EXPECTED_GENERATED_ICONS
                or len(ledger.get("registration_contracts", [])) != EXPECTED_GENERATED_ICONS
                or summary.get("prior_attachable_candidates") != EXPECTED_PRIOR_ATTACHABLES
                or summary.get("combined_regular_attachable_candidates") != 938
                or summary.get("new_generated_attachable_and_original_icon_candidates") != EXPECTED_GENERATED_ICONS
                or summary.get("pending_regular_contexts") != 1270
                or summary.get("special_occurrences_pending") != 23
                or summary.get("worn_player_slot_rigs") != 4
                or summary.get("worn_set_slot_routes") != 16
                or summary.get("bounded_geyser_api_source_registrations") != EXPECTED_GENERATED_ICONS
                or ledger.get("release_gate", {}).get("full_conversion_complete") is not False
                or ledger.get("release_gate", {}).get("mcpack_created") is not False):
            raise ValueError("Equipment-stage inventory/source/gates differ from reviewed TEST5 candidate")

        if set(by_name) != set(artifacts) | {"equipment-stage.json"}:
            raise ValueError("Equipment-stage files do not exactly match the complete hash ledger")
        payloads: dict[str, bytes] = {}
        for stage_name in sorted(artifacts):
            if not stage_name.startswith("resource_pack/"):
                continue
            body = _read_stage_member(archive, by_name, artifacts, stage_name)
            relative = actor.safe_pack_path(stage_name.removeprefix("resource_pack/"))
            if relative in payloads:
                raise ValueError("Duplicate equipment resource path after removing internal prefix")
            payloads[relative] = body
        if len(payloads) != 7951 or ITEM_TEXTURE_PATH not in payloads:
            raise ValueError("Equipment resource payload inventory is incomplete")

    texture_doc = json.loads(payloads[ITEM_TEXTURE_PATH])
    if (set(texture_doc) != {"resource_pack_name", "texture_name", "texture_data"}
            or texture_doc.get("texture_name") != "atlas.items"
            or not isinstance(texture_doc.get("texture_data"), dict)
            or len(texture_doc["texture_data"]) != EXPECTED_GENERATED_ICONS):
        raise ValueError("Generated-icon atlas contribution differs from the 15 reviewed icons")
    registered_icons = {row["icon"] for row in ledger["registration_contracts"]}
    if registered_icons != set(texture_doc["texture_data"]):
        raise ValueError("Generated-icon atlas and the 15 source mapping contracts disagree")
    for icon, row in texture_doc["texture_data"].items():
        if not re.fullmatch(r"ia_port\.icon_[0-9a-f]{32}", icon):
            raise ValueError("Generated icon key is not the reviewed ia_port context")
        texture = row.get("textures") if isinstance(row, dict) else None
        if not isinstance(texture, str) or not re.fullmatch(r"textures/ia_port/source/[0-9a-f]{32}", texture):
            raise ValueError("Generated icon does not point to a canonical original-source texture")
        if texture + ".png" not in payloads:
            raise ValueError("Generated icon texture is absent from equipment payloads")
    return payloads, ledger


def _strict_source_range(context: dict, source_zip: zipfile.ZipFile,
                         source_names: set[str]) -> tuple[str, float, float] | None:
    occurrences = context.get("occurrences")
    if not isinstance(occurrences, list) or len(occurrences) != 1:
        return None
    occurrence = occurrences[0]
    graph_path = occurrence.get("graph")
    pointer = occurrence.get("pointer")
    if not isinstance(graph_path, str) or graph_path not in source_names:
        return None
    if actor.safe_pack_path(graph_path) != graph_path:
        return None
    match = re.fullmatch(r"assets/([^/]+)/items/(.+)\.json", graph_path)
    pointer_match = re.fullmatch(r"/model/entries/(\d+)/model", pointer or "")
    if match is None or pointer_match is None:
        return None
    try:
        document = json.loads(source_zip.read(graph_path))
    except (KeyError, json.JSONDecodeError):
        return None
    graph = document.get("model", {})
    if (graph.get("type") not in {"range_dispatch", "minecraft:range_dispatch"}
            or graph.get("property") not in {"custom_model_data", "minecraft:custom_model_data"}
            or type(graph.get("index", 0)) is not int or graph.get("index", 0) != 0
            or type(graph.get("scale", 1)) not in (int, float) or graph.get("scale", 1) != 1):
        return None
    entries = graph.get("entries")
    index = int(pointer_match.group(1))
    if not isinstance(entries, list) or index + 1 >= len(entries):
        return None
    node = entries[index].get("model")
    if (not isinstance(node, dict) or node.get("type") not in {"model", "minecraft:model"}
            or digest(encode(node)) != occurrence.get("node_sha256")
            or node.get("model") != context.get("signature", {}).get("model")
            or node.get("tints", []) != context.get("signature", {}).get("tints", [])):
        return None
    lower = entries[index].get("threshold")
    upper = entries[index + 1].get("threshold")
    if (type(lower) not in (int, float) or type(upper) not in (int, float)
            or not math.isfinite(lower) or not math.isfinite(upper) or not lower < upper
            or int(lower) != lower or int(upper) != upper):
        return None
    carrier = match.group(1) + ":" + match.group(2)
    return carrier, float(lower), float(upper)


def _legacy_interval_rows(mapping: dict, java_item: str) -> tuple[list[tuple[float, dict]], list[dict]]:
    rows = mapping.get("items", {}).get(java_item, [])
    if not isinstance(rows, list):
        return [], []
    legacy = []
    for row in rows:
        value = row.get("custom_model_data")
        if (row.get("type") == "legacy" and type(value) in (int, float)
                and math.isfinite(value)):
            legacy.append((float(value), row))
    legacy.sort(key=lambda item: item[0])
    return legacy, rows


def _match_mapping_row(mapping: dict, java_item: str, lower: float, upper: float,
                       used_keys: set[tuple[str, float]]) -> tuple[dict | None, str | None]:
    legacy, rows = _legacy_interval_rows(mapping, java_item)
    exact = [(value, row) for value, row in legacy if value == lower]
    if len(exact) != 1:
        return None, "no_unique_legacy_row"
    thresholds = sorted({value for value, _ in legacy if value > lower})
    if not thresholds or thresholds[0] != upper:
        return None, "sidecar_interval_boundary_mismatch"
    key = (java_item, lower)
    if key in used_keys:
        return None, "mapping_row_reused_by_multiple_contexts"
    row = exact[0][1]
    if (not isinstance(row.get("bedrock_identifier"), str)
            or not isinstance(row.get("bedrock_options"), dict)
            or not isinstance(row["bedrock_options"].get("icon"), str)):
        return None, "legacy_mapping_row_lacks_reviewed_icon_options"
    return row, None


def build_mapping_candidate(mapping_path: Path, source_path: Path,
                            prior_contexts: list[dict], generated_contracts: list[dict],
                            icon_keys: set[str]) -> tuple[bytes, dict]:
    raw = actor._checked_input(mapping_path, {"bytes": 780_495, "sha256": actor.BASE_MAPPING_SHA256}).read_bytes()
    mapping = json.loads(raw)
    base_mapping = json.loads(raw)
    geyser_mapping.validate_mapping_document(base_mapping)
    if mapping.get("format_version") != 2 or not isinstance(mapping.get("items"), dict):
        raise ValueError("Pinned Geyser mapping sidecar has an unexpected schema")
    old_ids = [row.get("bedrock_identifier") for rows in mapping["items"].values() for row in rows]
    if (len(mapping["items"]) != EXPECTED_MAPPING_CARRIERS
            or len(old_ids) != EXPECTED_MAPPING_ROWS or len(set(old_ids)) != len(old_ids)):
        raise ValueError("Pinned mapping row/identifier inventory changed")

    used_keys: set[tuple[str, float]] = set()
    new_ids: set[str] = set()
    changes: list[dict] = []
    unmatched: dict[str, int] = {}
    prior_matched = 0
    with zipfile.ZipFile(source_path) as source_zip:
        source_names = set(source_zip.namelist())
        for context in sorted(prior_contexts, key=lambda row: row["id"]):
            if context.get("status") != "EXPERIMENTAL_LINKED_ATTACHABLE_NOT_REGISTERED":
                continue
            context_id = context.get("id")
            target = context.get("native_identifier_candidate")
            if (not isinstance(context_id, str) or not re.fullmatch(r"[0-9a-f]{32}", context_id)
                    or target != "ia_port:a_" + context_id):
                raise ValueError("Prior attachable candidate identifier differs from its context")
            source_range = _strict_source_range(context, source_zip, source_names)
            if source_range is None:
                unmatched["multiple_or_unsupported_source_occurrence"] = unmatched.get("multiple_or_unsupported_source_occurrence", 0) + 1
                continue
            java_item, lower, upper = source_range
            row, reason = _match_mapping_row(mapping, java_item, lower, upper, used_keys)
            if row is None:
                unmatched[reason] = unmatched.get(reason, 0) + 1
                continue
            key = (java_item, lower)
            used_keys.add(key)
            old_identifier = row["bedrock_identifier"]
            if target in new_ids or (target in old_ids and target != old_identifier):
                raise ValueError("Candidate Bedrock identifier would collide with another mapping")
            row["bedrock_identifier"] = target
            new_ids.add(target)
            changes.append({"context_id": context_id, "java_item": java_item,
                            "custom_model_data": int(lower), "lower_inclusive": lower,
                            "upper_exclusive": upper, "old_bedrock_identifier": old_identifier,
                            "new_bedrock_identifier": target, "icon_changed": False,
                            "mapping_kind": "prior_authored_attachable"})
            prior_matched += 1

    generated_matched = 0
    for contract in sorted(generated_contracts, key=lambda row: row["bedrock_identifier"]):
        target = contract.get("bedrock_identifier")
        context_id = target.removeprefix("ia_port:a_") if isinstance(target, str) else ""
        java_item = contract.get("java_item")
        lower, upper = contract.get("lower_inclusive"), contract.get("upper_exclusive")
        icon = contract.get("icon")
        if (not re.fullmatch(r"[0-9a-f]{32}", context_id)
                or target != "ia_port:a_" + context_id
                or not isinstance(java_item, str)
                or type(lower) not in (int, float) or type(upper) not in (int, float)
                or not math.isfinite(lower) or not math.isfinite(upper)
                or int(lower) != lower or int(upper) != upper
                or not isinstance(icon, str) or icon not in icon_keys):
            raise ValueError("Generated icon contract is malformed")
        row, reason = _match_mapping_row(mapping, java_item, float(lower), float(upper), used_keys)
        if row is None:
            raise ValueError("Generated icon does not have an exact exclusive mapping interval: " + str(reason))
        key = (java_item, float(lower))
        used_keys.add(key)
        old_identifier = row["bedrock_identifier"]
        old_icon = row["bedrock_options"]["icon"]
        if target in new_ids or (target in old_ids and target != old_identifier):
            raise ValueError("Generated candidate Bedrock identifier would collide with another mapping")
        row["bedrock_identifier"] = target
        row["bedrock_options"]["icon"] = icon
        new_ids.add(target)
        changes.append({"context_id": context_id, "java_item": java_item,
                        "custom_model_data": int(lower), "lower_inclusive": float(lower),
                        "upper_exclusive": float(upper), "old_bedrock_identifier": old_identifier,
                        "new_bedrock_identifier": target, "old_icon": old_icon,
                        "new_icon": icon, "icon_changed": True,
                        "mapping_kind": "generated_source_icon"})
        generated_matched += 1

    if (prior_matched != EXPECTED_SAFE_PRIOR_REBINDS
            or generated_matched != EXPECTED_GENERATED_ICONS
            or len(changes) != EXPECTED_TOTAL_REBINDS
            or sum(unmatched.values()) != EXPECTED_UNMAPPED_PRIOR):
        raise ValueError("Conservative mapping linker no longer matches the reviewed 877+15 / 46-held inventory")
    new_all_ids = [row.get("bedrock_identifier") for rows in mapping["items"].values() for row in rows]
    if len(new_all_ids) != len(set(new_all_ids)):
        raise ValueError("Candidate Geyser mapping contains duplicate Bedrock identifiers")
    if not icon_keys.issuperset(change["new_icon"] for change in changes if change["icon_changed"]):
        raise ValueError("Candidate icon references are absent from the merged atlas")
    geyser_mapping.compare_candidate_documents(
        base_mapping, mapping,
        expected_row_changes=EXPECTED_TOTAL_REBINDS,
        expected_icon_changes=EXPECTED_GENERATED_ICONS,
    )
    body = encode(mapping)
    report = {
        "source_file": mapping_path.name,
        "source_bytes": len(raw),
        "source_sha256": sha256(raw),
        "format_version": 2,
        "java_carriers": len(mapping["items"]),
        "mapping_rows": len(new_all_ids),
        "mapping_types": actor.validate_base_mapping(mapping_path)["mapping_types"],
        "rows_rebound_to_static_candidate_attachables": prior_matched,
        "generated_icon_rows_rebound_and_icon_updated": generated_matched,
        "total_rows_changed": len(changes),
        "unique_bedrock_identifiers": len(set(new_all_ids)),
        "unmapped_prior_candidate_reasons": dict(sorted(unmatched.items())),
        "full_mapping_or_runtime_acceptance": False,
        "file": MAPPING_FILE,
        "bytes": len(body),
        "sha256": sha256(body),
    }
    return body, {"report": report, "changes": changes}


def _merge_resource_payloads(actor_payloads: dict[str, bytes], equipment_payloads: dict[str, bytes],
                             contracts: list[dict]) -> tuple[dict[str, bytes], dict[str, dict]]:
    atlas_body = equipment_payloads.pop(ITEM_TEXTURE_PATH, None)
    if atlas_body is None:
        raise ValueError("Equipment stage has no generated icon atlas fragment")
    stage_atlas = json.loads(atlas_body)
    additions = stage_atlas["texture_data"]
    icon_keys = set(additions)
    if {row["icon"] for row in contracts} != icon_keys:
        raise ValueError("Generated item contracts and atlas fragment do not match exactly")
    for key, row in additions.items():
        texture_path = row["textures"] + ".png"
        if texture_path not in equipment_payloads:
            raise ValueError("Generated icon atlas references an absent source PNG")
    payloads = dict(actor_payloads)
    collisions = []
    for name, body in equipment_payloads.items():
        actor.safe_pack_path(name)
        previous = payloads.get(name)
        if previous is not None:
            if previous != body:
                raise ValueError("Actor/equipment stages have a different-byte path collision: " + name)
            collisions.append(name)
        else:
            payloads[name] = body
    if len(collisions) != 599 or len(payloads) != 11177:
        raise ValueError("Combined actor/equipment payload inventory differs from reviewed collision budget")
    return payloads, additions


def merge_item_texture_atlas(base_body: bytes, additions: dict[str, dict]) -> tuple[bytes, dict]:
    base_atlas = json.loads(base_body)
    if (not isinstance(base_atlas, dict)
            or base_atlas.get("texture_name") != "atlas.items"
            or not isinstance(base_atlas.get("texture_data"), dict)
            or not isinstance(additions, dict)):
        raise ValueError("Base or candidate item atlas schema differs")
    base_texture_data = base_atlas["texture_data"]
    if set(base_texture_data) & set(additions):
        raise ValueError("Generated icon aliases collide with the base item atlas")
    for icon, row in additions.items():
        if (not isinstance(icon, str) or not isinstance(row, dict)
                or not isinstance(row.get("textures"), str)):
            raise ValueError("Generated item atlas contribution is malformed")
    merged = dict(base_atlas)
    merged["texture_data"] = {**base_texture_data, **additions}
    body = encode(merged)
    checked = json.loads(body)
    if any(checked["texture_data"].get(key) != value for key, value in base_texture_data.items()):
        raise ValueError("Base item atlas entries changed during merge")
    if any(checked["texture_data"].get(key) != value for key, value in additions.items()):
        raise ValueError("Generated item atlas entries changed during merge")
    return body, {"base_entry_count": len(base_texture_data), "added_entry_count": len(additions),
                  "merged_entry_count": len(checked["texture_data"]),
                  "base_entries_preserved": True}


def build_combined_static_pack(base_path: Path, payloads: dict[str, bytes],
                               item_texture_additions: dict[str, dict], pack_name: str) -> tuple[bytes, dict]:
    entries, base_report = actor._base_pack_entries(base_path)
    atlas_body = entries.get(ITEM_TEXTURE_PATH)
    if atlas_body is None:
        raise ValueError("Base TEST5 pack lacks its item texture atlas")
    merged_atlas_body, atlas_merge_report = merge_item_texture_atlas(atlas_body, item_texture_additions)
    base_atlas = json.loads(atlas_body)
    base_texture_data = base_atlas["texture_data"]
    entries[ITEM_TEXTURE_PATH] = merged_atlas_body

    collisions = []
    additions = 0
    for name, body in payloads.items():
        actor.safe_pack_path(name)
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
        + "\nStatic-assets candidate: 1,075 actor definitions and 938 attachable/icon/armor candidates; 49 source-held actors and 1,270 pending contexts remain; runtime/visual acceptance pending.")
    for module in manifest["modules"]:
        module["version"] = list(PACK_VERSION)
    entries["manifest.json"] = encode(manifest)

    raw = actor.zip_bytes(entries)
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as check:
            if check.testzip() is not None:
                raise ValueError("Combined static candidate pack failed ZIP CRC verification")
            names = check.namelist()
            if len(names) != len(set(names)) or set(names) != set(entries):
                raise ValueError("Static candidate ZIP entry inventory is not exact")
            for name in names:
                if name.endswith(".json"):
                    json.loads(check.read(name))
            checked_manifest = json.loads(check.read("manifest.json"))
            if (checked_manifest["header"]["uuid"] != base_report["uuid"]
                    or checked_manifest["header"]["version"] != list(PACK_VERSION)
                    or checked_manifest["modules"][0]["version"] != list(PACK_VERSION)):
                raise ValueError("Static candidate manifest UUID/version differs")
            checked_atlas = json.loads(check.read(ITEM_TEXTURE_PATH))
            if any(checked_atlas["texture_data"].get(key) != value for key, value in base_texture_data.items()):
                raise ValueError("Base item-atlas entries changed during the generated icon merge")
            if any(checked_atlas["texture_data"].get(key) != value for key, value in item_texture_additions.items()):
                raise ValueError("Generated item-atlas entries changed during merge")
            base_entries = actor._base_pack_entries(base_path)[0]
            for name, old in base_entries.items():
                if name in {"manifest.json", ITEM_TEXTURE_PATH}:
                    continue
                if sha256(check.read(name)) != sha256(old):
                    raise ValueError("Existing TEST5 payload changed during static candidate merge: " + name)
    except zipfile.BadZipFile as error:
        raise ValueError("Static candidate output is not a valid mcpack") from error

    return raw, {
        "file": pack_name,
        "bytes": len(raw),
        "sha256": sha256(raw),
        "entry_count": len(entries),
        "base": base_report,
        "header_uuid": base_report["uuid"],
        "module_uuid": base_report["module_uuid"],
        "version": list(PACK_VERSION),
        "base_payloads_preserved_except_manifest_and_reviewed_icon_atlas_additions": True,
        "item_texture_atlas_merge": atlas_merge_report,
        "reviewed_base_resource_updates": [{"path": ITEM_TEXTURE_PATH,
            "existing_entries_preserved": len(base_texture_data),
            "candidate_icon_entries_added": len(item_texture_additions)}],
        "new_resource_entries": additions,
        "identical_path_collisions": collisions,
        "actor_stage_resources": 3826,
        "equipment_stage_resources_including_atlas_fragment": 7951,
        "combined_stage_resource_paths_after_deduplication": len(payloads),
        "combined_stage_resource_uncompressed_bytes": sum(map(len, payloads.values())),
        "scope": "Pinned TEST5 base plus 1,075 static actor definitions and 938 experimental attachable/icon/player-armor candidates. 49 source-held actors and 1,270 regular contexts remain unresolved; not full runtime or visual acceptance.",
    }


def build(input_path=actor.INPUT, base_pack_path=actor.BASE_PACK,
          mapping_path=actor.BASE_MAPPING, pack_output=PACK_OUTPUT,
          extension_output=EXTENSION_OUTPUT, mapping_output=MAPPING_OUTPUT,
          report_output=REPORT_OUTPUT) -> dict:
    outputs = output_paths(pack_output, extension_output, mapping_output, report_output)
    if any(path.exists() or path.is_symlink() for path in outputs.values()):
        raise ValueError("A static-candidate output already exists; builder never overwrites")
    source = actor._checked_input(input_path, {"bytes": actor.INPUT_BYTES, "sha256": actor.INPUT_SHA256})
    mapping_report = actor.validate_base_mapping(Path(mapping_path))
    runtime.verify_toolchain()
    geyser.producer.checked_sdks()
    geyser.producer.owner_jar()

    work_root = ROOT / "build"
    work_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".test5-static-candidate-", dir=work_root) as temp_name:
        workspace = Path(temp_name)
        actor_archive, display_archive, actor_report, display_report = actor._build_stage(source, workspace)
        actor_payloads, actor_stage_report = actor.read_full_display_stage(display_archive)

        equipment_archive = workspace / "test5-equipment.equipment-stage.tar.gz"
        equipment_report = equipment.build_stage(equipment_archive, source)
        equipment_payloads, equipment_ledger = read_equipment_stage(equipment_archive)
        if (equipment_report.get("result") != equipment.STAGE
                or equipment_report.get("summary") != equipment_ledger["summary"]
                or equipment_report.get("release_gate", {}).get("full_conversion_complete") is not False):
            raise ValueError("Fresh equipment stage report/ledger differs")

        prior_index = equipment.prior_index()
        icon_atlas_body = equipment_payloads.get(ITEM_TEXTURE_PATH)
        if icon_atlas_body is None:
            raise ValueError("Equipment icon atlas fragment disappeared")
        icon_keys = set(json.loads(icon_atlas_body)["texture_data"])
        generated_contracts = equipment_ledger["registration_contracts"]
        mapping_bytes, mapping_link = build_mapping_candidate(
            Path(mapping_path), source, prior_index["contexts"], generated_contracts, icon_keys)

        resource_payloads, atlas_additions = _merge_resource_payloads(
            actor_payloads, equipment_payloads, generated_contracts)
        pack_bytes, pack_report = build_combined_static_pack(
            Path(base_pack_path), resource_payloads, atlas_additions, outputs["pack"].name)

        support_library = workspace / "TEST5.r406-geyser-library.jar"
        support_registration = workspace / "TEST5.r406-geyser-registration.json"
        support_report = geyser.build(support_library, support_registration)
        if (support_report.get("result") != "COMPILED_PINNED_GEYSER_PUBLIC_API_16_PROPERTY_ROUTE_AND_R406_MODELENGINE_EVENT_OBSERVER_NOT_CORE_PATCH_PLUGIN_OR_FULL_PACK"
                or support_report.get("release_gate", {}).get("full_conversion_complete") is not False):
            raise ValueError("Pinned R4.0.6/Geyser support build changed scope or release gate")

        extension_bytes, compile_report, extension_contract = actor._compile_extension(
            workspace, support_library, pack_report, actor_stage_report["summary"],
            contract_result=RESULT)
        actor_catalog = json.loads(support_registration.read_text())
        if (actor_catalog.get("counts", {}).get("native_custom_entity_definitions") != actor.NATIVE_ACTORS
                or actor_catalog.get("counts", {}).get("whole_holds") != actor.WHOLE_HOLDS
                or actor_catalog.get("counts", {}).get("registered_during_build") != 0):
            raise ValueError("Static candidate extension catalog differs from the 1,075/49 actor contract")

        report = {
            "schema": 1,
            "result": RESULT,
            "input": {"file": source.name, "bytes": source.stat().st_size, "sha256": sha256(source.read_bytes())},
            "base_pack": pack_report["base"],
            "base_geyser_mapping": mapping_report,
            "actor_stage": {
                "actor_binding_result": actor_report["result"],
                "dual_rotation_result": display_report["result"],
                "reference_sha256": actor_stage_report["stage_reference_sha256"],
                "summary": actor_stage_report["summary"],
                "resource_paths": actor_stage_report["summary"]["resource_pack_path_counts"],
            },
            "equipment_stage": {
                "result": equipment_report["result"],
                "reference_sha256": equipment_ledger["reference_sha256"],
                "prior_index_sha256": equipment_ledger["prior_index_sha256"],
                "summary": equipment_report["summary"],
                "resource_pack_file_count": len([name for name in equipment_ledger["artifacts_excluding_this_ledger"]
                                                   if name.startswith("resource_pack/")]),
            },
            "combined_pack": pack_report,
            "geyser_mapping_candidate": mapping_link["report"],
            "geyser_mapping_changes": mapping_link["changes"],
            "geyser_extension": {
                "file": outputs["extension"].name,
                "bytes": len(extension_bytes),
                "sha256": sha256(extension_bytes),
                "extension_id": actor.EXTENSION_ID,
                "extension_name": actor.EXTENSION_NAME,
                "total_class_count": compile_report["extension_class_count"] + compile_report["support_class_count"],
                "compile": compile_report,
                "embedded_contract": extension_contract,
                "scope": "Registers the static actor catalog and exact combined pack for explicit preview only; mapping sidecar is separate and is not loaded by this extension.",
            },
            "registration_catalog": {
                "file": support_registration.name,
                "sha256": sha256(support_registration.read_bytes()),
                "native_entity_definitions": actor.NATIVE_ACTORS,
                "source_held_actors": actor.WHOLE_HOLDS,
                "registered_during_build": 0,
            },
            "geyser_mapping_file": {
                "file": outputs["mapping"].name,
                "bytes": len(mapping_bytes),
                "sha256": sha256(mapping_bytes),
                "row_count_unchanged": True,
                "loaded_by_extension": False,
            },
            "runtime_acceptance": {
                "previous_one_actor_server_spawn_accepted": True,
                "this_candidate_installed_geyser_binary_tested": False,
                "bedrock_client_visual_result_received": False,
                "live_modelengine_producer_connected": False,
                "staging_server_modified_by_build": False,
            },
            "release_gate": {
                "full_conversion_complete": False,
                "combined_static_resource_candidate_built": True,
                "static_actor_definitions": actor.NATIVE_ACTORS,
                "static_attachable_candidates": equipment_report["summary"]["combined_regular_attachable_candidates"],
                "candidate_mapping_rows_rebound": mapping_link["report"]["total_rows_changed"],
                "candidate_mapping_installed_or_loaded": False,
                "source_held_actor_count": actor.WHOLE_HOLDS,
                "unmapped_attachable_candidates": mapping_link["report"]["unmapped_prior_candidate_reasons"],
                "pending_regular_context_count": equipment_report["summary"]["pending_regular_contexts"],
                "special_occurrences_pending": equipment_report["summary"]["special_occurrences_pending"],
                "automatic_modelengine_runtime_bridge": False,
                "java_item_display_translator_added": False,
                "bedrock_client_visual_acceptance": False,
                "items_armor_ui_effect_font_audio_full_runtime_parity": False,
                "server_modified": False,
                "remaining": [
                    "Install/replace the existing Geyser sidecar with the clearly labeled candidate mapping and test the 892 exact links on Bedrock; the extension does not load this sidecar.",
                    "Review the 46 prior attachable candidates held from ID rebinding: 20 non-direct/unsupported occurrences, 23 interval-boundary mismatches, 2 unmapped rows, 1 multi-occurrence identity.",
                    "Connect actual ModelEngine R4.0.6 committed renderer frames to per-viewer Geyser carrier lifecycle; the extension still offers operator previews only.",
                    "Implement/review a supported carrier strategy for live display output; pinned Geyser still has no Java item_display translator.",
                    "Resolve or explicitly exclude 49 held source actors and 1,270 pending regular contexts; review generated vanilla/equipment/UI/effect/font/audio cases.",
                    "Validate pack import, all 938 attachables, animated timing, alpha/material/dye/pose/worn/drop, multi-viewer lifecycle, and performance on real Bedrock 26.66 staging clients."
                ],
            },
        }
        report_bytes = encode(report)
        if sha256(pack_bytes) != pack_report["sha256"] or sha256(mapping_bytes) != mapping_link["report"]["sha256"]:
            raise ValueError("Static candidate pack/mapping hash changed before publication")
        actor._publish_fresh(outputs, {
            "pack": pack_bytes,
            "extension": extension_bytes,
            "mapping": mapping_bytes,
            "report": report_bytes,
        })
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=actor.INPUT)
    parser.add_argument("--base-pack", type=Path, default=actor.BASE_PACK)
    parser.add_argument("--mapping", type=Path, default=actor.BASE_MAPPING)
    parser.add_argument("--pack-output", type=Path, default=PACK_OUTPUT)
    parser.add_argument("--extension-output", type=Path, default=EXTENSION_OUTPUT)
    parser.add_argument("--mapping-output", type=Path, default=MAPPING_OUTPUT)
    parser.add_argument("--report-output", type=Path, default=REPORT_OUTPUT)
    args = parser.parse_args(argv)
    try:
        report = build(args.input, args.base_pack, args.mapping, args.pack_output,
                       args.extension_output, args.mapping_output, args.report_output)
        print(encode({
            "result": report["result"],
            "combined_pack": {key: report["combined_pack"][key] for key in
                              ("file", "bytes", "sha256", "entry_count", "new_resource_entries", "version")},
            "actor_counts": report["actor_stage"]["summary"],
            "equipment_counts": report["equipment_stage"]["summary"],
            "mapping_candidate": {key: report["geyser_mapping_candidate"][key] for key in
                                  ("file", "bytes", "sha256", "rows_rebound_to_static_candidate_attachables",
                                   "generated_icon_rows_rebound_and_icon_updated", "total_rows_changed")},
            "geyser_extension": {key: report["geyser_extension"][key] for key in
                                  ("file", "bytes", "sha256", "extension_id", "extension_name")},
            "release_gate": report["release_gate"],
        }).decode(), end="")
        return 2
    except (ValueError, OSError, KeyError, TypeError, IndexError, OverflowError,
            zipfile.BadZipFile, tarfile.TarError, RuntimeError, json.JSONDecodeError) as error:
        print("TEST5 static-assets candidate build refused: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
