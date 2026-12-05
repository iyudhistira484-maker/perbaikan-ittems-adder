#!/usr/bin/env python3
"""Repair two available axe/hoe models, preserving the owner's missing-model choice.

Doombringer Ultimate: restore 24 visible face bindings from a matching healthy
sibling whose corresponding material has byte-identical decoded RGBA pixels.
Avarice Evolution: reconstruct two damaged shaft caps from a congruent segment
in the SAME model, changing just those bindings and two UV rectangles.

Restore the two CMD 2 leaves in ENVYFIX 1.21.11 / TEST3 26.3. Keep CMD 3 Avarice
Evolution 2 as vanilla hoe: its model is absent and the owner explicitly chose
repair_available_only. Never alias it to Evolution 1 or invent missing artwork.
No PNG, geometry, animation, source-server, panel, inventory or world edits.
"""
from __future__ import annotations

import argparse
from copy import copy, deepcopy
from decimal import Decimal
import gzip
import io
from pathlib import Path
import sys
import tempfile
import zipfile

from PIL import Image
import restore_envy_portals as envy
import client_pack_26_3 as port
import client_bake_fix_26_3 as bake
from audit_client_1_21_11 import read_pack
from fix_atlas_ownership_1_21_11 import payload_digest, verify_pngs
from hotfix_client_shaders import MAX_ZIP, publish_new, sha_file
from recover_client_1_21_11 import encode, load, location

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "profiles/client-skill-repairs/axe-hoe.json"
REVIEW_SHA256 = "b006e893707bbd905a0d78554fc9b3d10c3d898270d6ad50f5cfaa095ecb1ae0"
INPUTS = {
    "1.21.11": {"filename": "ItemsAdder-CLIENT-ENVYFIX-1.21.11.zip",
                 "sha256": "be54ae2a4ae6d18c338b4465e31e08d40e295d961143dd2f7fa5422f9ae1cd56", "format": [75, 0]},
    "26.3": {"filename": "ItemsAdder-CLIENT-TEST3-26.3.zip",
             "sha256": "5a8e1a16946174e42c60b11d0a23ccff7df150f151f6b282d3addcf9e3760ee2", "format": [97, 1]},
}
LABELS = {
    "1.21.11": "ItemsAdder | WEAPON FIX | Java 1.21.11\nDoombringer Ultimate + Avarice Evolution; Envy/world/atlas fixes retained.",
    "26.3": "ItemsAdder | CLIENT TEST 4 - WEAPON FIX | Java 26.3\nDoombringer Ultimate + Avarice Evolution; Envy + TEST2 bake fixes retained.",
}
LIMITS = [
    "Only DIAMOND_AXE CMD 2 (Doombringer Ultimate) and DIAMOND_HOE CMD 2 (Avarice Evolution) are restored. No other vanilla resets or fallback leaves are changed.",
    "DIAMOND_HOE CMD 3 (Avarice Evolution 2) intentionally remains vanilla hoe: the model is absent in the packs and both original/latest main source archives. Owner chose repair_available_only, not reuse of Evolution 1.",
    "24 axe face bindings use proven matching UV layouts and a pixel-identical healthy material. Two scythe cap bindings AND UV rectangles are reconstructed from a congruent healthy shaft segment in the same model; this is a constrained repair, not recovery of lost original author intent.",
    "All PNG/alpha/animation/frame/timing bytes, geometry, elements/faces, display transforms, slash/particle/sound/font/shader assets and existing Envy/world/atlas/TEST2 fixes are preserved. No new artwork, downscale or effect disabling.",
    "File-level and source-driven validation only; live item CMDs and post-fix Minecraft/GPU visual/skill acceptance are not established. Legacy armor/emote shaders, old warnings and 152 other fallback ranges remain unresolved.",
    "The 26.3 TEST2 translucent-material workaround retains its original out-of-sprite UV/sorting risks. This repair adds no such workaround and does not port the server, plugins, hosting, panel or worlds.",
]


def load_review(path=REVIEW):
    body = Path(path).read_bytes()
    if port.digest(body) != REVIEW_SHA256:
        raise ValueError("Weapon repair evidence identity changed")
    review = load(body)
    if review["owner_decision"]["selected_option_id"] != "repair_available_only":
        raise ValueError("Missing-model decision not authorized")
    return review


def same_shape(left, right):
    # Source JSON's decimal coordinates have five decimal places. Permit only
    # the one-unit rounding discrepancy of those authored coordinates, not
    # arbitrary rescaling or a different mesh. No coordinates are ever edited.
    def dimensions(e):
        return [Decimal(str(t)) - Decimal(str(f)) for f, t in zip(e["from"], e["to"])]
    return (all(abs(a - b) <= Decimal("0.00001") for a, b in zip(dimensions(left), dimensions(right)))
            and all(left["rotation"][k] == right["rotation"][k] for k in ("axis", "angle")))


