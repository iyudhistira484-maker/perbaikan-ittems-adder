#!/usr/bin/env python3
"""Historical per-atlas dependency audit of the recovered 1.21.11 client ZIP.

IMPORTANT: this v1 audit does NOT model item-first cross-atlas selection. A pass
here cannot certify rendering. Use audit_atlas_ownership_1_21_11.py for the v2
ownership/quad rules; retain this implementation for exact historical rebuilds.

Uses only pinned 1.21.11 vanilla data, never the separate 26.3 source audit.
Audits every emitted CMD range and interactive/fallback branch. Reports missing
artwork instead of substituting unrelated models or claiming a rendering test.
This does NOT enumerate world blockstate coverage: use the separate audit in
fix_world_blocks_1_21_11.py for the six overridden vanilla block families.
Requires the repository's Pillow/PyYAML test dependencies; no network access.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import io
import json
from pathlib import Path
import re
import stat
import sys
import zipfile

from PIL import Image

from audit_texture_links import Auditor, id_from_path
from check_itemsadder import animation_size
from hotfix_client_shaders import (MAX_ENTRIES, MAX_ENTRY, MAX_UNPACKED, MAX_ZIP,
                                  TARGETS, VANILLA_IMPORTS, safe_path, sha_file)
from recover_client_1_21_11 import REFERENCE, f32, load, location, nodes, resource

ASSET_COMMIT = "c5b876288e0df01b5cd5798434b066ab97eff88c"


def reference_data(reference=REFERENCE):
    reference = Path(reference)
    index = load((reference / "vanilla-file-index.json").read_bytes())
    if (index.get("version") != "1.21.11" or index.get("asset_commit") != ASSET_COMMIT
            or index.get("truncated") is not False):
        raise ValueError("Need the complete pinned 1.21.11 asset index")
    models = {path.relative_to(reference).as_posix(): path.read_bytes()
              for path in (reference / "assets/minecraft/models").rglob("*.json")}
    atlases = {path.stem: load(path.read_bytes())
              for path in (reference / "assets/minecraft/atlases").glob("*.json")}
    return index, models, atlases


def read_pack(path):
    path = Path(path)
    if path.stat().st_size > MAX_ZIP:
        raise ValueError("Pack exceeds the ZIP size limit")
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) > MAX_ENTRIES or sum(e.file_size for e in entries) > MAX_UNPACKED:
            raise ValueError("Pack exceeds the entry-count/expanded-size limit")
        names = set()
        for entry in entries:
            safe_path(entry.filename, directory=entry.is_dir())
            if entry.filename in names or entry.orig_filename != entry.filename:
                raise ValueError("Duplicate/truncated ZIP member")
            names.add(entry.filename)
            if (entry.flag_bits & 1 or entry.file_size > MAX_ENTRY
                    or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    or stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG, stat.S_IFDIR)
                    or entry.is_dir() and entry.file_size):
                raise ValueError("Unsupported/oversized/non-regular ZIP member")
        # archive.read validates each member's CRC, including non-asset files.
        assets = {e.filename: archive.read(e) for e in entries if not e.is_dir()}
    if "pack.mcmeta" not in assets or not any(p.startswith("assets/") for p in assets):
        raise ValueError("Expected a generated client ZIP, not a server-files bundle")
    return assets


def atlas_registry(documents, files):
    """Resolve the source kinds in the pinned item/block atlases, in pack order.

    Values are physical PNG dependencies. In 1.21.11 palettes still resolve
    under textures/, NOT the textures/palettes/ directory used by 26.3.
    """
    sprites = {}
    for document in documents:
        for source in document["sources"]:
            kind = source["type"].removeprefix("minecraft:")
            if kind == "single":
                physical = location(source["resource"])
                sprite = location(source.get("sprite", physical))
                sprites[sprite] = [resource(physical, "textures", ".png")]
            elif kind == "directory":
                directory, prefix = source["source"], source["prefix"]
                location("minecraft:" + directory)
                for path in sorted(files):
                    match = re.fullmatch(r"assets/([^/]+)/textures/" + re.escape(directory) + r"/(.+)\.png", path)
                    if match:
                        sprite = location(match[1] + ":" + prefix + match[2])
                        sprites[sprite] = [path]
            elif kind == "paletted_permutations":
                for texture in source["textures"]:
                    ns, path = location(texture).split(":", 1)
                    for suffix, palette in source["permutations"].items():
                        sprite = location(f"{ns}:{path}{source.get('separator', '_')}{suffix}")
                        sprites[sprite] = [resource(v, "textures", ".png")
                                           for v in (texture, source["palette_key"], palette)]
            else:
                raise ValueError(f"Atlas source not audited: {kind}")
    return sprites


class ClientAuditor(Auditor):
    def __init__(self, assets, vanilla_files=(), vanilla_models=None, item_sprites=None):
        super().__init__(assets, vanilla_files, vanilla_models)
        self.item_sprites = item_sprites or {}
        self.used_item_sprites = set()

    def texture(self, value, owner, *, bitmap=False, equipment_layer=None, declared_only=False):
        if bitmap or equipment_layer:
            return super().texture(value, owner, bitmap=bitmap, equipment_layer=equipment_layer,
                                   declared_only=declared_only)
        try:
            sprite = location(value)
        except (ValueError, TypeError):
            return super().texture(value, owner, declared_only=declared_only)
        self.used_item_sprites.add(sprite)
        if sprite in self.item_sprites:
            problems = set()
            for dependency in self.item_sprites[sprite]:
                self.reached_textures.add(dependency)
                if dependency not in self.assets and dependency not in self.vanilla_files:
                    problems.add(self.issue("missing_atlas_source", dependency, owner, f"Required by sprite {sprite}"))
                else:
                    problems.update(self.check_png(dependency))
            return problems
        problems = super().texture(value, owner, declared_only=declared_only)
        path = resource(sprite, "textures", ".png")
        if path in self.assets or path in self.vanilla_files:
            problems.add(self.issue("missing_item_atlas_sprite", sprite, owner,
                                       "PNG exists, but the 1.21.11 item atlas does not include this sprite"))
        return problems


def graph_problems(auditor, node):
    problems = set()
    for child in nodes(node):
        kind = child["type"].removeprefix("minecraft:")
        if kind in ("model", "special"):
            ref = child["model"] if kind == "model" else child["base"]
            problems.update(auditor.model(ref)["problems"])
        elif kind == "range_dispatch":
            bounds = [f32(entry["threshold"]) for entry in child["entries"]]
            if bounds != sorted(set(bounds)):
                raise ValueError("Range thresholds must be unique, ascending float32 values")
        elif kind not in ("condition", "select", "composite", "empty", "bundle/selected_item"):
            raise ValueError(f"Item node not audited: {kind}")
    return problems


def atlas_metrics(registry, assets):
    pixels, aligned, sprites = 0, 0, 0
    largest = []
    for sprite, dependencies in registry.items():
        path = dependencies[0]
        if path not in assets:
            continue  # Vanilla PNG bodies are not redistributed in this profile.
        with Image.open(io.BytesIO(assets[path])) as image:
            width, height = animation_size(*image.size, load(assets.get(path + ".mcmeta", b"{}")))
        pixels += width * height
        aligned += ((width + 15) // 16 * 16) * ((height + 15) // 16 * 16)
        sprites += 1
        largest.append({"sprite": sprite, "width": width, "height": height, "pixels": width * height})
    return {"pack_backed_sprites": sprites, "pack_sprite_frame_pixels": pixels,
            "pack_frame_pixels_aligned_to_16": aligned,
            "largest_pack_frames": sorted(largest, key=lambda item: (-item["pixels"], item["sprite"]))[:10],
            "limitation": "Lower bound from pack PNGs only; not atlas packing, GPU allocation or driver-limit verification."}


def audit_pack(path):
    path = Path(path)
    before = sha_file(path)
    assets = read_pack(path)
    index, vanilla_models, vanilla_atlases = reference_data()
    available = set(assets) | set(index["files"])
    metadata = load(assets["pack.mcmeta"])
    if (metadata["pack"].get("pack_format") != 75 or metadata["pack"].get("min_format") != [75, 0]
            or metadata["pack"].get("max_format") != [75, 0] or metadata.get("overlays") or metadata.get("filter")):
        raise ValueError("Expected the root-only, format-75.0 recovery ZIP")
    registries = {}
    for name in ("items", "blocks"):
        documents = [vanilla_atlases[name]]
        pack_path = f"assets/minecraft/atlases/{name}.json"
        if pack_path in assets:
            documents.append(load(assets[pack_path]))
        registries[name] = atlas_registry(documents, available)
    auditor = ClientAuditor(assets, index["files"], vanilla_models, registries["items"])
    for path_name in sorted(set(assets) & (TARGETS | VANILLA_IMPORTS)):
        auditor.issue("shader_fallback_obstructed", path_name, path_name)
    # Validate every JSON and resource name, not only the reached dependencies.
    for name, body in sorted(assets.items()):
        if name.startswith("assets/"):
            location(name.split("/")[1] + ":" + name.split("/", 2)[2])
        if name.endswith((".json", ".mcmeta")):
            load(body)
    ranges, materials = [], []
    for name in sorted(assets):
        if re.fullmatch(r"assets/[^/]+/items/.+\.json", name):
            material = id_from_path(name, "items")
            graph = auditor.definition(material)
            auditor.assign(graph["problems"], "raw_item_definitions", material)
            root = load(assets[name])["model"]
            if (root.get("type") != "minecraft:range_dispatch" or root.get("property") != "minecraft:custom_model_data"
                    or root.get("index") != 0):
                raise ValueError(f"Expected a converted numeric-CMD graph: {name}")
            graph_problems(auditor, root)
            for position, entry in enumerate(root["entries"]):
                end = root["entries"][position + 1]["threshold"] if position + 1 < len(root["entries"]) else None
                problems = graph_problems(auditor, entry["model"])
                ranges.append({"material": material, "threshold": entry["threshold"], "next_threshold_exclusive": end,
                               "problems": sorted(problems)})
            materials.append({"material": material, "problems": sorted(graph["problems"]),
                              "fallback_problems": sorted(graph_problems(auditor, root["fallback"]))})
        elif re.fullmatch(r"assets/[^/]+/font/.+\.json", name):
            auditor.font(name)
    if not materials:
        raise ValueError("No modern material definitions to audit")
    for name in sorted(assets):
        if re.fullmatch(r"assets/[^/]+/models/.+\.json", name):
            auditor.model(id_from_path(name, "models"))
        elif name.endswith(".png"):
            auditor.check_png(name)
    for atlas, registry in registries.items():
        for sprite, dependencies in registry.items():
            for dependency in dependencies:
                if dependency not in available:
                    auditor.issue("missing_atlas_source", dependency, f"assets/minecraft/atlases/{atlas}.json",
                                  f"Required by sprite {sprite}")
    range_owners = defaultdict(list)
    for entry in ranges:
        for key in entry["problems"]:
            range_owners[tuple(key)].append(f"{entry['material']}@{entry['threshold']:.9g}")
    issues, identifiers = [], {}
    omitted_vanilla_templates = []
    for key, issue in sorted(auditor.issues.items()):
        # Vanilla parent templates intentionally have unbound texture variables.
        # The child is re-resolved after overriding these slots. Do not invent
        # failures for standalone cube/cube_all templates from the reference.
        if (issue["code"] == "unresolved_texture_variable" and not issue["raw_item_definitions"]
                and not range_owners[key] and not any(owner in assets for owner in issue["owners"])):
            omitted_vanilla_templates.append(issue["resource"])
            continue
        entry = {key: sorted(value) if isinstance(value, set) else value for key, value in issue.items()}
        entry["id"] = f"C{len(issues) + 1:03}"
        entry["cmd_ranges"] = sorted(range_owners[key])
        identifiers[key] = entry["id"]
        issues.append(entry)
    for entry in ranges + materials:
        for field in ("problems", "fallback_problems"):
            if field in entry:
                entry[field] = [identifiers[tuple(key)] for key in entry[field]]
    counts = Counter(issue["code"] for issue in issues)
    if sha_file(path) != before:
        raise ValueError("Pack changed during audit")
    return {
        "result": "FAIL" if issues else "STATIC_DEPENDENCIES_ONLY_PASS",
        "target_client": "1.21.11", "resource_format": [75, 0],
        "input": {"path": str(path), "bytes": path.stat().st_size, **before},
        "input_kind": "generated_client_recovery_zip", "vanilla_asset_commit": ASSET_COMMIT,
        "minecraft_client_tested": False, "all_textures_verified_loaded": False,
        "server_modified": False, "hosted_download_verified": False,
        "summary": {
            "modern_material_definitions": len(materials),
            "material_definitions_with_findings": sum(bool(entry["problems"]) for entry in materials),
            "cmd_ranges": len(ranges), "cmd_ranges_with_findings": sum(bool(entry["problems"]) for entry in ranges),
            "pack_models_audited": sum(bool(re.fullmatch(r"assets/[^/]+/models/.+\.json", name)) for name in assets),
            "vanilla_model_bodies_read": len(auditor.vanilla_models_read),
            "png_files_decoded_including_pack_icon": len(auditor.png_checked),
            "invalid_png_or_animation": counts["invalid_png_or_animation"],
            "unique_findings": len(issues), "findings_by_code": dict(sorted(counts.items())),
            "findings_reached_by_cmd_ranges": sum(bool(issue["cmd_ranges"]) for issue in issues),
            "item_atlas_missing_sprite_findings": counts["missing_item_atlas_sprite"],
            "remaining_shader_files": sorted(name for name in assets if name.startswith("assets/minecraft/shaders/")),
        },
        "item_atlas_metrics": atlas_metrics(registries["items"], assets),
        "omitted_unbound_vanilla_parent_template_slots": omitted_vanilla_templates,
        "limits": [
            "This FAIL is retained while any assets/dependencies are unresolved; registration/reload is not rendering acceptance.",
            "CMD ranges are legacy thresholds, including ModelEngine pieces and vanilla resets, NOT a count of registered IA items.",
            "Every conditional branch is visited; unused pack models are inventoried separately via empty cmd_ranges.",
            "PNG/animation integrity, dependency closure and item sprite inclusion are static checks, not a full Minecraft codec or GPU test.",
            "Vanilla-only PNG bytes, skin downloads, runtime special renderers, sound playback and other active resource packs are not executed.",
            "Legacy font bitmap bytes (including spacing providers with negative heights/ascent) are preserved, not redesigned.",
            "Remaining old armor/entity shader filenames are retained, not ported; custom worn armor/emotes still need a compatible runtime.",
        ],
        "materials": materials, "cmd_ranges": ranges, "findings": issues,
    }


def write_outputs(report, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "client-recovery-audit-1.21.11.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    with (directory / "client-recovery-missing-assets-1.21.11.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["id", "problem", "resource", "cmd_ranges", "owners"])
        for issue in report["findings"]:
            writer.writerow([issue["id"], issue["code"], issue["resource"], "; ".join(issue["cmd_ranges"]), "; ".join(issue["owners"])])
    lookup = {issue["id"]: issue for issue in report["findings"]}
    with (directory / "client-recovery-affected-cmd-1.21.11.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["material", "cmd_threshold", "next_threshold_exclusive", "problem_codes", "resources"])
        for entry in report["cmd_ranges"]:
            if entry["problems"]:
                problems = [lookup[key] for key in entry["problems"]]
                writer.writerow([entry["material"], entry["threshold"], entry["next_threshold_exclusive"],
                                 "; ".join(sorted({issue["code"] for issue in problems})),
                                 "; ".join(sorted({issue["resource"] for issue in problems}))])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = audit_pack(args.pack)
        write_outputs(report, args.output_dir)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, zipfile.BadZipFile) as exc:
        print(f"Audit incomplete: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"result": report["result"], "summary": report["summary"]}, indent=2))
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
