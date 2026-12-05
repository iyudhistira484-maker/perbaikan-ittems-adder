"""Version-aware structural validation for the Java 26.3 migration.

This is deliberately NOT an implementation of the Minecraft renderer or a full
ItemsAdder schema. Unknown modern model node types fail instead of being ignored.
"""
from __future__ import annotations

from collections import defaultdict
import math
from pathlib import Path
import re
import struct

import yaml

from check_itemsadder import (Report, inspect_assets, load_json, load_yaml,
                             resource_file, resource_location, source_assets)

FORMAT = (97, 1)


def format_bound(value, *, maximum=False):
    if type(value) is int:
        pair = (value, 2147483647 if maximum else 0)
    elif isinstance(value, list) and len(value) in (1, 2) and all(type(x) is int for x in value):
        pair = (value[0], value[1] if len(value) == 2 else 2147483647 if maximum else 0)
    else:
        raise ValueError("Pack format must be an integer or [major, minor], never a decimal")
    if any(number < 0 for number in pair):
        raise ValueError("Pack format components must be nonnegative")
    return pair


def format_range(document):
    low = format_bound(document["min_format"])
    high = format_bound(document["max_format"], maximum=True)
    if low > high:
        raise ValueError("min_format exceeds max_format")
    return low, high


def check_modern_metadata(data, path, report):
    try:
        document = load_json(data)
        pack = document["pack"]
        low, high = format_range(pack)
        if not low <= FORMAT <= high:
            report.error("pack_format", path, f"Java 26.3 needs resource format 97.1; advertised range is {low}..{high}")
        # pack_format is optional now; it is still an integer major for legacy clients.
        if "pack_format" in pack and (type(pack["pack_format"]) is not int or pack["pack_format"] < 0):
            report.error("pack_format", path, "pack_format, if present, must be an integer major, not 97.1")
        if low[0] > 64 and "supported_formats" in pack:
            report.error("pack_format", path, "Do not use supported_formats with modern-only min_format; use min_format/max_format")
        if not isinstance(pack.get("description"), (str, dict, list)):
            report.error("pack_description", path, "Missing/invalid pack description")
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        report.error("pack_metadata", path, f"26.3 metadata: {exc}")


def effective_assets(all_files, report):
    """Resolve the overlays active for 97.1 in declared order (last wins).

This resolves resource-file precedence only, not the separate font/atlas merge
semantics implemented by Minecraft. Original ZIP entries still receive CRC checks.
"""
    assets = {name: data for name, data in all_files.items() if name == "pack.mcmeta" or name.startswith("assets/")}
    active = []
    try:
        document = load_json(all_files["pack.mcmeta"])
        entries = document.get("overlays", {}).get("entries", [])
        if not isinstance(entries, list):
            raise ValueError("overlays.entries must be a list")
        for overlay in entries:
            directory = overlay["directory"]
            if not isinstance(directory, str) or not re.fullmatch(r"[a-zA-Z0-9_.-]+", directory) or directory in (".", ".."):
                raise ValueError(f"Invalid overlay directory {directory!r}")
            if "min_format" in overlay or "max_format" in overlay:
                low, high = format_range(overlay)
            elif "formats" in overlay:
                legacy = overlay["formats"]
                if isinstance(legacy, dict):
                    low = format_bound(legacy["min_inclusive"])
                    high = format_bound(legacy["max_inclusive"], maximum=True)
                elif isinstance(legacy, list) and len(legacy) == 2:
                    low = format_bound(legacy[0])
                    high = format_bound(legacy[1], maximum=True)
                else:
                    low = format_bound(legacy)
                    high = format_bound(legacy, maximum=True)
                if low > high:
                    raise ValueError(f"Reversed formats range for overlay {directory}")
            else:
                raise ValueError(f"Overlay {directory} has no format range")
            if low <= FORMAT <= high:
                active.append(directory)
                prefix = directory + "/"
                for name, data in all_files.items():
                    if name.startswith(prefix + "assets/"):
                        assets[name[len(prefix):]] = data
        report.stats["active_overlays"] = active
    except (KeyError, ValueError, TypeError, AttributeError) as exc:
        report.error("invalid_overlays", "pack.mcmeta", exc)
    return assets


