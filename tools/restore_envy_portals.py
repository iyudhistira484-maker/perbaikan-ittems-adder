#!/usr/bin/env python3
"""Restore seven Envy Evolution portal mappings in v2 (1.21.11) / TEST2 (26.3).

The original artwork is present. Historical fallback incorrectly treated #missing
on zero-area side faces as a rendered dependency and redirected seven PAPER CMD
leaves to vanilla paper. Both pinned renderers skip those sides before material
lookup. Restore only the original seven leaves, corroborated by legacy overrides;
DO NOT modify models, pixels, UVs, frames, atlases, shaders or other fallbacks.

Build complete standalone ZIPs offline. 26.3 without --input reconstructs exact
TEST2 from the retained v2. This is not a generic fallback rollback or server fix.
"""
from __future__ import annotations

import argparse
from copy import copy, deepcopy
import gzip
import io
from pathlib import Path
import sys
import tempfile
import zipfile

import audit_atlas_ownership_1_21_11 as ownership
import client_bake_fix_26_3 as bake
import client_pack_26_3 as port
from audit_client_1_21_11 import read_pack
from fix_atlas_ownership_1_21_11 import payload_digest, verify_pngs
from fix_world_blocks_1_21_11 import audit_world_assets
from hotfix_client_shaders import MAX_ZIP, publish_new, sha_file
from recover_client_1_21_11 import encode, load, location

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "profiles/client-skill-repairs/envy-evolution.json"
REVIEW_SHA256 = "28a6c434a85372146b701005480bdaea8b73e2f0ee539ff07d71a8b254f25087"
PAPER = "assets/minecraft/items/paper.json"
LEGACY = "assets/minecraft/models/item/paper.json"
VANILLA = {"type": "minecraft:model", "model": "minecraft:item/paper"}
INPUTS = {
    "1.21.11": {"filename": port.INPUT.name, "sha256": port.INPUT_SHA256, "format": [75, 0]},
    "26.3": {"filename": "ItemsAdder-CLIENT-TEST2-26.3.zip",
             "sha256": "03ddda7f5bad975a9baa2e726f9146018d4125a6c2698eaffa7e92bb33fe2779", "format": [97, 1]},
}
LABELS = {
    "1.21.11": "ItemsAdder | ENVY EVOLUTION FIX | Java 1.21.11\nOriginal portal mapping restored; v2 world/atlas fixes retained.",
    "26.3": "ItemsAdder | CLIENT TEST 3 - ENVY EVOLUTION FIX | Java 26.3\nOriginal portal mapping restored; TEST2 bake fixes retained.",
}
LIMITS = [
    "Seven known PAPER CMD ranges only: 61011, 61021, 61031, 61041, 61051, 61061, 61071. Other historical vanilla fallbacks are not rolled back.",
    "The owner reported paper skill visuals in both versions; supplied TEST2 log has no earlier bake-bounds exceptions, but does not expose the live skill item material/CMD or authenticate ZIP bytes.",
    "Static original-mapping restoration and source-driven validation, not a Minecraft/GPU or live skill cast test. No full-component runtime acceptance.",
    "All original PNGs, models including skipped #missing side faces, particle assets, animations, UVs, sounds and shaders remain byte-identical. No arbitrary replacement artwork or face deletion.",
    "26.3 TEST2 material workaround and its outside-sprite UV/sorting risk remain. Legacy armor/emote shader port and particle/sound warnings remain unresolved.",
    "Server protocol must supply numeric CustomModelData at float index 0. This patch does not update skills, plugins, live server, hosting, panel, inventories or worlds.",
]


def load_review(path=REVIEW):
    path = Path(path)
    body = path.read_bytes()
    if port.digest(body) != REVIEW_SHA256:
        raise ValueError("Reviewed portal evidence identity changed")
    review = load(body)
    record = review["geometry_reference"]["1.21.11"]
    compressed = (path.parent / record["retained_gzip"]).read_bytes()
    if port.digest(compressed) != record["gzip_sha256"]:
        raise ValueError("Geometry source bundle identity changed")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as reader:
        source = reader.read(16385)
    if (len(source) != record["bytes"] or port.digest(source) != record["sha256"]
            or port.git_blob(source) != record["git_blob"]):
        raise ValueError("Geometry source body identity changed")
    if port.digest((ROOT / review["owner_fixture"]).read_bytes()) != review["owner_fixture_sha256"]:
        raise ValueError("Owner observation fixture identity changed")
    return review


