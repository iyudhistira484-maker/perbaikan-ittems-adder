#!/usr/bin/env python3
"""Strict, offline texture dependency audit of the delivered 26.3 SERVER bundle.

Checks the exact archive, not a possibly stale build directory. Resolves model
parents, inherited texture variables, every modern item state, equipment layers,
font bitmaps and IA font_images. Vanilla existence is checked against a pinned
26.3 file index, not guessed from a minecraft:item/... prefix. This does not run
Minecraft, build its atlases, compile GPU shaders, or execute ItemsAdder /iazip.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import zipfile

from PIL import Image

from check_itemsadder import (MAX_DOWNLOAD, MAX_ENTRY, MAX_UNPACKED, animation_size,
                             load_json, load_yaml, resource_location)

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "profiles/java-26.3/reference"
ASSET_PREFIX = "ItemsAdder/contents/_java26_3_migration/resourcepack/"
BUILTINS = {"minecraft:builtin/generated", "minecraft:builtin/entity"}


def location(value, default_namespace="minecraft"):
    ns, path = resource_location(value, default_namespace)
    return f"{ns}:{path}"


def json_resource(value, directory, suffix):
    """JSON model references omit extensions; do NOT silently strip bad ones."""
    ns, path = resource_location(value)
    return f"assets/{ns}/{directory}/{path}{suffix}"


def id_from_path(path, directory):
    ns = path.split("/")[1]
    value = path.split(f"/{directory}/", 1)[1].removesuffix(".json")
    return f"{ns}:{value}"


class Auditor:
    def __init__(self, assets, vanilla_files=(), vanilla_models=None, virtual_sprites=None):
        self.assets = assets
        self.vanilla_files = set(vanilla_files)
        self.vanilla_models = vanilla_models or {}
        # Virtual sprite -> physical palette/texture dependencies, NOT blanket exceptions.
        self.virtual_sprites = virtual_sprites or {}
        self.issues = {}
        self.models = {}
        self.item_definitions = {}
        self.png_checked = {}
        self.reached_models = set()
        self.reached_textures = set()
        self.vanilla_models_read = set()

    def issue(self, code, resource, owner, detail="", used_by=None):
        key = (code, resource)
        entry = self.issues.setdefault(key, {
            "code": code, "resource": resource, "details": set(), "owners": set(),
            "items": set(), "raw_item_definitions": set(), "font_images": set(),
        })
        entry["owners"].add(owner)
        if detail:
            entry["details"].add(detail)
        if used_by:
            category, actor = used_by
            entry[category].add(actor)
        return key

    def assign(self, problems, category, actor):
        for key in problems:
            self.issues[key][category].add(actor)

    def check_png(self, path):
        if path in self.png_checked:
            return self.png_checked[path]
        problems = set()
        if path not in self.assets:
            return problems
        try:
            data = self.assets[path]
            with Image.open(io.BytesIO(data)) as image:
                if image.format != "PNG":
                    raise ValueError("Not PNG data")
                size = image.size
                image.verify()
            with Image.open(io.BytesIO(data)) as image:
                image.load()
            meta = load_json(self.assets[path + ".mcmeta"]) if path + ".mcmeta" in self.assets else {}
            animation_size(*size, meta)
        except (ValueError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
            problems.add(self.issue("invalid_png_or_animation", path, path, str(exc)))
        self.png_checked[path] = problems
        return problems

    def texture(self, value, owner, *, bitmap=False, equipment_layer=None, declared_only=False):
        problems = set()
        try:
            ns, texture = resource_location(value)
            if bitmap:
                # Font bitmaps name an actual .png file; model sprites do not.
                path = f"assets/{ns}/textures/{texture}"
            elif equipment_layer:
                path = f"assets/{ns}/textures/entity/equipment/{equipment_layer}/{texture}.png"
            else:
                path = f"assets/{ns}/textures/{texture}.png"
            self.reached_textures.add(path)
            if path in self.assets:
                problems.update(self.check_png(path))
            elif path in self.vanilla_files:
                pass
            elif not bitmap and not equipment_layer and path in self.virtual_sprites:
                for dependency in self.virtual_sprites[path]:
                    if dependency not in self.assets and dependency not in self.vanilla_files:
                        problems.add(self.issue("missing_atlas_source", dependency, owner, f"Required to generate sprite {path}"))
                    else:
                        problems.update(self.check_png(dependency))
            else:
                code = "missing_font_bitmap" if bitmap else "missing_texture"
                problems.add(self.issue(code, path, owner, "Declared texture slot" if declared_only else "Required texture reference"))
        except (ValueError, TypeError) as exc:
            problems.add(self.issue("invalid_texture_reference", f"{owner}: {value!r}", owner, str(exc)))
        return problems

    def model(self, value, trail=()):
        name = location(value)
        if name in BUILTINS:
            return {"textures": {}, "elements": [], "generated": name == "minecraft:builtin/generated",
                    "problems": set(), "dependencies": set()}
        if name in trail:
            key = self.issue("model_parent_cycle", name, name, " -> ".join(trail + (name,)))
            return {"textures": {}, "elements": [], "generated": False,
                    "problems": {key}, "dependencies": set(trail + (name,))}
        if name in self.models:
            return self.models[name]
        path = json_resource(name, "models", ".json")
        data = self.assets.get(path)
        if data is None:
            data = self.vanilla_models.get(path)
            if data is not None:
                self.vanilla_models_read.add(path)
        result = {"textures": {}, "elements": [], "generated": False,
                  "problems": set(), "dependencies": {name}}
        if data is None:
            # Known vanilla model without a cached body is INCOMPLETE, not "valid".
            code = "vanilla_model_body_not_audited" if path in self.vanilla_files else "missing_model"
            result["problems"].add(self.issue(code, path, path))
            self.models[name] = result
            return result
        try:
            document = load_json(data)
            if not isinstance(document, dict):
                raise ValueError("Model must be an object")
            if document.get("parent"):
                parent = self.model(document["parent"], trail + (name,))
                result["textures"] = dict(parent["textures"])
                result["elements"] = parent["elements"]
                result["generated"] = parent["generated"]
                # Parent model existence/structure matters; texture slots must be
                # resolved AFTER the child has overridden them, not beforehand.
                result["problems"].update(parent.get("structural_problems", parent["problems"]))
                result["dependencies"].update(parent["dependencies"])
            textures = document.get("textures", {})
            if not isinstance(textures, dict):
                raise ValueError("textures must be a mapping")
            result["textures"].update(textures)
            if document.get("elements"):
                if not isinstance(document["elements"], list):
                    raise ValueError("elements must be a list")
                result["elements"] = document["elements"]
            result["structural_problems"] = set(result["problems"])
            required = []
            for element in result["elements"]:
                for face in element.get("faces", {}).values():
                    required.append(face["texture"])
            if result["generated"]:
                required.extend("#" + key for key in result["textures"] if re.fullmatch(r"layer[0-4]", key))
            if "particle" in result["textures"]:
                required.append("#particle")
            for ref in sorted(set(required)):
                result["problems"].update(self.resolve_slot(ref, result["textures"], path))
            # Inventory all declarations too, including stale/unused model slots.
            # These findings stay unassigned to an item unless actually required.
            for slot in result["textures"]:
                self.resolve_slot("#" + slot, result["textures"], path, declared_only=True)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            result["problems"].add(self.issue("invalid_model", path, path, str(exc)))
            result["structural_problems"] = set(result["problems"])
        self.models[name] = result
        return result

    def resolve_slot(self, value, textures, owner, *, declared_only=False):
        seen = set()
        while isinstance(value, str) and value.startswith("#"):
            slot = value[1:]
            if slot in seen:
                return {self.issue("texture_alias_cycle", owner + "#" + slot, owner)}
            seen.add(slot)
            if slot not in textures:
                return {self.issue("unresolved_texture_variable", owner + "#" + slot, owner,
                                   "Face/alias references a slot that is not defined by this model or its parents")}
            value = textures[slot]
        return self.texture(value, owner, declared_only=declared_only)

    def definition(self, value, trail=()):
        name = location(value)
        if name in self.item_definitions:
            return self.item_definitions[name]
        path = json_resource(name, "items", ".json")
        result = {"problems": set(), "models": set()}
        if path not in self.assets:
            result["problems"].add(self.issue("missing_item_definition", path, path))
        else:
            try:
                def walk(node, depth=0):
                    if depth > 64 or not isinstance(node, dict):
                        raise ValueError("Malformed/excessively nested item model")
                    kind = node["type"].removeprefix("minecraft:")
                    if kind in ("model", "special"):
                        ref = node["model"] if kind == "model" else node["base"]
                        data = self.model(ref)
                        result["problems"].update(data["problems"])
                        result["models"].update(data["dependencies"])
                    elif kind == "condition":
                        walk(node["on_true"], depth + 1)
                        walk(node["on_false"], depth + 1)
                    elif kind in ("range_dispatch", "select"):
                        for entry in node["entries" if kind == "range_dispatch" else "cases"]:
                            walk(entry["model"], depth + 1)
                        if "fallback" in node:
                            walk(node["fallback"], depth + 1)
                    elif kind == "composite":
                        for child in node["models"]:
                            walk(child, depth + 1)
                    elif kind not in ("empty", "bundle/selected_item"):
                        raise ValueError(f"Unaudited item model type {kind}")
                document = load_json(self.assets[path])
                walk(document["model"])
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                result["problems"].add(self.issue("invalid_item_definition", path, path, str(exc)))
        self.item_definitions[name] = result
        self.reached_models.update(result["models"])
        return result

    def equipment(self, value):
        path = json_resource(location(value), "equipment", ".json")
        if path not in self.assets:
            return {self.issue("missing_equipment", path, path)}
        problems = set()
        try:
            document = load_json(self.assets[path])
            for layer, entries in document["layers"].items():
                for entry in entries:
                    problems.update(self.texture(entry["texture"], path, equipment_layer=layer))
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            problems.add(self.issue("invalid_equipment", path, path, str(exc)))
        return problems

    def font(self, path):
        problems = set()
        try:
            document = load_json(self.assets[path])
            for provider in document["providers"]:
                kind = provider["type"].removeprefix("minecraft:")
                if kind == "bitmap":
                    problems.update(self.texture(provider["file"], path, bitmap=True))
                elif kind == "reference":
                    target = json_resource(location(provider["id"]), "font", ".json")
                    if target not in self.assets and target not in self.vanilla_files:
                        problems.add(self.issue("missing_font_definition", target, path))
                elif kind != "space":
                    problems.add(self.issue("font_provider_not_audited", path, path, kind))
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            problems.add(self.issue("invalid_font", path, path, str(exc)))
        return problems


def load_vanilla_reference(reference=REFERENCE):
    index = load_json((reference / "vanilla-file-index.json").read_bytes())
    if index.get("version") != "26.3" or index.get("truncated") is not False:
        raise ValueError("Need a complete version-pinned 26.3 vanilla index")
    directory = reference / "audit-vanilla"
    models = {path.relative_to(directory).as_posix(): path.read_bytes()
              for path in directory.rglob("*.json") if "/models/" in path.as_posix()}
    sprites = {}
    for path in (directory / "assets/minecraft/atlases").glob("*.json"):
        atlas = load_json(path.read_bytes())
        for source in atlas.get("sources", []):
            if source["type"].removeprefix("minecraft:") != "paletted_permutations":
                continue
            for texture in source["textures"]:
                ns, texture_path = resource_location(texture)
                for suffix, palette in source["permutations"].items():
                    sprite = f"assets/{ns}/textures/{texture_path}{source.get('separator', '_')}{suffix}.png"
                    # In 26.3 palette identifiers resolve under textures/palettes/,
                    # unlike ordinary model sprites. Do not report vanilla trims missing.
                    sprites[sprite] = [json_resource(texture, "textures", ".png"),
                                       json_resource(source["palette_key"], "textures/palettes", ".png"),
                                       json_resource(palette, "textures/palettes", ".png")]
    return index, models, sprites


def audit_bundle(bundle, reference=REFERENCE):
    bundle = Path(bundle)
    if bundle.stat().st_size > MAX_DOWNLOAD:
        raise ValueError("Bundle exceeds the audit input size limit")
    raw = bundle.read_bytes()
    index, vanilla_models, sprites = load_vanilla_reference(reference)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries) > 20000 or sum(entry.file_size for entry in entries) > MAX_UNPACKED or any(entry.file_size > MAX_ENTRY for entry in entries):
            raise ValueError("Bundle exceeds the ZIP expansion safety limit")
        names = archive.namelist()
        if len(names) != len(set(names)) or archive.testzip():
            raise ValueError("Duplicate entries or failed CRC in delivered bundle")
        assets = {name[len(ASSET_PREFIX):]: archive.read(name) for name in names
                  if name.startswith(ASSET_PREFIX) and not name.endswith("/")}
        if "pack.mcmeta" not in assets:
            raise ValueError("Expected the delivered 26.3 SERVER bundle; this is not a generic /iazip output reader")
        configs = {name.removeprefix("ItemsAdder/"): load_yaml(archive.read(name)) or {} for name in names
                   if name.startswith("ItemsAdder/contents/") and name.endswith(".yml")}
    auditor = Auditor(assets, index["files"], vanilla_models, sprites)
    items = []
    fonts = []
    used_definitions = set()
    armor_sets = {}
    for path, document in sorted(configs.items()):
        namespace = document.get("info", {}).get("namespace")
        for name, item in document.get("items", {}).items():
            key = f"{namespace}:{name}"
            item_model = location(item["item_model"], namespace)
            used_definitions.add(item_model)
            graph = auditor.definition(item_model)
            problems = set(graph["problems"])
            equipment = item.get("equipment", {}).get("id")
            if equipment:
                equipment = location(equipment, namespace)
                armor_sets[equipment] = auditor.equipment(equipment)
                problems.update(armor_sets[equipment])
            auditor.assign(problems, "items", key)
            items.append({"item": key, "enabled": item.get("enabled", True), "material": item["material"],
                          "item_model": item_model, "config": path,
                          "dependency_status": "BROKEN" if problems else "NO_MISSING_DEPENDENCY_FOUND",
                          "problems": sorted(problems), "models_checked": sorted(graph["models"])})
        for name, font in document.get("font_images", {}).items():
            key = f"{namespace}:{name}"
            value = location(font["path"].removesuffix(".png"), namespace)
            problems = auditor.texture(value, path)
            auditor.assign(problems, "font_images", key)
            fonts.append({"font_image": key, "path": value, "config": path,
                          "dependency_status": "BROKEN" if problems else "NO_MISSING_DEPENDENCY_FOUND", "problems": sorted(problems)})
    raw_items = []
    for name in sorted(assets):
        if re.fullmatch(r"assets/[^/]+/items/.+\.json", name):
            key = id_from_path(name, "items")
            if key not in used_definitions:
                graph = auditor.definition(key)
                auditor.assign(graph["problems"], "raw_item_definitions", key)
                raw_items.append({"item_model": key,
                                  "dependency_status": "BROKEN" if graph["problems"] else "NO_MISSING_DEPENDENCY_FOUND",
                                  "problems": sorted(graph["problems"]), "models_checked": sorted(graph["models"])})
        elif re.fullmatch(r"assets/[^/]+/font/.+\.json", name):
            auditor.font(name)
    # Audit unused models and PNG files too, but do not inflate affected-item counts.
    for name in sorted(assets):
        if re.fullmatch(r"assets/[^/]+/models/.+\.json", name):
            auditor.model(id_from_path(name, "models"))
        elif name.endswith(".png"):
            auditor.check_png(name)
    issues = []
    identifiers = {}
    for number, (key, value) in enumerate(sorted(auditor.issues.items()), start=1):
        entry = {name: sorted(data) if isinstance(data, set) else data for name, data in value.items()}
        entry["id"] = f"T{number:03}"
        entry["affects_ia_items"] = bool(entry["items"])
        issues.append(entry)
        identifiers[key] = entry["id"]
    for entry in items + fonts + raw_items:
        entry["problems"] = [identifiers[tuple(key)] for key in entry["problems"]]
    active = [item for item in items if item["enabled"]]
    affected = [item for item in items if item["problems"]]
    counts = Counter(issue["code"] for issue in issues)
    report = {
        "result": "FAIL" if issues else "STATIC_DEPENDENCIES_ONLY_PASS",
        "all_textures_verified_loaded": False,
        "minecraft_client_tested": False,
        "generated_zip_available": False,
        "input_kind": "delivered_server_source_bundle_not_generated_client_pack",
        "input_file": bundle.as_posix(), "input_sha256": hashlib.sha256(raw).hexdigest(),
        "minecraft_target": "Java 26.3", "vanilla_reference_tree": index["tree_sha"],
        "limits": [
            "File/JSON dependency audit, not a Minecraft renderer or a complete item model schema validator.",
            "PNG integrity and animation frame sizes were checked. PNG presence does not prove atlas inclusion or GPU upload.",
            "Custom atlas entries/font providers/shaders may be generated or changed by ItemsAdder /iazip; final output is not supplied.",
            "All conditional item states are inspected, including fallback branches; unused model findings are separated from item impact.",
            "The missing-asset heuristic from the earlier structural validator is not used: minecraft:item/... is not automatically assumed vanilla.",
        ],
        "summary": {
            "ia_items": len(items), "enabled_ia_items": len(active),
            "ia_items_with_broken_dependencies": len(affected),
            "enabled_ia_items_with_broken_dependencies": sum(bool(item["problems"]) for item in active),
            "ia_items_without_missing_dependency_found": len(items) - len(affected),
            "raw_item_definitions": len(raw_items), "raw_item_definitions_with_broken_dependencies": sum(bool(item["problems"]) for item in raw_items),
            "font_images": len(fonts), "font_images_with_broken_dependencies": sum(bool(font["problems"]) for font in fonts),
            "native_equipment_sets": len(armor_sets), "native_equipment_sets_with_broken_dependencies": sum(bool(v) for v in armor_sets.values()),
            "pack_png_files_decoded": len(auditor.png_checked), "invalid_png_or_animation": counts["invalid_png_or_animation"],
            "pack_models_audited": sum(bool(re.fullmatch(r"assets/[^/]+/models/.+\.json", path)) for path in assets),
            "vanilla_parent_models_read": len(auditor.vanilla_models_read),
            "unique_findings": len(issues), "findings_by_code": dict(sorted(counts.items())),
            "affected_items_by_namespace": dict(sorted(Counter(item["item"].split(":")[0] for item in affected).items())),
            "pack_has_custom_atlas_files": any("/atlases/" in path for path in assets),
        },
        "items": items, "raw_item_definitions": raw_items, "font_images": fonts, "findings": issues,
    }
    return report


def write_outputs(report, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "texture-audit-26.3.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    lookup = {entry["id"]: entry for entry in report["findings"]}
    with (directory / "affected-items-26.3.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["item", "enabled", "material", "config", "problem_codes", "missing_or_invalid_references"])
        for item in report["items"]:
            if not item["problems"]:
                continue
            issues = [lookup[key] for key in item["problems"]]
            writer.writerow([item["item"], item["enabled"], item["material"], item["config"],
                             "; ".join(sorted(set(x["code"] for x in issues))),
                             "; ".join(sorted(set(x["resource"] for x in issues)))])
    with (directory / "missing-assets-26.3.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["id", "problem", "resource", "affected_ia_items", "affected_raw_definitions", "owners"])
        for issue in report["findings"]:
            writer.writerow([issue["id"], issue["code"], issue["resource"], "; ".join(issue["items"]),
                             "; ".join(issue["raw_item_definitions"]), "; ".join(issue["owners"])])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", nargs="?", type=Path, default=ROOT / "deliverables/ItemsAdder-SERVER-FILES-26.3.zip")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "reports")
    args = parser.parse_args(argv)
    try:
        report = audit_bundle(args.bundle)
        write_outputs(report, args.output_dir)
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as exc:
        print(f"Audit incomplete: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"result": report["result"], "summary": report["summary"],
                      "all_textures_verified_loaded": False}, ensure_ascii=False, indent=2))
    print(f"Reports: {args.output_dir}")
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