def inspect_modern_assets(assets, report):
    item_definitions = 0
    equipment_definitions = 0

    def reference(value, kind, suffix, owner):
        try:
            path = resource_file(value, kind, suffix)
            if path not in assets:
                namespace, location = resource_location(value)
                vanilla = namespace == "minecraft" and location.startswith(("item/", "block/", "builtin/", "entity/"))
                if not vanilla:
                    report.warn("missing_modern_model", owner, path)
        except (ValueError, TypeError) as exc:
            report.error("invalid_modern_reference", owner, exc)

    def walk(node, owner, depth=0):
        if depth > 64:
            raise ValueError("Item model nesting exceeds 64 levels")
        if not isinstance(node, dict) or not isinstance(node.get("type"), str):
            raise ValueError("Modern item nodes require a string type")
        node_type = node["type"].removeprefix("minecraft:")
        if node_type == "model":
            reference(node["model"], "models", ".json", owner)
        elif node_type == "condition":
            resource_location(node["property"])
            walk(node["on_true"], owner, depth + 1)
            walk(node["on_false"], owner, depth + 1)
        elif node_type == "range_dispatch":
            resource_location(node["property"])
            if "scale" in node and (type(node["scale"]) not in (int, float) or not math.isfinite(node["scale"])):
                raise ValueError("range_dispatch scale must be finite")
            entries = node["entries"]
            if not isinstance(entries, list):
                raise ValueError("range_dispatch entries must be a list")
            thresholds = set()
            for entry in entries:
                threshold = entry["threshold"]
                if type(threshold) not in (int, float) or not math.isfinite(threshold):
                    raise ValueError("range_dispatch threshold must be a finite number")
                value = struct.unpack("f", struct.pack("f", threshold))[0]
                if not math.isfinite(value) or value in thresholds:
                    raise ValueError("range_dispatch has duplicate/invalid float32 thresholds")
                thresholds.add(value)
                walk(entry["model"], owner, depth + 1)
            if "fallback" in node:
                walk(node["fallback"], owner, depth + 1)
        elif node_type == "select":
            resource_location(node["property"])
            if not isinstance(node["cases"], list):
                raise ValueError("select cases must be a list")
            for case in node["cases"]:
                if "when" not in case:
                    raise ValueError("select case is missing when")
                walk(case["model"], owner, depth + 1)
            if "fallback" in node:
                walk(node["fallback"], owner, depth + 1)
        elif node_type == "composite":
            if not isinstance(node["models"], list):
                raise ValueError("composite models must be a list")
            for child in node["models"]:
                walk(child, owner, depth + 1)
        elif node_type == "special":
            reference(node["base"], "models", ".json", owner)
            resource_location(node["model"]["type"])
        elif node_type not in ("empty", "bundle/selected_item"):
            raise ValueError(f"Unsupported item model type {node_type!r}; inspect instead of assuming compatibility")
        if node.get("property", "").removeprefix("minecraft:") == "custom_model_data":
            if type(node.get("index", 0)) is not int or node.get("index", 0) < 0:
                raise ValueError("custom_model_data index must be a nonnegative integer")

    for name, data in sorted(assets.items()):
        if "/shaders/core/" in name:
            if name.endswith(".json"):
                report.error("legacy_shader_program", name, "Old core shader program JSON is not the 26.3 shader interface")
            if name.endswith((".vsh", ".fsh")):
                text = data.decode("utf-8", errors="replace")
                if "#moj_import" in text or re.search(r"#version\s+(150|110|120)\b", text):
                    report.error("legacy_shader_interface", name, "Port shader imports/uniforms/IO to the actual 26.3 interface; a metadata bump does not do this")
        if not name.endswith(".json"):
            continue
        try:
            document = load_json(data)
            if "/models/" in name and isinstance(document, dict) and document.get("overrides"):
                report.error("legacy_model_overrides", name, "Legacy predicates are ignored by modern item definitions; migrate to assets/<namespace>/items/")
            if re.fullmatch(r"assets/[^/]+/items/.+\.json", name):
                item_definitions += 1
                walk(document["model"], name)
            if re.fullmatch(r"assets/[^/]+/equipment/.+\.json", name):
                equipment_definitions += 1
                layers = document["layers"]
                if not isinstance(layers, dict):
                    raise ValueError("equipment.layers must be an object")
                for layer, entries in layers.items():
                    if not isinstance(entries, list):
                        raise ValueError("equipment layer must be a list")
                    for entry in entries:
                        ns, texture = resource_location(entry["texture"])
                        path = f"assets/{ns}/textures/entity/equipment/{layer}/{texture}.png"
                        if path not in assets:
                            report.warn("missing_equipment_texture", name, path)
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError) as exc:
            report.error("invalid_modern_asset", name, exc)
    report.stats["modern_item_definitions_checked"] = item_definitions
    report.stats["equipment_definitions_checked"] = equipment_definitions
    if item_definitions == 0:
        report.error("missing_modern_items", "assets", "This item pack has no modern item definitions; changing pack.mcmeta alone is not a conversion")