def portal_inventory(assets, review):
    """Fail closed on any changed artwork or newly visible missing side face."""
    if port.digest(assets[LEGACY]) != review["legacy_paper_sha256"]:
        raise ValueError("Legacy paper mapping differs from reviewed evidence")
    overrides = load(assets[LEGACY])["overrides"]
    resolver = ownership.QuadResolver(assets, {})
    inventory = []
    for row in review["portals"]:
        path, png = row["model_path"], row["png_path"]
        if (port.digest(assets[path]) != row["model_sha256"]
                or port.digest(assets[png]) != row["png_sha256"]):
            raise ValueError("Original portal model/PNG identity changed")
        matches = [o for o in overrides if o.get("predicate") == {"custom_model_data": row["cmd"]}]
        if len(matches) != 1 or location(matches[0]["model"]) != row["model"]:
            raise ValueError("Original legacy portal mapping not corroborated")
        doc = load(assets[path])
        usage = resolver.usage(row["model"])
        if (usage["unresolved_face_slots"] or usage["sprites"] != [row["sprite"]]
                or usage["particle"] != row["sprite"]):
            raise ValueError("Portal has a missing/changed rendered material")
        rendered, skipped = [], []
        for index, element in enumerate(doc["elements"]):
            visible = dict(bake.visible_faces(element))
            for direction, face in element["faces"].items():
                (rendered if direction in visible else skipped).append((index, direction, face))
        if (len(doc["elements"]) != row["geometry_elements"] or len(rendered) != row["rendered_faces"]
                or len(skipped) != row["skipped_zero_area_missing_slot_faces"]
                or any(f["texture"] != "#missing" for _, _, f in skipped)
                or any(f["texture"] != "#0" for _, _, f in rendered)):
            raise ValueError("Portal geometry no longer matches the reviewed collapsed-face case")
        if png + ".mcmeta" in assets:
            raise ValueError("Portal gained unreviewed PNG metadata")
        info = bake.sprite_info(assets[png])
        if info["image_size"] != row["png_size"]:
            raise ValueError("Unexpected portal image size")
        for index, direction, face in rendered:
            if bake.transparency_bounds(bake.face_uv(doc["elements"][index], direction, face), info)["would_throw"]:
                raise ValueError("Restored portal would exceed transparency scan bounds")
        inventory.append({**row, "png_decoded": True, "missing_rendered_slots": [],
                          "zero_area_side_faces_retained_unchanged": True})
    return inventory


def mapping_rows(assets, review):
    root = load(assets[PAPER])["model"]
    if (root.get("type") != "minecraft:range_dispatch" or root.get("property") != "minecraft:custom_model_data"
            or root.get("index") != 0 or root.get("scale", 1) != 1 or root.get("fallback") != VANILLA):
        raise ValueError("Expected the original unscaled float-index-0 paper dispatch")
    rows = []
    for row in review["portals"]:
        number = row["entry_index"]
        entry, following = root["entries"][number:number + 2]
        if entry["threshold"] != row["cmd"] or following["threshold"] != row["next_threshold_exclusive"]:
            raise ValueError("Portal CMD thresholds/order changed")
        expected = {"type": "minecraft:model", "model": row["model"]}
        rows.append({"cmd": row["cmd"], "next_threshold_exclusive": row["next_threshold_exclusive"],
                     "entry_index": number, "actual": entry["model"], "expected": expected,
                     "restored": entry["model"] == expected, "vanilla_paper": entry["model"] == VANILLA})
    return rows


def audit_assets(assets, version, *, review=None):
    if version not in INPUTS:
        raise ValueError("Supported versions are 1.21.11 and 26.3")
    review = review or load_review()
    inventory = portal_inventory(assets, review)
    mappings = mapping_rows(assets, review)
    if version == "26.3":
        ref = port.load_reference()
        record = review["geometry_reference"][version]
        body = ref["runtime"][record["path"]]
        if port.digest(body) != record["sha256"] or port.git_blob(body) != record["git_blob"]:
            raise ValueError("Target geometry reference identity changed")
        rendering = bake.audit_assets(assets, reference=ref)
    else:
        atlas, world = ownership.audit_assets(assets), audit_world_assets(assets)
        rendering = {"result": "FAIL" if "FAIL" in (atlas["result"], world["result"]) else "STATIC_ATLAS_AND_WORLD_PASS",
                     "atlas": atlas, "world_states": world}
    restored = sum(row["restored"] for row in mappings)
    return {"result": "FAIL" if restored != 7 or rendering["result"] == "FAIL" else "STATIC_ENVY_PORTAL_RESTORE_PASS_RUNTIME_PENDING",
            "target_client": version, "summary": {"reviewed_portal_ranges": 7, "restored_portal_ranges": restored,
                "vanilla_paper_portal_ranges": sum(row["vanilla_paper"] for row in mappings),
                "original_models_and_pngs_verified": 14, "rendered_portal_faces": 42,
                "skipped_zero_area_missing_slot_faces_preserved": 84},
            "mappings": mappings, "portal_inventory": inventory, "render_validation": rendering,
            "minecraft_client_tested_after_restore": False, "full_component_runtime_acceptance": False,
            "limits": LIMITS}