def model_state(body, row):
    digest = port.digest(body)
    if digest == row["before_sha256"]:
        return "original_unrepaired"
    if digest == row["after_sha256"]:
        return "repaired"
    raise ValueError("Weapon model differs from reviewed original/repaired identity")


def check_missing_evo2(assets, review):
    blocked = review["blocked"]
    if blocked["missing_path"] in assets:
        raise ValueError("Unexpected Evolution 2 model: requires a separate review")
    root = load(assets[blocked["item_definition"]])["model"]
    entry = root["entries"][blocked["entry_index"]]
    following = root["entries"][blocked["entry_index"] + 1]
    if (entry != {"threshold": blocked["cmd"], "model": blocked["retained_node"]}
            or following["threshold"] != blocked["next_threshold_exclusive"]):
        raise ValueError("Owner-selected Evolution 2 vanilla fallback was changed")


def verify_evidence(assets, review):
    check_missing_evo2(assets, review)
    for row in review["models"]:
        model_state(assets[row["path"]], row)
        if port.digest(assets[row["legacy_model"]]) != row["legacy_sha256"]:
            raise ValueError("Legacy item mapping evidence changed")
        overrides = load(assets[row["legacy_model"]])["overrides"]
        matches = [o for o in overrides if o.get("predicate") == {"custom_model_data": row["cmd"]}]
        if len(matches) != 1 or location(matches[0]["model"]) != row["model"]:
            raise ValueError("Original weapon mapping not corroborated")
        for path, identity in row["physical_textures"].items():
            metadata = assets.get(path + ".mcmeta")
            if (port.digest(assets[path]) != identity["sha256"]
                    or (port.digest(metadata) if metadata is not None else None) != identity["metadata_sha256"]):
                raise ValueError("Weapon PNG or animation metadata identity changed")
    evidence = review["axe_evidence"]
    if port.digest(assets[evidence["healthy_model"]]) != evidence["healthy_model_sha256"]:
        raise ValueError("Healthy axe witness identity changed")
    original = load(assets[review["models"][0]["path"]])
    witness = load(assets[evidence["healthy_model"]])
    for target, source in evidence["matching_element_pairs"]:
        left, right = original["elements"][target], witness["elements"][source]
        if not same_shape(left, right) or set(left["faces"]) != set(right["faces"]):
            raise ValueError("Axe witness geometry differs")
        for direction, face in left["faces"].items():
            other = right["faces"][direction]
            if ({k: v for k, v in face.items() if k != "texture"}
                    != {k: v for k, v in other.items() if k != "texture"}
                    or other["texture"] != evidence["healthy_texture_slot"]):
                raise ValueError("Axe UV/face witness differs")
    pixels = []
    for identity in evidence["textures"]:
        if port.digest(assets[identity["path"]]) != identity["png_sha256"]:
            raise ValueError("Axe material witness PNG changed")
        with Image.open(io.BytesIO(assets[identity["path"]])) as image:
            if image.format != "PNG" or list(image.size) != identity["size"]:
                raise ValueError("Axe material witness dimensions/format differ")
            raw = image.convert("RGBA").tobytes()
        if port.digest(raw) != identity["rgba_sha256"]:
            raise ValueError("Axe material witness decoded pixels differ")
        pixels.append(raw)
    if pixels[0] != pixels[1]:
        raise ValueError("Axe witness is not pixel-identical")
    scythe = load(assets[review["models"][1]["path"]])
    evidence = review["scythe_evidence"]
    left, right = (scythe["elements"][evidence[k]] for k in ("damaged_element", "healthy_element"))
    if not same_shape(left, right) or any(left["faces"][d] != right["faces"][d] for d in evidence["unchanged_side_faces"]):
        raise ValueError("Scythe shaft witness differs in geometry or side materials/UVs")
    for direction in evidence["reconstructed_cap_faces"]:
        if set(left["faces"][direction]) != {"uv", "texture"} or set(right["faces"][direction]) != {"uv", "texture"}:
            raise ValueError("Unreviewed scythe cap attributes")


def restore_graph(body, row):
    if port.digest(body) != row["item_before_sha256"]:
        raise ValueError("Item graph differs from exact baseline or is already repaired")
    doc = load(body)
    root = doc["model"]
    entry, following = root["entries"][row["entry_index"]:row["entry_index"] + 2]
    vanilla = {"type": "minecraft:model", "model": "minecraft:item/" + row["material"].split(":")[1]}
    if (root.get("type") != "minecraft:range_dispatch" or root.get("property") != "minecraft:custom_model_data"
            or root.get("index") != 0 or root.get("scale", 1) != 1 or root.get("fallback") != vanilla
            or entry != {"threshold": row["cmd"], "model": vanilla}
            or following["threshold"] != row["next_threshold_exclusive"]):
        raise ValueError("Original weapon dispatch shape or thresholds changed")
    entry["model"] = {"type": "minecraft:model", "model": row["model"]}
    return encode(doc)