def check_modern_source(root):
    root = Path(root)
    report = Report(root, "source", "26.3")
    report.warn("runtime_not_tested", root, "No ItemsAdder JAR or Minecraft client was run. Use an official build explicitly supporting 26.3, its own dependencies and newly generated config.")
    if not (root / "config.yml").exists():
        report.warn("fresh_config_required", root, "Intentional: v3 config is not shipped over v5 defaults. Configure hosting/merges in the fresh runtime config, then run /iazip and replace the hosted file.")
    else:
        try:
            config = load_yaml((root / "config.yml").read_text()) or {}
            if "resource-pack" in config and "hosting" in config["resource-pack"]:
                report.warn("legacy_runtime_config", root / "config.yml", "This resembles the v3/v4 hosting config. Confirm the exact runtime schema; v5 uses pack_hosting.")
        except (OSError, ValueError, yaml.YAMLError, TypeError) as exc:
            report.error("invalid_config", root / "config.yml", exc)
    assets = source_assets(root, report)
    if "pack.mcmeta" not in assets:
        report.error("missing_pack_metadata", root, "Missing pack.mcmeta")
    else:
        check_modern_metadata(assets["pack.mcmeta"], "pack.mcmeta", report)
    seen = {}
    definitions = {}
    equipment_sets = {}
    equipment_uses = []
    materials = defaultdict(int)
    for path in sorted((root / "contents").rglob("*.yml")):
        relative = path.relative_to(root)
        try:
            document = load_yaml(path.read_text(encoding="utf-8")) or {}
            ns = document.get("info", {}).get("namespace")
            if "armors_rendering" in document:
                report.error("legacy_armor", relative, "Migrate legacy color/shader armor to equipments before using this profile")
            for name, equipment in document.get("equipments", {}).items():
                key = f"{ns}:{name}"
                resource_location(key)
                if key in equipment_sets:
                    raise ValueError(f"Duplicate equipment ID {key}")
                equipment_sets[key] = equipment
                for layer in ("layer_1", "layer_2"):
                    texture = resource_file(equipment[layer], "textures", ".png", ns)
                    if texture not in assets:
                        report.error("missing_equipment_layer", relative, texture)
            for name, item in document.get("items", {}).items():
                key = f"{ns}:{name}"
                resource_location(key)
                if key in seen:
                    raise ValueError(f"Duplicate item {key} ({seen[key]})")
                seen[key] = relative.as_posix()
                if "resource" in item:
                    report.error("legacy_item", relative, f"{key} still uses resource; profile expects named item_model components")
                material = item.get("material")
                if not isinstance(material, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]*", material):
                    raise ValueError(f"{key}: missing/invalid explicit material")
                materials[material] += 1
                model = item.get("item_model")
                location = resource_file(model, "items", ".json", ns)
                if location not in assets:
                    report.error("missing_item_definition", relative, f"{key} -> {location}")
                if model in definitions:
                    report.error("shared_item_definition", relative, f"{key} and {definitions[model]} have the same item_model")
                definitions[model] = key
                if item.get("equipment", {}).get("id"):
                    equipment_uses.append((key, item["equipment"]["id"], relative))
        except (OSError, ValueError, KeyError, TypeError, AttributeError, yaml.YAMLError) as exc:
            report.error("invalid_modern_config", relative, exc)
    for item, equipment, path in equipment_uses:
        if equipment not in equipment_sets:
            report.error("missing_equipment_definition", path, f"{item} -> {equipment}")
    report.stats.update({"unique_items": len(seen), "unique_named_item_models": len(definitions),
                         "native_equipment_sets": len(equipment_sets), "armor_items": len(equipment_uses),
                         "materials": dict(sorted(materials.items())), "asset_paths_in_inventory": len(assets)})
    inspect_assets(assets, report)
    inspect_modern_assets(assets, report)
    return report
