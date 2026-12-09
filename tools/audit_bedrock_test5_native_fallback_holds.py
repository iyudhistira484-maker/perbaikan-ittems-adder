#!/usr/bin/env python3
"""Re-audit every held TEST5 native-fallback context and mapping row.

This audit is source-pinned and read-only. It recomputes the existing fallback
ledger from the TEST5 item graphs, validates every held legacy row against the
base mapping, checks the static/native-fallback candidates preserve those rows,
and records the first non-native source outcome for each held Java carrier.
It does not install or load mappings in Geyser.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import bedrock_vanilla_delegation as vanilla  # noqa: E402
import build_bedrock_test5_vanilla_fallback_candidate as builder  # noqa: E402
import validate_geyser_v2_mapping_candidate as geyser_mapping  # noqa: E402
from bedrock_target import encode  # noqa: E402

BUILD_REPORT = builder.REPORT_OUTPUT
MAPPING_CANDIDATE = builder.MAPPING_OUTPUT
JSON_OUTPUT = ROOT / "reports/bedrock-test5-native-fallback-hold-audit.json"
MARKDOWN_OUTPUT = ROOT / "reports/bedrock-test5-native-fallback-hold-audit.md"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json_file(path: Path, label: str) -> tuple[dict, bytes]:
    raw = Path(path).read_bytes()
    try:
        value = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"{label} is not valid JSON") from error
    if not isinstance(value, dict):
        raise ValueError(f"{label} root is not an object")
    return value, raw


def _legacy_rows(mapping: dict, java_item: str) -> list[dict]:
    rows = mapping.get("items", {}).get(java_item, [])
    if not isinstance(rows, list):
        raise ValueError(f"Mapping rows for {java_item} are not an array")
    return [row for row in rows if isinstance(row, dict) and row.get("type") == "legacy"]


def _rows_for_key(mapping: dict, java_item: str, cmd: int) -> list[dict]:
    return [row for row in _legacy_rows(mapping, java_item)
            if type(row.get("custom_model_data")) is int
            and row["custom_model_data"] == cmd]


def _format_int_ranges(values: list[int]) -> str:
    ordered = sorted(set(values))
    if not ordered:
        return "—"
    ranges: list[tuple[int, int]] = []
    start = previous = ordered[0]
    for value in ordered[1:]:
        if value == previous + 1:
            previous = value
            continue
        ranges.append((start, previous))
        start = previous = value
    ranges.append((start, previous))
    return ", ".join(str(start) if start == end else f"{start}–{end}"
                      for start, end in ranges)


def _escape_cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def build_audit_report(
    build_report_path: Path = BUILD_REPORT,
    mapping_candidate_path: Path = MAPPING_CANDIDATE,
) -> dict:
    """Recompute and validate the held context/row audit from pinned inputs."""
    build_report_path = Path(build_report_path)
    mapping_candidate_path = Path(mapping_candidate_path)
    build_report, build_report_raw = _json_file(build_report_path, "Native-fallback build report")
    mapping_record = build_report.get("geyser_mapping_candidate", {})
    mapping_raw = builder.checked_bytes(
        mapping_candidate_path,
        mapping_record.get("bytes"),
        mapping_record.get("sha256"),
        "Native-fallback mapping candidate",
    )
    mapping_candidate, _ = _json_file(mapping_candidate_path, "Native-fallback mapping candidate")

    source_raw = builder.checked_bytes(
        builder.SOURCE_PACK, builder.SOURCE_BYTES, builder.SOURCE_SHA256, "TEST5 source archive")
    index, index_raw = builder.load_index(builder.ATTACHABLE_INDEX)
    base_mapping_raw = builder.checked_bytes(
        builder.BASE_MAPPING, 780_495, builder.BASE_MAPPING_SHA256, "Base mapping")
    static_mapping_raw = builder.checked_bytes(
        builder.STATIC_MAPPING, builder.STATIC_MAPPING.stat().st_size,
        builder.STATIC_MAPPING_SHA256, "Static-assets candidate mapping")
    static_report, static_report_raw = _json_file(builder.STATIC_REPORT, "Static-assets report")
    base_mapping, _ = _json_file(builder.BASE_MAPPING, "Base mapping")
    static_mapping, _ = _json_file(builder.STATIC_MAPPING, "Static-assets candidate mapping")
    static_ledger, pack_path, extension_path = builder._verify_static_candidate(
        source_raw, base_mapping_raw, static_mapping_raw, static_report, static_report_raw)

    input_report = build_report.get("input", {})
    for key, raw in (("source_archive", source_raw),
                     ("attachable_index", index_raw),
                     ("base_mapping", base_mapping_raw)):
        identity = input_report.get(key, {})
        if identity.get("sha256") != _sha256(raw) or identity.get("bytes") != len(raw):
            raise ValueError(f"Build report {key} identity does not match the pinned input")

    source_archive = zipfile.ZipFile(builder.SOURCE_PACK)
    source_names = source_archive.namelist()
    if len(source_names) != len(set(source_names)):
        source_archive.close()
        raise ValueError("Pinned TEST5 source archive contains duplicate member names")
    bedrock_pack, bedrock_names = builder._verified_zip(
        pack_path, builder.PACK_SHA256, "Static-assets resource pack")
    try:
        if builder.sha256_file(extension_path) != builder.EXTENSION_SHA256:
            raise ValueError("Static-assets extension hash differs from the pinned candidate")
        with zipfile.ZipFile(extension_path) as extension_archive:
            if extension_archive.testzip() is not None:
                raise ValueError("Static-assets extension failed ZIP CRC verification")
        delegation = vanilla.analyze_native_vanilla_delegations(
            index["contexts"], source_names, source_archive.read, base_mapping, bedrock_names)
        if delegation != build_report.get("vanilla_delegation"):
            raise ValueError("Recomputed source context/mapping ledger differs from the candidate report")

        deletion_keys = vanilla.mapping_deletion_keys(delegation)
        comparison = geyser_mapping.compare_candidate_documents(
            base_mapping, mapping_candidate,
            expected_row_changes=892,
            expected_icon_changes=15,
            expected_row_omissions=deletion_keys,
        )
        expected_diff = build_report["geyser_mapping_validation"]["candidate_diff"]
        for key in ("row_changes", "row_omissions", "icon_changes", "preserved_row_count",
                    "row_omissions_by_type"):
            if comparison.get(key) != expected_diff.get(key):
                raise ValueError(f"Recomputed mapping diff field {key} differs from the build report")
        if (comparison["row_omissions"] != 3
                or comparison["row_omissions_by_type"] != {"legacy": 3}
                or comparison["preserved_row_count"] != 1455):
            raise ValueError("Native-fallback mapping diff is outside the reviewed 892+3 ledger")

        held_contexts = delegation["held_contexts"]
        delegated_contexts = delegation["delegated_contexts"]
        held_rows = delegation["mapping_rows_held"]
        safe_rows = delegation["mapping_rows_to_omit"]
        if (len(held_contexts) != 74 or len(delegated_contexts) != 1
                or len(held_rows) != 175 or len(safe_rows) != 3):
            raise ValueError("Recomputed native-fallback context or row inventory differs")

        context_by_id = {row["context_id"]: row for row in held_contexts}
        if len(context_by_id) != len(held_contexts):
            raise ValueError("Held context ledger duplicates context IDs")
        held_keys: set[tuple[str, int]] = set()
        held_rows_by_item: dict[str, list[dict]] = defaultdict(list)
        for held in held_rows:
            java_item = held.get("java_item")
            cmd = held.get("custom_model_data")
            key = (java_item, cmd)
            if (not isinstance(java_item, str) or type(cmd) is not int or key in held_keys
                    or held.get("lower_bound_predicate_interaction_reviewed") is not True):
                raise ValueError("Held mapping-row ledger has a malformed or duplicate key")
            held_keys.add(key)
            held_rows_by_item[java_item].append(held)
            matches = _rows_for_key(base_mapping, java_item, cmd)
            if len(matches) != 1:
                raise ValueError(f"Held source key {key} does not match one base legacy row")
            base_row = matches[0]
            if (_sha256(encode(base_row)) != held.get("base_row_sha256")
                    or base_row.get("bedrock_identifier") != held.get("base_bedrock_identifier")
                    or bool(base_row.get("components")) != held.get("base_row_has_components")):
                raise ValueError(f"Held source key {key} differs from its exact base-row ledger")
            if held.get("source_graph") not in source_names:
                raise ValueError(f"Held source key {key} references a missing source graph")
            if _sha256(source_archive.read(held["source_graph"])) != held.get("source_graph_sha256"):
                raise ValueError(f"Held source key {key} graph hash differs")
            static_rows = _rows_for_key(static_mapping, java_item, cmd)
            candidate_rows = _rows_for_key(mapping_candidate, java_item, cmd)
            if static_rows != [base_row] or candidate_rows != [base_row]:
                raise ValueError(f"Held source key {key} changed in a candidate mapping")
            context_ids = held.get("context_ids")
            if not isinstance(context_ids, list) or not context_ids or not set(context_ids) <= set(context_by_id):
                raise ValueError(f"Held source key {key} has an invalid held-context backlink")

        context_keys: set[tuple[str, int]] = set()
        for context in held_contexts:
            if context.get("status") != "HELD_NATIVE_FALLBACK_NOT_PROVEN":
                raise ValueError("Held context ledger contains a promoted context")
            for row in context.get("mapping_keys", []):
                key = (row.get("java_item"), row.get("custom_model_data"))
                if key not in held_keys:
                    raise ValueError(f"Held context {context['context_id']} has a missing mapping-row ledger")
                context_keys.add(key)
        if context_keys != held_keys:
            raise ValueError("Held mapping-row and context ledgers do not cover the same source keys")
        if held_keys & deletion_keys:
            raise ValueError("Held row key overlaps the exact native omission allowlist")

        carrier_audits = []
        for java_item, item_rows in sorted(held_rows_by_item.items()):
            graph_names = {row["source_graph"] for row in item_rows}
            if len(graph_names) != 1:
                raise ValueError(f"{java_item} maps to multiple unreviewed source item graphs")
            graph = next(iter(graph_names))
            graph_raw = source_archive.read(graph)
            graph_review = vanilla._review_complete_native_item_graph(
                java_item, graph, source_archive.read, bedrock_names)
            if graph_review.get("safe") is not False:
                raise ValueError(f"Held Java carrier {java_item} unexpectedly has an all-native complete graph")

            legacy_rows = _legacy_rows(base_mapping, java_item)
            definition_rows = [row for row in base_mapping.get("items", {}).get(java_item, [])
                               if isinstance(row, dict) and row.get("type") == "definition"]
            source_cmds = sorted(row["custom_model_data"] for row in item_rows)
            all_cmds = sorted(row["custom_model_data"] for row in legacy_rows
                              if type(row.get("custom_model_data")) is int)
            if len(all_cmds) != len(legacy_rows) or len(set(all_cmds)) != len(all_cmds):
                raise ValueError(f"{java_item} base legacy rows contain invalid or duplicate CMD values")
            unrepresented_cmds = sorted(set(all_cmds) - set(source_cmds))
            if not unrepresented_cmds:
                raise ValueError(f"{java_item} has no legacy rows outside the source CMD context ledger")

            item_contexts = [context for context in held_contexts
                             if java_item in context.get("java_item_candidates", [])]
            component_legacy_cmds = sorted(
                row["custom_model_data"] for row in legacy_rows
                if type(row.get("custom_model_data")) is int and bool(row.get("components")))
            item_reasons = sorted({reason for row in item_rows for reason in row["hold_reasons"]})
            carrier_audits.append({
                "java_item": java_item,
                "source_graph": graph,
                "source_graph_sha256": _sha256(graph_raw),
                "held_context_count": len({context["context_id"] for context in item_contexts}),
                "held_context_models": sorted({context["model"] for context in item_contexts}),
                "source_legacy_rows_held": len(item_rows),
                "source_legacy_cmds_held": source_cmds,
                "source_legacy_cmd_ranges_held": _format_int_ranges(source_cmds),
                "base_legacy_row_count": len(legacy_rows),
                "base_legacy_cmds_without_source_context": unrepresented_cmds,
                "base_legacy_cmd_ranges_without_source_context": _format_int_ranges(unrepresented_cmds),
                "base_legacy_rows_with_components": len(component_legacy_cmds),
                "base_legacy_cmds_with_components": component_legacy_cmds,
                "base_definition_row_count": len(definition_rows),
                "any_base_mapping_row_has_components": any(
                    row.get("components") not in (None, {})
                    for row in base_mapping.get("items", {}).get(java_item, [])),
                "held_source_rows_with_components": sum(
                    row.get("base_row_has_components") is True for row in item_rows),
                "held_source_rows_with_item_component_gate": sum(
                    "mapping_row_adds_unreviewed_components" in row["hold_reasons"]
                    for row in item_rows),
                "all_hold_reasons": item_reasons,
                "complete_graph_review": graph_review,
                "source_row_ledger": item_rows,
            })

        if len(carrier_audits) != 26:
            raise ValueError("Held Java carrier count differs from the reviewed inventory")
        graph_failure_counts = Counter(
            row["complete_graph_review"].get("reason") for row in carrier_audits)
        if graph_failure_counts != {"complete_source_item_graph_has_non_native_or_unsupported_outcome": 26}:
            raise ValueError("At least one held carrier lacks a source-graph failure witness")

        reason_counts = Counter(
            reason for context in held_contexts for reason in context.get("prior_reasons", []))
        if reason_counts != Counter({
            "PENDING_VANILLA_REFERENCE_MODEL": 49,
            "PENDING_GENERATED_LAYER_EXTRUSION_AND_GUI_ADAPTER": 25,
        }):
            raise ValueError("Held prior-context reason counts differ from the reviewed inventory")
        leather_trim_contexts = [context for context in held_contexts
                                 if context["model"].startswith("minecraft:item/leather_")
                                 and context["model"].endswith("_trim")]
        leather_base_contexts = [context for context in held_contexts
                                 if context["model"] in {
                                     "minecraft:item/leather_helmet",
                                     "minecraft:item/leather_chestplate",
                                     "minecraft:item/leather_leggings",
                                     "minecraft:item/leather_boots",
                                 }]
        horse_armor_contexts = [context for context in held_contexts
                                if context["model"] == "minecraft:item/leather_horse_armor"]
        potion_contexts = [context for context in held_contexts
                           if context["model"] == "minecraft:item/potion"]
        generated_contexts = [context for context in held_contexts
                              if "PENDING_GENERATED_LAYER_EXTRUSION_AND_GUI_ADAPTER"
                              in context.get("prior_reasons", [])]
        vanilla_reference_contexts = [context for context in held_contexts
                                      if "PENDING_VANILLA_REFERENCE_MODEL"
                                      in context.get("prior_reasons", [])]
        vanilla_reference_nonleather = [context for context in vanilla_reference_contexts
                                        if context not in leather_trim_contexts]
        generated_other_contexts = [context for context in generated_contexts
                                    if context not in leather_base_contexts
                                    and context not in horse_armor_contexts
                                    and context not in potion_contexts]
        if (len(leather_trim_contexts) != 44 or len(leather_base_contexts) != 4
                or len(horse_armor_contexts) != 1 or len(potion_contexts) != 1
                or len(generated_contexts) != 25 or len(vanilla_reference_contexts) != 49
                or len(vanilla_reference_nonleather) != 5
                or len(generated_other_contexts) != 19):
            raise ValueError("Held context categories do not reconcile to 74")

        initial_index_statuses = Counter(row.get("status") for row in index["contexts"])
        if initial_index_statuses != Counter({
            "PENDING_CONTEXT_ADAPTER": 1195,
            "EXPERIMENTAL_LINKED_ATTACHABLE_NOT_REGISTERED": 923,
            "PENDING_NON_AUTHORED_CONTEXT": 90,
        }):
            raise ValueError("Pinned attachable index status totals differ from the reviewed baseline")

        safe_row_count = len(safe_rows)
        summary = {
            "initial_index_pending_non_authored_contexts": initial_index_statuses["PENDING_NON_AUTHORED_CONTEXT"],
            "source_vanilla_contexts_reviewed": len(delegation["delegated_contexts"]) + len(held_contexts),
            "source_vanilla_contexts_delegated": len(delegation["delegated_contexts"]),
            "source_vanilla_contexts_held": len(held_contexts),
            "held_context_prior_reason_counts": dict(sorted(reason_counts.items())),
            "held_contexts_leather_trim": len(leather_trim_contexts),
            "held_contexts_vanilla_reference_nonleather": len(vanilla_reference_nonleather),
            "held_contexts_generated_leather_base": len(leather_base_contexts),
            "held_contexts_generated_leather_horse_armor": len(horse_armor_contexts),
            "held_contexts_generated_potion_tint": len(potion_contexts),
            "held_contexts_generated_other": len(generated_other_contexts),
            "held_contexts_generated_total": len(generated_contexts),
            "source_java_item_cmd_keys_reviewed": len(held_keys) + safe_row_count,
            "native_legacy_rows_omitted": safe_row_count,
            "source_legacy_rows_held": len(held_rows),
            "held_java_carriers": len(carrier_audits),
            "held_carriers_with_non_native_complete_graphs": len(carrier_audits),
            "held_source_rows_with_individual_components": sum(
                row.get("base_row_has_components") is True for row in held_rows),
            "held_source_rows_with_item_component_gate": sum(
                "mapping_row_adds_unreviewed_components" in row["hold_reasons"]
                for row in held_rows),
            "definition_rows_on_held_carriers": sum(row["base_definition_row_count"]
                                                    for row in carrier_audits),
            "held_carriers_with_unrepresented_legacy_rows": sum(
                bool(row["base_legacy_cmds_without_source_context"]) for row in carrier_audits),
            "additional_omissions_authorized_by_current_whole_item_legacy_rule": 0,
            "mapping_candidate_installed_or_loaded": False,
            "live_geyser_parser_executed": False,
            "bedrock_visual_acceptance": False,
        }
        if (summary["held_source_rows_with_individual_components"] != 12
                or summary["held_source_rows_with_item_component_gate"] != 136
                or summary["definition_rows_on_held_carriers"] != 12
                or summary["held_carriers_with_unrepresented_legacy_rows"] != 26):
            raise ValueError("Held mapping/component/definition audit summary differs")

        base_identity = build_report["input"]["base_mapping"]
        return {
            "schema": 1,
            "result": "SOURCE_AND_MAPPING_HOLD_AUDIT_COMPLETE_RUNTIME_ACCEPTANCE_PENDING",
            "inputs": {
                "native_fallback_build_report": {
                    "file": build_report_path.name,
                    "bytes": len(build_report_raw),
                    "sha256": _sha256(build_report_raw),
                },
                "source_archive": build_report["input"]["source_archive"],
                "attachable_index": build_report["input"]["attachable_index"],
                "base_mapping": base_identity,
                "static_mapping": {
                    "file": builder.STATIC_MAPPING.name,
                    "bytes": len(static_mapping_raw),
                    "sha256": _sha256(static_mapping_raw),
                },
                "resource_pack": {
                    "file": pack_path.name,
                    "bytes": pack_path.stat().st_size,
                    "sha256": builder.PACK_SHA256,
                },
                "extension": {
                    "file": extension_path.name,
                    "bytes": extension_path.stat().st_size,
                    "sha256": builder.EXTENSION_SHA256,
                },
                "candidate_mapping": {
                    "file": mapping_candidate_path.name,
                    "bytes": len(mapping_raw),
                    "sha256": _sha256(mapping_raw),
                },
                "geyser_source_revision": build_report["geyser_mapping_validation"][
                    "geyser_source"]["revision"],
            },
            "summary": summary,
            "held_contexts": held_contexts,
            "delegated_contexts": delegated_contexts,
            "held_mapping_rows": held_rows,
            "delegated_mapping_rows": safe_rows,
            "held_carriers": carrier_audits,
            "mapping_candidate_diff": {
                "row_changes": comparison["row_changes"],
                "icon_changes": comparison["icon_changes"],
                "row_omissions": comparison["row_omissions"],
                "row_omissions_by_type": comparison["row_omissions_by_type"],
                "preserved_row_count": comparison["preserved_row_count"],
                "held_source_rows_unchanged_from_base": len(held_rows),
            },
            "scope_note": (
                "This report completes the static source/context/mapping hold audit under the current "
                "Geyser legacy lower-bound strategy. It does not run the Java Geyser parser or a live "
                "server/client; it does not authorize deleting any of the 175 held rows."
            ),
        }
    finally:
        bedrock_pack.close()
        source_archive.close()


def render_markdown(report: dict) -> bytes:
    summary = report["summary"]
    lines = [
        "# TEST5 native-fallback context and mapping hold audit",
        "",
        "**Result: source and mapping hold audit complete; runtime acceptance remains pending.**",
        "",
        "## Audited result",
        "",
        "- Reviewed **75** non-authored vanilla item/block contexts: **1 delegated** (golden apple), **74 held**.",
        "- Reviewed **178** unique Java-item/CMD keys: **3 exact legacy rows omitted**, **175 held**.",
        "- Recomputed all 74 held contexts and all 175 held mapping-row records from the pinned source pack, attachable index, and base mapping; each held mapping row matches its exact base-row digest.",
        "- All **26 held Java carriers** have at least one non-native/unsupported outcome in the complete source item graph and at least one legacy mapping row not represented by the source CMD context ledger. Under the current whole-item legacy rule, **no additional omission is authorized**.",
        "- The 175 held rows are byte-for-byte unchanged from the base mapping in both static and native-fallback candidate sidecars.",
        "",
        "This is a static/source-level audit, not Geyser parser execution, Paper runtime, or Bedrock-client acceptance.",
        "",
        "## Context inventory",
        "",
        "| Held category | Contexts | Finding |",
        "|---|---:|---|",
        "| Vanilla leather-trim models | 44 | 11 trim-material contexts each for helmet, chestplate, leggings, and boots; component/definition mapping rows remain in those carriers. |",
        "| Other vanilla-reference models | 5 | Three bow-pulling states, fishing-rod-cast, and sea-lantern block model. |",
        "| Generated leather armor base models | 4 | One each for helmet, chestplate, leggings, and boots; graph also contains custom armor outcomes. |",
        "| Generated leather horse armor | 1 | Shares its carrier with other custom mappings; graph also has a non-native ModelEngine outcome. |",
        "| Generated potion model | 1 | The vanilla potion model uses an unsupported potion-content tint; graph also contains custom outcomes. |",
        "| Other generated vanilla models | 19 | Remaining pending generated-layer contexts after the categories above; golden apple is the one delegated context. |",
        "| **Held total** | **74** | 49 prior `PENDING_VANILLA_REFERENCE_MODEL` + 25 prior `PENDING_GENERATED_LAYER_EXTRUSION_AND_GUI_ADAPTER`. |",
        "",
        "The initial attachable index had 90 pending non-authored contexts. Equipment-stage updates promoted 15 `_iainternal`/`null_armor`/`darkness_armor` entries to experimental generated-icon candidates; they are not part of this 75-context vanilla-model audit. The separate 26 pending generated-vanilla contexts reconcile exactly with the equipment-stage inventory. Those 15 candidates remain unregistered/unloaded at runtime and are not accepted visually.",
        "",
        "## Held mapping rows by Java carrier",
        "",
        "`Held CMD` lists every source-indexed legacy row retained. `Other base legacy CMDs` lists mappings on the same Java carrier without a source CMD context; because Geyser's legacy predicate is `value >= threshold`, removing only the indexed rows can expose a lower threshold. `First complete-graph blocker` is a source witness that this carrier also has a non-native outcome.",
        "",
        "| Java carrier | Contexts | Held rows / base legacy rows | Held CMD | Other base legacy CMDs | Definitions | Base component CMDs | First complete-graph blocker |",
        "|---|---:|---:|---|---|---:|---|---|",
    ]
    for carrier in report["held_carriers"]:
        lines.append(
            "| `{}` | {} | {}/{} | `{}` | `{}` | {} | `{}` | `{}` |".format(
                carrier["java_item"],
                carrier["held_context_count"],
                carrier["source_legacy_rows_held"],
                carrier["base_legacy_row_count"],
                _escape_cell(carrier["source_legacy_cmd_ranges_held"]),
                _escape_cell(carrier["base_legacy_cmd_ranges_without_source_context"]),
                carrier["base_definition_row_count"],
                _escape_cell(_format_int_ranges(carrier["base_legacy_cmds_with_components"])),
                _escape_cell(carrier["complete_graph_review"].get("review_error", "")),
            )
        )
    lines += [
        "",
        "## Hold reasons and mapping-contract checks",
        "",
        f"- **{summary['held_source_rows_with_individual_components']} / 175** source-linked rows themselves add components (the leather armor `minecraft:equippable` rows).",
        f"- **{summary['held_source_rows_with_item_component_gate']} / 175** source-linked rows are held by an item-level component contract: coal has a separate component-bearing CMD row, and four leather armor carriers have component-bearing rows across their mapping arrays.",
        f"- **{summary['definition_rows_on_held_carriers']}** `definition` rows on leather armor carriers are not part of the legacy deletion allowlist and need individual predicate/runtime review.",
        f"- All **{summary['held_carriers_with_unrepresented_legacy_rows']} / 26** held carriers have other legacy CMD rows without source-context coverage; all 175 held rows are reviewed for lower-bound leakage.",
        "- The potion context's selected `minecraft:item/potion` model has an unsupported potion-content tint in this static proof; the source item graph also includes custom model outcomes.",
        "- No held key overlaps the three exact `minecraft:golden_apple` omissions. No held row was deleted or rewritten.",
        "",
        "## Input identities",
        "",
        "| Input | Bytes | SHA-256 |",
        "|---|---:|---|",
    ]
    for key, identity in report["inputs"].items():
        if isinstance(identity, dict) and {"file", "bytes", "sha256"} <= set(identity):
            lines.append(f"| `{identity['file']}` ({key}) | {identity['bytes']} | `{identity['sha256']}` |")
        else:
            lines.append(f"| `{key}` | — | `{_escape_cell(identity)}` |")
    lines += [
        "",
        "The build report's `vanilla_delegation.held_contexts` and `mapping_rows_held` arrays remain the full machine-readable ledger, including context IDs, source pointers, graph hashes, exact Java CMD keys, base-row hashes, and hold reasons. This audit adds per-carrier complete-graph blocker witnesses and checks that every held row is unchanged in both candidate sidecars.",
        "",
        "**Runtime gate remains closed:** the replacement sidecar is not loaded in Geyser; the Java reader/parser, Paper/ItemsAdder host integration, Bedrock import/visual behavior, and full conversion are not verified.",
        "",
    ]
    return "\n".join(lines).encode("utf-8")


def _publish_fresh(outputs: dict[Path, bytes]) -> None:
    if not outputs or any(path.exists() or path.is_symlink() for path in outputs):
        raise ValueError("Hold-audit outputs must be fresh; tool never overwrites")
    for path, body in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-report", type=Path, default=BUILD_REPORT)
    parser.add_argument("--mapping-candidate", type=Path, default=MAPPING_CANDIDATE)
    parser.add_argument("--json-output", type=Path, default=JSON_OUTPUT)
    parser.add_argument("--markdown-output", type=Path, default=MARKDOWN_OUTPUT)
    args = parser.parse_args(argv)
    if args.json_output.resolve() == args.markdown_output.resolve():
        parser.error("JSON and Markdown outputs must be distinct")
    try:
        report = build_audit_report(args.build_report, args.mapping_candidate)
        report_bytes = encode(report)
        markdown_bytes = render_markdown(report)
        _publish_fresh({args.json_output: report_bytes, args.markdown_output: markdown_bytes})
        print(json.dumps({
            "result": report["result"],
            "summary": report["summary"],
            "json": {"file": args.json_output.name, "bytes": len(report_bytes),
                     "sha256": _sha256(report_bytes)},
            "markdown": {"file": args.markdown_output.name, "bytes": len(markdown_bytes),
                         "sha256": _sha256(markdown_bytes)},
        }, sort_keys=True, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError, IndexError, OverflowError,
            zipfile.BadZipFile, RuntimeError, json.JSONDecodeError) as error:
        print("TEST5 native-fallback hold audit refused: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