def restored_paper(assets, review):
    if port.digest(assets[PAPER]) != review["paper_before_sha256"]:
        raise ValueError("Paper dispatch differs from exact v2/TEST2, or is already restored")
    rows = mapping_rows(assets, review)
    if not all(row["vanilla_paper"] for row in rows):
        raise ValueError("Not the seven reviewed vanilla paper fallbacks")
    document = load(assets[PAPER])
    for row in rows:
        document["model"]["entries"][row["entry_index"]]["model"] = deepcopy(row["expected"])
    return encode(document)


def verify_preservation(before, after, version, review):
    allowed = {PAPER, "pack.mcmeta"}
    if set(before) != set(after) or {p for p in before if before[p] != after[p]} != allowed:
        raise ValueError("Unexpected payload addition/removal/change outside paper dispatch and label")
    if after[PAPER] != restored_paper(before, review):
        raise ValueError("Unexpected CMD, graph control flow, neighboring entry or other paper mutation")
    metadata = load(after["pack.mcmeta"])
    if metadata["pack"]["description"] != LABELS[version]:
        raise ValueError("Wrong portal-fix label")
    metadata["pack"]["description"] = load(before["pack.mcmeta"])["pack"]["description"]
    if metadata != load(before["pack.mcmeta"]):
        raise ValueError("Metadata changed beyond pack description")
    if payload_digest(before, allowed) != payload_digest(after, allowed):
        raise ValueError("Unreviewed original payload mutation")
    return sorted(allowed)


def plan_fix(assets, version):
    if version not in INPUTS:
        raise ValueError("Supported versions are 1.21.11 and 26.3")
    review = load_review()
    paper = restored_paper(assets, review)
    before = audit_assets(assets, version, review=review)
    if before["render_validation"]["result"] == "FAIL":
        raise ValueError("Input failed existing atlas/world/bake validation")
    result = dict(assets)
    result[PAPER] = paper
    metadata = load(assets["pack.mcmeta"])
    metadata["pack"]["description"] = LABELS[version]
    result["pack.mcmeta"] = encode(metadata)
    modified = verify_preservation(assets, result, version, review)
    after = audit_assets(result, version, review=review)
    if after["result"] == "FAIL":
        raise ValueError("Restored pack failed mapping/render validation")
    counts = {"png_files": sum(p.endswith(".png") for p in assets),
              "model_json_files": sum(bool(ownership.MODEL_PATH.fullmatch(p)) for p in assets),
              "png_metadata_files": sum(p.endswith(".png.mcmeta") for p in assets),
              "animation_metadata_files": sum(p.endswith(".png.mcmeta") and "animation" in load(b) for p, b in assets.items()),
              "ogg_files": sum(p.endswith(".ogg") for p in assets), "shader_files": sum("/shaders/" in p for p in assets),
              "untouched_item_definition_files": sum(bool(ownership.ITEM_PATH.fullmatch(p)) and p != PAPER for p in assets)}
    report = {"operation": "restore_seven_original_envy_evolution_portal_cmd_leaves",
              "target_client": version, "resource_format": INPUTS[version]["format"],
              "status": "LOCAL_PORTAL_RESTORE_CANDIDATE_RUNTIME_PENDING", "review_sha256": REVIEW_SHA256,
              "modified_entries": modified, "added_entries": [], "removed_entries": [],
              "unchanged_entry_payloads": len(assets) - 2, "unchanged_component_counts": counts,
              "unchanged_payload_manifest_sha256": payload_digest(assets, set(modified)),
              "restored_cmds": [r["cmd"] for r in review["portals"]], "paper_cmd_ranges": 839,
              "all_cmd_thresholds_control_flow_and_unrelated_leaves_preserved": True,
              "all_original_models_png_uvs_animation_particle_sound_shader_bytes_preserved": True,
              "world_atlas_fixes_and_26_3_test2_bake_workaround_preserved": True,
              "historical_fallback_ranges_not_restored": 154, "new_vanilla_fallbacks": False,
              "before": before["summary"], "after": after["summary"], "layered_audit_result": after["result"],
              "minecraft_client_tested_after_restore": False, "full_component_runtime_acceptance": False,
              "custom_armor_emote_shader_port_complete": False, "server_modified": False,
              "hosting_updated": False, "panel_access_performed": False, "world_files_modified": False, "limits": LIMITS}
    return result, report, {"before": before, "after": after}


