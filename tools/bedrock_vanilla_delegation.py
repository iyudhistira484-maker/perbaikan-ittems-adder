#!/usr/bin/env python3
"""Prove when TEST5 custom-item rows can safely fall back to vanilla Geyser items.

This is deliberately a static, source-pinned analysis. It omits only exact
legacy custom-model-data rows only when the complete Java item-model graph is
native for that item and every mapping row for the Java item can be removed
without a lower-bound predicate leaking across the CMD range. The 12
leather-armor rows that add an ``equippable`` component and the potion-content
tint rows are held, as are rows for item graphs with authored custom outcomes.
Geyser loading and Bedrock rendering still require live acceptance.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Callable, Iterable

from bedrock_target import encode

EXPECTED_SOURCE_CONTEXTS = 75
EXPECTED_SOURCE_MAPPING_ROWS = 178
EXPECTED_DELEGATED_CONTEXTS = 1
EXPECTED_HELD_CONTEXTS = 74
EXPECTED_SAFE_MAPPING_ROWS = 3
EXPECTED_HELD_MAPPING_ROWS = 175
ALLOWED_PENDING_REASONS = {
    "PENDING_GENERATED_LAYER_EXTRUSION_AND_GUI_ADAPTER",
    "PENDING_VANILLA_REFERENCE_MODEL",
}
TRIM_MATERIALS = {
    "quartz", "iron", "netherite", "redstone", "copper", "gold",
    "emerald", "diamond", "lapis", "amethyst", "resin",
}
LEATHER_ITEMS = {
    "minecraft:leather_helmet",
    "minecraft:leather_chestplate",
    "minecraft:leather_leggings",
    "minecraft:leather_boots",
}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _model_member(model: str) -> str:
    if not isinstance(model, str) or model.count(":") != 1:
        raise ValueError("Vanilla delegation model identifier is malformed")
    namespace, path = model.split(":", 1)
    parts = path.split("/")
    if (namespace != "minecraft" or len(parts) < 2
            or parts[0] not in {"item", "block"}
            or any(not re.fullmatch(r"[a-z0-9_.-]+", part) for part in parts)):
        raise ValueError("Vanilla delegation requires a namespaced vanilla item/block model")
    return f"assets/{namespace}/models/{parts[0]}/{'/'.join(parts[1:])}.json"


def _is_native_model_for_item(model: object, java_item: str) -> bool:
    if (not isinstance(model, str)
            or not re.fullmatch(r"minecraft:[a-z0-9_./-]+", java_item)):
        return False
    item_path = java_item.removeprefix("minecraft:")
    if model == f"minecraft:item/{item_path}":
        return True
    if java_item in LEATHER_ITEMS:
        return model in {
            f"minecraft:item/{item_path}_{material}_trim"
            for material in TRIM_MATERIALS
        }
    if java_item == "minecraft:bow":
        return model in {
            "minecraft:item/bow_pulling_0",
            "minecraft:item/bow_pulling_1",
            "minecraft:item/bow_pulling_2",
        }
    if java_item == "minecraft:fishing_rod":
        return model == "minecraft:item/fishing_rod_cast"
    if java_item == "minecraft:sea_lantern":
        return model == "minecraft:block/sea_lantern"
    return False


def _resolve_pointer(document: object, pointer: str):
    if not isinstance(pointer, str) or not pointer.startswith("/"):
        raise ValueError("Vanilla delegation occurrence has an invalid JSON pointer")
    value = document
    for raw_part in pointer[1:].split("/"):
        part = raw_part.replace("~1", "/").replace("~0", "~")
        if isinstance(value, list):
            if not part.isdecimal():
                raise ValueError("Vanilla delegation JSON pointer has a non-numeric array index")
            index = int(part)
            if index >= len(value):
                raise ValueError("Vanilla delegation JSON pointer array index is out of range")
            value = value[index]
        elif isinstance(value, dict):
            if part not in value:
                raise ValueError("Vanilla delegation JSON pointer references a missing key")
            value = value[part]
        else:
            raise ValueError("Vanilla delegation JSON pointer traverses a scalar")
    return value


def _native_model_leaves(node: object, java_item: str, bedrock_pack_members: set[str],
                         *, where: str) -> list[dict]:
    """Enumerate all model outcomes, rejecting any non-native branch or override."""
    if not isinstance(node, dict):
        raise ValueError(f"{where}: expected an item-model node object")
    kind = node.get("type")
    if kind == "minecraft:model":
        model = node.get("model")
        if not _is_native_model_for_item(model, java_item):
            raise ValueError(f"{where}: branch also selects a non-native model {model!r}")
        member = _model_member(model)
        if member in bedrock_pack_members:
            raise ValueError(f"{where}: Bedrock candidate pack overrides the purported vanilla model {member!r}")
        tints = node.get("tints", [])
        if not isinstance(tints, list):
            raise ValueError(f"{where}: native model tint list is malformed")
        for tint in tints:
            if (not isinstance(tint, dict) or tint.get("type") != "minecraft:dye"
                    or set(tint) - {"type", "default"}
                    or ("default" in tint and (type(tint["default"]) is not int
                                                or not -(2**31) <= tint["default"] <= 2**31 - 1))):
                raise ValueError(f"{where}: unsupported tint blocks native delegation")
        return [{"model": model, "model_member": member, "tints": tints}]

    if kind == "minecraft:condition":
        branches = [node.get("on_true"), node.get("on_false")]
        if any(not isinstance(branch, dict) for branch in branches):
            raise ValueError(f"{where}: condition does not expose both outcomes")
    elif kind == "minecraft:select":
        cases = node.get("cases")
        fallback = node.get("fallback")
        if (not isinstance(cases, list) or not cases
                or any(not isinstance(case, dict) or not isinstance(case.get("model"), dict)
                       for case in cases)
                or not isinstance(fallback, dict)):
            raise ValueError(f"{where}: select does not expose every outcome")
        branches = [case["model"] for case in cases] + [fallback]
    elif kind == "minecraft:range_dispatch":
        entries = node.get("entries")
        fallback = node.get("fallback")
        if (not isinstance(entries, list) or not entries
                or any(not isinstance(entry, dict) or not isinstance(entry.get("model"), dict)
                       for entry in entries)
                or not isinstance(fallback, dict)):
            raise ValueError(f"{where}: nested range dispatch does not expose every outcome")
        branches = [entry["model"] for entry in entries] + [fallback]
    else:
        raise ValueError(f"{where}: unsupported outcome node {kind!r}")

    leaves: list[dict] = []
    for branch in branches:
        leaves.extend(_native_model_leaves(branch, java_item, bedrock_pack_members, where=where))
    return leaves


def _source_entry(document: dict, pointer: str, *, where: str) -> tuple[int | None, int | None, dict | None]:
    """Resolve a source occurrence to its top-level CMD row, if it has one."""
    model_root = document.get("model")
    if not isinstance(model_root, dict):
        raise ValueError(f"{where}: item definition has no model root")
    if (model_root.get("type") != "minecraft:range_dispatch"
            or model_root.get("property") != "minecraft:custom_model_data"
            or type(model_root.get("index", 0)) is not int or model_root.get("index", 0) != 0
            or type(model_root.get("scale", 1)) not in (int, float)
            or model_root.get("scale", 1) != 1):
        return None, None, None

    match = re.match(r"^/model/entries/(\d+)/model(?:/|$)", pointer)
    if match:
        entry_index = int(match.group(1))
        entries = model_root.get("entries")
        if not isinstance(entries, list) or entry_index >= len(entries):
            raise ValueError(f"{where}: occurrence points outside the top-level CMD entries")
        entry = entries[entry_index]
        threshold = entry.get("threshold") if isinstance(entry, dict) else None
        if (isinstance(threshold, bool) or not isinstance(threshold, (int, float))
                or not math.isfinite(float(threshold)) or int(threshold) != threshold):
            return None, None, None
        return int(threshold), entry_index, entry

    if pointer == "/model/fallback" or pointer.startswith("/model/fallback/"):
        fallback = model_root.get("fallback")
        if not isinstance(fallback, dict):
            raise ValueError(f"{where}: source graph fallback is missing")
        return None, None, None

    return None, None, None


def _mapping_rows(mapping: dict, java_item: str, custom_model_data: int) -> list[dict]:
    rows = mapping.get("items", {}).get(java_item, [])
    if not isinstance(rows, list):
        return []
    return [row for row in rows if isinstance(row, dict)
            and row.get("type") == "legacy"
            and type(row.get("custom_model_data")) is int
            and row["custom_model_data"] == custom_model_data]


def _review_complete_native_item_graph(java_item: str, graph_member: str,
                                       read_member: Callable[[str], bytes],
                                       bedrock_pack_members: set[str]) -> dict:
    """Require every CMD/state outcome in an item's graph to remain vanilla.

    This stronger whole-item proof is needed because Geyser legacy CMD rows are
    lower-bound predicates. Removing one row in isolation can leave a lower row
    matching the same stack. We only authorize removal when every mapping row for
    the Java item can be removed together and the complete source graph (entries
    and fallback) uses native models for that item.
    """
    try:
        body = read_member(graph_member)
        document = json.loads(body)
    except (KeyError, UnicodeDecodeError, json.JSONDecodeError) as error:
        return {"safe": False, "reason": "complete_source_item_graph_unreadable"}
    if not isinstance(document, dict):
        return {"safe": False, "reason": "complete_source_item_graph_not_an_object"}
    root = document.get("model")
    if (not isinstance(root, dict) or root.get("type") != "minecraft:range_dispatch"
            or root.get("property") != "minecraft:custom_model_data"
            or type(root.get("index", 0)) is not int or root.get("index", 0) != 0
            or type(root.get("scale", 1)) not in (int, float)
            or root.get("scale", 1) != 1):
        return {"safe": False, "reason": "complete_source_item_graph_root_not_supported"}
    entries = root.get("entries")
    fallback = root.get("fallback")
    if not isinstance(entries, list) or not entries or not isinstance(fallback, dict):
        return {"safe": False, "reason": "complete_source_item_graph_missing_entries_or_fallback"}
    thresholds = []
    leaves = []
    try:
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict):
                raise ValueError("range entry is malformed")
            threshold = entry.get("threshold")
            if (isinstance(threshold, bool) or not isinstance(threshold, (int, float))
                    or not math.isfinite(float(threshold))):
                raise ValueError("range threshold is not finite")
            thresholds.append(float(threshold))
            leaves.extend(_native_model_leaves(
                entry.get("model"), java_item, bedrock_pack_members,
                where=f"{java_item} full graph entry {index}"))
        if any(left >= right for left, right in zip(thresholds, thresholds[1:])):
            raise ValueError("range thresholds are not strictly increasing")
        leaves.extend(_native_model_leaves(
            fallback, java_item, bedrock_pack_members, where=f"{java_item} full graph fallback"))
    except ValueError as error:
        return {
            "safe": False,
            "reason": "complete_source_item_graph_has_non_native_or_unsupported_outcome",
            "review_error": str(error),
        }
    return {
        "safe": True,
        "graph": graph_member,
        "graph_sha256": _sha256(body),
        "entry_count": len(entries),
        "thresholds": thresholds,
        "native_model_ids": sorted({row["model"] for row in leaves}),
        "model_members_absent_from_bedrock_pack": sorted({row["model_member"] for row in leaves}),
        "fallback_all_native_for_java_item": True,
    }


def analyze_native_vanilla_delegations(
    contexts: Iterable[dict],
    source_members: Iterable[str],
    read_member: Callable[[str], bytes],
    base_mapping: dict,
    bedrock_pack_members: Iterable[str] = (),
) -> dict:
    """Build a source-backed list of vanilla Geyser mapping rows safe to omit.

    Context coverage is conservative. A whole context is marked delegated only
    when every one of its CMD outcomes can use the vanilla translator. A mapping
    row is omitted only if its complete source graph branch is native for the
    same Java item, the corresponding model files are absent from the supplied
    pack, there is exactly one legacy mapping row, and that mapping row adds no
    components. Component-bearing rows and contexts remain explicitly held.
    """
    source_names = set(source_members)
    bedrock_names = set(bedrock_pack_members)
    context_rows = list(contexts)
    context_by_id = {row.get("id"): row for row in context_rows if isinstance(row, dict)}
    if len(context_by_id) != len(context_rows):
        raise ValueError("Vanilla delegation context index has duplicate or invalid rows")

    eligible = []
    for context in context_rows:
        if context.get("status") != "PENDING_NON_AUTHORED_CONTEXT":
            continue
        model = context.get("signature", {}).get("model")
        if not isinstance(model, str) or not model.startswith(("minecraft:item/", "minecraft:block/")):
            continue
        reasons = context.get("reasons")
        if (not isinstance(reasons, list) or not reasons
                or not set(reasons) <= ALLOWED_PENDING_REASONS):
            raise ValueError("Native vanilla-model context has an unreviewed pending reason")
        eligible.append(context)

    row_evidence: dict[tuple[str, int], dict] = {}
    context_evidence = []
    for context in sorted(eligible, key=lambda row: row["id"]):
        context_id = context.get("id")
        model = context["signature"]["model"]
        if not isinstance(context_id, str) or not re.fullmatch(r"[0-9a-f]{32}", context_id):
            raise ValueError("Native vanilla context ID is malformed")
        occurrences = context.get("occurrences")
        if not isinstance(occurrences, list) or not occurrences:
            raise ValueError(f"{context_id}: native vanilla context has no source occurrences")
        model_member = _model_member(model)
        context_reasons: set[str] = set()
        if model_member in bedrock_names:
            context_reasons.add("vanilla_model_member_overridden_by_bedrock_candidate_pack")

        occurrence_evidence = []
        context_keys: set[tuple[str, int]] = set()
        for occurrence in occurrences:
            graph_member = occurrence.get("graph") if isinstance(occurrence, dict) else None
            pointer = occurrence.get("pointer") if isinstance(occurrence, dict) else None
            graph_match = (re.fullmatch(r"assets/minecraft/items/([a-z0-9_.-]+(?:/[a-z0-9_.-]+)*)\.json", graph_member)
                           if isinstance(graph_member, str) else None)
            if graph_match is None or graph_member not in source_names:
                raise ValueError(f"{context_id}: source graph is not a bundled vanilla item definition")
            java_item = "minecraft:" + graph_match.group(1)
            selected_leaf_native = _is_native_model_for_item(model, java_item)
            if not selected_leaf_native:
                context_reasons.add("model_not_native_to_source_java_item")
            try:
                graph_body = read_member(graph_member)
                document = json.loads(graph_body)
            except (KeyError, UnicodeDecodeError, json.JSONDecodeError) as error:
                raise ValueError(f"{context_id}: cannot read source item graph {graph_member}") from error
            if not isinstance(document, dict):
                raise ValueError(f"{context_id}: source item graph is not an object")
            node = _resolve_pointer(document, pointer)
            if (not isinstance(node, dict) or node.get("type") != "minecraft:model"
                    or node.get("model") != model
                    or node.get("tints", []) != context["signature"].get("tints", [])):
                raise ValueError(f"{context_id}: source model leaf differs from its indexed signature")
            if occurrence.get("node_sha256") != _sha256(encode(node)):
                raise ValueError(f"{context_id}: source model leaf hash differs from its index")

            try:
                selected_leaf = _native_model_leaves(node, java_item, bedrock_names,
                                                     where=f"{context_id}:{graph_member}:{pointer}")
            except ValueError as error:
                selected_leaf_native = False
                context_reasons.add("selected_vanilla_model_not_safely_delegatable")
                selected_leaf = [{"model": model, "review_note": str(error)}]

            threshold, entry_index, entry = _source_entry(
                document, pointer, where=f"{context_id}:{graph_member}:{pointer}")
            if entry is None and threshold is None and entry_index is None:
                # Distinguish an actual fallback leaf from an unrecognized source
                # graph/occurrence shape. The fallback is native by definition
                # only when the selected leaf itself passed the all-outcome check.
                if pointer != "/model/fallback" and not pointer.startswith("/model/fallback/"):
                    context_reasons.add("source_cmd_graph_shape_or_entry_not_supported")
            elif entry is not None:
                key = (java_item, threshold)
                context_keys.add(key)
                graph_hash = _sha256(graph_body)
                group = row_evidence.setdefault(key, {
                    "java_item": java_item,
                    "custom_model_data": threshold,
                    "source_graph": graph_member,
                    "source_graph_sha256": graph_hash,
                    "entry_index": entry_index,
                    "context_ids": set(),
                    "occurrences": [],
                    "branch_review_error": None,
                    "native_model_ids": set(),
                })
                if (group["source_graph"] != graph_member or group["entry_index"] != entry_index
                        or group["source_graph_sha256"] != graph_hash):
                    raise ValueError("One native CMD row is backed by conflicting source graph entries")
                group["context_ids"].add(context_id)
                occurrence_row = {
                    "context_id": context_id,
                    "graph": graph_member,
                    "graph_sha256": graph_hash,
                    "pointer": pointer,
                    "java_item": java_item,
                    "custom_model_data": threshold,
                    "selected_model": model,
                    "entry_index": entry_index,
                }
                group["occurrences"].append(occurrence_row)
                try:
                    branch_leaves = _native_model_leaves(entry.get("model"), java_item, bedrock_names,
                                                         where=f"{java_item} CMD {threshold}")
                    group["native_model_ids"].update(row["model"] for row in branch_leaves)
                except ValueError as error:
                    group["branch_review_error"] = str(error)

            occurrence_evidence.append({
                "graph": graph_member,
                "graph_sha256": _sha256(graph_body),
                "pointer": pointer,
                "java_item": java_item,
                "custom_model_data": threshold,
                "selected_model": model,
                "selected_model_member": model_member,
                "entry_index": entry_index,
                "selected_leaf_native_for_java_item": selected_leaf_native,
                "selected_leaf_evidence": selected_leaf,
            })

        context_evidence.append({
            "context_id": context_id,
            "model": model,
            "prior_status": context["status"],
            "prior_reasons": list(context["reasons"]),
            "model_member": model_member,
            "model_member_absent_from_pack": model_member not in bedrock_names,
            "java_item_candidates": sorted({row["java_item"] for row in occurrence_evidence}),
            "mapping_keys": [{"java_item": item, "custom_model_data": cmd}
                             for item, cmd in sorted(context_keys)],
            "source_occurrences": occurrence_evidence,
            "custom_item_definition_required": False,
            "_context_reasons": sorted(context_reasons),
        })

    safe_mapping_rows = []
    held_mapping_rows = []
    safe_keys: set[tuple[str, int]] = set()
    fully_delegated_items: set[str] = set()
    item_groups: dict[str, dict[int, dict]] = {}
    for (java_item, cmd), group in row_evidence.items():
        item_groups.setdefault(java_item, {})[cmd] = group

    for java_item, groups in sorted(item_groups.items()):
        mapping_rows = base_mapping.get("items", {}).get(java_item, [])
        if not isinstance(mapping_rows, list):
            mapping_rows = []
        legacy_rows = [row for row in mapping_rows
                       if isinstance(row, dict) and row.get("type") == "legacy"]
        definition_rows = [row for row in mapping_rows
                           if isinstance(row, dict) and row.get("type") == "definition"]
        graph_names = {group["source_graph"] for group in groups.values()}
        item_reasons: set[str] = set()
        if len(graph_names) != 1:
            item_reasons.add("source_item_graph_identity_is_not_unique")
            graph_member = sorted(graph_names)[0] if graph_names else ""
            complete_graph = {"safe": False, "reason": "source_item_graph_identity_is_not_unique"}
        else:
            graph_member = next(iter(graph_names))
            complete_graph = _review_complete_native_item_graph(
                java_item, graph_member, read_member, bedrock_names)
            if not complete_graph.get("safe"):
                item_reasons.add(complete_graph.get("reason", "complete_source_item_graph_not_native"))
        if definition_rows:
            item_reasons.add("definition_mapping_rows_need_individual_runtime_predicate_review")
        if not legacy_rows:
            item_reasons.add("no_legacy_mapping_rows_to_omit")
        mapping_cmds = [row.get("custom_model_data") for row in legacy_rows]
        if (any(type(cmd) is not int for cmd in mapping_cmds)
                or len(set(mapping_cmds)) != len(mapping_cmds)
                or set(mapping_cmds) != set(groups)):
            item_reasons.add("not_every_legacy_mapping_row_has_a_source_cmd_context")
        if len(mapping_rows) != len(legacy_rows) + len(definition_rows):
            item_reasons.add("mapping_contains_unreviewed_row_type")
        for cmd, group in groups.items():
            if group["branch_review_error"] is not None:
                item_reasons.add("cmd_branch_has_non_native_or_unsupported_outcome")
            if not _mapping_rows(base_mapping, java_item, cmd):
                item_reasons.add("no_unique_legacy_mapping_row")
        if len(legacy_rows) != len(groups):
            # Geyser's legacy CMD predicates are lower bounds: deleting only the
            # indexed rows would let a remaining lower threshold keep matching.
            item_reasons.add("other_legacy_rows_would_still_match_after_partial_omission")
        if any(row.get("components") not in (None, {}) for row in mapping_rows):
            item_reasons.add("mapping_row_adds_unreviewed_components")

        item_safe = not item_reasons and complete_graph.get("safe") is True
        if item_safe:
            fully_delegated_items.add(java_item)
            for row in legacy_rows:
                cmd = row["custom_model_data"]
                group = groups[cmd]
                safe_keys.add((java_item, cmd))
                safe_mapping_rows.append({
                    "java_item": java_item,
                    "custom_model_data": cmd,
                    "source_graph": group["source_graph"],
                    "source_graph_sha256": group["source_graph_sha256"],
                    "entry_index": group["entry_index"],
                    "context_ids": sorted(group["context_ids"]),
                    "native_model_ids": complete_graph["native_model_ids"],
                    "source_occurrences": sorted(
                        group["occurrences"],
                        key=lambda occurrence: (occurrence["graph"], occurrence["pointer"], occurrence["context_id"])),
                    "complete_item_graph": complete_graph,
                    "base_row_sha256": _sha256(encode(row)),
                    "base_bedrock_identifier": row.get("bedrock_identifier"),
                    "base_row_has_components": False,
                    "omit_only_this_legacy_custom_model_data_row": True,
                    "remove_all_custom_mapping_rows_for_java_item": True,
                    "other_item_rows_preserved": True,
                })
        else:
            if not item_reasons:
                item_reasons.add("complete_java_item_mapping_not_eligible_for_vanilla_fallback")
            for cmd, group in sorted(groups.items()):
                matches = _mapping_rows(base_mapping, java_item, cmd)
                row = matches[0] if len(matches) == 1 else None
                held_mapping_rows.append({
                    "java_item": java_item,
                    "custom_model_data": cmd,
                    "source_graph": group["source_graph"],
                    "source_graph_sha256": group["source_graph_sha256"],
                    "entry_index": group["entry_index"],
                    "context_ids": sorted(group["context_ids"]),
                    "native_model_ids": sorted(group["native_model_ids"]),
                    "source_occurrences": sorted(
                        group["occurrences"],
                        key=lambda occurrence: (occurrence["graph"], occurrence["pointer"], occurrence["context_id"])),
                    "lower_bound_predicate_interaction_reviewed": True,
                    "hold_reasons": sorted(item_reasons),
                    **({
                        "base_row_sha256": _sha256(encode(row)),
                        "base_bedrock_identifier": row.get("bedrock_identifier"),
                        "base_row_has_components": bool(row.get("components")),
                    } if row is not None else {}),
                })

    delegated_contexts = []
    held_contexts = []
    held_row_reasons = {}
    for row in held_mapping_rows:
        for reason in row["hold_reasons"]:
            held_row_reasons[reason] = held_row_reasons.get(reason, 0) + 1
    held_by_key = {(row["java_item"], row["custom_model_data"]): row for row in held_mapping_rows}
    for context in context_evidence:
        reasons = list(context.pop("_context_reasons"))
        candidate_items = set(context["java_item_candidates"])
        if not candidate_items or not candidate_items <= fully_delegated_items:
            reasons.append("java_item_custom_mapping_not_fully_delegated")
        for key_row in context["mapping_keys"]:
            key = (key_row["java_item"], key_row["custom_model_data"])
            if key not in safe_keys:
                reason_row = held_by_key.get(key)
                reasons.extend(reason_row["hold_reasons"] if reason_row else ["mapping_row_not_authorized_for_omission"])
        reasons = sorted(set(reasons))
        if reasons:
            held_contexts.append({**context, "status": "HELD_NATIVE_FALLBACK_NOT_PROVEN",
                                  "hold_reasons": reasons,
                                  "custom_item_definition_required": "unresolved"})
        else:
            delegated_contexts.append({
                **context,
                "status": "NATIVE_VANILLA_MODEL_DELEGATED_TO_GEYSER_FALLBACK",
                "custom_item_definition_required": False,
                "delegation_basis": "the complete source item-model graph is native for this Java item and every Geyser custom mapping row for that item is omitted together, leaving no lower-bound legacy predicate to capture the stack",
                "live_geyser_and_bedrock_acceptance": False,
            })

    if (len(eligible) != EXPECTED_SOURCE_CONTEXTS
            or len(row_evidence) != EXPECTED_SOURCE_MAPPING_ROWS
            or len(delegated_contexts) != EXPECTED_DELEGATED_CONTEXTS
            or len(held_contexts) != EXPECTED_HELD_CONTEXTS
            or len(safe_mapping_rows) != EXPECTED_SAFE_MAPPING_ROWS
            or len(held_mapping_rows) != EXPECTED_HELD_MAPPING_ROWS):
        raise ValueError(
            "Native vanilla delegation differs from reviewed TEST5 source inventory: "
            f"{len(eligible)} contexts, {len(row_evidence)} CMD keys, "
            f"{len(delegated_contexts)} delegated/{len(held_contexts)} held contexts, "
            f"{len(safe_mapping_rows)} safe/{len(held_mapping_rows)} held rows")

    return {
        "schema": 1,
        "result": "STATIC_NATIVE_VANILLA_FALLBACK_LINKS_VERIFIED_LIVE_ACCEPTANCE_PENDING",
        "input_inventory": {
            "pending_non_authored_vanilla_contexts": len(eligible),
            "unique_source_java_item_cmd_keys": len(row_evidence),
        },
        "delegated_contexts": delegated_contexts,
        "held_contexts": held_contexts,
        "mapping_rows_to_omit": safe_mapping_rows,
        "mapping_rows_held": held_mapping_rows,
        "summary": {
            "pending_non_authored_vanilla_contexts": len(eligible),
            "native_vanilla_contexts_delegated": len(delegated_contexts),
            "native_vanilla_contexts_held": len(held_contexts),
            "fully_delegated_java_items": sorted(fully_delegated_items),
            "unique_source_java_item_cmd_keys": len(row_evidence),
            "custom_mapping_rows_to_omit": len(safe_mapping_rows),
            "mapping_rows_held_for_component_contract": sum(
                row.get("base_row_has_components") is True for row in held_mapping_rows),
            "mapping_rows_held_due_to_any_component_in_java_item_mapping": held_row_reasons.get(
                "mapping_row_adds_unreviewed_components", 0),
            "mapping_rows_held_for_complete_graph_or_lower_bound_interaction": len(held_mapping_rows),
            "all_omitted_rows_are_unique_legacy_rows_without_components": True,
            "all_omitted_cmd_branches_select_only_native_models_for_same_item": True,
            "all_omitted_model_files_absent_from_bedrock_candidate_pack": True,
            "live_geyser_runtime_tested": False,
            "bedrock_visual_acceptance": False,
        },
    }


def mapping_deletion_keys(delegation_report: dict, *,
                          expected_count: int = EXPECTED_SAFE_MAPPING_ROWS) -> set[tuple[str, int]]:
    if (not isinstance(delegation_report, dict) or delegation_report.get("schema") != 1
            or delegation_report.get("result") != "STATIC_NATIVE_VANILLA_FALLBACK_LINKS_VERIFIED_LIVE_ACCEPTANCE_PENDING"):
        raise ValueError("Native vanilla delegation report identity differs")
    rows = delegation_report.get("mapping_rows_to_omit")
    summary = delegation_report.get("summary")
    if (not isinstance(rows, list) or not isinstance(summary, dict)
            or summary.get("custom_mapping_rows_to_omit") != len(rows)
            or summary.get("all_omitted_rows_are_unique_legacy_rows_without_components") is not True
            or summary.get("all_omitted_cmd_branches_select_only_native_models_for_same_item") is not True):
        raise ValueError("Native vanilla mapping row ledger or summary is malformed")
    if type(expected_count) is not int or expected_count < 0:
        raise ValueError("Expected native vanilla omission count is malformed")
    keys = set()
    for row in rows:
        if (not isinstance(row, dict)
                or row.get("omit_only_this_legacy_custom_model_data_row") is not True
                or row.get("remove_all_custom_mapping_rows_for_java_item") is not True
                or row.get("other_item_rows_preserved") is not True
                or row.get("base_row_has_components") is not False
                or not re.fullmatch(r"[0-9a-f]{64}", row.get("base_row_sha256", ""))):
            raise ValueError("Native vanilla row is not authorized for exact omission")
        java_item, cmd = row.get("java_item"), row.get("custom_model_data")
        if (not isinstance(java_item, str) or not re.fullmatch(r"minecraft:[a-z0-9_./-]+", java_item)
                or type(cmd) is not int):
            raise ValueError("Native vanilla mapping key is malformed")
        key = (java_item, cmd)
        if key in keys:
            raise ValueError("Native vanilla delegation ledger duplicates a mapping key")
        keys.add(key)
    if len(keys) != expected_count:
        raise ValueError("Native vanilla delegation row count differs from the reviewed safe-omission count")
    return keys