def repair_model(body, row):
    if model_state(body, row) != "original_unrepaired":
        raise ValueError("Weapon model is already repaired")
    doc = load(body)
    for change in row["face_repairs"]:
        face = doc["elements"][change["element"]]["faces"][change["face"]]
        if face != change["before"]:
            raise ValueError("Target face differs from reviewed damage")
        doc["elements"][change["element"]]["faces"][change["face"]] = deepcopy(change["after"])
    result = encode(doc)
    if port.digest(result) != row["after_sha256"]:
        raise ValueError("Repaired model differs from reviewed target")
    return result


def audit_assets(assets, version, *, review=None):
    if version not in INPUTS:
        raise ValueError("Supported versions are 1.21.11 and 26.3")
    review = review or load_review()
    verify_evidence(assets, review)
    resolver = envy.ownership.QuadResolver(assets, {})
    rows = []
    for row in review["models"]:
        root = load(assets[row["item_definition"]])["model"]
        entry, following = root["entries"][row["entry_index"]:row["entry_index"] + 2]
        if entry["threshold"] != row["cmd"] or following["threshold"] != row["next_threshold_exclusive"]:
            raise ValueError("Weapon CMD interval changed")
        usage = resolver.usage(row["model"])
        doc = load(assets[row["path"]])
        visible = [(d, f) for e in doc["elements"] for d, f in bake.visible_faces(e)]
        missing_faces = sum(envy.ownership.resolve_slot(f["texture"], doc["textures"]) is None for _, f in visible)
        rows.append({"material": row["material"], "cmd": row["cmd"], "model": row["model"],
                     "state": model_state(assets[row["path"]], row), "actual_leaf": entry["model"],
                     "original_model_selected": entry["model"] == {"type": "minecraft:model", "model": row["model"]},
                     "rendered_faces": len(visible), "unresolved_rendered_faces": missing_faces,
                     "unresolved_rendered_slots": usage["unresolved_face_slots"]})
    retained = envy.audit_assets(assets, version)
    repaired = sum(r["state"] == "repaired" and r["original_model_selected"] and not r["unresolved_rendered_faces"] for r in rows)
    return {"result": "FAIL" if repaired != 2 or retained["result"] == "FAIL" else "STATIC_TWO_WEAPONS_REPAIRED_WITH_EVO2_FALLBACK_RUNTIME_PENDING",
            "target_client": version, "summary": {"reviewed_weapons": 2, "repaired_and_selected_weapons": repaired,
                "unresolved_rendered_faces": sum(r["unresolved_rendered_faces"] for r in rows),
                "reviewed_rendered_faces": sum(r["rendered_faces"] for r in rows),
                "missing_evolution_2_fallbacks_intentionally_retained": 1},
            "weapons": rows, "blocked_missing_model": review["blocked"], "retained_envy_and_render_validation": retained,
            "minecraft_client_tested_after_fix": False, "full_component_runtime_acceptance": False, "limits": LIMITS}


def verify_preservation(before, after, version, review):
    allowed = {"pack.mcmeta"} | {r[k] for r in review["models"] for k in ("path", "item_definition")}
    if set(before) != set(after) or {p for p in before if before[p] != after[p]} != allowed:
        raise ValueError("Unexpected payload addition/removal/change")
    for row in review["models"]:
        if after[row["path"]] != repair_model(before[row["path"]], row):
            raise ValueError("Unexpected model/geometry/UV/material mutation")
        if after[row["item_definition"]] != restore_graph(before[row["item_definition"]], row):
            raise ValueError("Unexpected neighboring CMD or graph mutation")
    metadata = load(after["pack.mcmeta"])
    if metadata["pack"]["description"] != LABELS[version]:
        raise ValueError("Wrong weapon-fix label")
    metadata["pack"]["description"] = load(before["pack.mcmeta"])["pack"]["description"]
    if metadata != load(before["pack.mcmeta"]):
        raise ValueError("Metadata changed beyond description")
    if payload_digest(before, allowed) != payload_digest(after, allowed):
        raise ValueError("Unreviewed original asset mutation")
    check_missing_evo2(after, review)
    return sorted(allowed)


