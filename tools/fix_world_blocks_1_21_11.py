#!/usr/bin/env python3
"""Repair the proven incomplete vanilla blockstates in the 1.21.11 fallback ZIP.

Audit all combinations of the six overridden block families, including weighted
models, multipart conditions, inherited model textures and the BLOCK atlas.
Replace only five byte-pinned legacy mappings that have coverage holes; fire is
already complete and remains unchanged. Never alter a world, server or item ID.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import copy
import hashlib
import itertools
import json
from pathlib import Path
import sys
import tempfile
import zipfile

from audit_client_1_21_11 import (ASSET_COMMIT, ClientAuditor, atlas_registry,
                                 audit_pack, read_pack, reference_data)
from hotfix_client_shaders import MAX_ZIP, publish_new, sha_file
from recover_client_1_21_11 import encode, load, location

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "profiles/client-1.21.11/world-reference"
SUMMARY_COMMIT = "c976eb3b2cfcb9f205171527dec46b266afa3ac9"
BLOCKS = ("brown_mushroom_block", "chorus_plant", "fire", "mushroom_stem", "note_block", "red_mushroom_block")
FIX_BLOCKS = tuple(name for name in BLOCKS if name != "fire")
LABEL = "ItemsAdder | VANILLA FALLBACK + WORLD FIX | Java 1.21.11\nMissing custom items use vanilla; world blockstate coverage repaired."


def block_path(name):
    return f"assets/minecraft/blockstates/{name}.json"


def load_reference():
    manifest = load((REFERENCE / "sources.json").read_bytes())
    if manifest["asset_commit"] != ASSET_COMMIT or manifest["summary_commit"] != SUMMARY_COMMIT:
        raise ValueError("Wrong version-pinned world reference")
    for name, record in manifest["files"].items():
        body = (REFERENCE / name).read_bytes()
        if hashlib.sha256(body).hexdigest() != record["sha256"]:
            raise ValueError(f"Reference bytes differ from provenance manifest: {name}")
        if "git_blob" in record:
            blob = hashlib.sha1(b"blob " + str(len(body)).encode() + b"\0" + body).hexdigest()
            if blob != record["git_blob"]:
                raise ValueError(f"Vanilla reference blob mismatch: {name}")
    properties = load((REFERENCE / "block-properties.json").read_bytes())
    if properties["version"] != "1.21.11" or set(properties["blocks"]) != set(BLOCKS):
        raise ValueError("Missing/incorrect block property domains")
    return manifest, {name: value[0] for name, value in properties["blocks"].items()}


def all_states(domains):
    keys = sorted(domains)
    size = 1
    for name in keys:
        values = domains[name]
        if not values or len(values) != len(set(values)) or any(not isinstance(value, str) for value in values):
            raise ValueError("Invalid property domain")
        size *= len(values)
    if size > 10000:
        raise ValueError("State space exceeds the bounded audit scope")
    return [dict(zip(keys, values)) for values in itertools.product(*(domains[name] for name in keys))]


def atom_matches(name, value, state, domains, *, alternatives=True):
    if name not in domains or not isinstance(value, str):
        raise ValueError(f"Unknown block property or non-string selector: {name}")
    allowed = value.split("|") if alternatives else [value]
    if not allowed or any(part not in domains[name] for part in allowed):
        raise ValueError(f"Value outside the pinned domain: {name}={value}")
    return state[name] in allowed


def condition_matches(condition, state, domains, depth=0):
    if not isinstance(condition, dict) or depth > 32:
        raise ValueError("Invalid/deep multipart condition")
    logical = set(condition) & {"OR", "AND"}
    if logical:
        if len(logical) != 1 or len(condition) != 1:
            raise ValueError("Mixed logical multipart condition needs manual review")
        kind = next(iter(logical))
        children = condition[kind]
        if not isinstance(children, list) or not children:
            raise ValueError("Logical conditions need nonempty arrays")
        # Evaluate every branch, even if a previous one already determines the
        # boolean result: invalid properties must not hide behind short-circuiting.
        results = [condition_matches(child, state, domains, depth + 1) for child in children]
        return any(results) if kind == "OR" else all(results)
    return all([atom_matches(name, value, state, domains) for name, value in condition.items()])


def variant_matches(selector, state, domains):
    if not isinstance(selector, str):
        raise ValueError("Variant selector must be a string")
    if selector == "":
        return True
    pairs = [part.split("=") for part in selector.split(",")]
    if any(len(pair) != 2 for pair in pairs) or len({pair[0] for pair in pairs}) != len(pairs):
        raise ValueError("Malformed/duplicate property in variant selector")
    return all([atom_matches(name, value, state, domains, alternatives=False) for name, value in pairs])


def application_models(application):
    alternatives = application if isinstance(application, list) else [application]
    if not alternatives:
        raise ValueError("Empty weighted model application")
    result = []
    for node in alternatives:
        if not isinstance(node, dict) or set(node) - {"model", "x", "y", "uvlock", "weight"}:
            raise ValueError("Unsupported block model application")
        for rotation in ("x", "y"):
            if rotation in node and (type(node[rotation]) is not int or node[rotation] not in (0, 90, 180, 270)):
                raise ValueError("Unsupported block model rotation")
        if "uvlock" in node and type(node["uvlock"]) is not bool:
            raise ValueError("uvlock must be boolean")
        if type(node.get("weight", 1)) is not int or node.get("weight", 1) <= 0:
            raise ValueError("Model weight must be a positive integer")
        result.append(location(node["model"]))
    return result


def state_models(document, state, domains):
    """Return every possible selected model, never just the first weighted choice."""
    if not isinstance(document, dict) or set(document) not in ({"variants"}, {"multipart"}):
        raise ValueError("Expected exactly variants or multipart in blockstate definition")
    models, matches = [], 0
    if "variants" in document:
        if not isinstance(document["variants"], dict):
            raise ValueError("variants must be an object")
        for selector, application in document["variants"].items():
            refs = application_models(application)
            if variant_matches(selector, state, domains):
                matches += 1
                models.extend(refs)
        return models, matches > 1
    if not isinstance(document["multipart"], list):
        raise ValueError("multipart must be an array")
    for part in document["multipart"]:
        if not isinstance(part, dict) or set(part) - {"when", "apply"}:
            raise ValueError("Unsupported multipart record")
        refs = application_models(part["apply"])
        if condition_matches(part.get("when", {}), state, domains):
            models.extend(refs)
    return models, False  # Multiple multipart records are expected, not ambiguous.


class BlockAuditor(ClientAuditor):
    def issue(self, code, resource, owner, detail="", used_by=None):
        if code == "missing_item_atlas_sprite":
            code = "missing_block_atlas_sprite"
        return super().issue(code, resource, owner, detail, used_by)


def audit_world_assets(assets):
    manifest, domains_by_block = load_reference()
    actual = {name for name in assets if name.startswith("assets/") and "/blockstates/" in name and name.endswith(".json")}
    expected = {block_path(name) for name in BLOCKS}
    if actual - expected:
        raise ValueError("Unexpected custom blockstate family; do not claim full override coverage")
    index, models, atlases = reference_data()
    models.update({path.relative_to(REFERENCE).as_posix(): path.read_bytes()
                   for path in (REFERENCE / "assets/minecraft/models").rglob("*.json")})
    documents = [atlases["blocks"]]
    if "assets/minecraft/atlases/blocks.json" in assets:
        documents.append(load(assets["assets/minecraft/atlases/blocks.json"]))
    sprites = atlas_registry(documents, set(assets) | set(index["files"]))
    checker = BlockAuditor(assets, index["files"], models, sprites)
    rows, findings = [], {}
    for block in BLOCKS:
        path = block_path(block)
        document = load(assets.get(path, (REFERENCE / path).read_bytes()))
        states = all_states(domains_by_block[block])
        failures = {"unmapped": [], "ambiguous": [], "dependency": []}
        references = set()
        for state in states:
            selected, ambiguous = state_models(document, state, domains_by_block[block])
            if not selected:
                failures["unmapped"].append(state)
            if ambiguous:
                failures["ambiguous"].append(state)
            problems = set()
            for model in set(selected):
                references.add(model)
                problems.update(checker.model(model)["problems"])
            if problems:
                failures["dependency"].append(state)
                for code, resource in problems:
                    entry = findings.setdefault((code, resource), {"code": code, "resource": resource, "blocks": set()})
                    entry["blocks"].add(block)
        rows.append({"block": "minecraft:" + block, "path": path,
                     "definition_source": "pack_override" if path in assets else "pinned_vanilla",
                     "state_count": len(states), "unmapped_states": len(failures["unmapped"]),
                     "ambiguous_states": len(failures["ambiguous"]), "states_with_dependency_findings": len(failures["dependency"]),
                     "failure_examples": {kind: values[:8] for kind, values in failures.items() if values},
                     "root_models_checked": sorted(references)})
    totals = {key: sum(row[key] for row in rows) for key in ("state_count", "unmapped_states", "ambiguous_states", "states_with_dependency_findings")}
    fail = any(totals[key] for key in totals if key != "state_count")
    return {"result": "FAIL" if fail else "STATIC_BLOCKSTATE_DEPENDENCIES_PASS", "target_client": "1.21.11",
            "asset_commit": ASSET_COMMIT, "property_summary_commit": SUMMARY_COMMIT,
            "summary": {"block_families": len(rows), **totals, "vanilla_model_bodies_read": len(checker.vanilla_models_read)},
            "blocks": rows,
            "findings": [{**value, "blocks": sorted(value["blocks"])} for _, value in sorted(findings.items())],
            "minecraft_client_tested": False, "all_world_rendering_certified": False,
            "limits": ["All combinations of the six pack-overridden vanilla block families only; not every Minecraft block/entity.",
                       "Every weighted/multipart model is resolved through parent textures and the block atlas; no actual GPU, world or renderer execution.",
                       "This audit is separate from the modern item CMD graph audit. A loaded resource pack is not proof that all blockstates render."]}


def plan_world_fix(assets):
    manifest, _ = load_reference()
    metadata = load(assets["pack.mcmeta"])
    if (metadata["pack"].get("pack_format") != 75 or metadata["pack"].get("min_format") != [75, 0]
            or metadata["pack"].get("max_format") != [75, 0] or metadata.get("filter") or metadata.get("overlays")):
        raise ValueError("Expected the root-only 1.21.11 fallback pack")
    # An unknown mapping might contain real custom blocks. Do not erase it by
    # selecting vanilla solely because its filename happens to match a target.
    for block in FIX_BLOCKS:
        path = block_path(block)
        expected = manifest["files"]["legacy-input/" + path]["sha256"]
        if path not in assets or hashlib.sha256(assets[path]).hexdigest() != expected:
            raise ValueError(f"Blockstate differs from reviewed legacy input (possibly custom/already fixed): {path}")
    before = audit_world_assets(assets)
    broken = {row["block"].removeprefix("minecraft:") for row in before["blocks"] if row["unmapped_states"]}
    if broken != set(FIX_BLOCKS):
        raise ValueError("Actual coverage failures differ from the reviewed five-family fix")
    result = dict(assets)
    for block in FIX_BLOCKS:
        result[block_path(block)] = (REFERENCE / block_path(block)).read_bytes()
    old_description = metadata["pack"].get("description")
    metadata["pack"]["description"] = LABEL
    result["pack.mcmeta"] = encode(metadata)
    after = audit_world_assets(result)
    if after["result"] != "STATIC_BLOCKSTATE_DEPENDENCIES_PASS":
        raise ValueError("World blockstates still fail coverage/dependency/atlas checks")
    modified = sorted(name for name in assets if assets[name] != result[name])
    if set(assets) != set(result) or set(modified) != {block_path(block) for block in FIX_BLOCKS} | {"pack.mcmeta"}:
        raise ValueError("Unexpected asset mutation outside reviewed blockstates and label")
    return result, {"operation": "restore_five_pinned_vanilla_blockstate_definitions", "target_client": "1.21.11",
                    "resource_format": [75, 0], "modified_entries": modified, "added_entries": [], "removed_entries": [],
                    "unchanged_entries": len(assets) - len(modified), "pack_description_before": old_description,
                    "pack_description_after": LABEL, "block_audit_before": before, "block_audit_after": after,
                    "all_item_definitions_cmd_models_png_fonts_sounds_atlases_preserved": True,
                    "fire_blockstate_preserved": True, "world_files_modified": False, "server_modified": False,
                    "hosting_updated": False, "minecraft_client_tested": False,
                    "limitations": ["The user reported successful pack reload but missing world rendering; the exact screenshot block ID is not confirmed by F3/logs.",
                                    "Restores vanilla shapes/faces for five reviewed vanilla-only mappings, not arbitrary custom-block artwork.",
                                    "Existing deliberate COAL/other item fallbacks remain; custom armor/emote effects and atlas memory pressure are unchanged.",
                                    "No Minecraft/GPU or live download test was performed here. Recheck the same affected location with this exact ZIP.",
                                    "This 1.21.11 client recovery does not complete the standing server-and-client 26.3 migration."]}


def output_paths(output):
    output = Path(output)
    return {"zip": output, **{kind: output.with_name(output.name + suffix) for kind, suffix in (
        ("receipt", ".report.json"), ("items", ".items-audit.json"), ("sha256", ".sha256"), ("sha1", ".sha1"))}}


def fix_world_pack(source, output):
    source, output = Path(source), Path(output)
    destinations = output_paths(output)
    if output.suffix.lower() != ".zip":
        raise ValueError("Output must be a new .zip file")
    if any(path.resolve() == source.resolve() or path.exists() or path.is_symlink() for path in destinations.values()):
        raise ValueError("Input/output must differ; existing output or sidecar files are never overwritten")
    if not source.is_file() or source.stat().st_size > MAX_ZIP:
        raise ValueError("Input must be a bounded regular pack ZIP")
    hashes = sha_file(source)
    original = read_pack(source)
    items_before = audit_pack(source)
    if items_before["summary"]["material_definitions_with_findings"]:
        raise ValueError("Apply the chosen item fallback before the world fix")
    assets, report = plan_world_fix(original)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".world-block-fix-", dir=output.parent) as temporary:
        temporary = Path(temporary)
        staged = {kind: temporary / path.name for kind, path in destinations.items()}
        with zipfile.ZipFile(source) as reader, zipfile.ZipFile(staged["zip"], "w") as writer:
            writer.comment = reader.comment
            for entry in reader.infolist():
                writer.writestr(copy(entry), b"" if entry.is_dir() else assets[entry.filename],
                                compress_type=entry.compress_type, compresslevel=9)
        if staged["zip"].stat().st_size > MAX_ZIP or read_pack(staged["zip"]) != assets:
            raise ValueError("Written ZIP differs from the bounded preserved-member plan")
        actual_world_audit = audit_world_assets(read_pack(staged["zip"]))
        if actual_world_audit != report["block_audit_after"]:
            raise ValueError("Written ZIP blockstate audit differs from the plan")
        items_after = audit_pack(staged["zip"])
        if (items_before["summary"] != items_after["summary"] or items_before["materials"] != items_after["materials"]
                or items_before["cmd_ranges"] != items_after["cmd_ranges"] or items_before["findings"] != items_after["findings"]):
            raise ValueError("World fix unexpectedly changed item dependency coverage/inventory")
        if sha_file(source) != hashes:
            raise ValueError("Input changed while writing the world fix")
        report["input"] = {"path": str(source), "bytes": source.stat().st_size, **hashes}
        report["output"] = {"path": str(output), "bytes": staged["zip"].stat().st_size, **sha_file(staged["zip"])}
        report["item_audit_summary_preserved"] = items_after["summary"]
        report["crc_and_member_bytes_verified"] = True
        report["input_bytes_unchanged"] = True
        items_after["input"]["path"] = str(output)
        items_after["temporary_vanilla_fallback"] = True
        items_after["world_blockstate_fix_applied"] = True
        staged["receipt"].write_bytes(encode(report))
        staged["items"].write_bytes(encode(items_after))
        for kind in ("sha256", "sha1"):
            staged[kind].write_text(report["output"][kind] + "  " + output.name + "\n", encoding="utf-8")
        created = []
        try:
            for kind, path in destinations.items():
                publish_new(staged[kind], path)
                created.append(path)
        except BaseException:
            for path in created:
                path.unlink(missing_ok=True)
            raise
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = fix_world_pack(args.input, args.output)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError, zipfile.BadZipFile) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {args.output}; five vanilla blockstate mappings repaired, fire and all item data preserved.")
    print("Before:", json.dumps(report["block_audit_before"]["summary"]))
    print("After:", json.dumps(report["block_audit_after"]["summary"]))
    print("SHA256", report["output"]["sha256"])
    print("Static checks only; no world/server changes, hosting update or Minecraft/GPU test.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
