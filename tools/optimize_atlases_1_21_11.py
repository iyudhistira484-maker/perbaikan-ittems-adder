#!/usr/bin/env python3
"""Reproduce the historical v1 optimization of the reviewed WORLDFIX archive.

WARNING: v1 retains a log-proven cross-atlas ownership bug. Its existence-only
checks do not certify rendering. Apply fix_atlas_ownership_1_21_11.py next for
OPTIMIZED v2. This stage stays byte-reproducible for regression and provenance.

Never remove/resample PNGs, edit geometry/UVs, alter animation timing, or deploy.
Keep the item atlas byte-identical, every vanilla block-atlas sprite, every
vanilla-only registration, every block/special-base dependency, and all block-only
registrations. Only identical pack-backed item/block sprite registrations with no
protected block consumer are eligible. One reviewed spawner-particle registration
is added. Exactly blocks.json and the pack description may change.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import copy
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import zipfile

from audit_client_1_21_11 import ASSET_COMMIT, atlas_registry, audit_pack, read_pack, reference_data
from audit_pack_performance_1_21_11 import analyze_assets, graph_nodes
from fix_world_blocks_1_21_11 import BlockAuditor, application_models, audit_world_assets
from hotfix_client_shaders import MAX_ZIP, publish_new, sha_file
from recover_client_1_21_11 import encode, load, location, resource

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "profiles/client-1.21.11/atlas-reference"
INDEX = ROOT / "profiles/client-1.21.11/reference/vanilla-file-index.json"
INPUT_SHA256 = "5306baf8fdbf0c83650f695883de6f8e0d1f5a2bc2ded11d8fa9b9ef6570c6b4"
BLOCK_ATLAS = "assets/minecraft/atlases/blocks.json"
ITEM_ATLAS = "assets/minecraft/atlases/items.json"
EMPTY_SPRITE = "minecraft:item/empty"
EMPTY_PNG = "assets/minecraft/textures/item/empty.png"
SPAWNER = "assets/minecraft/models/block/spawner.json"
LABEL = "ItemsAdder | ATLAS OPTIMIZED + WORLD FIX | Java 1.21.11\nOriginal textures, models and animations preserved; duplicate block-atlas registrations reduced."
FOLDERS = {"models", "blockstates", "items", "atlases", "particles"}
MAX_REFERENCE_BYTES = 16 * 1024 * 1024
MODEL_KEYS = {"parent", "textures", "elements", "ambientocclusion", "display", "gui_light", "groups", "texture_size", "credit", "name"}
MODEL_PATH = re.compile(r"assets/[^/]+/models/.+\.json\Z")
BLOCKSTATE_PATH = re.compile(r"assets/[^/]+/blockstates/.+\.json\Z")
ITEM_PATH = re.compile(r"assets/[^/]+/items/.+\.json\Z")
BUILTINS = {"minecraft:builtin/generated", "minecraft:builtin/entity"}


def digest(body):
    return hashlib.sha256(body).hexdigest()


def load_reference(directory=REFERENCE):
    directory = Path(directory)
    manifest = load((directory / "sources.json").read_bytes())
    if (manifest.get("version") != "1.21.11" or manifest.get("asset_commit") != ASSET_COMMIT
            or manifest.get("resource_format") != [75, 0] or manifest.get("upstream_tree_truncated") is not False
            or manifest.get("asset_file_index_sha256") != digest(INDEX.read_bytes())):
        raise ValueError("Atlas reference/index is not the pinned complete 1.21.11 version")
    record = manifest["bundle"]
    if record["path"] != "vanilla-consumers.json.gz":
        raise ValueError("Unexpected reference bundle path")
    compressed = (directory / record["path"]).read_bytes()
    if len(compressed) > MAX_REFERENCE_BYTES or len(compressed) != record["bytes"] or digest(compressed) != record["sha256"]:
        raise ValueError("Reference gzip differs from provenance")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as reader:
        raw = reader.read(MAX_REFERENCE_BYTES + 1)
    if len(raw) > MAX_REFERENCE_BYTES or len(raw) != record["uncompressed_bytes"] or digest(raw) != record["uncompressed_sha256"]:
        raise ValueError("Reference body differs from bounded provenance")
    document = load(raw)
    if document.get("version") != "1.21.11" or document.get("asset_commit") != ASSET_COMMIT:
        raise ValueError("Wrong reference bundle version")
    index = load(INDEX.read_bytes())
    expected = {path for path in index["files"] if path.startswith("assets/minecraft/")
                and path.split("/")[2] in FOLDERS and path.endswith(".json")}
    if set(document["files"]) != expected:
        raise ValueError("Reference omits/adds a vanilla consumer JSON")
    bodies = {}
    for path, entry in document["files"].items():
        body = entry["text"].encode("utf-8")
        blob = hashlib.sha1(b"blob " + str(len(body)).encode() + b"\0" + body).hexdigest()
        if blob != entry["git_blob"] or digest(body) != entry["sha256"]:
            raise ValueError(f"Reference member differs from pinned Git blob: {path}")
        load(body)
        bodies[path] = body
    if dict(Counter(path.split("/")[2] for path in bodies)) != manifest["folders"]:
        raise ValueError("Reference directory coverage differs from manifest")
    return index, bodies, manifest


def block_roots(assets, vanilla):
    """Conservative union of ALL applications; never choose one weighted branch."""
    documents = {p: b for p, b in {**vanilla, **assets}.items() if BLOCKSTATE_PATH.fullmatch(p)}
    roots = set()
    for path, body in sorted(documents.items()):
        doc = load(body)
        if not isinstance(doc, dict) or set(doc) not in ({"variants"}, {"multipart"}):
            raise ValueError(f"Unsupported blockstate shape: {path}")
        if "variants" in doc:
            if not isinstance(doc["variants"], dict):
                raise ValueError("Block variants must be a mapping")
            applications = list(doc["variants"].values())
        else:
            if not isinstance(doc["multipart"], list):
                raise ValueError("Block multipart must be an array")
            applications = []
            for part in doc["multipart"]:
                if not isinstance(part, dict) or set(part) - {"when", "apply"}:
                    raise ValueError("Unsupported multipart fields")
                applications.append(part["apply"])
        if not applications:
            raise ValueError(f"Empty blockstate needs manual review: {path}")
        for application in applications:
            roots.update(application_models(application))
    return roots, sorted(documents)


def special_bases(assets):
    roots, types = set(), Counter()
    for path, body in sorted(assets.items()):
        if not ITEM_PATH.fullmatch(path):
            continue
        for node in graph_nodes(load(body)["model"]):
            if node["type"].removeprefix("minecraft:") != "special":
                continue
            special = node["model"]
            kind = location(special["type"])
            allowed = {"minecraft:player_head": {"type"}, "minecraft:shield": {"type"}, "minecraft:head": {"type", "kind"}}
            if kind not in allowed or set(special) != allowed[kind]:
                raise ValueError("Unreviewed special renderer/texture binding; do not prune its atlas")
            if kind == "minecraft:head" and special["kind"] != "skeleton":
                raise ValueError("Unreviewed head renderer")
            roots.add(location(node["base"]))
            types[kind] += 1
    return roots, dict(sorted(types.items()))


def consumer_sprites(roots, assets, vanilla, *, inactive_legacy_paths=()):
    """Over-approximate texture dependencies through every parent declaration.

    Keep literal values even when a child overrides them. Slot references resolve
    to literals in these dictionaries; literal face references are also protected.
    This intentionally over-retains instead of labelling a component unused.
    The reviewed shield base retains an INACTIVE old override array; explicit
    1.21.11 item graphs select its branches, and those bytes remain unchanged.
    Only explicitly named legacy paths may have that non-active field.
    """
    models = {p: load(b) for p, b in {**vanilla, **assets}.items() if MODEL_PATH.fullmatch(p)}
    visited, sprites = set(), set()

    def literal(value):
        if not isinstance(value, str):
            raise ValueError("Unsupported non-string texture binding")
        if not value.startswith("#"):
            sprites.add(location(value))

    def visit(ref, trail=()):
        ref = location(ref)
        if ref in BUILTINS:
            return
        if ref in trail or len(trail) > 64:
            raise ValueError("Cyclic/deep block-consumer model parent chain")
        if ref in visited:
            return
        path = resource(ref, "models", ".json")
        if path not in models:
            raise ValueError(f"Missing block-consumer model body: {path}")
        doc = models[path]
        allowed = MODEL_KEYS | ({"overrides"} if path in inactive_legacy_paths else set())
        if not isinstance(doc, dict) or set(doc) - allowed:
            raise ValueError(f"Unreviewed block-consumer model fields: {path}")
        if "overrides" in doc and not isinstance(doc["overrides"], list):
            raise ValueError("Reviewed inactive legacy override field must remain an array")
        textures = doc.get("textures", {})
        if not isinstance(textures, dict):
            raise ValueError("Model textures must be a mapping")
        for value in textures.values():
            literal(value)
        elements = doc.get("elements", [])
        if not isinstance(elements, list):
            raise ValueError("Model elements must be an array")
        for element in elements:
            faces = element.get("faces", {})
            if not isinstance(faces, dict):
                raise ValueError("Model faces must be a mapping")
            for face in faces.values():
                literal(face["texture"])
        if doc.get("parent"):
            visit(doc["parent"], trail + (ref,))
        visited.add(ref)

    for ref in sorted(roots):
        visit(ref)
    return sprites, visited


def choose_removals(block_registry, item_registry, vanilla_registry, protected, assets):
    removed = set()
    for sprite, dependencies in block_registry.items():
        if (sprite not in protected and sprite not in vanilla_registry and len(dependencies) == 1
                and dependencies[0] in assets and item_registry.get(sprite) == dependencies):
            removed.add(sprite)
    return removed


def explicit_sources(registry, vanilla_registry):
    sources = []
    for sprite, dependencies in sorted(registry.items()):
        if vanilla_registry.get(sprite) == dependencies:
            continue
        if len(dependencies) != 1:
            raise ValueError("Cannot express a generated/paletted source as a single")
        match = re.fullmatch(r"assets/([^/]+)/textures/(.+)\.png", dependencies[0])
        if not match:
            raise ValueError("Atlas physical dependency is not a texture PNG")
        sources.append({"type": "minecraft:single", "resource": location(match[1] + ":" + match[2]), "sprite": sprite})
    return {"sources": sources}


def root_dependency_audit(assets, index, vanilla, roots, registry):
    checker = BlockAuditor(assets, index["files"], {p: b for p, b in vanilla.items() if MODEL_PATH.fullmatch(p)}, registry)
    findings = []
    for root in sorted(roots):
        for code, ref in sorted(checker.model(root)["problems"]):
            findings.append({"root": root, "code": code, "resource": ref})
    return {"root_models": len(roots), "resolved_model_bodies": len(checker.models), "findings": findings,
            "scope": "Comparative generic dependency checker, not a complete vanilla renderer. Builtin/special vanilla cases remain explicit baseline findings."}


def plan_optimization(assets):
    index, vanilla, manifest = load_reference()
    metadata = load(assets["pack.mcmeta"])
    if (metadata["pack"].get("pack_format") != 75 or metadata["pack"].get("min_format") != [75, 0]
            or metadata["pack"].get("max_format") != [75, 0] or metadata.get("overlays") or metadata.get("filter")):
        raise ValueError("Expected the reviewed root-only WORLDFIX format-75.0 pack")
    actual_atlases = {p for p in assets if re.fullmatch(r"assets/[^/]+/atlases/.+\.json", p)}
    if actual_atlases != {BLOCK_ATLAS, ITEM_ATLAS}:
        raise ValueError("Unreviewed extra/missing atlas; refusing optimization")
    available = set(index["files"]) | set(assets)
    default_blocks = load(vanilla[BLOCK_ATLAS])
    default_items = load(vanilla[ITEM_ATLAS])
    vanilla_registry = atlas_registry([default_blocks], available)
    old_blocks = atlas_registry([default_blocks, load(assets[BLOCK_ATLAS])], available)
    items = atlas_registry([default_items, load(assets[ITEM_ATLAS])], available)
    roots, blockstate_paths = block_roots(assets, vanilla)
    special_roots, special_types = special_bases(assets)
    block_sprites, block_models = consumer_sprites(roots, assets, vanilla)
    special_sprites, special_models = consumer_sprites(
        special_roots, assets, vanilla, inactive_legacy_paths={"assets/minecraft/models/item/shield.json"})
    protected = block_sprites | special_sprites | set(vanilla_registry)
    removed = choose_removals(old_blocks, items, vanilla_registry, protected, assets)
    if not removed:
        raise ValueError("No proven redundant registrations; pack may already be optimized")
    desired = {sprite: dependencies for sprite, dependencies in old_blocks.items() if sprite not in removed}
    # The wider audit finds this reviewed pack model's particle sprite missing
    # from the old block atlas. Add its real 16x16 PNG, never substitute artwork.
    expected_spawner = {"parent": "block/cube_all", "textures": {"all": "block/spawner", "particle": "item/empty"}}
    if (load(assets.get(SPAWNER, b"{}")) != expected_spawner or EMPTY_SPRITE not in block_sprites
            or EMPTY_PNG not in assets or items.get(EMPTY_SPRITE) != [EMPTY_PNG] or EMPTY_SPRITE in old_blocks):
        raise ValueError("Spawner particle binding differs from reviewed input")
    desired[EMPTY_SPRITE] = [EMPTY_PNG]
    document = explicit_sources(desired, vanilla_registry)
    result = dict(assets)
    result[BLOCK_ATLAS] = encode(document)
    old_description = metadata["pack"].get("description")
    metadata["pack"]["description"] = LABEL
    result["pack.mcmeta"] = encode(metadata)
    new_blocks = atlas_registry([default_blocks, document], available)
    if new_blocks != desired or any(new_blocks.get(s) != d for s, d in vanilla_registry.items()):
        raise ValueError("Written atlas source plan changes a protected vanilla registration")
    for sprite in protected:
        if sprite == EMPTY_SPRITE:
            continue
        if old_blocks.get(sprite) != new_blocks.get(sprite):
            raise ValueError(f"Block/special dependency changed: {sprite}")
    for sprite in removed:
        if sprite in new_blocks or items.get(sprite) != old_blocks[sprite]:
            raise ValueError("Removed sprite is not preserved identically in the item atlas")
    if assets[ITEM_ATLAS] != result[ITEM_ATLAS]:
        raise ValueError("Item atlas must be byte-identical")
    all_roots = roots | special_roots
    before = root_dependency_audit(assets, index, vanilla, all_roots, old_blocks)
    after = root_dependency_audit(result, index, vanilla, all_roots, new_blocks)
    spawner_finding = {"root": "minecraft:block/spawner", "code": "missing_block_atlas_sprite", "resource": EMPTY_SPRITE}
    if (spawner_finding not in before["findings"]
            or after["findings"] != [f for f in before["findings"] if f != spawner_finding]):
        raise ValueError("Unexpected full-root dependency change; not a safe atlas-only optimization")
    world = audit_world_assets(result)
    if world["result"] != "STATIC_BLOCKSTATE_DEPENDENCIES_PASS":
        raise ValueError("Exhaustive repaired-blockstate audit regressed")
    modified = sorted(p for p in assets if assets[p] != result[p])
    if set(result) != set(assets) or set(modified) != {BLOCK_ATLAS, "pack.mcmeta"}:
        raise ValueError("Unexpected asset change outside atlas registrations/label")
    kept_pack_only = sorted(s for s, deps in new_blocks.items() if deps[0] in assets and s not in items)
    report = {"operation": "conservative_duplicate_block_atlas_registration_optimization", "target_client": "1.21.11",
              "resource_format": [75, 0], "source_archive_sha256_required": INPUT_SHA256,
              "reference_asset_commit": ASSET_COMMIT, "reference_bundle_sha256": manifest["bundle"]["sha256"],
              "reference_body_count": len(vanilla), "blockstate_definitions_examined": len(blockstate_paths),
              "all_variant_weighted_multipart_root_models": len(roots), "block_parent_model_closure": len(block_models),
              "special_base_roots": len(special_roots), "special_base_model_closure": len(special_models),
              "reviewed_special_types": special_types,
              "protected_block_texture_literals_including_overretained_parent_slots": len(block_sprites),
              "vanilla_default_sprite_registrations_preserved": len(vanilla_registry),
              "block_registry_before": len(old_blocks), "block_registry_after": len(new_blocks),
              "old_pack_atlas_sources": len(load(assets[BLOCK_ATLAS])["sources"]), "new_pack_atlas_sources": len(document["sources"]),
              "removed_block_registrations": [{"sprite": s, "physical_png": old_blocks[s][0],
                                                "item_atlas_binding_unchanged": True, "png_sha256": digest(assets[old_blocks[s][0]])}
                                               for s in sorted(removed)],
              "removed_registration_count": len(removed),
              "retained_pack_block_only_registrations": kept_pack_only,
              "added_registrations": [{"sprite": EMPTY_SPRITE, "physical_png": EMPTY_PNG, "reason": "Existing reviewed spawner model particle dependency; original PNG retained"}],
              "full_root_dependency_audit_before": before, "full_root_dependency_audit_after": after,
              "full_root_audit_result": "NO_NEW_DEPENDENCY_FINDINGS_WITH_REVIEWED_SPAWNER_FIX",
              "exhaustive_world_audit_after": world,
              "modified_entries": modified, "added_entries": [], "removed_entries": [],
              "unchanged_entry_payloads": len(assets) - len(modified),
              "pack_description_before": old_description, "pack_description_after": LABEL,
              "item_atlas_and_all_item_model_png_animation_font_sound_particle_shader_bytes_preserved": True,
              "no_resolution_frame_timing_geometry_uv_or_id_changes": True,
              "block_only_or_vanilla_only_registration_pruning_performed": False,
              "minecraft_client_tested": False, "gpu_memory_or_reload_time_measured": False,
              "runtime_freeze_resolved": False, "server_modified": False, "hosting_updated": False,
              "limitations": ["Only the exact reviewed WORLDFIX ZIP is accepted by the public builder; unknown inputs need a new audit.",
                              "Full block-root dependency checks are comparative: 20 generic-checker builtin/special vanilla baseline findings remain explicit, not a claim of zero global rendering issues.",
                              "All original PNG/model/animation/effect bytes remain. No proof of live skill functionality, GPU allocation or FPS; test the exact output in Java 1.21.11.",
                              "The item atlas is still large. This reduces a duplicated load, not every performance cost or guaranteed freeze elimination.",
                              "Chosen vanilla fallback appearances, historical inventory findings and unported armor/emote limitations remain; no missing artwork was recreated.",
                              "26.3 server/client migration and automatic deployment are separate; no live access performed."]}
    return result, report


def performance_summary(report):
    return {"atlases": {name: {key: metrics[key] for key in (
        "pack_backed_sprites", "pack_sprite_frame_pixels", "decoded_sheet_rgba8_bytes_per_registration",
        "animated_sprite_registrations", "scheduled_base_rgba_upload_bytes_per_second_20tps", "capacity_bounds_pack_only")}
        for name, metrics in report["atlases"].items()},
        "cross_atlas_shared_pack_png_paths": report["duplicates"]["paths_registered_in_both_atlases"],
        "combined_frame_pixels": report["atlas_totals"]["pack_frame_pixels_per_registration"],
        "scheduled_animation_base_rgba_bytes_per_second_20tps": report["animations"]["scheduled_base_rgba_upload_bytes_per_second_20tps"],
        "scope": "Registration/area/schedule calculations only, not measured runtime speed or memory."}


def output_paths(output):
    output = Path(output)
    return {"zip": output, **{key: output.with_name(output.name + suffix) for key, suffix in (
        ("receipt", ".report.json"), ("items", ".items-audit.json"), ("performance", ".performance.json"),
        ("removed", ".atlas-changes.csv"), ("sha256", ".sha256"), ("sha1", ".sha1"))}}


def optimize_pack(source, output):
    source, output = Path(source), Path(output)
    paths = output_paths(output)
    if output.suffix.lower() != ".zip" or not source.is_file() or source.stat().st_size > MAX_ZIP:
        raise ValueError("Expected bounded input ZIP and a new .zip output")
    if any(p.resolve() == source.resolve() or p.exists() or p.is_symlink() for p in paths.values()):
        raise ValueError("Input/output must differ; existing ZIPs or sidecars are never overwritten")
    initial = sha_file(source)
    if initial["sha256"] != INPUT_SHA256:
        raise ValueError("Input is not the byte-reviewed WORLDFIX ZIP; unknown/already-optimized packs are refused")
    original = read_pack(source)
    items_before = audit_pack(source)
    if items_before["summary"]["material_definitions_with_findings"] or items_before["summary"]["cmd_ranges_with_findings"]:
        raise ValueError("Reviewed item graphs must remain complete before atlas optimization")
    planned, report = plan_optimization(original)
    index, vanilla_models, vanilla_atlases = reference_data()
    perf_before, _, _ = analyze_assets(original, index, vanilla_models, vanilla_atlases)
    perf_after, _, _ = analyze_assets(planned, index, vanilla_models, vanilla_atlases)
    report["performance_before"] = performance_summary(perf_before)
    report["performance_after"] = performance_summary(perf_after)
    if perf_before["atlases"]["items"] != perf_after["atlases"]["items"]:
        raise ValueError("Item atlas performance inventory unexpectedly changed")
    if (perf_after["atlases"]["blocks"]["pack_sprite_frame_pixels"] >= perf_before["atlases"]["blocks"]["pack_sprite_frame_pixels"]
            or perf_before["models"] != perf_after["models"] or perf_before["fonts"] != perf_after["fonts"]):
        raise ValueError("Expected smaller block atlas with identical model/font inventory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".atlas-optimized-", dir=output.parent) as folder:
        staged = {key: Path(folder) / p.name for key, p in paths.items()}
        with zipfile.ZipFile(source) as reader, zipfile.ZipFile(staged["zip"], "w") as writer:
            writer.comment = reader.comment
            for entry in reader.infolist():
                writer.writestr(copy(entry), b"" if entry.is_dir() else planned[entry.filename],
                                compress_type=entry.compress_type, compresslevel=9)
        if staged["zip"].stat().st_size > MAX_ZIP or read_pack(staged["zip"]) != planned:
            raise ValueError("Written archive does not match the preserved-member plan")
        items_after = audit_pack(staged["zip"])
        for key in ("summary", "materials", "cmd_ranges", "findings", "item_atlas_metrics"):
            if items_before[key] != items_after[key]:
                raise ValueError(f"Item dependency audit changed: {key}")
        if sha_file(source) != initial:
            raise ValueError("Input changed during optimization")
        report["input"] = {"path": str(source), "bytes": source.stat().st_size, **initial}
        report["output"] = {"path": str(output), "bytes": staged["zip"].stat().st_size, **sha_file(staged["zip"])}
        report["crc_and_all_member_payloads_verified"] = True
        report["input_bytes_unchanged"] = True
        report["item_audit_summary_preserved"] = items_after["summary"]
        items_after["input"]["path"] = str(output)
        items_after["temporary_vanilla_fallback"] = True
        items_after["world_blockstate_fix_applied"] = True
        items_after["atlas_registration_optimization_applied"] = True
        perf_after["input"] = {"name": output.name, "sha256": report["output"]["sha256"], "sha1": report["output"]["sha1"],
                               "bytes": report["output"]["bytes"], "entries": len(planned)}
        perf_after["input_sha256_after_audit"] = report["output"]["sha256"]
        perf_after["comparison_to_worldfix"] = {"before": report["performance_before"], "after": report["performance_after"]}
        staged["receipt"].write_bytes(encode(report))
        staged["items"].write_bytes(encode(items_after))
        staged["performance"].write_bytes(encode(perf_after))
        with staged["removed"].open("w", newline="", encoding="utf-8") as file:
            fields = ["sprite", "physical_png", "item_atlas_binding_unchanged", "png_sha256"]
            writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(report["removed_block_registrations"])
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
        report = optimize_pack(args.input, args.output)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, RecursionError, zipfile.BadZipFile) as exc:
        print(f"Atlas optimization refused/incomplete: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"output": report["output"], "removed_block_registrations": report["removed_registration_count"],
                      "modified_entries": report["modified_entries"], "performance_before": report["performance_before"],
                      "performance_after": report["performance_after"], "minecraft_client_tested": False}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
