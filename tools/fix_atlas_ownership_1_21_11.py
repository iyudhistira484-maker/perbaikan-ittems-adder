#!/usr/bin/env python3
"""Repair the log-proven cross-atlas ownership bug in OPTIMIZED v1.

Accept only the reviewed v1 ZIP. Remove 9 block sprite registrations from items
and 195 noncanonical registrations from blocks (194 special-atlas sprites and
item/empty). Retain each sprite's exact canonical binding. Change only the two
atlas definitions and pack description; every model, PNG, animation and other
payload stays byte-identical. No deployment, world changes or quality reduction.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import copy, deepcopy
import csv
import gzip
import hashlib
import io
from pathlib import Path
import re
import sys
import tempfile
import zipfile

from PIL import Image

import audit_atlas_ownership_1_21_11 as ownership
from audit_client_1_21_11 import atlas_metrics, read_pack
from check_itemsadder import animation_size
from fix_world_blocks_1_21_11 import audit_world_assets
from hotfix_client_shaders import MAX_ZIP, publish_new, sha_file
from optimize_atlases_1_21_11 import load_reference
from recover_client_1_21_11 import encode, load, location, resource

INPUT_SHA256 = "f9f95aa3781f747352e5ce9dec478b53af4108e8d41497317ab64167a49c2744"
LABEL = "ItemsAdder | OPTIMIZED v2 - ATLAS OWNERSHIP FIX | Java 1.21.11\nWorld fixes retained; original textures, models, animations and effects preserved."
ATLAS_PATHS = {f"assets/minecraft/atlases/{name}.json" for name in ("items", "blocks")}
ALLOWED_CHANGES = ATLAS_PATHS | {"pack.mcmeta"}
BLOCK_SPRITES = {"minecraft:block/" + name for name in (
    "brown_mushroom_block", "chorus_plant", "dark_oak_planks", "mushroom_stem", "note_block",
    "red_mushroom_block", "sea_lantern", "soul_sand", "spawner")}


def payload_digest(assets, exclude=ALLOWED_CHANGES):
    """Path + length + content hash, unambiguously framed and deterministically sorted."""
    result = hashlib.sha256()
    for path, body in sorted(assets.items()):
        if path in exclude:
            continue
        name = path.encode("utf-8")
        result.update(len(name).to_bytes(4, "big"))
        result.update(name)
        result.update(len(body).to_bytes(8, "big"))
        result.update(hashlib.sha256(body).digest())
    return result.hexdigest()


def prune_noncanonical_sources(document, atlas, canonical, effective):
    if not isinstance(document, dict) or set(document) != {"sources"} or not isinstance(document["sources"], list):
        raise ValueError("Unreviewed atlas document shape")
    kept, removed = [], []
    for source in document["sources"]:
        if (not isinstance(source, dict) or set(source) - {"type", "resource", "sprite"}
                or source.get("type") != "minecraft:single"):
            raise ValueError("This repair only accepts the reviewed explicit single sources")
        physical = resource(source["resource"], "textures", ".png")
        sprite = location(source.get("sprite", source["resource"]))
        candidates = canonical.get(sprite, {})
        if len(candidates) > 1:
            raise ValueError(f"Ambiguous canonical owner: {sprite}")
        if candidates and atlas not in candidates:
            owner, dependencies = next(iter(candidates.items()))
            if dependencies != [physical] or effective[owner].get(sprite) != dependencies:
                raise ValueError(f"Canonical binding is not identical; do not discard artwork: {sprite}")
            removed.append({"from_atlas": atlas, "sprite": sprite, "canonical_atlas": owner, "physical_png": physical})
        else:
            kept.append(source)
    return {"sources": kept}, removed


def verify_pngs(assets):
    count, metadata_count = 0, 0
    for path, body in sorted(assets.items()):
        if not path.endswith(".png"):
            continue
        with Image.open(io.BytesIO(body)) as image:
            if image.format != "PNG":
                raise ValueError(f"Invalid PNG format: {path}")
            image.verify()
        with Image.open(io.BytesIO(body)) as image:
            image.load()
            metadata = load(assets.get(path + ".mcmeta", b"{}"))
            animation_size(*image.size, metadata)
        metadata_count += path + ".mcmeta" in assets
        count += 1
    return {"fully_decoded_pngs_including_pack_icon": count, "png_metadata_files_checked": metadata_count}


def plan_repair(assets):
    if {p for p in assets if ownership.ATLAS_PATH.fullmatch(p)} != ATLAS_PATHS:
        raise ValueError("Expected exactly the two reviewed pack atlas overrides")
    reference = load_reference()
    index, vanilla, _ = reference
    defaults, old_registries = ownership.atlas_sets(assets, index, vanilla)
    canonical = ownership.sprite_owners(defaults)
    if any(len(owners) != 1 for owners in canonical.values()):
        raise ValueError("Vanilla source rules themselves collide; manual review required")
    before = ownership.audit_assets(assets, reference=reference)
    if (before["summary"]["cross_atlas_colliding_sprite_ids"] != 204
            or before["summary"]["rejected_block_model_roots"] != 35
            or before["summary"]["mixed_atlas_item_model_roots"] != 2):
        raise ValueError("Input no longer reproduces the reviewed runtime failure")
    result, removals = dict(assets), []
    for atlas in ("blocks", "items"):
        path = f"assets/minecraft/atlases/{atlas}.json"
        planned, removed = prune_noncanonical_sources(load(assets[path]), atlas, canonical, old_registries)
        result[path] = encode(planned)
        removals.extend(removed)
    if (Counter(row["from_atlas"] for row in removals) != {"blocks": 195, "items": 9}
            or {row["sprite"] for row in removals if row["from_atlas"] == "items"} != BLOCK_SPRITES):
        raise ValueError("Removal plan differs from the reviewed 204 canonical duplicates")
    metadata = load(assets["pack.mcmeta"])
    new_metadata = deepcopy(metadata)
    new_metadata["pack"]["description"] = LABEL
    result["pack.mcmeta"] = encode(new_metadata)
    _, new_registries = ownership.atlas_sets(result, index, vanilla)
    old_owners = ownership.sprite_owners(old_registries)
    new_owners = ownership.sprite_owners(new_registries)
    if set(new_owners) != set(old_owners):
        raise ValueError("A sprite ID was lost or introduced")
    for sprite, owners in old_owners.items():
        old_dependencies = {tuple(d) for d in owners.values()}
        if len(old_dependencies) != 1 or {tuple(d) for d in new_owners[sprite].values()} != old_dependencies:
            raise ValueError(f"Sprite physical dependencies changed: {sprite}")
    for atlas, registry in defaults.items():
        if any(new_registries[atlas].get(s) != deps for s, deps in registry.items()):
            raise ValueError("A canonical default registration changed")
    after = ownership.audit_assets(result, reference=reference)
    if after["result"] == "FAIL":
        raise ValueError("Atlas ownership/quad compatibility still fails")
    if before["particle_warnings"] != after["particle_warnings"]:
        raise ValueError("Unexpected particle-slot mutation; not an atlas-only repair")
    world = audit_world_assets(result)
    if world["result"] != "STATIC_BLOCKSTATE_DEPENDENCIES_PASS":
        raise ValueError("The earlier six-family world coverage/dependency check regressed")
    changed = sorted(p for p in assets if assets[p] != result[p])
    if set(result) != set(assets) or set(changed) != ALLOWED_CHANGES or payload_digest(assets) != payload_digest(result):
        raise ValueError("Unexpected asset mutation outside atlas definitions/label")
    counts = {"png_files": sum(p.endswith(".png") for p in assets),
              "model_json_files": sum(bool(ownership.MODEL_PATH.fullmatch(p)) for p in assets),
              "png_metadata_files": sum(p.endswith(".png.mcmeta") for p in assets),
              "animation_metadata_files": sum(p.endswith(".png.mcmeta") and "animation" in load(body)
                                              for p, body in assets.items()),
              "ogg_files": sum(p.endswith(".ogg") for p in assets),
              "font_json_files": sum(bool(re.fullmatch(r"assets/[^/]+/font/.+\.json", p)) for p in assets),
              "item_definition_files": sum(bool(ownership.ITEM_PATH.fullmatch(p)) for p in assets)}
    metrics = {when: {atlas: atlas_metrics(regs[atlas], result) for atlas in ("blocks", "items")}
               for when, regs in (("before", old_registries), ("after", new_registries))}
    report = {
        "operation": "repair_log_proven_cross_atlas_ownership", "target_client": "1.21.11", "resource_format": [75, 0],
        "source_archive_sha256_required": INPUT_SHA256,
        "before": before["summary"], "after": after["summary"],
        "atlas_sprite_counts_before": before["atlas_sprite_counts"], "atlas_sprite_counts_after": after["atlas_sprite_counts"],
        "removed_registration_count": len(removals), "removed_registrations_by_atlas": dict(Counter(r["from_atlas"] for r in removals)),
        "removed_registrations": sorted(removals, key=lambda r: (r["from_atlas"], r["sprite"])),
        "global_sprite_ids_and_physical_dependencies_preserved": True,
        "canonical_registrations_from_all_15_vanilla_atlas_rules_preserved": True,
        "modified_entries": changed, "added_entries": [], "removed_entries": [],
        "unchanged_entry_payloads": len(assets) - len(changed), "unchanged_component_counts": counts,
        "unchanged_payload_manifest_sha256": payload_digest(result),
        "all_models_pngs_animations_particles_fonts_sounds_shaders_and_item_graph_bytes_preserved": True,
        "geometry_uv_resolution_frame_timing_and_cmd_ids_changed": False,
        "pack_description_before": metadata["pack"].get("description"), "pack_description_after": LABEL,
        "world_state_check": {"result": world["result"], "summary": world["summary"],
                              "scope": "Earlier exhaustive six-family state coverage plus the separate new ownership check of every effective blockstate"},
        "pack_only_atlas_area_metrics": metrics,
        "existing_particle_slot_warnings_preserved": True,
        "minecraft_client_tested_after_fix": False, "gpu_rendering_tested_after_fix": False,
        "runtime_world_rendering_confirmed_fixed": False, "runtime_performance_gain_measured": False,
        "server_modified": False, "hosting_updated": False, "world_files_modified": False,
        "limits": ["The user's v1 runtime log proves the failure; v2 has source-driven static checks, not a new client run.",
                   "Historical v1 per-atlas checks missed item-first sprite selection; 360 passing tests did not certify rendering.",
                   "Existing missing particle slots, missing sound references and unrepaired inventory artwork remain explicit, not fixed by this atlas-only change.",
                   "Special renderer execution, shader compatibility, hosting, anticheat and network/skin authentication are separate and unchanged.",
                   "All prior optimization removals remain; atlas item memory is still large. No FPS, reload or stitched-size improvement is promised.",
                   "The standing server + client 26.3 migration is not completed by this 1.21.11 repair."]}
    return result, report, {"before": before, "after": after}


def output_paths(output):
    output = Path(output)
    return {"zip": output, **{name: output.with_name(output.name + suffix) for name, suffix in (
        ("receipt", ".report.json"), ("audit", ".atlas-audit.json.gz"), ("changes", ".atlas-changes.csv"),
        ("sha1", ".sha1"), ("sha256", ".sha256"))}}


def fix_pack(source, output):
    source, output = Path(source), Path(output)
    paths = output_paths(output)
    if not source.is_file() or source.stat().st_size > MAX_ZIP or output.suffix.lower() != ".zip":
        raise ValueError("Expected bounded input ZIP and new .zip output")
    if any(p.resolve() == source.resolve() or p.exists() or p.is_symlink() for p in paths.values()):
        raise ValueError("Input/output must differ; existing ZIPs and sidecars are never overwritten")
    initial = sha_file(source)
    if initial["sha256"] != INPUT_SHA256:
        raise ValueError("Input is not the exact reviewed OPTIMIZED v1; regenerated/already-fixed packs require a new audit")
    assets = read_pack(source)
    planned, report, audits = plan_repair(assets)
    report["image_integrity"] = verify_pngs(planned)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".atlas-ownership-fix-", dir=output.parent) as folder:
        staged = {key: Path(folder) / path.name for key, path in paths.items()}
        with zipfile.ZipFile(source) as reader, zipfile.ZipFile(staged["zip"], "w") as writer:
            writer.comment = reader.comment
            for entry in reader.infolist():
                writer.writestr(copy(entry), b"" if entry.is_dir() else planned[entry.filename],
                                compress_type=entry.compress_type, compresslevel=9)
        if staged["zip"].stat().st_size > MAX_ZIP or read_pack(staged["zip"]) != planned:
            raise ValueError("Written ZIP failed CRC or differs from the preservation plan")
        if sha_file(source) != initial:
            raise ValueError("Input changed during repair")
        report["input"] = {"path": str(source), "bytes": source.stat().st_size, **initial}
        report["output"] = {"path": str(output), "bytes": staged["zip"].stat().st_size, **sha_file(staged["zip"])}
        report["input_bytes_unchanged"] = True
        report["crc_and_all_member_payloads_verified"] = True
        staged["receipt"].write_bytes(encode(report))
        staged["audit"].write_bytes(gzip.compress(encode(audits), mtime=0))
        with staged["changes"].open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=["from_atlas", "sprite", "canonical_atlas", "physical_png"], lineterminator="\n")
            writer.writeheader()
            writer.writerows(report["removed_registrations"])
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
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = fix_pack(args.input, args.output)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, RecursionError, zipfile.BadZipFile) as exc:
        print(f"Atlas ownership repair refused/incomplete: {exc}", file=sys.stderr)
        return 1
    print(encode({"output": report["output"], "before": report["before"], "after": report["after"],
                  "modified_entries": report["modified_entries"], "minecraft_client_tested_after_fix": False}).decode(), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
