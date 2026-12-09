from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import audit_bedrock_test5_native_fallback_holds as audit  # noqa: E402


class Test5NativeFallbackHoldAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = audit.build_audit_report()
        cls.markdown = audit.render_markdown(cls.report)

    def test_recomputed_ledger_covers_all_held_contexts_and_mapping_rows(self):
        summary = self.report["summary"]
        self.assertEqual(summary["source_vanilla_contexts_reviewed"], 75)
        self.assertEqual(summary["source_vanilla_contexts_delegated"], 1)
        self.assertEqual(summary["source_vanilla_contexts_held"], 74)
        self.assertEqual(summary["source_java_item_cmd_keys_reviewed"], 178)
        self.assertEqual(summary["source_legacy_rows_held"], 175)
        self.assertEqual(len(self.report["held_contexts"]), 74)
        self.assertEqual(len(self.report["held_mapping_rows"]), 175)
        self.assertEqual(
            {row["context_id"] for row in self.report["held_contexts"]},
            {context_id for row in self.report["held_mapping_rows"]
             for context_id in row["context_ids"]},
        )

    def test_every_held_carrier_fails_whole_graph_and_has_unmapped_legacy_rows(self):
        summary = self.report["summary"]
        carriers = self.report["held_carriers"]
        self.assertEqual(len(carriers), 26)
        self.assertEqual(summary["held_carriers_with_non_native_complete_graphs"], 26)
        self.assertEqual(summary["held_carriers_with_unrepresented_legacy_rows"], 26)
        self.assertEqual(summary["additional_omissions_authorized_by_current_whole_item_legacy_rule"], 0)
        for carrier in carriers:
            self.assertFalse(carrier["complete_graph_review"]["safe"])
            self.assertEqual(carrier["complete_graph_review"]["reason"],
                             "complete_source_item_graph_has_non_native_or_unsupported_outcome")
            self.assertTrue(carrier["base_legacy_cmds_without_source_context"])

    def test_component_and_definition_holds_are_counted_without_overstating_row_components(self):
        summary = self.report["summary"]
        self.assertEqual(summary["held_source_rows_with_individual_components"], 12)
        self.assertEqual(summary["held_source_rows_with_item_component_gate"], 136)
        self.assertEqual(summary["definition_rows_on_held_carriers"], 12)
        held_with_components = [row for row in self.report["held_mapping_rows"]
                                if row["base_row_has_components"]]
        self.assertEqual(len(held_with_components), 12)
        self.assertTrue(all(row["java_item"] in {
            "minecraft:leather_helmet", "minecraft:leather_chestplate",
            "minecraft:leather_leggings", "minecraft:leather_boots",
        } for row in held_with_components))

    def test_context_inventory_splits_vanilla_trim_and_generated_contexts_exactly(self):
        summary = self.report["summary"]
        self.assertEqual(summary["held_context_prior_reason_counts"], {
            "PENDING_GENERATED_LAYER_EXTRUSION_AND_GUI_ADAPTER": 25,
            "PENDING_VANILLA_REFERENCE_MODEL": 49,
        })
        self.assertEqual(summary["held_contexts_leather_trim"], 44)
        self.assertEqual(summary["held_contexts_vanilla_reference_nonleather"], 5)
        self.assertEqual(summary["held_contexts_generated_leather_base"], 4)
        self.assertEqual(summary["held_contexts_generated_leather_horse_armor"], 1)
        self.assertEqual(summary["held_contexts_generated_potion_tint"], 1)
        self.assertEqual(summary["held_contexts_generated_other"], 19)
        self.assertEqual(summary["held_contexts_generated_total"], 25)

    def test_candidate_diff_and_runtime_boundary_are_explicit_in_audit_document(self):
        diff = self.report["mapping_candidate_diff"]
        self.assertEqual(diff["row_changes"], 892)
        self.assertEqual(diff["icon_changes"], 15)
        self.assertEqual(diff["row_omissions"], 3)
        self.assertEqual(diff["held_source_rows_unchanged_from_base"], 175)
        self.assertFalse(self.report["summary"]["mapping_candidate_installed_or_loaded"])
        self.assertFalse(self.report["summary"]["live_geyser_parser_executed"])
        self.assertFalse(self.report["summary"]["bedrock_visual_acceptance"])
        text = self.markdown.decode("utf-8")
        self.assertIn("no additional omission is authorized", text)
        self.assertIn("not Geyser parser execution", text)
        self.assertIn("minecraft:golden_apple", self.report["delegated_contexts"][0]["java_item_candidates"])

    def test_published_json_and_markdown_match_recomputed_audit(self):
        self.assertEqual(json.loads(audit.JSON_OUTPUT.read_text()), self.report)
        self.assertEqual(audit.MARKDOWN_OUTPUT.read_bytes(), self.markdown)


if __name__ == "__main__":
    unittest.main()