def output_paths(output):
    output = Path(output)
    return {"zip": output, **{k: output.with_name(output.name + s) for k, s in (
        ("receipt", ".report.json"), ("audit", ".audit.json.gz"), ("sha1", ".sha1"), ("sha256", ".sha256"))}}


def build_pack(output, version, source=None):
    if version not in INPUTS:
        raise ValueError("Supported versions are 1.21.11 and 26.3")
    output = Path(output)
    paths = output_paths(output)
    if output.suffix.lower() != ".zip":
        raise ValueError("Expected a .zip output")
    if any(p.exists() or p.is_symlink() for p in paths.values()):
        raise ValueError("Existing outputs/sidecars are never overwritten")
    initial_source = Path(source) if source is not None else port.INPUT
    if (not initial_source.is_file() or initial_source.is_symlink() or initial_source.stat().st_size > MAX_ZIP
            or any(p.resolve() == initial_source.resolve() for p in paths.values())):
        raise ValueError("Expected a bounded regular input, distinct from output")
    initial = sha_file(initial_source)
    expected = INPUTS[version]["sha256"] if source is not None else port.INPUT_SHA256
    if initial["sha256"] != expected:
        raise ValueError("Only exact v2 (1.21.11), exact TEST2 (26.3) or offline reconstruction from v2 is supported")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".envy-portal-", dir=output.parent) as folder:
        folder = Path(folder)
        reconstructed = source is None and version == "26.3"
        source = folder / "baseline" / INPUTS[version]["filename"] if reconstructed else initial_source
        if reconstructed:
            bake.build_pack(source)
        if sha_file(source)["sha256"] != INPUTS[version]["sha256"]:
            raise ValueError("Reconstructed baseline differs from published input")
        assets = read_pack(source)
        planned, report, audits = plan_fix(assets, version)
        report["image_integrity"] = verify_pngs(planned)
        staged = {k: folder / p.name for k, p in paths.items()}
        with zipfile.ZipFile(source) as reader, zipfile.ZipFile(staged["zip"], "w") as writer:
            writer.comment = reader.comment
            for entry in reader.infolist():
                writer.writestr(copy(entry), b"" if entry.is_dir() else planned[entry.filename],
                                compress_type=entry.compress_type, compresslevel=9)
        if staged["zip"].stat().st_size > MAX_ZIP or read_pack(staged["zip"]) != planned:
            raise ValueError("Written ZIP failed CRC/payload check")
        if sha_file(initial_source) != initial or sha_file(source)["sha256"] != INPUTS[version]["sha256"]:
            raise ValueError("Input changed while building")
        report["input"] = {"filename": INPUTS[version]["filename"], "bytes": source.stat().st_size, **sha_file(source)}
        report["offline_test2_reconstruction_used"] = reconstructed
        report["output"] = {"filename": output.name, "bytes": staged["zip"].stat().st_size, **sha_file(staged["zip"])}
        report["input_bytes_unchanged"] = True
        report["crc_and_all_member_payloads_verified"] = True
        staged["receipt"].write_bytes(encode(report))
        staged["audit"].write_bytes(gzip.compress(encode(audits), mtime=0))
        for kind in ("sha1", "sha256"):
            staged[kind].write_text(report["output"][kind] + "  " + output.name + "\n", encoding="utf-8")
        published = []
        try:
            for key, path in paths.items():
                publish_new(staged[key], path)
                published.append(path)
        except BaseException:
            for path in published:
                path.unlink(missing_ok=True)
            raise
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build", help="Build a complete version-specific ZIP; no --input rebuilds offline from v2")
    build.add_argument("--version", choices=sorted(INPUTS), required=True)
    build.add_argument("--input", type=Path)
    build.add_argument("--output", type=Path, required=True)
    audit = sub.add_parser("audit", help="Check portal selection AND retained version-specific render validation")
    audit.add_argument("pack", type=Path)
    audit.add_argument("--version", choices=sorted(INPUTS), required=True)
    audit.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            result = build_pack(args.output, args.version, args.input)
            print(encode({"output": result["output"], "before": result["before"], "after": result["after"]}).decode(), end="")
        else:
            result = audit_assets(read_pack(args.pack), args.version)
            if args.report:
                with args.report.open("xb") as stream:
                    stream.write(encode(result))
            print(encode({"result": result["result"], "summary": result["summary"]}).decode(), end="")
            return 1 if result["result"] == "FAIL" else 0
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, RecursionError, OverflowError, zipfile.BadZipFile) as exc:
        print(f"Envy portal restore refused/incomplete: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
