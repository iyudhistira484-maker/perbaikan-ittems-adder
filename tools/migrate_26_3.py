#!/usr/bin/env python3
"""Reproducibly migrate the repaired 1.20.1 sources to Java 26.3 server inputs.

No plugin binary is bundled or run. The output is NOT a generated client ZIP.
The original ItemsAdder directory is read-only; output must be a new directory.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import struct
import sys
import zipfile

import yaml

from check_itemsadder import (GAME_EXTENSIONS, load_json, load_yaml, material_for,
                             resource_file, resource_location)

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "profiles/java-26.3"
CONTENT_NAME = "_java26_3_migration"
MODEL_PREFIX = "migrated26_3"


def encode_json(document):
    return (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def dump_yaml(document):
    return yaml.safe_dump(document, allow_unicode=True, sort_keys=False, width=120)


def qualified(value, namespace, suffix=".json"):
    ns, path = resource_location(value, namespace)
    return f"{ns}:{path.removesuffix(suffix)}"


def fingerprint(root):
    """Fingerprint paths AND bytes; used to prove the 1.20.1 sources are unchanged."""
    digest = hashlib.sha256()
    for path in sorted(Path(root).rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Symlinks are not allowed in migration inputs: {path}")
        if path.is_file():
            name = path.relative_to(root).as_posix().encode()
            digest.update(len(name).to_bytes(4, "big"))
            digest.update(name)
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def read_assets(source, backup, manifest):
    """Normalize layouts; standard resourcepack assets win over legacy raw copies.

