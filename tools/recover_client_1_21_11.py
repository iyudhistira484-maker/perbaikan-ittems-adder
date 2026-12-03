#!/usr/bin/env python3
"""Build a 1.21.11 client recovery ZIP from an actual legacy /iazip output.

Not a server/plugin upgrade. Keep numeric CMD values, last-matching override
precedence, bow/shield/fishing states and version-pinned vanilla fallbacks. Remove
only the two failing shader pairs, add modern item definitions and an item atlas,
and normalize the demonstrated empty ModelEngine model filename. Never invent
missing artwork or claim a real Minecraft/GPU test.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import sys
import tempfile
import zipfile

from hotfix_client_shaders import (MAX_ZIP, inspect_archive, publish_new, reject_constant,
                                  sha_file, unique_json)

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "profiles/client-1.21.11/reference"
MATERIAL_PREFIX = "assets/minecraft/models/item/"
BROKEN_MODEL = "modelengine:fx_compassion_circle_blue/"
FIXED_MODEL = "modelengine:fx_compassion_circle_blue/root"
BOOL_PROPERTIES = {"shield": ("blocking", "minecraft:using_item"),
                   "fishing_rod": ("cast", "minecraft:fishing_rod/cast")}


def load(data):
    return json.loads(data, object_pairs_hook=unique_json, parse_constant=reject_constant)


def encode(document):
    return (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode()


def location(value):
    if not isinstance(value, str):
        raise ValueError("Expected a resource location string")
    ns, path = value.split(":", 1) if ":" in value else ("minecraft", value)
    if (not re.fullmatch(r"[a-z0-9_.-]+", ns) or not re.fullmatch(r"[a-z0-9_./-]+", path)
            or any(part in ("", ".", "..") for part in path.split("/"))):
        raise ValueError(f"Invalid resource location: {value!r}")
    return f"{ns}:{path}"


def resource(value, kind, suffix):
    ns, path = location(value).split(":", 1)
    return f"assets/{ns}/{kind}/{path}{suffix}"


def f32(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Predicate threshold must be a finite number")
    try:
        value = struct.unpack("!f", struct.pack("!f", value))[0]
    except OverflowError as exc:
        raise ValueError("Predicate threshold exceeds float32") from exc
    if not math.isfinite(value) or value < 0:
        raise ValueError("Predicate threshold must be nonnegative float32")
    return value


def nodes(node):
    yield node
    kind = node["type"].removeprefix("minecraft:")
    if kind == "condition":
        yield from nodes(node["on_false"])
        yield from nodes(node["on_true"])
    elif kind in ("range_dispatch", "select"):
        for entry in node["entries" if kind == "range_dispatch" else "cases"]:
            yield from nodes(entry["model"])
        if "fallback" in node:
            yield from nodes(node["fallback"])
    elif kind == "composite":
        for entry in node["models"]:
            yield from nodes(entry)


def vanilla_definition(material):
    return load((REFERENCE / f"assets/minecraft/items/{material}.json").read_bytes())


def vanilla_leaf(node, model):
    for candidate in nodes(node):
        if candidate.get("model") == model or candidate.get("base") == model:
            return deepcopy(candidate)
    return None


def model_leaf(model, material, vanilla, legacy_entity_models):
    model = location(model)
    # IA emits an explicit reset to the vanilla material at the end of a table.
    # Preserve the FULL modern fallback: trims, dyes, special heads and states.
    if model == f"minecraft:item/{material}":
        return deepcopy(vanilla["model"])
    pinned = vanilla_leaf(vanilla["model"], model)
    if pinned is not None:
        return pinned
    if model in legacy_entity_models:
        if material not in ("player_head", "skeleton_skull", "shield"):
            raise ValueError(f"Unmapped builtin/entity renderer for {material}: {model}")
        special = next((n for n in nodes(vanilla["model"]) if n["type"] == "minecraft:special"), None)
        if special is None:
            raise ValueError(f"Missing pinned special renderer for {material}")
        return {"type": "minecraft:special", "base": model, "model": deepcopy(special["model"])}
    leaf = {"type": "minecraft:model", "model": model}
    tint_sets = [n["tints"] for n in nodes(vanilla["model"]) if "tints" in n]
    if tint_sets:
        if any(tints != tint_sets[0] for tints in tint_sets):
            raise ValueError(f"Material {material} needs an explicit tint conversion")
        leaf["tints"] = deepcopy(tint_sets[0])
    return leaf


def validate_rows(material, rows):
    allowed = {"custom_model_data"}
    if material == "bow":
        allowed |= {"pull", "pulling"}
    elif material in BOOL_PROPERTIES:
        allowed.add(BOOL_PROPERTIES[material][0])
    if not isinstance(rows, list):
        raise ValueError("Legacy overrides must be a list")
    result, rounded = [], {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"predicate", "model"} or not isinstance(row["predicate"], dict):
            raise ValueError("Unknown legacy override shape; refusing to discard fields")
        if not row["predicate"] or set(row["predicate"]) - allowed:
            raise ValueError(f"Unsupported {material} predicate: {row['predicate']}")
        predicate = {key: f32(value) for key, value in row["predicate"].items()}
        if "custom_model_data" in predicate:
            original = row["predicate"]["custom_model_data"]
            value = predicate["custom_model_data"]
            if value in rounded and original != rounded[value]:
                raise ValueError("Distinct CMD values collide in float32")
            rounded[value] = original
        result.append({"predicate": predicate, "model": location(row["model"])})
    return result


def repair_reset_boundaries(material, rows):
    """Fix only IA's final max-CMD+1 reset when it rounds onto the last item.

    Registered IDs are unchanged. Real item-to-item float collisions still fail
    validation; they cannot be solved by a client pack without changing IDs.
    """
    rows = deepcopy(rows)
    repairs = []
    if not rows:
        return rows, repairs
    last = rows[-1]
    ids = [row.get("predicate", {}).get("custom_model_data") for row in rows[:-1]]
    ids = [value for value in ids if value is not None]
    threshold = last.get("predicate", {}).get("custom_model_data")
    if (ids and type(threshold) is int and all(type(value) is int for value in ids)
            and set(last.get("predicate", {})) == {"custom_model_data"}
            and location(last.get("model")) == f"minecraft:item/{material}"
            and threshold == max(ids) + 1 and f32(threshold) == f32(max(ids))):
        bits = struct.unpack("!I", struct.pack("!f", f32(max(ids))))[0]
        next_value = struct.unpack("!f", struct.pack("!I", bits + 1))[0]
        if not math.isfinite(next_value):
            raise ValueError("Vanilla reset has no finite float32 boundary")
        last["predicate"]["custom_model_data"] = int(next_value)
        repairs.append({"material": material, "registered_max_cmd_unchanged": max(ids),
                        "original_reset_threshold": threshold, "new_reset_threshold": int(next_value),
                        "reason": "The synthetic vanilla reset rounded onto the last real item in float32"})
    return rows, repairs


def selected_model(rows, properties):
    selected = None
    for row in rows:
        if all(properties.get(key, 0) is not None and f32(properties.get(key, 0)) >= value
               for key, value in row["predicate"].items()):
            selected = row["model"]
    return selected


def compile_definition(material, raw_rows, vanilla, legacy_entity_models=()):
    rows = validate_rows(material, raw_rows)
    def choose(cmd, **states):
        ref = selected_model(rows, {"custom_model_data": cmd, **states})
        return (deepcopy(vanilla["model"]) if ref is None else
                model_leaf(ref, material, vanilla, legacy_entity_models))

    def states(cmd):
        if material == "bow":
            normal = choose(cmd, pulling=0, pull=0)
            fallback = choose(cmd, pulling=1, pull=0)
            entries, previous = [], fallback
            bounds = sorted({row["predicate"]["pull"] for row in rows if row["predicate"].get("pull", 0) > 0})
            for bound in bounds:
                current = choose(cmd, pulling=1, pull=bound)
                if current != previous:
                    entries.append({"threshold": bound, "model": current})
                    previous = current
            pulling = fallback if not entries else {
                "type": "minecraft:range_dispatch", "property": "minecraft:use_duration", "scale": 0.05,
                "entries": entries, "fallback": fallback,
            }
            return normal if normal == pulling else {
                "type": "minecraft:condition", "property": "minecraft:using_item",
                "on_false": normal, "on_true": pulling,
            }
        if material in BOOL_PROPERTIES:
            old, modern = BOOL_PROPERTIES[material]
            idle, active = choose(cmd, **{old: 0}), choose(cmd, **{old: 1})
            return idle if idle == active else {
                "type": "minecraft:condition", "property": modern, "on_false": idle, "on_true": active,
            }
        return choose(cmd)

    bounds = sorted({row["predicate"]["custom_model_data"] for row in rows if "custom_model_data" in row["predicate"]})
    # Below the first threshold, only non-CMD state predicates can match.
    # None is this sentinel, NOT absent item data (Minecraft evaluates that as 0
    # and can select a threshold-0 entry). Preserve the full vanilla fallback.
    fallback = states(None)
    entries = [{"threshold": value, "model": states(value)} for value in bounds]
    definition = deepcopy(vanilla)
    definition["model"] = {"type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data",
                           "index": 0, "entries": entries, "fallback": fallback}
    return definition


def replace_reference(document, old, new):
    if isinstance(document, dict):
        return {key: replace_reference(value, old, new) for key, value in document.items()}
    if isinstance(document, list):
        return [replace_reference(value, old, new) for value in document]
    return new if document == old else document


def build_item_atlas(assets, reference_models, vanilla_files):
    # Scan model declarations, not every PNG/font/GUI or all vanilla entity skins.
    # Keep original explicit sprite aliases too. Vanilla's own item directory and
    # trim permutations are merged by Minecraft from the lower pack stack.
    sprites = {}
    blocks = load(assets.get("assets/minecraft/atlases/blocks.json", b'{"sources":[]}'))
    for entry in blocks["sources"]:
        if entry.get("type", "").removeprefix("minecraft:") == "single":
            physical = location(entry["resource"])
            sprite = location(entry.get("sprite", physical))
            path = resource(physical, "textures", ".png")
            if path in assets or path in vanilla_files:
                if sprite in sprites and sprites[sprite] != physical:
                    raise ValueError(f"Conflicting atlas sprite alias: {sprite}")
                sprites[sprite] = physical
    for name, data in {**reference_models, **assets}.items():
        if "/models/" not in name or not name.endswith(".json"):
            continue
        document = load(data)
        for value in document.get("textures", {}).values():
            if not isinstance(value, str) or value.startswith("#"):
                continue
            sprite = location(value)
            path = resource(sprite, "textures", ".png")
            if path in assets or path in vanilla_files:
                sprites.setdefault(sprite, sprite)
    return {"sources": [{"type": "minecraft:single", "resource": physical, "sprite": sprite}
                        for sprite, physical in sorted(sprites.items())]}


def convert(assets):
    assets = dict(assets)
    version = load((REFERENCE / "version.json").read_bytes())
    if version["id"] != "1.21.11" or (version["resource_pack_version"], version["resource_pack_version_minor"]) != (75, 0):
        raise ValueError("Wrong version-pinned vanilla reference")
    metadata = load(assets["pack.mcmeta"])
    if (type(metadata["pack"].get("pack_format")) is not int or metadata["pack"]["pack_format"] != 15
            or metadata.get("overlays") or metadata.get("filter")):
        raise ValueError("This recovery expects a legacy format-15 pack without overlays/filters")
    if any(re.fullmatch(r"assets/[^/]+/items/.+\.json", name) for name in assets):
        raise ValueError("Existing modern item definitions need review; refusing double conversion")
    report = {"target_client": "1.21.11", "resource_format": [75, 0], "model_path_repair": None,
              "builtin_entity_bases_normalized": [], "definitions": [], "inactive_legacy_override_tables": [],
              "float32_reset_boundary_repairs": [], "existing_artwork_path_aliases": [],
              "minecraft_client_tested": False, "server_files_modified": False,
              "missing_artwork_repaired": False, "custom_armor_equipment_migrated": False,
              "old_emote_shader_behavior_restored": False}
    old_path = "assets/modelengine/models/fx_compassion_circle_blue/.json"
    new_path = resource(FIXED_MODEL, "models", ".json")
    if old_path in assets:
        if new_path in assets and assets[new_path] != assets[old_path]:
            raise ValueError("Conflicting ModelEngine root alias")
        data = assets.pop(old_path)
        assets[new_path] = data
        changed = []
        for name, body in list(assets.items()):
            if "/models/" in name and name.endswith(".json"):
                document = load(body)
                repaired = replace_reference(document, BROKEN_MODEL, FIXED_MODEL)
                if document != repaired:
                    assets[name] = encode(repaired)
                    changed.append(name)
        report["model_path_repair"] = {"from": old_path, "to": new_path,
                                        "payload_sha256": hashlib.sha256(data).hexdigest(), "references_updated": changed}
    # These four real PNGs were incorrectly stored under models/armor/. Their
    # corresponding models AND original block atlas explicitly request the
    # minecraft:models/armor sprite. Alias existing bytes, never synthesize art.
    for part in ("boots", "chestplate", "helmet", "leggings"):
        source = f"assets/flamos/models/armor/flamos_{part}.png"
        destination = f"assets/minecraft/textures/models/armor/flamos_{part}.png"
        model_path = f"assets/flamos/models/custom/armor/flamos_{part}.json"
        if source not in assets or model_path not in assets:
            continue
        sprite = f"minecraft:models/armor/flamos_{part}"
        values = load(assets[model_path]).get("textures", {}).values()
        if not any(isinstance(value, str) and not value.startswith("#") and location(value) == sprite for value in values):
            raise ValueError(f"Unexpected Flamos texture reference: {model_path}")
        if destination in assets and assets[destination] != assets[source]:
            raise ValueError(f"Conflicting artwork path alias: {destination}")
        assets[destination] = assets[source]
        report["existing_artwork_path_aliases"].append({"from": source, "to": destination,
                                                      "sha256": hashlib.sha256(assets[source]).hexdigest()})
    legacy_entity = set()
    tables = {}
    for name, body in list(assets.items()):
        if "/models/" not in name or not name.endswith(".json"):
            continue
        document = load(body)
        if document.get("parent", "").removeprefix("minecraft:") == "builtin/entity":
            if document.get("elements"):
                raise ValueError("builtin/entity model with explicit geometry needs manual conversion")
            ns = name.split("/")[1]
            ref = ns + ":" + name.split("/models/", 1)[1].removesuffix(".json")
            legacy_entity.add(ref)
            document.pop("parent")
            assets[name] = encode(document)
            report["builtin_entity_bases_normalized"].append(name)
        if document.get("overrides"):
            if not name.startswith(MATERIAL_PREFIX) or "/" in name[len(MATERIAL_PREFIX):]:
                ref = name.split("/")[1] + ":" + name.split("/models/", 1)[1].removesuffix(".json")
                owners = [owner for owner, data in assets.items() if owner != name and "/models/" in owner
                          and owner.endswith(".json") and ref in json.dumps(load(data))]
                if owners:
                    raise ValueError(f"Referenced non-root override table needs manual review: {name}")
                report["inactive_legacy_override_tables"].append(name)
                continue
            tables[Path(name).stem] = document["overrides"]
    for material, rows in sorted(tables.items()):
        rows, boundary_repairs = repair_reset_boundaries(material, rows)
        report["float32_reset_boundary_repairs"].extend(boundary_repairs)
        definition = compile_definition(material, rows, vanilla_definition(material), legacy_entity)
        destination = f"assets/minecraft/items/{material}.json"
        assets[destination] = encode(definition)
        report["definitions"].append({"material": material, "path": destination,
                                      "legacy_rows": len(rows), "cmd_ranges": len(definition["model"]["entries"])})
    if not tables:
        raise ValueError("No generated vanilla material override tables were found")
    reference_models = {path.relative_to(REFERENCE).as_posix(): path.read_bytes()
                        for path in (REFERENCE / "assets/minecraft/models").rglob("*.json")}
    vanilla_files = set(load((REFERENCE / "vanilla-file-index.json").read_bytes())["files"])
    atlas_path = "assets/minecraft/atlases/items.json"
    if atlas_path in assets:
        raise ValueError("Existing item atlas needs manual merging")
    atlas = build_item_atlas(assets, reference_models, vanilla_files)
    assets[atlas_path] = encode(atlas)
    report["item_atlas_sprites"] = len(atlas["sources"])
    metadata["pack"].update(pack_format=75, min_format=[75, 0], max_format=[75, 0])
    metadata["pack"].pop("supported_formats", None)
    assets["pack.mcmeta"] = encode(metadata)
    report["limitations"] = [
        "Requires the server protocol bridge to forward numeric CustomModelData as modern float index 0.",
        "Texture/model dependencies missing in the original remain findings, not invented placeholder artwork.",
        "Legacy colored worn armor needs compatible server equipment components; this client-only pack does not supply them.",
        "Text/leash shader effects are disabled; old player/emote distortion and animated/emissive armor are not restored.",
        "Atlas/GPU limits and actual client rendering still require a real 1.21.11 test.",
        "This recovery is separate from the eventual server-and-client 26.3 migration.",
    ]
    return assets, report


def recover_pack(source, output):
    source, output = Path(source), Path(output)
    receipt = output.with_name(output.name + ".report.json")
    if source.resolve() in (output.resolve(), receipt.resolve()):
        raise ValueError("Do not overwrite the original pack")
    if any(path.exists() or path.is_symlink() for path in (output, receipt)):
        raise ValueError("Choose new output/receipt paths")
    if source.stat().st_size > MAX_ZIP:
        raise ValueError("Input exceeds the pack size limit")
    before = sha_file(source)
    with zipfile.ZipFile(source) as archive:
        entries, _, _, removed, _ = inspect_archive(archive)
        original = {entry.filename: archive.read(entry) for entry in entries}
        comment = archive.comment
    assets = {name: data for name, data in original.items() if name not in removed}
    assets, report = convert(assets)
    report.update(input={"path": str(source), **before}, removed_shader_overrides=removed)
    report["removed_entries"] = sorted(set(original) - set(assets))
    report["added_entries"] = sorted(set(assets) - set(original))
    report["modified_entries"] = sorted(name for name in original.keys() & assets.keys() if original[name] != assets[name])
    report["unchanged_entries"] = sum(assets.get(name) == data for name, data in original.items())
    pngs = [name for name in original if name.endswith(".png")]
    report["all_original_png_bytes_preserved"] = all(assets.get(name) == original[name] for name in pngs)
    report["png_count"] = len(pngs)
    if not report["all_original_png_bytes_preserved"]:
        raise ValueError("Unexpected artwork mutation")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".client-recovery-", dir=output.parent) as temporary:
        temporary = Path(temporary)
        staged = temporary / "pack.zip"
        with zipfile.ZipFile(staged, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            archive.comment = comment
            for name, data in sorted(assets.items()):
                entry = zipfile.ZipInfo(name, date_time=(2026, 12, 3, 0, 0, 0))
                entry.compress_type = zipfile.ZIP_DEFLATED
                entry.external_attr = (0o40755 if name.endswith("/") else 0o100644) << 16
                archive.writestr(entry, data)
        if staged.stat().st_size > MAX_ZIP:
            raise ValueError("Output exceeds the pack size limit")
        with zipfile.ZipFile(staged) as archive:
            if set(archive.namelist()) != set(assets) or any(archive.read(name) != data for name, data in assets.items()):
                raise ValueError("ZIP member verification failed")
        if sha_file(source) != before:
            raise ValueError("Input changed during conversion")
        report.update(output={"path": str(output), **sha_file(staged)}, zip_crc_checked=True,
                      preserved_member_bytes_verified=True)
        staged_report = temporary / "report.json"
        staged_report.write_bytes(encode(report))
        publish_new(staged, output)
        try:
            publish_new(staged_report, receipt)
        except BaseException:
            output.unlink(missing_ok=True)
            raise
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = recover_pack(args.input, args.output)
    except (OSError, ValueError, KeyError, TypeError, OverflowError, zipfile.BadZipFile) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {args.output}: {len(report['definitions'])} material definitions, {report['item_atlas_sprites']} item sprites.")
    print(f"Preserved all {report['png_count']} PNGs; SHA256 {report['output']['sha256']}.")
    print("Client-only recovery. Missing artwork/worn armor/emote behavior and real client acceptance are NOT certified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
