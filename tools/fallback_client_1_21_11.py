#!/usr/bin/env python3
"""Create an explicitly opted-in temporary vanilla fallback, without deploying it.

Input: the format-75.0 CLIENT-RECOVERY ZIP, NOT an old /iazip or SERVER-FILES ZIP.
Only item-model leaves with demonstrated missing model/texture/slot dependencies
are replaced with the pinned vanilla graph for that same material. Keep every
CMD threshold, healthy sibling/state, model/PNG/font/sound and the input itself.
This is a deliberate loss of custom appearance, NOT restoration of artwork.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import copy, deepcopy
import csv
import io
from pathlib import Path
import re
import sys
import tempfile
import zipfile

from audit_client_1_21_11 import (ClientAuditor, atlas_registry, audit_pack,
                                 graph_problems, read_pack, reference_data)
from hotfix_client_shaders import MAX_ZIP, TARGETS, VANILLA_IMPORTS, publish_new, sha_file
from recover_client_1_21_11 import encode, load, location, vanilla_definition

FALLBACK_CODES = frozenset({"missing_model", "missing_texture", "unresolved_texture_variable"})
PACK_LABEL = "ItemsAdder | TEMPORARY VANILLA FALLBACK | Java 1.21.11\nMissing custom models use vanilla; artwork is NOT restored."
ITEM_PATH = re.compile(r"assets/minecraft/items/([a-z0-9_]+)\.json\Z")


def checker_for(assets):
    index, models, atlases = reference_data()
    available = set(assets) | set(index["files"])
    documents = [atlases["items"]]
    if "assets/minecraft/atlases/items.json" in assets:
        documents.append(load(assets["assets/minecraft/atlases/items.json"]))
    return ClientAuditor(assets, index["files"], models, atlas_registry(documents, available))


def require_supported(problems):
    unsupported = {code for code, _ in problems} - FALLBACK_CODES
    if unsupported:
        raise ValueError("Fallback cannot conceal an incomplete/invalid audit: " + ", ".join(sorted(unsupported)))


def replace_broken_leaves(node, checker, vanilla_graph, pointer="/model", depth=0):
    """Keep control flow and healthy leaves exactly; never descend into a replacement.

    The replacement vanilla graph must have been checked in the effective pack,
    because the input may override even vanilla model or texture paths.
    """
    if depth > 48 or not isinstance(node, dict):
        raise ValueError("Malformed or excessively nested item graph")
    result = deepcopy(node)
    kind = node["type"].removeprefix("minecraft:")
    replacements = []
    if kind in ("model", "special"):
        model = node["model"] if kind == "model" else node["base"]
        problems = checker.model(model)["problems"]
        require_supported(problems)
        if problems:
            if graph_problems(checker, vanilla_graph):
                raise ValueError("Vanilla fallback itself has unresolved dependencies in this pack")
            result = deepcopy(vanilla_graph)
            replacements.append({"json_pointer": pointer, "original_model": location(model),
                                 "original_node": deepcopy(node),
                                 "reasons": [{"code": code, "resource": resource} for code, resource in sorted(problems)]})
    elif kind == "condition":
        for field in ("on_false", "on_true"):
            result[field], changes = replace_broken_leaves(node[field], checker, vanilla_graph, pointer + "/" + field, depth + 1)
            replacements.extend(changes)
    elif kind in ("range_dispatch", "select"):
        field = "entries" if kind == "range_dispatch" else "cases"
        for number, entry in enumerate(node[field]):
            result[field][number]["model"], changes = replace_broken_leaves(
                entry["model"], checker, vanilla_graph, f"{pointer}/{field}/{number}/model", depth + 1)
            replacements.extend(changes)
        if "fallback" in node:
            result["fallback"], changes = replace_broken_leaves(node["fallback"], checker, vanilla_graph, pointer + "/fallback", depth + 1)
            replacements.extend(changes)
    elif kind == "composite":
        for number, child in enumerate(node["models"]):
            result["models"][number], changes = replace_broken_leaves(child, checker, vanilla_graph, f"{pointer}/models/{number}", depth + 1)
            replacements.extend(changes)
    elif kind not in ("empty", "bundle/selected_item"):
        raise ValueError(f"Item graph type needs manual review: {kind}")
    return result, replacements


def prepare_fallback(assets):
    """Pure in-memory plan; independent audit of the written ZIP follows publication staging."""
    metadata = load(assets["pack.mcmeta"])
    pack = metadata["pack"]
    if (type(pack.get("pack_format")) is not int or pack["pack_format"] != 75
            or pack.get("min_format") != [75, 0] or pack.get("max_format") != [75, 0]
            or metadata.get("overlays") or metadata.get("filter")):
        raise ValueError("Use the format-75.0 root-only CLIENT-RECOVERY ZIP")
    if set(assets) & (TARGETS | VANILLA_IMPORTS):
        raise ValueError("Text/leash shader fallback is obstructed; recover shaders first")
    checker = checker_for(assets)
    result = dict(assets)
    changed_ranges, definition_paths, total_ranges = [], [], 0
    for path in sorted(assets):
        if not re.fullmatch(r"assets/[^/]+/items/.+\.json", path):
            continue
        match = ITEM_PATH.fullmatch(path)
        if not match:
            raise ValueError(f"Only the recovered vanilla material tables are in scope: {path}")
        material = match[1]
        definition_paths.append(path)
        document = load(assets[path])
        root = document["model"]
        if (root.get("type") != "minecraft:range_dispatch"
                or root.get("property") != "minecraft:custom_model_data" or root.get("index") != 0
                or root.get("scale", 1) != 1):
            raise ValueError(f"Expected an unscaled CMD float-index-0 root: {path}")
        problems = graph_problems(checker, root)
        require_supported(problems)
        if graph_problems(checker, root["fallback"]):
            raise ValueError(f"Ordinary no-CMD fallback is damaged; manual review required: {path}")
        vanilla = vanilla_definition(material)["model"]
        if graph_problems(checker, vanilla):
            raise ValueError(f"Pinned vanilla material has unresolved effective dependencies: {material}")
        replaced = deepcopy(document)
        changes_for_material = []
        for number, entry in enumerate(root["entries"]):
            next_threshold = root["entries"][number + 1]["threshold"] if number + 1 < len(root["entries"]) else None
            new_node, changes = replace_broken_leaves(entry["model"], checker, vanilla, f"/model/entries/{number}/model")
            if changes:
                replaced["model"]["entries"][number]["model"] = new_node
                changes_for_material.append({"material": f"minecraft:{material}", "definition_path": path,
                                             "cmd_threshold": entry["threshold"], "next_threshold_exclusive": next_threshold,
                                             "replacement_definition": f"minecraft:{material}",
                                             "replacement_policy": "Full pinned vanilla material graph; only broken leaves substituted",
                                             "replaced_leaves": changes})
        total_ranges += len(root["entries"])
        if changes_for_material:
            # Do not reserialize healthy definitions or alter dispatch thresholds/control fields.
            result[path] = encode(replaced)
            changed_ranges.extend(changes_for_material)
    if not definition_paths or not changed_ranges:
        raise ValueError("No broken reachable item leaves found; no fallback ZIP written (possibly already applied)")
    original_description = deepcopy(pack.get("description"))
    metadata["pack"]["description"] = PACK_LABEL
    result["pack.mcmeta"] = encode(metadata)
    after = checker_for(result)
    for path in definition_paths:
        if graph_problems(after, load(result[path])["model"]):
            raise ValueError(f"Unresolved reachable dependency after substitution: {path}")
    changed = sorted(path for path in assets if assets[path] != result[path])
    if set(result) != set(assets) or any(path != "pack.mcmeta" and not ITEM_PATH.fullmatch(path) for path in changed):
        raise ValueError("Unexpected member/model/artwork mutation")
    return result, {
        "operation": "explicit_temporary_vanilla_fallback_for_broken_item_leaves",
        "target_client": "1.21.11", "resource_format": [75, 0],
        "custom_appearance_restored": False, "minecraft_client_tested": False,
        "all_textures_verified_loaded": False, "live_server_modified": False, "hosting_updated": False,
        "pack_description_before": original_description, "pack_description_after": PACK_LABEL,
        "modified_entries": changed, "added_entries": [], "removed_entries": [],
        "unchanged_entries": len(assets) - len(changed),
        "all_non_definition_asset_bytes_preserved": True,
        "all_png_font_sound_model_and_atlas_bytes_preserved": True,
        "cmd_thresholds_preserved": True, "healthy_subgraphs_preserved": True,
        "summary": {
            "material_definitions": len(definition_paths), "cmd_ranges": total_ranges,
            "substituted_cmd_ranges": len(changed_ranges), "untouched_cmd_ranges": total_ranges - len(changed_ranges),
            "replaced_leaf_occurrences": sum(len(entry["replaced_leaves"]) for entry in changed_ranges),
            "substituted_ranges_by_material": dict(sorted(Counter(entry["material"] for entry in changed_ranges).items())),
        },
        "substitutions": changed_ranges,
        "limitations": [
            "Explicit temporary appearance downgrade, not restored custom artwork. Skills/effects using a broken model can now look like the underlying vanilla item.",
            "Only modern CMD item graphs are redirected. Unused damaged model files and legacy override references remain intact for future restoration.",
            "All input PNG/model/font/sound/atlas files are unchanged. This does not reduce atlas/GPU memory pressure or port worn armor/emote shaders.",
            "Server protocol translation must still supply numeric CustomModelData as float index 0. Server item IDs, behavior and storage are not edited.",
            "No Minecraft/GPU, live download or deployment test. Use a clean vanilla 1.21.11 client before hosting these exact bytes.",
            "This is separate from the standing server-and-client 26.3 migration. A subsequent /iazip requires recovery then fallback on the new build.",
        ],
    }


def substitutions_csv(report):
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["material", "cmd_threshold", "next_threshold_exclusive", "original_model", "vanilla_replacement_definition",
                     "problem_codes", "resources", "json_pointer"])
    for entry in report["substitutions"]:
        for leaf in entry["replaced_leaves"]:
            writer.writerow([entry["material"], entry["cmd_threshold"], entry["next_threshold_exclusive"], leaf["original_model"],
                             entry["replacement_definition"], "; ".join(sorted({reason["code"] for reason in leaf["reasons"]})),
                             "; ".join(sorted({reason["resource"] for reason in leaf["reasons"]})), leaf["json_pointer"]])
    return output.getvalue().encode("utf-8-sig")


def output_paths(output):
    output = Path(output)
    return {"zip": output, **{kind: output.with_name(output.name + suffix) for kind, suffix in (
        ("receipt", ".report.json"), ("audit", ".audit.json"), ("changes", ".changes.csv"),
        ("sha256", ".sha256"), ("sha1", ".sha1"))}}


def create_fallback(source, output, *, accept_vanilla_fallback=False):
    if accept_vanilla_fallback is not True:
        raise ValueError("Custom appearance changes: explicitly accept temporary vanilla fallback first")
    source, output = Path(source), Path(output)
    destinations = output_paths(output)
    if output.suffix.lower() != ".zip":
        raise ValueError("Output must be a new .zip file")
    if any(path.resolve() == source.resolve() for path in destinations.values()):
        raise ValueError("Never overwrite the input recovery pack")
    if any(path.exists() or path.is_symlink() for path in destinations.values()):
        raise ValueError("Choose new output/sidecar paths; existing files are never overwritten")
    if not source.is_file() or source.stat().st_size > MAX_ZIP:
        raise ValueError("Input must be a regular pack file within the ZIP size limit")
    before = sha_file(source)
    original = read_pack(source)
    before_audit = audit_pack(source)
    require_supported({(issue["code"], issue["resource"]) for issue in before_audit["findings"]})
    assets, report = prepare_fallback(original)
    report["explicit_vanilla_fallback_accepted"] = True
    report["input"] = {"path": str(source), "bytes": source.stat().st_size, **before}
    report["input_audit_summary"] = before_audit["summary"]
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".vanilla-fallback-", dir=output.parent) as temporary:
        temporary = Path(temporary)
        staged = {name: temporary / path.name for name, path in destinations.items()}
        with zipfile.ZipFile(source) as reader, zipfile.ZipFile(staged["zip"], "w") as writer:
            writer.comment = reader.comment
            for entry in reader.infolist():
                body = assets[entry.filename] if not entry.is_dir() else b""
                writer.writestr(copy(entry), body, compress_type=entry.compress_type, compresslevel=9)
        if staged["zip"].stat().st_size > MAX_ZIP:
            raise ValueError("Output exceeds the pack ZIP size limit")
        verified = read_pack(staged["zip"])
        if verified != assets:
            raise ValueError("Written ZIP bytes differ from the independently verified member plan")
        after_audit = audit_pack(staged["zip"])
        if (after_audit["summary"]["cmd_ranges"] != report["summary"]["cmd_ranges"]
                or after_audit["summary"]["modern_material_definitions"] != report["summary"]["material_definitions"]
                or after_audit["summary"]["cmd_ranges_with_findings"]
                or after_audit["summary"]["material_definitions_with_findings"]
                or after_audit["summary"]["invalid_png_or_animation"]
                or any(entry["fallback_problems"] for entry in after_audit["materials"])):
            raise ValueError("Written ZIP still has active item dependency failures or changed dispatch coverage")
        require_supported({(issue["code"], issue["resource"]) for issue in after_audit["findings"]})
        if sha_file(source) != before:
            raise ValueError("Input changed during fallback; copy a finished recovery build first")
        hashes = sha_file(staged["zip"])
        report["output"] = {"path": str(output), "bytes": staged["zip"].stat().st_size, **hashes}
        report["output_audit_summary"] = after_audit["summary"]
        report["active_item_dependencies"] = "STATIC_PASS_WITH_EXPLICIT_VANILLA_SUBSTITUTIONS"
        # Do not convert an inventory FAIL to a global PASS merely by disconnecting broken models.
        report["all_assets_inventory_result"] = after_audit["result"]
        report["original_recovery_unchanged"] = True
        report["zip_crc_and_preserved_member_bytes_verified"] = True
        after_audit["input"]["path"] = str(output)
        after_audit["temporary_vanilla_fallback"] = True
        staged["receipt"].write_bytes(encode(report))
        staged["audit"].write_bytes(encode(after_audit))
        staged["changes"].write_bytes(substitutions_csv(report))
        for kind in ("sha1", "sha256"):
            staged[kind].write_text(hashes[kind] + "  " + output.name + "\n", encoding="utf-8")
        created = []
        try:
            for kind, destination in destinations.items():
                publish_new(staged[kind], destination)
                created.append(destination)
        except BaseException:
            for path in created:
                path.unlink(missing_ok=True)
            raise
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Already converted CLIENT-RECOVERY 1.21.11 ZIP")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--accept-vanilla-fallback", action="store_true", help="Acknowledge custom appearance will be lost on broken model branches")
    args = parser.parse_args(argv)
    try:
        report = create_fallback(args.input, args.output, accept_vanilla_fallback=args.accept_vanilla_fallback)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError, zipfile.BadZipFile) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {args.output}: {report['summary']['substituted_cmd_ranges']} CMD ranges use explicit vanilla fallback.")
    print(f"Active item dependency findings: {report['output_audit_summary']['cmd_ranges_with_findings']}; original artwork retained, not restored.")
    print(f"All-assets inventory: {report['all_assets_inventory_result']} ({report['output_audit_summary']['unique_findings']} remaining findings).")
    print(f"SHA256 {report['output']['sha256']}. Not deployed; Minecraft/GPU/hosting NOT tested.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