Identical copies are deduplicated. Different files at the SAME precedence fail
instead of guessing. A discarded legacy variant is saved outside ItemsAdder.
Vanilla item override tables are merged separately, never last-file-wins.
"""
    candidates = defaultdict(list)
    for content in sorted((source / "contents").iterdir()):
        if not content.is_dir():
            continue
        bases = [(content / "resourcepack", "pack", 0),
                 (content / "resource_pack", "pack", 1),
                 (content / "resourcepacks", "pack", 1),
                 (content / "assets", "assets", 2)]
        bases += [(content / kind, kind, 0) for kind in ("textures", "models", "sounds", "font")]
        for base, layout, priority in bases:
            if not base.is_dir():
                continue
            if priority:
                manifest["normalized_layouts"].append(base.relative_to(source).as_posix())
            for path in sorted(base.rglob("*")):
                if not path.is_file() or path.suffix not in GAME_EXTENSIONS:
                    continue
                relative = path.relative_to(base).as_posix()
                if layout == "pack":
                    name = relative if relative.startswith("assets/") or relative in ("pack.mcmeta", "pack.png") else "assets/" + relative
                elif layout == "assets":
                    name = "assets/" + relative
                else:
                    name = f"assets/{content.name}/{layout}/{relative}"
                candidates[name].append((priority, path, path.read_bytes()))
    assets = {}
    overrides = defaultdict(list)
    for name, choices in sorted(candidates.items()):
        choices.sort(key=lambda choice: (choice[0], choice[1].as_posix()))
        normalized = []
        for priority, path, data in choices:
            if "/models/" in name and name.endswith(".json"):
                document = load_json(data)
                if "overrides" in document:
                    for override in document.pop("overrides"):
                        overrides[name].append((override, path.relative_to(source).as_posix()))
                    save_backup(backup, path.relative_to(source), data)
                    data = encode_json(document)
            normalized.append((priority, path, data))
        best_priority, best_path, best_data = normalized[0]
        assets[name] = best_data
        for priority, path, data in normalized[1:]:
            if data == best_data:
                manifest["deduplicated_assets"] += 1
                continue
            # Compare model JSON semantically, not formatting/whitespace.
            if name.endswith(".json") and load_json(data) == load_json(best_data):
                manifest["deduplicated_assets"] += 1
                continue
            if priority == best_priority:
                raise ValueError(f"Ambiguous active asset {name}: {best_path} vs {path}")
            save_backup(backup, path.relative_to(source), path.read_bytes())
            manifest["legacy_asset_conflicts"].append({
                "asset": name, "kept": best_path.relative_to(source).as_posix(),
                "archived": path.relative_to(source).as_posix(),
                "reason": "Standard resourcepack/ is authoritative; legacy/raw alternative archived, not destroyed.",
            })
    return assets, overrides


def save_backup(root, relative, data):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() != data:
        raise ValueError(f"Backup path collision: {relative}")
    path.write_bytes(data)


def model_leaf(model, material=None):
    node = {"type": "minecraft:model", "model": model}
    if material in ("LEATHER_HORSE_ARMOR", "POTION"):
        # Preserve vanilla dye/potion tint behavior for faces with tintindex 0.
        vanilla = load_json((PROFILE / "reference/items" / f"{material.lower()}.json").read_bytes())
        node["tints"] = deepcopy(vanilla["model"]["tints"])
    return node


def interactive_model(material, normal, assets):
    """Keep all bow pull stages, shield blocking and fishing casts."""
    def exists(model):
        return resource_file(model, "models", ".json") in assets

    leaf = model_leaf(normal, material)
    if material == "BOW":
        states = [normal + f"_{index}" for index in range(3)]
        if not all(exists(model) for model in states):
            raise ValueError(f"Cannot migrate bow {normal}: pulling model(s) missing")
        return {"type": "minecraft:condition", "property": "minecraft:using_item", "on_false": leaf,
                "on_true": {"type": "minecraft:range_dispatch", "property": "minecraft:use_duration", "scale": 0.05,
                            "fallback": model_leaf(states[0]),
                            "entries": [{"threshold": 0.65, "model": model_leaf(states[1])},
                                        {"threshold": 0.9, "model": model_leaf(states[2])}]}}
    if material in ("SHIELD", "FISHING_ROD"):
        suffix, prop = ("_blocking", "minecraft:using_item") if material == "SHIELD" else ("_cast", "minecraft:fishing_rod/cast")
        if not exists(normal + suffix):
            raise ValueError(f"Cannot migrate {material} {normal}: {suffix} model missing")
        return {"type": "minecraft:condition", "property": prop,
                "on_false": leaf, "on_true": model_leaf(normal + suffix)}
    if material in ("CROSSBOW", "TRIDENT"):
        raise ValueError(f"Explicit conversion is required for {material}; refusing to drop its states")
    return leaf


def convert_equipment(document, namespace, assets, manifest):
    old_sets = document.pop("armors_rendering", {})
    if not old_sets:
        return
    if "equipments" in document:
        raise ValueError("Source already contains equipments; refusing ambiguous double conversion")
    equipments = {}
    for name, values in old_sets.items():
        unsupported = set(values) - {"color", "layer_1", "layer_2", "use_color"}
        if unsupported or values.get("use_color"):
            raise ValueError(f"{namespace}:{name}: colored/animated armor needs explicit migration: {unsupported}")
        equipment = {"type": "armor"}
        layers = {}
        for legacy, modern in (("layer_1", "humanoid"), ("layer_2", "humanoid_leggings")):
            texture = qualified(values[legacy], namespace, ".png")
            source_texture = resource_file(texture, "textures", ".png")
            if source_texture not in assets:
                raise ValueError(f"Missing armor wear layer: {source_texture}")
            equipment[legacy] = texture
            destination = f"assets/{namespace}/textures/entity/equipment/{modern}/{name}.png"
            put_new(assets, destination, assets[source_texture])
            layers[modern] = [{"texture": f"{namespace}:{name}"}]
        put_new(assets, f"assets/{namespace}/equipment/{name}.json", encode_json({"layers": layers}))
        equipments[name] = equipment
        manifest["equipment_sets"].append(f"{namespace}:{name}")
    document["equipments"] = equipments


def put_new(assets, name, data):
    if name in assets and assets[name] != data:
        raise ValueError(f"Refusing to overwrite an existing asset: {name}")
    assets[name] = data


def convert_item(name, item, namespace, assets, manifest, file):
    item_id = f"{namespace}:{name}"
    resource_location(item_id)
    resource = item.get("resource")
    if not isinstance(resource, dict):
        raise ValueError(f"{item_id}: expected legacy resource section")
    unsupported = set(resource) - {"material", "model_id", "model_path", "generate", "textures"}
    if unsupported or any(key in item for key in ("graphics", "item_model", "material")):
        raise ValueError(f"{item_id}: source contains unsupported/modern fields: {unsupported}")
    material = material_for(item)
    if not material:
        raise ValueError(f"{item_id}: missing material")
    item.pop("resource")
    if "display_name" in item:
        if "name" in item:
            raise ValueError(f"{item_id}: both display_name and name are set")
        item["name"] = item.pop("display_name")
    item["material"] = material
    item_model = f"{namespace}:{MODEL_PREFIX}/{name}"
    item["item_model"] = item_model
    legacy_id = resource.get("model_id")
    if resource.get("generate"):
        textures = resource.get("textures")
        if not isinstance(textures, list) or not 1 <= len(textures) <= 5:
            raise ValueError(f"{item_id}: cannot migrate generated model without 1..5 texture layers")
        texture_map = {f"layer{index}": qualified(texture, namespace, ".png") for index, texture in enumerate(textures)}
        generated = {"parent": "minecraft:item/generated", "textures": texture_map}
        put_new(assets, resource_file(item_model, "models", ".json"), encode_json(generated))
        model = item_model
        manifest["generated_flat_models"] += 1
    else:
        model = qualified(resource["model_path"], namespace)
    definition = {"model": interactive_model(material, model, assets)}
    put_new(assets, resource_file(item_model, "items", ".json"), encode_json(definition))
    if material in ("BOW", "SHIELD", "FISHING_ROD"):
        manifest["interactive_items"].append(item_id)
    specific = item.get("specific_properties", {})
    if "armor" in specific:
        armor = specific.pop("armor")
        if set(armor) - {"slot", "custom_armor"}:
            raise ValueError(f"{item_id}: armor properties need explicit conversion")
        item["equipment"] = {"id": qualified(armor["custom_armor"], namespace, "")}
        attributes = item.pop("attribute_modifiers", {})
        slot = armor["slot"]
        if set(attributes) - {slot}:
            raise ValueError(f"{item_id}: attributes affect slots other than its armor slot")
        if attributes.get(slot):
            item["equipment"]["slot_attribute_modifiers"] = attributes[slot]
        if not specific:
            item.pop("specific_properties")
        manifest["armor_items"] += 1
    durability = item.get("durability", {})
    if "max_custom_durability" in durability:
        if "max_durability" in durability:
            raise ValueError(f"{item_id}: conflicting durability settings")
        durability["max_durability"] = durability.pop("max_custom_durability")
    manifest["items"].append({"id": item_id, "material": material, "old_model_id": legacy_id,
                              "item_model": item_model, "model": model, "config": file})


def convert_configs(source, output, assets, manifest):
    seen = set()
    destinations = set()
    for path in sorted((source / "contents").rglob("*.yml")):
        relative = path.relative_to(source)
        parts = list(relative.parts)
        # Only normalize the structural config directory, not namespace/item IDs.
        if len(parts) > 2 and parts[2] in ("config", "items_packs"):
            parts[2] = "configs"
        dest = Path(*parts)
        if dest in destinations:
            raise ValueError(f"Duplicate normalized YAML destination: {dest}")
        destinations.add(dest)
        document = load_yaml(path.read_text(encoding="utf-8")) or {}
        namespace = document.get("info", {}).get("namespace")
        convert_equipment(document, namespace, assets, manifest)
        for name, item in document.get("items", {}).items():
            key = f"{namespace}:{name}"
            if key in seen:
                raise ValueError(f"Duplicate namespaced item: {key}")
            seen.add(key)
            convert_item(name, item, namespace, assets, manifest, dest.as_posix())
        target = output / dest
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(dump_yaml(document), encoding="utf-8")
    return seen


def convert_raw_overrides(assets, tables, manifest):
    """Translate independent legacy vanilla CMD tables to modern float index 0.

