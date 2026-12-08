from __future__ import annotations

import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import bedrock_vanilla_delegation as delegation  # noqa: E402
from bedrock_target import encode  # noqa: E402


class NativeVanillaDelegationTests(unittest.TestCase):
    GRAPH = "assets/minecraft/items/paper.json"
    MODEL = "minecraft:item/paper"

    def _fixture(self, *, entry_model=None, mapping_components=None, pointer="/model/entries/0/model"):
        leaf = {"type": "minecraft:model", "model": self.MODEL}
        selected_entry = entry_model if entry_model is not None else leaf
        document = {
            "model": {
                "type": "minecraft:range_dispatch",
                "property": "minecraft:custom_model_data",
                "index": 0,
                "entries": [{"threshold": 7.0, "model": selected_entry}],
                "fallback": leaf,
            }
        }
        if pointer.endswith("/cases/0/model"):
            source_node = document["model"]["entries"][0]["model"]["cases"][0]["model"]
        else:
            source_node = document["model"]["entries"][0]["model"]
        context = {
            "id": "a" * 32,
            "status": "PENDING_NON_AUTHORED_CONTEXT",
            "reasons": ["PENDING_VANILLA_REFERENCE_MODEL"],
            "signature": {"model": self.MODEL, "tints": []},
            "occurrences": [{
                "graph": self.GRAPH,
                "pointer": pointer,
                "node_sha256": delegation._sha256(encode(source_node)),
            }],
        }
        mapping_row = {
            "type": "legacy",
            "bedrock_identifier": "itemsadder:paper_7",
            "custom_model_data": 7,
            "bedrock_options": {"icon": "paper_7"},
        }
        if mapping_components is not None:
            mapping_row["components"] = copy.deepcopy(mapping_components)
        mapping = {"format_version": 2, "items": {"minecraft:paper": [mapping_row]}}
        return context, encode(document), mapping

    def _analyze(self, context, graph_body, mapping, *, bedrock_members=(),
                 expected_delegated=None, expected_safe_rows=None):
        row_has_components = bool(mapping["items"]["minecraft:paper"][0].get("components"))
        expected_delegated = (0 if row_has_components else 1) if expected_delegated is None else expected_delegated
        expected_safe_rows = (0 if row_has_components else 1) if expected_safe_rows is None else expected_safe_rows
        with patch.multiple(
            delegation,
            EXPECTED_SOURCE_CONTEXTS=1,
            EXPECTED_SOURCE_MAPPING_ROWS=1,
            EXPECTED_DELEGATED_CONTEXTS=expected_delegated,
            EXPECTED_HELD_CONTEXTS=1 - expected_delegated,
            EXPECTED_SAFE_MAPPING_ROWS=expected_safe_rows,
            EXPECTED_HELD_MAPPING_ROWS=1 - expected_safe_rows,
        ):
            return delegation.analyze_native_vanilla_delegations(
                [context], [self.GRAPH], lambda _: graph_body, mapping, bedrock_members)

    def test_exact_native_cmd_row_is_delegated_and_ledgered(self):
        context, graph_body, mapping = self._fixture()
        report = self._analyze(context, graph_body, mapping)
        self.assertEqual(report["summary"]["native_vanilla_contexts_delegated"], 1)
        self.assertEqual(report["summary"]["custom_mapping_rows_to_omit"], 1)
        self.assertEqual(delegation.mapping_deletion_keys(report, expected_count=1), {("minecraft:paper", 7)})
        self.assertEqual(report["delegated_contexts"][0]["source_occurrences"][0]["pointer"],
                         "/model/entries/0/model")

    def test_component_bearing_row_and_its_context_remain_held(self):
        component = {"minecraft:equippable": {"slot": "head"}}
        context, graph_body, mapping = self._fixture(mapping_components=component)
        report = self._analyze(context, graph_body, mapping)
        self.assertEqual(report["summary"]["native_vanilla_contexts_held"], 1)
        self.assertEqual(report["summary"]["custom_mapping_rows_to_omit"], 0)
        self.assertIn("mapping_row_adds_unreviewed_components",
                      report["mapping_rows_held"][0]["hold_reasons"])
        self.assertEqual(delegation.mapping_deletion_keys(report, expected_count=0), set())

    def test_any_non_native_sibling_outcome_holds_the_whole_cmd_row(self):
        entry_model = {
            "type": "minecraft:select",
            "property": "minecraft:display_context",
            "cases": [
                {"when": "gui", "model": {"type": "minecraft:model", "model": self.MODEL}},
                {"when": "firstperson_righthand", "model": {
                    "type": "minecraft:model", "model": "itemsadder:custom_pickaxe"}},
            ],
            "fallback": {"type": "minecraft:model", "model": self.MODEL},
        }
        pointer = "/model/entries/0/model/cases/0/model"
        context, graph_body, mapping = self._fixture(entry_model=entry_model, pointer=pointer)
        report = self._analyze(context, graph_body, mapping,
                               expected_delegated=0, expected_safe_rows=0)
        self.assertEqual(report["summary"]["custom_mapping_rows_to_omit"], 0)
        self.assertIn("cmd_branch_has_non_native_or_unsupported_outcome",
                      report["mapping_rows_held"][0]["hold_reasons"])

    def test_bedrock_pack_model_override_blocks_fallback(self):
        context, graph_body, mapping = self._fixture()
        report = self._analyze(
            context, graph_body, mapping,
            bedrock_members={"assets/minecraft/models/item/paper.json"},
            expected_delegated=0, expected_safe_rows=0)
        self.assertEqual(report["summary"]["custom_mapping_rows_to_omit"], 0)
        self.assertIn("vanilla_model_member_overridden_by_bedrock_candidate_pack",
                      report["held_contexts"][0]["hold_reasons"])

    def test_changed_source_leaf_hash_is_rejected(self):
        context, graph_body, mapping = self._fixture()
        context["occurrences"][0]["node_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "leaf hash differs"):
            self._analyze(context, graph_body, mapping)

    def test_deletion_ledger_rejects_duplicate_or_component_bearing_entries(self):
        context, graph_body, mapping = self._fixture()
        report = self._analyze(context, graph_body, mapping)
        tampered = copy.deepcopy(report)
        tampered["mapping_rows_to_omit"].append(copy.deepcopy(tampered["mapping_rows_to_omit"][0]))
        tampered["summary"]["custom_mapping_rows_to_omit"] = 2
        with self.assertRaisesRegex(ValueError, "duplicates a mapping key"):
            delegation.mapping_deletion_keys(tampered, expected_count=1)

        tampered = copy.deepcopy(report)
        tampered["mapping_rows_to_omit"][0]["base_row_has_components"] = True
        with self.assertRaisesRegex(ValueError, "not authorized"):
            delegation.mapping_deletion_keys(tampered, expected_count=1)


if __name__ == "__main__":
    unittest.main()
