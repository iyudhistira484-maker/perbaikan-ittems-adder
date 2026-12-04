#!/usr/bin/env python3
"""Read-only performance inventory of a format-75.0 client resource pack.

Measures atlas registrations, PNG/frame sizes, declared animation schedules and
JSON geometry; does not run Minecraft, benchmark the user's GPU, remove assets,
change quality or produce a replacement ZIP. Counts are not runtime allocations.
Only the pinned 1.21.11 blocks/items atlas source kinds are supported. PNGs outside
those atlases are never labelled unused: fonts, entities and other renderers exist.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import zipfile

from PIL import Image

from audit_client_1_21_11 import ASSET_COMMIT, atlas_registry, read_pack, reference_data
from check_itemsadder import animation_size
from hotfix_client_shaders import publish_new, sha_file
from recover_client_1_21_11 import load, location, resource

MODEL_PATH = re.compile(r"assets/[^/]+/models/.+\.json\Z")
ITEM_PATH = re.compile(r"assets/[^/]+/items/.+\.json\Z")
FONT_PATH = re.compile(r"assets/[^/]+/font/.+\.json\Z")
PARTICLE_PATH = re.compile(r"assets/[^/]+/particles/.+\.json\Z")
TOP = 20


def digest(body):
    return hashlib.sha256(body).hexdigest()


def animation_metrics(width, height, metadata):
    """Scheduled full-frame uploads at 20 ticks/s, NOT a measured GPU bandwidth.

    Count wrap-around changes; repeated identical frame indices do not transition.
    Interpolation adds intermediate ticks only between different frame indices.
    No assumption of simultaneous CPU residency, visibility, mip level or FPS.
    """
    fw, fh = animation_size(width, height, metadata)
    animation = metadata.get("animation")
    count = (width // fw) * (height // fh)
    result = {"frame_width": fw, "frame_height": fh, "frame_pixels": fw * fh,
              "sheet_frame_slots": count, "animation_declared": animation is not None,
              "distinct_scheduled_frames": 1, "schedule_entries": 0, "cycle_ticks": 0,
              "interpolate": False, "frame_changes_per_cycle": 0,
              "intermediate_uploads_per_cycle": 0, "scheduled_uploads_per_second_20tps": 0.0,
              "scheduled_base_rgba_upload_bytes_per_second_20tps": 0.0}
    if animation is None:
        return result
    interpolate = animation.get("interpolate", False)
    if type(interpolate) is not bool:
        raise ValueError("animation.interpolate must be boolean")
    default_time = animation.get("frametime", 1)
    entries = animation.get("frames") or list(range(count))
    sequence = [(entry.get("index"), entry.get("time", default_time)) if isinstance(entry, dict)
                else (entry, default_time) for entry in entries]
    distinct = len({index for index, _ in sequence})
    changes = intermediate = 0
    ticks = sum(time for _, time in sequence)
    for position, (index, duration) in enumerate(sequence):
        next_index = sequence[(position + 1) % len(sequence)][0]
        if next_index != index:
            changes += 1
            if interpolate:
                intermediate += duration - 1
    frequency = Fraction(20 * (changes + intermediate), ticks)
    result.update(distinct_scheduled_frames=distinct, schedule_entries=len(sequence), cycle_ticks=ticks,
                  interpolate=interpolate, frame_changes_per_cycle=changes,
                  intermediate_uploads_per_cycle=intermediate,
                  scheduled_uploads_per_second_20tps=float(frequency),
                  scheduled_base_rgba_upload_bytes_per_second_20tps=float(frequency * fw * fh * 4))
    return result


def texture_inventory(assets):
    rows = {}
    for path, body in sorted(assets.items()):
        if not path.endswith(".png"):
            continue
        with Image.open(io.BytesIO(body)) as image:
            if image.format != "PNG":
                raise ValueError(f"Not a PNG: {path}")
            width, height = image.size
            image.verify()  # Header/chunk validation; not a rendering benchmark.
        meta_body = assets.get(path + ".mcmeta")
        metadata = load(meta_body) if meta_body is not None else {}
        rows[path] = {"path": path, "width": width, "height": height,
                      "sheet_pixels": width * height, "png_bytes": len(body),
                      "sha256": digest(body), "metadata_sha256": digest(meta_body) if meta_body is not None else None,
                      "atlases": [], "bitmap_provider_uses": 0,
                      **animation_metrics(width, height, metadata)}
    return rows


def ranked(rows, key, count=TOP):
    return sorted(rows, key=lambda row: (-row[key], row["path"]))[:count]


def alpha_footprints(assets, textures):
    """Decode only the largest atlas-backed sheets/frames, one PNG at a time.

    Transparent pixels still occupy sprite area. This is not permission to crop:
    UVs, filtering, animation frame layout and every renderer binding must survive.
    """
    active = [row for row in textures.values() if row["atlases"]]
    chosen = {row["path"] for key in ("sheet_pixels", "frame_pixels") for row in ranked(active, key)}
    samples, skipped = [], []
    for path in sorted(chosen):
        row = textures[path]
        if row["sheet_pixels"] > 16_777_216:
            skipped.append({"path": path, "reason": "Alpha sample exceeds the 16M-pixel per-image decode budget"})
            continue
        with Image.open(io.BytesIO(assets[path])) as image:
            with image.convert("RGBA") as rgba, rgba.getchannel("A") as alpha:
                histogram = alpha.histogram()
                bbox = alpha.getbbox()
        nonzero = row["sheet_pixels"] - histogram[0]
        row["alpha_nonzero_pixels"] = nonzero
        row["alpha_nonzero_percent"] = 100 * nonzero / row["sheet_pixels"]
        samples.append({"path": path, "width": row["width"], "height": row["height"],
                        "atlases": row["atlases"], "nontransparent_pixels": nonzero,
                        "nontransparent_percent": row["alpha_nonzero_percent"],
                        "nontransparent_bbox_across_whole_sheet": list(bbox) if bbox else None})
    return {"sampled_pngs": len(samples), "samples": samples, "skipped": skipped,
            "scope": "Union of top 20 atlas-backed sheets and top 20 frames; PNG alpha>0 only, not UV usage or visibility. Transparent area still occupies the full sprite. No cropping/resizing performed."}


def area_bounds(pixels):
    """Geometry-only lower bounds, assuming RGBA8 and power-of-two atlas sides.

    A bounding area does not prove a layout fits; it omits vanilla, gaps, driver
    allocations and padding. The mip-4 scenario requires both sides >=16 pixels.
    """
    if not pixels:
        return {"sprite_rgba8_bytes": 0, "power_of_two_area_floor_pixels": 0,
                "power_of_two_rgba8_level0_floor_bytes": 0,
                "minimum_possible_max_side_if_power_of_two": 0,
                "power_of_two_rgba8_levels_0_to_4_ideal_floor_bytes": 0}
    area = 1 << (pixels - 1).bit_length()
    exponent = area.bit_length() - 1
    mip_factor = sum((Fraction(1, 4 ** level) for level in range(5)), Fraction())
    return {"sprite_rgba8_bytes": pixels * 4, "power_of_two_area_floor_pixels": area,
            "power_of_two_rgba8_level0_floor_bytes": area * 4,
            "minimum_possible_max_side_if_power_of_two": 1 << ((exponent + 1) // 2),
            "power_of_two_rgba8_levels_0_to_4_ideal_floor_bytes": int(area * 4 * mip_factor)
            if area >= 256 else None}


def atlas_metrics(name, registry, textures, pack_document):
    entries = []
    for sprite, dependencies in sorted(registry.items()):
        if dependencies[0] not in textures:
            continue  # Vanilla PNG pixel bodies are not included in the reference.
        if len(dependencies) != 1:
            raise ValueError("Generated pack-backed palette sprite needs a separate pixel audit")
        texture = textures[dependencies[0]]
        if name not in texture["atlases"]:
            texture["atlases"].append(name)
        entries.append({**texture, "sprite": sprite})
    animated = [row for row in entries if row["distinct_scheduled_frames"] > 1]
    pixels = sum(row["frame_pixels"] for row in entries)
    sheets = sum(row["sheet_pixels"] for row in entries)
    namespace_pixels = Counter()
    for row in entries:
        namespace_pixels[row["sprite"].split(":", 1)[0]] += row["frame_pixels"]
    sources = pack_document.get("sources", [])
    return {"registered_sprites_including_vanilla": len(registry),
            "pack_source_count": len(sources),
            "pack_source_types": dict(sorted(Counter(s["type"].removeprefix("minecraft:") for s in sources).items())),
            "pack_directory_sources": [s for s in sources if s["type"].removeprefix("minecraft:") == "directory"],
            "pack_backed_sprites": len(entries), "unique_pack_png_paths": len({r["path"] for r in entries}),
            "pack_sprite_frame_pixels": pixels, "pack_sheet_pixels_per_registration": sheets,
            "decoded_sheet_rgba8_bytes_per_registration": sheets * 4,
            "capacity_bounds_pack_only": area_bounds(pixels),
            "animated_sprite_registrations": len(animated),
            "animated_sheet_pixels_per_registration": sum(row["sheet_pixels"] for row in animated),
            "animated_frame_pixels_per_registration": sum(row["frame_pixels"] for row in animated),
            "interpolated_sprite_registrations": sum(row["interpolate"] for row in animated),
            "scheduled_base_rgba_upload_bytes_per_second_20tps": sum(
                row["scheduled_base_rgba_upload_bytes_per_second_20tps"] for row in animated),
            "non_16_divisible_frames": [{"path": row["path"], "width": row["frame_width"], "height": row["frame_height"]}
                                        for row in entries if row["frame_width"] % 16 or row["frame_height"] % 16],
            "namespace_frame_pixels": dict(namespace_pixels.most_common()),
            "largest_frames": [{key: row[key] for key in ("path", "sprite", "frame_width", "frame_height", "frame_pixels")}
                               for row in ranked(entries, "frame_pixels")],
            "scope": "Registrations, not live GPU residency. Vanilla pixels, final stitching and actual mip level unknown."}


def graph_nodes(node, depth=0):
    if depth > 64 or not isinstance(node, dict):
        raise ValueError("Malformed/deep item model graph")
    yield node
    kind = node["type"].removeprefix("minecraft:")
    if kind in ("model", "special", "empty", "bundle/selected_item"):
        return
    if kind == "condition":
        children = [node["on_false"], node["on_true"]]
    elif kind in ("range_dispatch", "select"):
        children = [entry["model"] for entry in node["entries" if kind == "range_dispatch" else "cases"]]
        if "fallback" in node:
            children.append(node["fallback"])
    elif kind == "composite":
        children = node["models"]
    else:
        raise ValueError(f"Unsupported item node in performance inventory: {kind}")
    for child in children:
        yield from graph_nodes(child, depth + 1)


def model_inventory(assets, vanilla_models):
    documents = {name: load(body) for name, body in {**vanilla_models, **assets}.items() if MODEL_PATH.fullmatch(name)}
    roots, graphs = set(), []
    for path, body in sorted(assets.items()):
        if not ITEM_PATH.fullmatch(path):
            continue
        graph = list(graph_nodes(load(body)["model"]))
        for node in graph:
            kind = node["type"].removeprefix("minecraft:")
            if kind in ("model", "special"):
                roots.add(location(node["model"] if kind == "model" else node["base"]))
        graphs.append({"path": path, "json_bytes": len(body), "nodes": len(graph),
                       "top_level_cmd_ranges": len(load(body)["model"].get("entries", [])),
                       "node_types": dict(sorted(Counter(n["type"].removeprefix("minecraft:") for n in graph).items()))})
    reached, unresolved, depths = set(), set(), []

    def visit(ref, trail=()):
        if ref in ("minecraft:builtin/generated", "minecraft:builtin/entity"):
            return
        if ref in trail or len(trail) > 64:
            raise ValueError("Cyclic/deep model parent chain")
        reached.add(ref)
        path = resource(ref, "models", ".json")
        if path not in documents:
            unresolved.add(path)
            return
        depths.append(len(trail))
        parent = documents[path].get("parent")
        if parent:
            visit(location(parent), trail + (ref,))

    for root in sorted(roots):
        visit(root)
    rows = []
    for path, document in sorted(documents.items()):
        if path not in assets:
            continue
        elements = document.get("elements", [])
        if not isinstance(elements, list):
            raise ValueError("Model elements must be an array")
        ref = path.split("/")[1] + ":" + path.split("/models/", 1)[1][:-5]
        rows.append({"path": path, "json_bytes": len(assets[path]), "sha256": digest(assets[path]),
                     "declared_elements": len(elements),
                     "declared_faces": sum(len(element.get("faces", {})) for element in elements),
                     "parent": document.get("parent", ""),
                     "legacy_override_entries": len(document.get("overrides", [])),
                     "reached_from_modern_item_graph": ref in reached})
    summary = {"pack_model_files": len(rows), "declared_elements": sum(r["declared_elements"] for r in rows),
               "declared_faces": sum(r["declared_faces"] for r in rows),
               "models_reached_from_modern_item_graph": sum(r["reached_from_modern_item_graph"] for r in rows),
               "declared_elements_in_reached_pack_model_files": sum(r["declared_elements"] for r in rows if r["reached_from_modern_item_graph"]),
               "declared_faces_in_reached_pack_model_files": sum(r["declared_faces"] for r in rows if r["reached_from_modern_item_graph"]),
               "legacy_override_entries_stored_not_counted_as_modern_branches": sum(r["legacy_override_entries"] for r in rows),
               "modern_item_definitions": len(graphs), "modern_graph_nodes": sum(r["nodes"] for r in graphs),
               "modern_root_model_ids": len(roots), "max_reached_parent_depth": max(depths, default=0),
               "unresolved_reached_model_bodies": sorted(unresolved),
               "largest_models": ranked(rows, "declared_faces"),
               "largest_item_graphs": ranked(graphs, "nodes", 8),
               "scope": "Declared JSON geometry only, not baked/generated quads, instance counts or draw calls. Parent closure excludes legacy override arrays; non-reached does not mean unused."}
    return summary, rows


def font_metrics(assets, textures):
    docs, uses, paths = [], [], set()
    for path, body in sorted(assets.items()):
        if not FONT_PATH.fullmatch(path):
            continue
        providers = load(body)["providers"]
        docs.append({"path": path, "providers": len(providers),
                     "types": dict(sorted(Counter(p["type"].removeprefix("minecraft:") for p in providers).items()))})
        for provider in providers:
            if provider["type"].removeprefix("minecraft:") != "bitmap":
                continue
            ns, name = location(provider["file"]).split(":", 1)
            png = f"assets/{ns}/textures/{name}"
            if png in textures:
                uses.append(png)
                paths.add(png)
                textures[png]["bitmap_provider_uses"] += 1
    return {"documents": docs, "pack_bitmap_provider_uses": len(uses), "unique_pack_bitmap_pngs": len(paths),
            "unique_bitmap_sheet_pixels": sum(textures[p]["sheet_pixels"] for p in paths),
            "provider_weighted_sheet_pixels": sum(textures[p]["sheet_pixels"] for p in uses),
            "scope": "Bitmap declarations only; glyph cache allocation and inherited vanilla providers not measured."}


def duplicate_metrics(textures):
    by_content = defaultdict(list)
    for row in textures.values():
        by_content[(row["sha256"], row["metadata_sha256"])].append(row)
    groups = []
    for rows in by_content.values():
        if len(rows) < 2:
            continue
        groups.append({"paths": [row["path"] for row in rows],
                       "same_png_and_metadata_sha256": [rows[0]["sha256"], rows[0]["metadata_sha256"]],
                       "extra_file_sheet_pixels": (len(rows) - 1) * rows[0]["sheet_pixels"],
                       "members_in_audited_atlases": sum(bool(row["atlases"]) for row in rows)})
    shared = [row for row in textures.values() if len(row["atlases"]) > 1]
    return {"identical_png_and_metadata_groups": len(groups),
            "extra_files_in_identical_groups": sum(len(g["paths"]) - 1 for g in groups),
            "largest_identical_groups": sorted(groups, key=lambda g: (-g["extra_file_sheet_pixels"], g["paths"]))[:TOP],
            "paths_registered_in_both_atlases": len(shared),
            "shared_frame_pixels": sum(r["frame_pixels"] for r in shared),
            "shared_sheet_pixels": sum(r["sheet_pixels"] for r in shared),
            "scope": "Identical bytes/metadata are not permission to merge sprite IDs, emissive roles or renderer bindings. No removal suggested by reachability alone."}


def analyze_assets(assets, index, vanilla_models, vanilla_atlases):
    pack = load(assets["pack.mcmeta"])
    meta = pack["pack"]
    if (meta.get("pack_format") != 75 or meta.get("min_format") != [75, 0]
            or meta.get("max_format") != [75, 0] or pack.get("overlays") or pack.get("filter")):
        raise ValueError("Expected a root-only format-75.0 client pack")
    other_atlases = [p for p in assets if re.fullmatch(r"assets/[^/]+/atlases/.+\.json", p)
                     and p not in {"assets/minecraft/atlases/blocks.json", "assets/minecraft/atlases/items.json"}]
    if other_atlases:
        raise ValueError("Additional atlas definitions need an explicit performance audit")
    textures = texture_inventory(assets)
    available = set(assets) | set(index["files"])
    atlas_reports = {}
    for name in ("blocks", "items"):
        document = load(assets.get(f"assets/minecraft/atlases/{name}.json", b'{"sources":[]}'))
        registry = atlas_registry([vanilla_atlases[name], document], available)
        atlas_reports[name] = atlas_metrics(name, registry, textures, document)
    font_report = font_metrics(assets, textures)
    model_report, model_rows = model_inventory(assets, vanilla_models)
    alpha_report = alpha_footprints(assets, textures)
    all_rows = list(textures.values())
    active = [r for r in all_rows if r["atlases"]]
    animated = [r for r in active if r["distinct_scheduled_frames"] > 1]
    namespace_pixels = Counter()
    for row in active:
        namespace_pixels[row["path"].split("/")[1]] += row["sheet_pixels"]
    shader_paths = [p for p in sorted(assets) if "/shaders/" in p]
    report = {"result": "STATIC_PERFORMANCE_INVENTORY_NOT_RUNTIME_PROOF", "target_client": "1.21.11",
              "vanilla_asset_commit": ASSET_COMMIT, "read_only": True,
              "minecraft_client_tested": False, "gpu_allocations_measured": False, "user_freeze_cause_proven": False,
              "assets_removed": 0, "assets_resized": 0, "animation_schedules_changed": 0,
              "pack_modified": False, "deployment_performed": False,
              "textures": {"png_files": len(all_rows), "png_encoded_bytes": sum(r["png_bytes"] for r in all_rows),
                           "all_png_sheet_pixels_inventory_only": sum(r["sheet_pixels"] for r in all_rows),
                           "all_png_sheet_rgba8_bytes_inventory_only": sum(r["sheet_pixels"] * 4 for r in all_rows),
                           "animation_metadata_files": sum(r["animation_declared"] for r in all_rows),
                           "unique_paths_in_audited_atlases": len(active),
                           "unique_atlas_backed_sheet_pixels": sum(r["sheet_pixels"] for r in active),
                           "unique_atlas_backed_sheet_rgba8_bytes": sum(r["sheet_pixels"] * 4 for r in active),
                           "paths_not_in_audited_atlases_not_necessarily_unused": len(all_rows) - len(active),
                           "largest_all_png_sheets": ranked(all_rows, "sheet_pixels"),
                           "largest_atlas_backed_sheets": ranked(active, "sheet_pixels"),
                           "atlas_backed_sheet_pixels_by_namespace": dict(namespace_pixels.most_common())},
              "atlases": atlas_reports,
              "atlas_totals": {
                  "pack_frame_pixels_per_registration": sum(a["pack_sprite_frame_pixels"] for a in atlas_reports.values()),
                  "decoded_sheet_rgba8_bytes_per_registration_not_peak": sum(a["decoded_sheet_rgba8_bytes_per_registration"] for a in atlas_reports.values()),
                  "power_of_two_rgba8_level0_floor_bytes": sum(a["capacity_bounds_pack_only"]["power_of_two_rgba8_level0_floor_bytes"] for a in atlas_reports.values())},
              "animations": {"unique_atlas_backed_ticking_pngs": len(animated),
                             "sprite_registrations": sum(a["animated_sprite_registrations"] for a in atlas_reports.values()),
                             "scheduled_base_rgba_upload_bytes_per_second_20tps": sum(a["scheduled_base_rgba_upload_bytes_per_second_20tps"] for a in atlas_reports.values()),
                             "largest_scheduled_uploads_per_unique_png": ranked(animated, "scheduled_base_rgba_upload_bytes_per_second_20tps"),
                             "scope": "20-tick/s full-frame upload arithmetic, not measured bus traffic/FPS. Mips, visible sprites, driver behavior and tick rate can differ."},
              "duplicates": duplicate_metrics(textures), "models": model_report, "fonts": font_report,
              "alpha_footprints": alpha_report,
              "other_components": {"standard_particle_json_definitions": sum(bool(PARTICLE_PATH.fullmatch(p)) for p in assets),
                                   "slash_named_model_files": sum("slash" in r["path"].lower() for r in model_rows),
                                   "slash_named_png_files": sum("slash" in r["path"].lower() for r in all_rows),
                                   "particle_named_png_files": sum("particle" in r["path"].lower() for r in all_rows),
                                   "ogg_files": sum(p.endswith(".ogg") for p in assets),
                                   "ogg_encoded_bytes": sum(len(b) for p, b in assets.items() if p.endswith(".ogg")),
                                   "shader_files": shader_paths, "shader_bytes": sum(len(assets[p]) for p in shader_paths),
                                   "optifine_files": sum("/optifine/" in p for p in assets),
                                   "scope": "Name hints are not an effects inventory. Skill/particle rates, model instances, server TPS and active shader pipelines are not available in this ZIP."},
              "limits": ["Static registrations/geometry only; actual reload time, atlas dimensions/mips, RAM/VRAM and FPS require client logs/profiling.",
                         "RGBA8 counts assume 4 bytes/pixel. Whole-sheet sums are accounting totals, not simultaneous memory peaks.",
                         "Power-of-two capacity bounds exclude vanilla PNG bodies, packing holes, padding and driver overhead; not a stitch simulation.",
                         "Only blocks/items atlases plus direct pack bitmap-font declarations are inventoried. Other renderer consumers can exist.",
                         "No texture/model/frame/particle/font/sound/ID was modified, aliased, resized or removed."]}
    return report, all_rows, model_rows


def compare_assets(before, after):
    categories = {"png": lambda p: p.endswith(".png"),
                  "texture_metadata": lambda p: p.endswith(".png.mcmeta"),
                  "models": lambda p: bool(MODEL_PATH.fullmatch(p)),
                  "atlases": lambda p: "/atlases/" in p and p.endswith(".json"),
                  "fonts": lambda p: bool(FONT_PATH.fullmatch(p)),
                  "sounds": lambda p: "/sounds/" in p or p.endswith("sounds.json"),
                  "shaders": lambda p: "/shaders/" in p,
                  "particle_definitions": lambda p: bool(PARTICLE_PATH.fullmatch(p))}
    changed = sorted(p for p in before.keys() & after.keys() if before[p] != after[p])
    added = sorted(after.keys() - before.keys())
    removed = sorted(before.keys() - after.keys())
    delta = set(changed + added + removed)
    result = {"added_members": added, "removed_members": removed, "changed_members": changed,
              "unchanged_member_payloads": len(before.keys() & after.keys()) - len(changed), "categories": {}}
    for category, matches in categories.items():
        paths = {p for p in before.keys() | after.keys() if matches(p)}
        result["categories"][category] = {"before_count": sum(p in before for p in paths),
                                          "after_count": sum(p in after for p in paths),
                                          "changed_added_removed": sorted(paths & delta),
                                          "all_paths_and_bytes_identical": not bool(paths & delta)}
    return result


def audit(path, compare=()):
    path = Path(path)
    initial = sha_file(path)
    assets = read_pack(path)
    index, models, atlases = reference_data()
    report, textures, model_rows = analyze_assets(assets, index, models, atlases)
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        report["input"] = {"name": path.name, "sha256": initial["sha256"], "sha1": initial["sha1"],
                           "bytes": path.stat().st_size, "entries": len(entries),
                           "uncompressed_member_bytes_still_encoded_png_ogg": sum(e.file_size for e in entries),
                           "compressed_member_bytes": sum(e.compress_size for e in entries)}
    comparisons = []
    for previous in compare:
        previous = Path(previous)
        previous_hash = sha_file(previous)
        comparison = compare_assets(read_pack(previous), assets)
        if sha_file(previous) != previous_hash:
            raise ValueError("Comparison input changed during read-only audit")
        comparisons.append({"name": previous.name, **previous_hash, **comparison})
    report["comparisons"] = comparisons
    if sha_file(path) != initial:
        raise ValueError("Input changed during read-only audit")
    report["input_sha256_after_audit"] = initial["sha256"]
    return report, textures, model_rows


def csv_text(rows, fields):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({key: ";".join(row[key]) if isinstance(row.get(key), list) else row.get(key, "")
                         for key in fields})
    return stream.getvalue()


def write_reports(destination, report, textures, models):
    destination = Path(destination)
    if destination.suffix != ".json":
        raise ValueError("Report destination must end in .json, not .zip")
    paths = (destination, destination.with_suffix(".textures.csv"), destination.with_suffix(".models.csv"))
    if any(p.exists() or p.is_symlink() for p in paths):
        raise ValueError("Refusing to overwrite an existing report/sidecar; choose a new name")
    texture_fields = ("path", "width", "height", "frame_width", "frame_height", "sheet_pixels", "frame_pixels",
                      "sheet_frame_slots", "animation_declared", "distinct_scheduled_frames", "schedule_entries", "cycle_ticks",
                      "interpolate", "scheduled_base_rgba_upload_bytes_per_second_20tps", "atlases", "bitmap_provider_uses",
                      "alpha_nonzero_pixels", "alpha_nonzero_percent", "png_bytes", "sha256")
    model_fields = ("path", "json_bytes", "declared_elements", "declared_faces", "parent",
                    "legacy_override_entries", "reached_from_modern_item_graph", "sha256")
    bodies = (json.dumps(report, ensure_ascii=False, indent=2) + "\n",
              csv_text(textures, texture_fields), csv_text(models, model_fields))
    destination.parent.mkdir(parents=True, exist_ok=True)
    published = []
    try:
        with tempfile.TemporaryDirectory(prefix="performance-audit-") as temporary:
            for number, (path, body) in enumerate(zip(paths, bodies)):
                staged = Path(temporary) / str(number)
                staged.write_text(body, encoding="utf-8")
                publish_new(staged, path)
                published.append(path)
    except BaseException:
        for path in published:
            path.unlink(missing_ok=True)
        raise
    return paths


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    parser.add_argument("--compare", type=Path, action="append", default=[], help="Optional historical ZIP; byte comparison only")
    parser.add_argument("--report", type=Path, required=True, help="New JSON path; also writes .textures.csv and .models.csv")
    args = parser.parse_args(argv)
    try:
        if args.pack.resolve() == args.report.resolve():
            raise ValueError("Report must not overwrite the input pack")
        report, textures, models = audit(args.pack, args.compare)
        paths = write_reports(args.report, report, textures, models)
    except (ValueError, OSError, KeyError, TypeError, zipfile.BadZipFile) as exc:
        print(f"Performance audit incomplete: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"result": report["result"], "input_sha256": report["input"]["sha256"],
                      "pack_modified": False, "reports": [str(p) for p in paths]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