def plan_fix(assets, version):
    if version not in INPUTS:
        raise ValueError("Supported versions are 1.21.11 and 26.3")
    review = load_review()
    verify_evidence(assets, review)
    result = dict(assets)
    for row in review["models"]:
        result[row["path"]] = repair_model(assets[row["path"]], row)
        result[row["item_definition"]] = restore_graph(assets[row["item_definition"]], row)
    metadata = load(assets["pack.mcmeta"])
    metadata["pack"]["description"] = LABELS[version]
    result["pack.mcmeta"] = encode(metadata)
    modified = verify_preservation(assets, result, version, review)
    before = audit_assets(assets, version, review=review)
    if before["retained_envy_and_render_validation"]["result"] == "FAIL":
        raise ValueError("Baseline failed existing Envy/atlas/world/bake validation")
    after = audit_assets(result, version, review=review)
    if after["result"] == "FAIL":
        raise ValueError("Repaired weapon pack failed validation")
    counts = {"png_files": sum(p.endswith(".png") for p in assets),
              "png_metadata_files": sum(p.endswith(".png.mcmeta") for p in assets),
              "animation_metadata_files": sum(p.endswith(".png.mcmeta") and "animation" in load(b) for p, b in assets.items()),
              "unchanged_model_json_files": sum(bool(envy.ownership.MODEL_PATH.fullmatch(p)) and p not in modified for p in assets),
              "ogg_files": sum(p.endswith(".ogg") for p in assets), "shader_files": sum("/shaders/" in p for p in assets),
              "untouched_item_definition_files": sum(bool(envy.ownership.ITEM_PATH.fullmatch(p)) and p not in modified for p in assets)}
    report = {"operation": "repair_two_available_weapon_models_and_restore_two_cmd_leaves", "target_client": version,
              "status": "TWO_WEAPONS_REPAIRED_ONE_MISSING_VARIANT_RETAINED_RUNTIME_PENDING", "resource_format": INPUTS[version]["format"],
              "review_sha256": REVIEW_SHA256, "owner_choice": review["owner_decision"], "blocked": review["blocked"],
              "modified_entries": modified, "added_entries": [], "removed_entries": [],
              "unchanged_entry_payloads": len(assets) - len(modified), "unchanged_component_counts": counts,
              "unchanged_payload_manifest_sha256": payload_digest(assets, set(modified)),
              "repaired_face_texture_bindings": 26, "intentionally_reconstructed_uv_rectangles": 2,
              "axe_numeric_uvs_unchanged": True, "all_other_scythe_uvs_unchanged": True,
              "all_geometry_elements_faces_rotations_and_display_preserved": True,
              "all_png_alpha_animation_frame_timing_sound_particle_font_shader_bytes_preserved": True,
              "all_cmd_thresholds_controls_unrelated_leaves_and_missing_evo2_fallback_preserved": True,
              "envy_portal_and_world_atlas_and_test2_bake_fixes_retained": True,
              "new_vanilla_fallbacks": False, "historical_fallback_ranges_remaining": 152,
              "before": before["summary"], "after": after["summary"], "layered_audit_result": after["result"],
              "minecraft_client_tested_after_fix": False, "full_component_runtime_acceptance": False,
              "custom_armor_emote_shader_port_complete": False, "server_modified": False, "hosting_updated": False,
              "panel_access_performed": False, "world_or_inventory_modified": False, "limits": LIMITS}
    return result, report, {"before": before, "after": after}


output_paths = envy.output_paths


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
    if initial["sha256"] != (INPUTS[version]["sha256"] if source is not None else port.INPUT_SHA256):
        raise ValueError("Only exact ENVYFIX/TEST3 or offline reconstruction from exact v2 is supported")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".weapon-restore-", dir=output.parent) as folder:
        folder = Path(folder)
        reconstructed = source is None
        source = folder / "baseline" / INPUTS[version]["filename"] if reconstructed else initial_source
        if reconstructed:
            envy.build_pack(source, version)
        if sha_file(source)["sha256"] != INPUTS[version]["sha256"]:
            raise ValueError("Reconstructed weapon baseline differs from published input")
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
            raise ValueError("Written ZIP failed CRC/payload verification")
        if sha_file(initial_source) != initial or sha_file(source)["sha256"] != INPUTS[version]["sha256"]:
            raise ValueError("Input changed while building")
        report["input"] = {"filename": INPUTS[version]["filename"], "bytes": source.stat().st_size, **sha_file(source)}
        report["offline_baseline_reconstruction_used"] = reconstructed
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
    build = sub.add_parser("build", help="Build both supported client variants; no --input reconstructs baseline offline")
    build.add_argument("--version", choices=sorted(INPUTS), required=True)
    build.add_argument("--input", type=Path)
    build.add_argument("--output", type=Path, required=True)
    audit = sub.add_parser("audit", help="Check two repaired weapons, retained missing-model choice and previous fixes")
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
        print(f"Axe/hoe repair refused/incomplete: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
