from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import validate_geyser_v2_mapping_candidate as validator  # noqa: E402


class GeyserV2MappingCandidateValidationTests(unittest.TestCase):
    def setUp(self):
        self.base = json.loads(validator.BASE_MAPPING.read_text())
        self.candidate = json.loads(validator.CANDIDATE_MAPPING.read_text())

    def test_real_base_and_candidate_match_the_pinned_v2_reader_subset(self):
        base_summary = validator.validate_mapping_document(self.base)
        candidate_summary = validator.validate_mapping_document(self.candidate)
        self.assertEqual(base_summary["java_carriers"], 30)
        self.assertEqual(base_summary["mapping_rows"], 2350)
        self.assertEqual(base_summary["mapping_types"], {"definition": 12, "legacy": 2338})
        self.assertEqual(candidate_summary, base_summary)
        self.assertEqual(candidate_summary["predicate_shapes"], {
            "legacy_custom_model_data": 2338,
            "match.trim_material": 12,
            "range_dispatch.custom_model_data": 12,
        })
        self.assertEqual(candidate_summary["components"], {"minecraft:equippable": 33})
        self.assertEqual(candidate_summary["equippable_slots"], {
            "chest": 8, "feet": 8, "head": 9, "legs": 8,
        })

    def test_candidate_diff_changes_only_892_ids_and_15_generated_icons(self):
        comparison = validator.compare_candidate_documents(
            self.base, self.candidate, expected_row_changes=892, expected_icon_changes=15)
        self.assertEqual(comparison["row_changes_by_type"], {"legacy": 892})
        self.assertEqual(comparison["preserved_row_count"], 1458)
        self.assertEqual(comparison["identifier_changes"], 892)
        self.assertEqual(comparison["icon_changes"], 15)
        self.assertEqual(comparison["other_field_changes"], 0)
        self.assertTrue(comparison["all_other_predicates_options_and_components_preserved"])

    def test_report_is_explicitly_static_and_keeps_full_runtime_gate_closed(self):
        report = validator.build_report(validator.BASE_MAPPING, validator.CANDIDATE_MAPPING)
        self.assertEqual(report["result"], "PINNED_GEYSER_V2_READER_SCHEMA_COMPATIBLE_STATIC_ANALYSIS")
        self.assertFalse(report["reader_contract_review"]["extension_or_server_java_parser_executed"])
        self.assertFalse(report["reader_contract_review"]["candidate_mapping_loaded_by_geyser"])
        self.assertTrue(report["vanilla_fallback_source_review"]["legacy_custom_model_data_predicate_is_value_greater_or_equal_threshold"])
        self.assertTrue(report["vanilla_fallback_source_review"]["safe_native_fallback_requires_removing_every_custom_mapping_row_for_that_java_item"])
        self.assertFalse(report["release_gate"]["full_conversion_complete"])
        self.assertEqual(report["geyser_source"]["revision"], validator.GEYSER_SOURCE_REVISION)

    def test_fractional_or_out_of_range_legacy_custom_model_data_is_rejected(self):
        broken = copy.deepcopy(self.base)
        broken["items"]["minecraft:bow"][0]["custom_model_data"] = 10000.5
        with self.assertRaisesRegex(ValueError, "signed 32-bit integer"):
            validator.validate_mapping_document(broken)

        broken = copy.deepcopy(self.base)
        broken["items"]["minecraft:bow"][0]["custom_model_data"] = 2**31
        with self.assertRaisesRegex(ValueError, "signed 32-bit integer"):
            validator.validate_mapping_document(broken)

    def test_unsupported_predicate_component_and_minecraft_custom_id_are_rejected(self):
        broken_predicate = copy.deepcopy(self.base)
        definition = next(row for rows in broken_predicate["items"].values() for row in rows
                          if row["type"] == "definition")
        definition["predicate"][0]["property"] = "bundle_fullness"
        with self.assertRaisesRegex(ValueError, "outside the reviewed v2 subset"):
            validator.validate_mapping_document(broken_predicate)

        broken_component = copy.deepcopy(self.base)
        legacy = next(row for rows in broken_component["items"].values() for row in rows
                      if row.get("components"))
        legacy["components"]["minecraft:unknown"] = {}
        with self.assertRaisesRegex(ValueError, "unsupported by this reviewed candidate subset"):
            validator.validate_mapping_document(broken_component)

        broken_identifier = copy.deepcopy(self.base)
        broken_identifier["items"]["minecraft:bow"][0]["bedrock_identifier"] = "minecraft:forbidden"
        with self.assertRaisesRegex(ValueError, "cannot use the minecraft namespace"):
            validator.validate_mapping_document(broken_identifier)

    def test_duplicate_registration_predicate_is_rejected(self):
        mapping = {
            "format_version": 2,
            "items": {
                "minecraft:paper": [
                    {
                        "type": "legacy",
                        "bedrock_identifier": "itemsadder:first",
                        "custom_model_data": 7,
                        "bedrock_options": {"icon": "paper", "allow_offhand": True},
                    },
                    {
                        "type": "legacy",
                        "bedrock_identifier": "itemsadder:second",
                        "custom_model_data": 7,
                        "bedrock_options": {"icon": "paper_2", "allow_offhand": False},
                    },
                ],
            },
        }
        with self.assertRaisesRegex(ValueError, "same predicates"):
            validator.validate_mapping_document(mapping)

    def test_candidate_diff_rejects_predicate_component_and_option_drift(self):
        for field in ("custom_model_data", "components", "bedrock_options"):
            broken = copy.deepcopy(self.candidate)
            row = next(row for rows in broken["items"].values() for row in rows
                       if row.get("bedrock_identifier", "").startswith("ia_port:a_")
                       and not row.get("bedrock_options", {}).get("icon", "").startswith("ia_port.icon_"))
            if field == "custom_model_data":
                row[field] += 1
            elif field == "components":
                row[field] = {"minecraft:equippable": {"slot": "feet"}}
            else:
                row[field]["allow_offhand"] = not row[field]["allow_offhand"]
            with self.subTest(field=field), self.assertRaises(ValueError):
                validator.compare_candidate_documents(self.base, broken)

    def test_candidate_diff_rejects_row_addition_and_unrelated_icon_rebind(self):
        broken = copy.deepcopy(self.candidate)
        extra = copy.deepcopy(broken["items"]["minecraft:paper"][0])
        extra["bedrock_identifier"] = "ia_port:a_" + "f" * 32
        extra["custom_model_data"] = 999999
        extra["bedrock_options"]["icon"] = "ia_port.icon_" + "f" * 32
        broken["items"]["minecraft:paper"].append(extra)
        with self.assertRaisesRegex(ValueError, "row count"):
            validator.compare_candidate_documents(self.base, broken)

        broken = copy.deepcopy(self.candidate)
        row = next(row for rows in broken["items"].values() for row in rows
                   if row.get("bedrock_identifier", "").startswith("ia_port:a_")
                   and not row.get("bedrock_options", {}).get("icon", "").startswith("ia_port.icon_"))
        row["bedrock_options"]["icon"] = "ia_port.icon_" + row["bedrock_identifier"].removeprefix("ia_port:a_")
        with self.assertRaisesRegex(ValueError, "expected 15"):
            validator.compare_candidate_documents(self.base, broken, expected_icon_changes=15)

    def test_native_fallback_allowlist_removes_only_an_exact_component_free_legacy_row(self):
        base = {
            "format_version": 2,
            "items": {"minecraft:paper": [
                {"type": "legacy", "bedrock_identifier": "itemsadder:paper_7",
                 "custom_model_data": 7, "bedrock_options": {"icon": "paper_7"}},
                {"type": "legacy", "bedrock_identifier": "itemsadder:paper_8",
                 "custom_model_data": 8, "bedrock_options": {"icon": "paper_8"}},
            ]},
        }
        candidate = copy.deepcopy(base)
        candidate["items"]["minecraft:paper"].pop(0)
        comparison = validator.compare_candidate_documents(
            base, candidate, expected_row_changes=0, expected_icon_changes=0,
            expected_row_omissions={("minecraft:paper", 7)})
        self.assertEqual(comparison["row_omissions"], 1)
        self.assertEqual(comparison["row_omissions_by_type"], {"legacy": 1})
        self.assertEqual(comparison["preserved_row_count"], 1)
        self.assertEqual(comparison["candidate"]["mapping_rows"], 1)
        self.assertEqual(comparison["omitted_keys"], [
            {"java_item": "minecraft:paper", "custom_model_data": 7}])

    def test_native_fallback_allowlist_rejects_component_rows_and_unlisted_deletions(self):
        base = {
            "format_version": 2,
            "items": {"minecraft:paper": [
                {"type": "legacy", "bedrock_identifier": "itemsadder:paper_7",
                 "custom_model_data": 7, "bedrock_options": {"icon": "paper_7"},
                 "components": {"minecraft:equippable": {"slot": "head"}}},
                {"type": "legacy", "bedrock_identifier": "itemsadder:paper_8",
                 "custom_model_data": 8, "bedrock_options": {"icon": "paper_8"}},
            ]},
        }
        candidate = copy.deepcopy(base)
        candidate["items"]["minecraft:paper"].pop(0)
        with self.assertRaisesRegex(ValueError, "component-bearing rows cannot be omitted"):
            validator.compare_candidate_documents(
                base, candidate, expected_row_omissions={("minecraft:paper", 7)})

        base["items"]["minecraft:paper"][0].pop("components")
        with self.assertRaisesRegex(ValueError, "row count"):
            validator.compare_candidate_documents(base, candidate)
        with self.assertRaisesRegex(ValueError, "one exact legacy row"):
            validator.compare_candidate_documents(
                base, candidate, expected_row_omissions={("minecraft:paper", 9)})

    def test_full_native_fallback_can_leave_an_empty_java_carrier_array(self):
        base = {
            "format_version": 2,
            "items": {"minecraft:golden_apple": [
                {"type": "legacy", "bedrock_identifier": "itemsadder:apple_1000",
                 "custom_model_data": 1000, "bedrock_options": {"icon": "apple_1000"}},
            ]},
        }
        candidate = {"format_version": 2, "items": {"minecraft:golden_apple": []}}
        comparison = validator.compare_candidate_documents(
            base, candidate, expected_row_changes=0, expected_icon_changes=0,
            expected_row_omissions={("minecraft:golden_apple", 1000)})
        self.assertEqual(comparison["candidate"]["java_carriers"], 1)
        self.assertEqual(comparison["candidate"]["mapping_rows"], 0)
        self.assertEqual(comparison["row_omissions"], 1)


if __name__ == "__main__":
    unittest.main()
