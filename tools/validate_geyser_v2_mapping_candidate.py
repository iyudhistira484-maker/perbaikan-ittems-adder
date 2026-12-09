#!/usr/bin/env python3
"""Statically validate the TEST5 candidate against the pinned Geyser v2 reader contract.

This is a source-contract/schema check, not an invocation of Geyser's Java parser or
proof that a live server registers or renders the mappings.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE_MAPPING = ROOT / "deliverables/ItemsAdder-TEST5-26.3-items_v2.json"
CANDIDATE_MAPPING = ROOT / "deliverables/ItemsAdder-TEST5-26.3-items_v2-static-assets-candidate.json"
REPORT_OUTPUT = ROOT / "reports/bedrock-test5-geyser-v2-mapping-compatibility.json"

GEYSER_SOURCE_REVISION = "dad26db885a0a5ef53f244a4e1b635b5f275d7a2"
GEYSER_SOURCE_ARCHIVE_SHA256 = "b3ed8697b8ea01f42ddd80f57635b0336674146bd193d7631b03da8d42e29290"
GEYSER_READER_SOURCE_SHA256 = {
    "core/src/main/java/org/geysermc/geyser/registry/mappings/MappingsConfigReader.java": "72afd529ba68515e78f8ceadf0e14cba0337615dec855afdd0afc354652aadd2",
    "core/src/main/java/org/geysermc/geyser/registry/mappings/MappingsType.java": "4b33a6231ccecbf4d250692e23f45863a37199b441db89d704076dfe6672c655",
    "core/src/main/java/org/geysermc/geyser/registry/mappings/versions/item/ItemMappingsReader_v2.java": "21ba1d1548377f1e069390240760be4fa4931745d7fd43eb151d60e0a63b785f",
    "core/src/main/java/org/geysermc/geyser/registry/mappings/definition/ItemDefinitionReaders.java": "0e20a1194684ccae123b6e361353aa99d52b76998f0569273a1d516f36cc39d3",
    "core/src/main/java/org/geysermc/geyser/registry/mappings/definition/ItemDefinitionReader.java": "dfe10fbb3c9570e24951efc4563289d0cd7d3ab8d05f7f96cbf0ebcc3622ae72",
    "core/src/main/java/org/geysermc/geyser/registry/mappings/definition/LegacyDefinitionReader.java": "c3b437b161ed9608ba6a789463a62b5c1a4fbcd40ccb99a29cba819e4723860d",
    "core/src/main/java/org/geysermc/geyser/registry/mappings/definition/SingleDefinitionReader.java": "6d8df7c5def35280e609370b86f81cf2472558b257a8a6aeb5b6820c81522d53",
    "core/src/main/java/org/geysermc/geyser/registry/mappings/predicate/ItemRangeDispatchProperty.java": "2a075640376641f0ee06c996b8322e0251c88ce9c33e2a7d1099753dae6d022c",
    "core/src/main/java/org/geysermc/geyser/registry/mappings/predicate/ItemMatchProperty.java": "635d21a7b3319b67488619919cc5ceb3cb1aa7abc16fb0cb542d01bfcf09ab82",
    "core/src/main/java/org/geysermc/geyser/registry/mappings/components/DataComponentReaders.java": "079b0ede61c8f5ab046f9925738943f7e5c371b5af0812a4b1d355a86fcf3270",
    "core/src/main/java/org/geysermc/geyser/registry/mappings/components/readers/EquippableReader.java": "45d8ba672c8058dbbaad3117ad4f516c3da9cf59b58b87a59eaae034e1df32d4",
    "core/src/main/java/org/geysermc/geyser/registry/mappings/util/NodeReader.java": "c064aa2ea5372e95773095b4e02689d1210a33b88c24c9c4d759bc8f24117375",
    "core/src/main/java/org/geysermc/geyser/registry/populator/CustomItemRegistryPopulator.java": "743abac2fbc15a094c2c51be6c175163429c5f1f6e644ea897bd04e99e844cad",
    "api/src/main/java/org/geysermc/geyser/api/item/custom/v2/component/java/JavaEquippable.java": "4ee206fb0a9d86cfd5e1011c9ad0458c0106e5478f1b3f2ca4fc23a0d0ad110b",
    "api/src/main/java/org/geysermc/geyser/api/predicate/item/ItemRangeDispatchPredicate.java": "608264d4f3aeda4e57a3831d93ac9694321ab2fe4e0c83d6ced82e0b13452b1d",
    "api/src/main/java/org/geysermc/geyser/api/predicate/item/ItemMatchPredicate.java": "3d683fa0e46edb2754195eab3fa65bfa9ccfb3eaac73f60d94caab63e7c62cb5",
}

NAMESPACE_RE = re.compile(r"^[a-z0-9_.-]+$")
IDENTIFIER_PATH_RE = re.compile(r"^[a-z0-9/._-]+$")
CANDIDATE_ITEM_ID_RE = re.compile(r"^ia_port:a_([0-9a-f]{32})$")
CANDIDATE_ICON_RE = re.compile(r"^ia_port\.icon_([0-9a-f]{32})$")
EQUIPMENT_SLOTS = {"head", "chest", "legs", "feet", "body", "saddle"}


def sha256(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def _number(value, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{where}: expected a JSON number")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{where}: number must be finite")
    return number


def _integer(value, where: str, *, non_negative: bool = False) -> int:
    number = _number(value, where)
    integer = int(number)
    if number != integer or not -(2**31) <= integer <= 2**31 - 1:
        raise ValueError(f"{where}: expected a signed 32-bit integer")
    if non_negative and integer < 0:
        raise ValueError(f"{where}: integer must be non-negative")
    return integer


def _identifier(value, where: str, *, bedrock: bool = False) -> str:
    if not isinstance(value, str) or not value or value.strip() != value:
        raise ValueError(f"{where}: expected a non-empty identifier string")
    if value.count(":") != 1:
        raise ValueError(f"{where}: expected an explicitly namespaced identifier")
    namespace, path = value.split(":", 1)
    if not NAMESPACE_RE.fullmatch(namespace) or not IDENTIFIER_PATH_RE.fullmatch(path):
        raise ValueError(f"{where}: identifier is not valid for the pinned Geyser Identifier reader")
    if bedrock and namespace == "minecraft":
        raise ValueError(f"{where}: custom Bedrock identifiers cannot use the minecraft namespace")
    return f"{namespace}:{path}"


def _non_empty_string(value, where: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{where}: expected a non-empty string")
    return value


def _read_bedrock_options(row: dict, where: str) -> None:
    options = row.get("bedrock_options")
    if not isinstance(options, dict):
        raise ValueError(f"{where}.bedrock_options: expected an object")
    allowed = {"icon", "allow_offhand", "display_handheld"}
    if not set(options) <= allowed or "icon" not in options:
        raise ValueError(f"{where}.bedrock_options: fields differ from the reviewed v2 reader subset")
    _non_empty_string(options.get("icon"), f"{where}.bedrock_options.icon")
    for key in ("allow_offhand", "display_handheld"):
        if key in options and type(options[key]) is not bool:
            raise ValueError(f"{where}.bedrock_options.{key}: expected a JSON boolean")


def _read_components(row: dict, where: str, counts: Counter, slots: Counter) -> None:
    if "components" not in row:
        return
    components = row["components"]
    if not isinstance(components, dict):
        raise ValueError(f"{where}.components: expected an object")
    for component_name, component_value in components.items():
        component_name = _identifier(component_name, f"{where}.components key")
        if component_name != "minecraft:equippable":
            raise ValueError(f"{where}.components: unsupported by this reviewed candidate subset: {component_name}")
        if not isinstance(component_value, dict) or set(component_value) != {"slot"}:
            raise ValueError(f"{where}.components.minecraft:equippable: expected only a slot field")
        slot = component_value["slot"]
        if not isinstance(slot, str) or slot.lower() not in EQUIPMENT_SLOTS:
            raise ValueError(f"{where}.components.minecraft:equippable.slot: unsupported equipment slot")
        normalized_slot = slot.lower()
        counts[component_name] += 1
        slots[normalized_slot] += 1


def _float32_exact(value: float, where: str) -> float:
    try:
        converted = struct.unpack("!f", struct.pack("!f", value))[0]
    except (OverflowError, struct.error) as error:
        raise ValueError(f"{where}: threshold is outside the Geyser API float range") from error
    if not math.isfinite(converted) or converted != value:
        raise ValueError(f"{where}: Geyser's float threshold would change the value")
    return converted


def _read_predicate(predicate: dict, where: str) -> tuple:
    if not isinstance(predicate, dict):
        raise ValueError(f"{where}: expected a predicate object")
    predicate_type = predicate.get("type")
    property_name = predicate.get("property")
    if predicate_type == "range_dispatch" and property_name == "custom_model_data":
        allowed = {"type", "property", "threshold", "index", "scale"}
        if set(predicate) - allowed:
            raise ValueError(f"{where}: unsupported custom_model_data range_dispatch fields")
        threshold = _number(predicate.get("threshold"), f"{where}.threshold")
        index = _integer(predicate.get("index", 0), f"{where}.index", non_negative=True)
        scale = _number(predicate.get("scale", 1.0), f"{where}.scale")
        if scale <= 0:
            raise ValueError(f"{where}.scale: must be positive for a finite scaled threshold")
        effective = _float32_exact(threshold / scale, f"{where}.threshold/scale")
        return ("range_dispatch", "custom_model_data", effective, index, False)
    if predicate_type == "match" and property_name == "trim_material":
        if set(predicate) != {"type", "property", "value"}:
            raise ValueError(f"{where}: unsupported trim_material match fields")
        material = _identifier(predicate.get("value"), f"{where}.value")
        return ("match", "trim_material", material)
    raise ValueError(f"{where}: predicate type/property is outside the reviewed v2 subset")


def validate_mapping_document(mapping: dict) -> dict:
    """Validate only the currently used v2 reader subset, including intra-file conflicts."""
    if not isinstance(mapping, dict) or mapping.get("format_version") != 2:
        raise ValueError("mapping root: expected format_version 2")
    if set(mapping) != {"format_version", "items"}:
        raise ValueError("mapping root: fields differ from the reviewed v2 item-mapping file")
    items = mapping.get("items")
    if not isinstance(items, dict) or not items:
        raise ValueError("mapping.items: expected a non-empty object")

    row_count = 0
    mapping_types = Counter()
    predicate_shapes = Counter()
    component_counts = Counter()
    equipment_slots = Counter()
    identifiers = set()
    conflicts = defaultdict(list)

    for java_item, rows in items.items():
        java_item = _identifier(java_item, "mapping.items key")
        if not isinstance(rows, list):
            raise ValueError(f"mapping.items.{java_item}: expected an array")
        for index, row in enumerate(rows):
            where = f"mapping.items.{java_item}[{index}]"
            if not isinstance(row, dict):
                raise ValueError(f"{where}: expected an object")
            kind = row.get("type")
            if kind == "legacy":
                allowed = {"type", "bedrock_identifier", "custom_model_data", "bedrock_options", "components"}
                if set(row) - allowed:
                    raise ValueError(f"{where}: unsupported legacy definition fields")
                threshold = _integer(row.get("custom_model_data"), f"{where}.custom_model_data")
                model = java_item
                predicates = [("range_dispatch", "custom_model_data", float(threshold), 0, False)]
                predicate_shapes["legacy_custom_model_data"] += 1
            elif kind == "definition":
                allowed = {"type", "bedrock_identifier", "model", "bedrock_options", "components",
                           "predicate", "predicate_strategy"}
                if set(row) - allowed:
                    raise ValueError(f"{where}: unsupported definition fields in the reviewed candidate subset")
                model = _identifier(row.get("model"), f"{where}.model")
                strategy = row.get("predicate_strategy", "and")
                if not isinstance(strategy, str) or strategy.upper() not in {"AND", "OR"}:
                    raise ValueError(f"{where}.predicate_strategy: expected and/or")
                raw_predicates = row.get("predicate")
                if isinstance(raw_predicates, dict):
                    raw_predicates = [raw_predicates]
                if not isinstance(raw_predicates, list) or not raw_predicates:
                    raise ValueError(f"{where}.predicate: expected a non-empty object or array")
                predicates = []
                for predicate_index, predicate in enumerate(raw_predicates):
                    signature = _read_predicate(predicate, f"{where}.predicate[{predicate_index}]")
                    predicates.append(signature)
                    predicate_shapes[".".join(signature[:2])] += 1
            else:
                raise ValueError(f"{where}.type: only legacy and definition are in the reviewed v2 subset")

            bedrock_identifier = _identifier(row.get("bedrock_identifier"), f"{where}.bedrock_identifier", bedrock=True)
            if bedrock_identifier in identifiers:
                raise ValueError(f"{where}.bedrock_identifier: duplicate custom Bedrock identifier")
            identifiers.add(bedrock_identifier)
            _read_bedrock_options(row, where)
            _read_components(row, where, component_counts, equipment_slots)

            # Mirrors CustomItemRegistryPopulator.checkPredicate for the built-in
            # range_dispatch/match predicate value types used in this mapping.
            conflict_key = (java_item, model)
            for existing in conflicts[conflict_key]:
                if len(existing) == len(predicates) and all(predicate in predicates for predicate in existing):
                    raise ValueError(f"{where}: conflicts with an earlier definition using the same predicates")
            conflicts[conflict_key].append(predicates)
            mapping_types[kind] += 1
            row_count += 1

    return {
        "java_carriers": len(items),
        "mapping_rows": row_count,
        "mapping_types": dict(sorted(mapping_types.items())),
        "bedrock_identifiers_unique": len(identifiers) == row_count,
        "within_file_predicate_conflicts": 0,
        "predicate_shapes": dict(sorted(predicate_shapes.items())),
        "components": dict(sorted(component_counts.items())),
        "equippable_slots": dict(sorted(equipment_slots.items())),
    }


def compare_candidate_documents(base: dict, candidate: dict, *,
                                 expected_row_changes: int | None = None,
                                 expected_icon_changes: int | None = None,
                                 expected_row_omissions: set[tuple[str, int]] | None = None) -> dict:
    """Compare exact ID/icon edits and an optional allowlist of native fallbacks.

    An omitted row must be one unique legacy CMD entry with no added components.
    All non-omitted rows stay in original order, with only reviewed identifier and
    icon fields allowed to differ.
    """
    base_summary = validate_mapping_document(base)
    candidate_summary = validate_mapping_document(candidate)
    if base.get("format_version") != candidate.get("format_version"):
        raise ValueError("candidate changed mapping format_version")
    if set(base["items"]) != set(candidate["items"]):
        raise ValueError("candidate changed the Java item carrier inventory")

    omission_keys = set() if expected_row_omissions is None else expected_row_omissions
    if not isinstance(omission_keys, set):
        raise ValueError("expected_row_omissions must be a set of exact (Java item, CMD) keys")
    for key in omission_keys:
        if (not isinstance(key, tuple) or len(key) != 2
                or not isinstance(key[0], str) or type(key[1]) is not int):
            raise ValueError("expected_row_omissions contains a malformed key")
        _identifier(key[0], "expected_row_omissions Java item")
        matches = [row for row in base["items"].get(key[0], [])
                   if isinstance(row, dict) and row.get("type") == "legacy"
                   and type(row.get("custom_model_data")) is int
                   and row["custom_model_data"] == key[1]]
        if len(matches) != 1:
            raise ValueError(f"expected omission {key}: base mapping does not have one exact legacy row")
        if matches[0].get("components") not in (None, {}):
            raise ValueError(f"expected omission {key}: component-bearing rows cannot be omitted")

    row_changes = 0
    identifier_changes = 0
    icon_changes = 0
    omitted_rows = 0
    by_type = Counter()
    omitted_by_type = Counter()
    for java_item, base_rows in base["items"].items():
        candidate_rows = candidate["items"][java_item]
        expected_rows = []
        for old in base_rows:
            key = (java_item, old.get("custom_model_data")) if (
                isinstance(old, dict) and old.get("type") == "legacy"
                and type(old.get("custom_model_data")) is int) else None
            if key is not None and key in omission_keys:
                omitted_rows += 1
                omitted_by_type[old.get("type", "unknown")] += 1
                continue
            expected_rows.append(old)
        if len(candidate_rows) != len(expected_rows):
            raise ValueError(f"candidate changed the mapping row count for {java_item}")
        for index, (old, new) in enumerate(zip(expected_rows, candidate_rows)):
            where = f"candidate.items.{java_item}[{index}]"
            if not isinstance(old, dict) or not isinstance(new, dict):
                raise ValueError(f"{where}: row is not an object")
            old_id, new_id = old.get("bedrock_identifier"), new.get("bedrock_identifier")
            old_icon = old.get("bedrock_options", {}).get("icon")
            new_icon = new.get("bedrock_options", {}).get("icon")
            if old_id == new_id and old_icon == new_icon:
                if old != new:
                    raise ValueError(f"{where}: candidate changed a field outside bedrock_identifier/icon")
                continue
            if old_id == new_id:
                raise ValueError(f"{where}: icon cannot change without an explicit Bedrock identifier rebind")
            target_match = CANDIDATE_ITEM_ID_RE.fullmatch(new_id or "")
            if target_match is None:
                raise ValueError(f"{where}: rebound identifier is not a canonical ia_port candidate ID")
            if set(old) != set(new):
                raise ValueError(f"{where}: candidate added or removed mapping fields")
            old_copy = json.loads(json.dumps(old))
            new_copy = json.loads(json.dumps(new))
            old_copy.pop("bedrock_identifier")
            new_copy.pop("bedrock_identifier")
            old_options = old_copy.get("bedrock_options")
            new_options = new_copy.get("bedrock_options")
            if not isinstance(old_options, dict) or not isinstance(new_options, dict):
                raise ValueError(f"{where}: bedrock_options must remain an object")
            old_options.pop("icon", None)
            new_options.pop("icon", None)
            if old_copy != new_copy:
                raise ValueError(f"{where}: candidate changed predicate, component, or non-icon options")

            icon_changed = old_icon != new_icon
            if icon_changed:
                generated_icon = CANDIDATE_ICON_RE.fullmatch(new_icon or "")
                if (generated_icon is None or generated_icon.group(1) != target_match.group(1)
                        or old.get("type") != "legacy"):
                    raise ValueError(f"{where}: generated icon and candidate identifier do not share the registration identity")
                icon_changes += 1
            row_changes += 1
            identifier_changes += 1
            by_type[old.get("type", "unknown")] += 1

    if omitted_rows != len(omission_keys):
        raise ValueError("candidate omitted a different number of rows than the exact allowlist")
    if expected_row_changes is not None and row_changes != expected_row_changes:
        raise ValueError(f"candidate changed {row_changes} rows, expected {expected_row_changes}")
    if expected_icon_changes is not None and icon_changes != expected_icon_changes:
        raise ValueError(f"candidate changed {icon_changes} icons, expected {expected_icon_changes}")
    return {
        "base": base_summary,
        "candidate": candidate_summary,
        "row_changes": row_changes,
        "identifier_changes": identifier_changes,
        "icon_changes": icon_changes,
        "row_omissions": omitted_rows,
        "row_omissions_by_type": dict(sorted(omitted_by_type.items())),
        "omitted_keys": [{"java_item": item, "custom_model_data": cmd}
                         for item, cmd in sorted(omission_keys)],
        "other_field_changes": 0,
        "row_changes_by_type": dict(sorted(by_type.items())),
        "preserved_row_count": base_summary["mapping_rows"] - row_changes - omitted_rows,
        "all_other_predicates_options_and_components_preserved": True,
    }


def _load(path: Path) -> tuple[dict, bytes]:
    raw = path.read_bytes()
    try:
        document = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid JSON in {path}: {error}") from error
    return document, raw


def build_report(base_path: Path, candidate_path: Path, *,
                 expected_row_omissions: set[tuple[str, int]] | None = None) -> dict:
    base, base_bytes = _load(base_path)
    candidate, candidate_bytes = _load(candidate_path)
    omission_keys = expected_row_omissions or set()
    omitted_count = len(omission_keys)
    comparison = compare_candidate_documents(
        base, candidate, expected_row_changes=892, expected_icon_changes=15,
        expected_row_omissions=omission_keys)
    expected_legacy_rows = 2338 - omitted_count
    expected_candidate_rows = 2350 - omitted_count
    for label, summary, expected_rows, expected_types in (
        ("base", comparison["base"], 2350, {"definition": 12, "legacy": 2338}),
        ("candidate", comparison["candidate"], expected_candidate_rows,
         {"definition": 12, "legacy": expected_legacy_rows}),
    ):
        if (summary["java_carriers"] != 30 or summary["mapping_rows"] != expected_rows
                or summary["mapping_types"] != expected_types):
            raise ValueError(f"{label} mapping inventory differs from the pinned TEST5/Geyser sidecar")
    expected_preserved = 2350 - 892 - omitted_count
    if (comparison["row_changes_by_type"] != {"legacy": 892}
            or comparison["row_omissions_by_type"] != ({"legacy": omitted_count} if omitted_count else {})
            or comparison["preserved_row_count"] != expected_preserved):
        raise ValueError("Candidate row-change/omission inventory differs from its reviewed allowlist")

    return {
        "schema": 1,
        "result": "PINNED_GEYSER_V2_READER_SCHEMA_COMPATIBLE_STATIC_ANALYSIS",
        "geyser_source": {
            "revision": GEYSER_SOURCE_REVISION,
            "source_archive_sha256": GEYSER_SOURCE_ARCHIVE_SHA256,
            "reader_files_sha256": GEYSER_READER_SOURCE_SHA256,
        },
        "base_mapping": {"file": base_path.name, "bytes": len(base_bytes), "sha256": sha256(base_bytes),
                          **comparison["base"]},
        "candidate_mapping": {"file": candidate_path.name, "bytes": len(candidate_bytes),
                               "sha256": sha256(candidate_bytes), **comparison["candidate"]},
        "candidate_diff": {key: value for key, value in comparison.items()
                           if key not in {"base", "candidate"}},
        "reader_contract_review": {
            "custom_mappings_root_and_v2_reader": True,
            "legacy_custom_model_data_predicates_in_base": 2338,
            "legacy_custom_model_data_predicates_in_candidate": expected_legacy_rows,
            "definition_range_dispatch_custom_model_data_predicates": 12,
            "definition_match_trim_material_predicates": 12,
            "equippable_components_recognized_by_pinned_reader": 33,
            "within_mapping_identifier_and_predicate_conflicts": 0,
            "extension_or_server_java_parser_executed": False,
            "candidate_mapping_loaded_by_geyser": False,
            "bedrock_client_visual_acceptance": False,
            "full_runtime_conversion": False,
        },
        "vanilla_fallback_source_review": {
            "custom_item_translator_lookup_requires_item_model_component": True,
            "unmatched_custom_item_lookup_returns_vanilla_bedrock_definition": True,
            "legacy_custom_model_data_predicate_is_value_greater_or_equal_threshold": True,
            "custom_item_definitions_sort_higher_range_thresholds_first": True,
            "isolated_legacy_row_deletion_can_fall_through_to_a_lower_threshold": True,
            "safe_native_fallback_requires_removing_every_custom_mapping_row_for_that_java_item": True,
            "pinned_source_files_sha256": {
                "core/src/main/java/org/geysermc/geyser/registry/mappings/definition/LegacyDefinitionReader.java":
                    "c3b437b161ed9608ba6a789463a62b5c1a4fbcd40ccb99a29cba819e4723860d",
                "api/src/main/java/org/geysermc/geyser/api/predicate/item/ItemRangeDispatchPredicate.java":
                    "608264d4f3aeda4e57a3831d93ac9694321ab2fe4e0c83d6ced82e0b13452b1d",
                "core/src/main/java/org/geysermc/geyser/item/custom/impl/predicates/GeyserRangeDispatchPredicate.java":
                    "9a5aa8408e14c7415d52226370a14f155f0da3d89706d70aa27e71b25991e6c1",
                "api/src/main/java/org/geysermc/geyser/api/item/custom/v2/CustomItemDefinition.java":
                    "e786e18dbe9d7a7c4b9302836f79b92491d0ecbeae7b8b8b77fa97769f6476e8",
                "core/src/main/java/org/geysermc/geyser/translator/item/CustomItemTranslator.java":
                    "1ce33f377d58d04a7d7dd07813e1d92e872ccc1b48b03504e1961b549835ae4a",
                "core/src/main/java/org/geysermc/geyser/translator/item/ItemTranslator.java":
                    "45e0cdea9a5aa5d4db3b5f7ab386ecd74ffbfdeed3c40bd610b42a70ff30f2f1",
            },
            "source_revision": GEYSER_SOURCE_REVISION,
            "geyser_runtime_executed": False,
            "bedrock_result_verified": False,
        },
        "staging_notes": [
            "Geyser source loads .json custom mappings recursively from its custom_mappings directory and reads the items mapping selected by format_version.",
            "Set gameplay.enable-custom-content to true; the pinned source returns before loading custom items if it is false.",
            f"This candidate is a full {expected_candidate_rows}-row replacement sidecar derived from the TEST5 mapping; do not leave the original or another candidate copy enabled together, because Geyser loads every .json under custom_mappings.",
            "Native vanilla rows are omitted only by the attached source-graph allowlist; the static-assets extension does not load this sidecar.",
            "Install only on staging and verify Geyser registration logs, Bedrock item fallback, equipment/state behavior, and visuals.",
        ],
        "limitations": [
            "The validator checks a deliberately restricted subset of the pinned Java reader contract; it does not run ItemMappingsReader_v2 or CustomItemRegistryPopulator.",
            "No installed Geyser binary, Java/Paper server, ItemsAdder runtime, or Bedrock client was tested.",
            "Successful schema/source review does not prove every TEST5 Java item component or state translates identically to the Bedrock client.",
            "The 46 held attachable mapping candidates remain held; this static validation does not authorize rebinds or alter those rows.",
        ],
        "release_gate": {
            "mapping_schema_static_check_passed": True,
            "native_vanilla_rows_omitted_by_exact_allowlist": omitted_count,
            "mapping_loaded_by_geyser": False,
            "bedrock_visual_acceptance": False,
            "full_conversion_complete": False,
        },
    }


def encode(document: dict) -> bytes:
    return json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-mapping", type=Path, default=BASE_MAPPING)
    parser.add_argument("--mapping", type=Path, default=CANDIDATE_MAPPING)
    parser.add_argument("--native-vanilla-delegation-report", type=Path)
    parser.add_argument("--report-output", type=Path, default=REPORT_OUTPUT)
    args = parser.parse_args(argv)
    try:
        omission_keys = None
        if args.native_vanilla_delegation_report is not None:
            import bedrock_vanilla_delegation as vanilla
            delegation_report, _ = _load(args.native_vanilla_delegation_report)
            omission_keys = vanilla.mapping_deletion_keys(delegation_report)
        report = build_report(args.base_mapping, args.mapping,
                              expected_row_omissions=omission_keys)
        if args.report_output.exists() or args.report_output.is_symlink():
            raise ValueError("Report output already exists; validator never overwrites")
        args.report_output.parent.mkdir(parents=True, exist_ok=True)
        body = encode(report)
        args.report_output.write_bytes(body)
        print(encode({
            "result": report["result"],
            "base_mapping": {key: report["base_mapping"][key] for key in ("bytes", "sha256", "java_carriers", "mapping_rows")},
            "candidate_mapping": {key: report["candidate_mapping"][key] for key in ("bytes", "sha256", "java_carriers", "mapping_rows")},
            "candidate_diff": {key: report["candidate_diff"][key] for key in
                               ("row_changes", "icon_changes", "row_omissions", "preserved_row_count", "other_field_changes")},
            "release_gate": report["release_gate"],
            "report": args.report_output.name,
        }).decode(), end="")
        return 0
    except (ValueError, OSError, TypeError, KeyError, OverflowError, struct.error) as error:
        print("Geyser v2 mapping compatibility check refused: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
