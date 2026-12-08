from __future__ import annotations

import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import bedrock_vanilla_delegation as delegation  # noqa: E402
import build_bedrock_test5_vanilla_fallback_candidate as builder  # noqa: E402
from bedrock_target import encode  # noqa: E402


class NativeFallbackMappingBuilderTests(unittest.TestCase):
    def _fixture(self):
        graph = {
            "model": {
                "type": "minecraft:range_dispatch",
                "property": "minecraft:custom_model_data",
                "entries": [
                    {"threshold": 7.0, "model": {
                        "type": "minecraft:model", "model": "minecraft:item/paper"}},
                ],
                "fallback": {"type": "minecraft:model", "model": "minecraft:item/paper"},
            }
        }
        graph_path = "assets/minecraft/items/paper.json"
        leaf = graph["model"]["entries"][0]["model"]
        context = {
            "id": "a" * 32,
            "status": "PENDING_NON_AUTHORED_CONTEXT",
            "reasons": ["PENDING_VANILLA_REFERENCE_MODEL"],
            "signature": {"model": "minecraft:item/paper", "tints": []},
            "occurrences": [{
                "graph": graph_path,
                "pointer": "/model/entries/0/model",
                "node_sha256": delegation._sha256(encode(leaf)),
            }],
        }
        base = {
            "format_version": 2,
            "items": {
                "minecraft:paper": [
                    {"type": "legacy", "bedrock_identifier": "itemsadder:paper_7",
                     "custom_model_data": 7, "bedrock_options": {"icon": "paper_7"}},
                ],
                "minecraft:stone": [
                    {"type": "legacy", "bedrock_identifier": "itemsadder:stone_8",
                     "custom_model_data": 8, "bedrock_options": {"icon": "stone_8"}},
                ],
            },
        }
        with patch.multiple(
            delegation,
            EXPECTED_SOURCE_CONTEXTS=1,
            EXPECTED_SOURCE_MAPPING_ROWS=1,
            EXPECTED_DELEGATED_CONTEXTS=1,
            EXPECTED_HELD_CONTEXTS=0,
            EXPECTED_SAFE_MAPPING_ROWS=1,
            EXPECTED_HELD_MAPPING_ROWS=0,
        ):
            report = delegation.analyze_native_vanilla_delegations(
                [context], [graph_path], lambda _: encode(graph), base, [])
        return base, report

    def test_only_allowlisted_base_row_is_removed_and_order_of_others_is_kept(self):
        base, report = self._fixture()
        derived, comparison = builder.apply_native_fallback_omissions(
            base, copy.deepcopy(base), report, set(),
            expected_row_changes=0, expected_icon_changes=0, expected_omissions=1)
        self.assertEqual(derived["items"]["minecraft:paper"], [])
        self.assertEqual(derived["items"]["minecraft:stone"], base["items"]["minecraft:stone"])
        self.assertEqual(comparison["row_omissions"], 1)
        self.assertEqual(comparison["preserved_row_count"], 1)

    def test_rebound_key_cannot_also_be_removed_as_vanilla_fallback(self):
        base, report = self._fixture()
        with self.assertRaisesRegex(ValueError, "overlap static rebind changes"):
            builder.apply_native_fallback_omissions(
                base, copy.deepcopy(base), report, {("minecraft:paper", 7)},
                expected_row_changes=0, expected_icon_changes=0, expected_omissions=1)

    def test_changed_candidate_row_is_not_removed_under_a_base_source_ledger(self):
        base, report = self._fixture()
        changed = copy.deepcopy(base)
        changed["items"]["minecraft:paper"][0]["bedrock_identifier"] = "itemsadder:changed"
        with self.assertRaisesRegex(ValueError, "already changed in the static candidate"):
            builder.apply_native_fallback_omissions(
                base, changed, report, set(),
                expected_row_changes=0, expected_icon_changes=0, expected_omissions=1)

    def test_stale_source_row_digest_refuses_candidate_build(self):
        base, report = self._fixture()
        tampered = copy.deepcopy(report)
        tampered["mapping_rows_to_omit"][0]["base_row_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "source-ledgered base row"):
            builder.apply_native_fallback_omissions(
                base, copy.deepcopy(base), tampered, set(),
                expected_row_changes=0, expected_icon_changes=0, expected_omissions=1)


if __name__ == "__main__":
    unittest.main()