These are NOT the 1055 IA items, which now use named item_model components.
The original JSON bases are kept (without the obsolete overrides field).
"""
    for base, rows in sorted(tables.items()):
        namespace = base.split("/")[1]
        model_path = base.split("/models/", 1)[1].removesuffix(".json")
        if not model_path.startswith("item/"):
            raise ValueError(f"Non-item override table needs a manual conversion: {base}")
        item = model_path.removeprefix("item/")
        values = {}
        rounded = {}
        for row, source in rows:
            predicate = row.get("predicate", {})
            if set(predicate) != {"custom_model_data"}:
                raise ValueError(f"Unsupported override predicate in {source}: {predicate}")
            threshold = predicate["custom_model_data"]
            if type(threshold) is not int or not 0 < threshold <= 2147483647:
                raise ValueError(f"Invalid custom_model_data in {source}: {threshold}")
            float32 = struct.unpack("f", struct.pack("f", threshold))[0]
            if float32 in rounded and rounded[float32] != threshold:
                raise ValueError(f"Float32 collision in raw overrides: {threshold} and {rounded[float32]}")
            rounded[float32] = threshold
            model = qualified(row["model"], "minecraft")
            # A non-minecraft legacy base sometimes omitted its own namespace.
            own_model = qualified(row["model"], namespace)
            if resource_file(model, "models", ".json") not in assets and resource_file(own_model, "models", ".json") in assets:
                manifest["reference_fixes"].append({"source": source, "old": model, "new": own_model})
                model = own_model
            if threshold in values and values[threshold] != model:
                raise ValueError(f"Conflicting raw override {namespace}:{item}/{threshold}: {values[threshold]} vs {model}")
            values[threshold] = model
        if namespace == "minecraft":
            reference = PROFILE / "reference/items" / f"{item}.json"
            if not reference.exists():
                raise ValueError(f"Missing version-pinned vanilla fallback for {item}")
            definition = load_json(reference.read_bytes())
            fallback = definition["model"]
        else:
            definition = {}
            fallback = model_leaf(f"{namespace}:{model_path}")
        definition["model"] = {"type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data", "index": 0,
                               "entries": [{"threshold": threshold, "model": model_leaf(model)} for threshold, model in sorted(values.items())],
                               "fallback": fallback}
        put_new(assets, f"assets/{namespace}/items/{item}.json", encode_json(definition))
        manifest["raw_override_tables"].append({"item_model": f"{namespace}:{item}", "entries": len(values)})


def port_leash_shader(assets, manifest):
    vertex_name = "assets/minecraft/shaders/core/rendertype_leash.vsh"
    fragment_name = "assets/minecraft/shaders/core/rendertype_leash.fsh"
    if vertex_name not in assets or fragment_name not in assets:
        raise ValueError("Expected the original paired MagicCosmetics leash shaders")
    old_vertex = assets[vertex_name].decode()
    old_fragment = assets[fragment_name].decode()
    if "(gl_VertexID) % 100 > 1" not in old_vertex or "vertexColor.a == 0.0" not in old_fragment:
        raise ValueError("Leash behavior changed; refusing to overwrite an unknown shader")
    vertex = (PROFILE / "reference/shaders/rendertype_leash.vsh").read_text()
    fragment = (PROFILE / "reference/shaders/rendertype_leash.fsh").read_text()
    old_line = "vertexColor = Color * ColorModulator * sample_lightmap(Sampler2, UV2);"
    if vertex.count(old_line) != 1 or fragment.count("void main() {") != 1:
        raise ValueError("Version-pinned shader template changed unexpectedly")
    vertex = vertex.replace(old_line, old_line[:-1] + " * float((gl_VertexID) % 100 > 1);")
    fragment = fragment.replace("void main() {", "void main() {\n    // Keep the original cosmetic leash transparency behavior.\n    if (vertexColor.a == 0.0) {\n        discard;\n    }\n")
    assets[vertex_name] = vertex.encode()
    assets[fragment_name] = fragment.encode()
    # Shader program JSON was removed from the modern core shader format.
    assets.pop("assets/minecraft/shaders/core/rendertype_leash.json", None)
    manifest["shader_port"] = {
        "shader": "rendertype_leash", "client_interface": "26.3 / GLSL 330 / #include / uniform blocks",
        "original_alpha_and_vertex_id_logic_preserved": True, "gpu_compile_tested": False,
        "old_program_json_removed": True,
    }


def build(source, destination):
    source = Path(source).resolve()
    destination = Path(destination).resolve()
    if source == destination or source in destination.parents or destination in source.parents:
        raise ValueError("Destination must not overlap the source tree")
    if destination.exists():
        raise ValueError(f"Destination already exists; choose a NEW output directory: {destination}")
    if not (source / "contents").is_dir():
        raise ValueError(f"Not an ItemsAdder source directory: {source}")
    input_hash = fingerprint(source)
    version = load_json((PROFILE / "reference/version.json").read_bytes())
    if version["id"] != "26.3" or (version["resource_pack_version"], version["resource_pack_version_minor"]) != (97, 1):
        raise ValueError("Wrong version-pinned Minecraft reference")
    manifest = {
        "target": "Minecraft Java 26.3", "resource_pack_format": [97, 1],
        "source_tree_sha256": input_hash, "normalized_layouts": [], "deduplicated_assets": 0,
        "legacy_asset_conflicts": [], "items": [], "equipment_sets": [], "armor_items": 0,
        "generated_flat_models": 0, "interactive_items": [], "raw_override_tables": [], "reference_fixes": [],
        "plugin_iazip_executed": False, "minecraft_client_tested": False,
        "server_config_included": False,
        "notice": "Migrated server inputs, NOT proof of client loading. Fresh 26.3-compatible ItemsAdder runtime/config and /iazip still required. Missing original artwork is NOT fabricated.",
    }
    destination.mkdir(parents=True)
    plugin = destination / "ItemsAdder"
    backup = destination / "migration-backup"
    assets, overrides = read_assets(source, backup, manifest)
    convert_configs(source, plugin, assets, manifest)
    convert_raw_overrides(assets, overrides, manifest)
    port_leash_shader(assets, manifest)
    metadata = load_json(assets["pack.mcmeta"])
    metadata["pack"]["pack_format"] = 97  # NEVER a decimal 97.1.
    metadata["pack"]["min_format"] = [97, 1]
    metadata["pack"]["max_format"] = [97, 1]
    metadata["pack"].pop("supported_formats", None)
    assets["pack.mcmeta"] = encode_json(metadata)
    base = plugin / "contents" / CONTENT_NAME / "resourcepack"
    for name, data in sorted(assets.items()):
        path = base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    # Never copy the v3 config, runtime IDs/players, JARs, or stale output into a v5 setup.
    for name in ("config.yml", "ia_gui.yml"):
        if (source / name).exists():
            save_backup(backup, Path(name), (source / name).read_bytes())
    report_dir = destination / "reports"
    report_dir.mkdir()
    manifest["items_converted"] = len(manifest["items"])
    manifest["modern_item_definitions"] = sum(1 for name in assets if "/items/" in name and name.endswith(".json"))
    manifest["source_tree_unchanged"] = fingerprint(source) == input_hash
    if not manifest["source_tree_unchanged"]:
        raise ValueError("The source changed during migration; do not use this build")
    (report_dir / "migration-26.3.json").write_bytes(encode_json(manifest))
    shutil.copy2(PROFILE / "README.md", destination / "README-26.3.md")
    shutil.copy2(PROFILE / "sources.json", destination / "sources-26.3.json")
    return manifest


def portable_report(report, plugin_root):
    """Remove build-directory names so equivalent builds have identical reports."""
    document = report.as_dict()
    document["target"] = "ItemsAdder"
    prefixes = (str(plugin_root), str(Path(plugin_root).resolve()))
    for issue in document["errors"] + document["warnings"]:
        for prefix in prefixes:
            if issue["path"] == prefix or issue["path"].startswith(prefix + "/"):
                issue["path"] = "ItemsAdder" + issue["path"][len(prefix):]
                break
    return document


def package(destination, archive_path):
    destination, archive_path = Path(destination), Path(archive_path)
    archive_path = archive_path.resolve()
    if destination.resolve() == archive_path or destination.resolve() in archive_path.parents:
        raise ValueError("Archive must be outside the build directory")
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = archive_path.with_name(archive_path.name + ".tmp")
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in sorted(destination.rglob("*")):
                if not path.is_file():
                    continue
                name = path.relative_to(destination).as_posix()
                if name.startswith(("ItemsAdder/storage/", "ItemsAdder/output/")) or name == "ItemsAdder/config.yml":
                    raise ValueError(f"Unsafe file in 26.3 bundle: {name}")
                info = zipfile.ZipInfo(name, date_time=(2026, 12, 3, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                archive.writestr(info, path.read_bytes())
        with zipfile.ZipFile(temporary) as archive:
            if archive.testzip():
                raise ValueError("Generated server bundle failed ZIP CRC checks")
        temporary.replace(archive_path)
    finally:
        temporary.unlink(missing_ok=True)
    sha256 = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    archive_path.with_suffix(archive_path.suffix + ".sha256").write_text(f"{sha256}  {archive_path.name}\n")
    return sha256


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "ItemsAdder")
    parser.add_argument("--output", type=Path, default=ROOT / "build/java-26.3")
    parser.add_argument("--archive", type=Path, help="Optional server-files ZIP, not a client resource pack")
    args = parser.parse_args(argv)
    try:
        manifest = build(args.source, args.output)
        from modern_pack import check_modern_source
        report = check_modern_source(args.output / "ItemsAdder")
        (args.output / "reports/source-validation-26.3.json").write_bytes(encode_json(portable_report(report, args.output / "ItemsAdder")))
        print(f"Converted {manifest['items_converted']} items; {len(report.errors)} errors, {len(report.warnings)} warnings.")
        if report.errors:
            for error in report.errors[:20]:
                print(error)
            return 1
        if args.archive:
            print(f"Server bundle: {args.archive}; SHA256 {package(args.output, args.archive)}")
        print("Original source preserved. Minecraft client and ItemsAdder runtime NOT tested; run /iazip on a compatible server.")
        return 0
    except (OSError, ValueError, KeyError, yaml.YAMLError) as exc:
        print(f"Migration stopped: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
