from __future__ import annotations

import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_bedrock_test5_static_candidate as candidate  # noqa: E402


class StaticAssetCandidateReconciliationTests(unittest.TestCase):
    def test_atlas_merge_preserves_all_legacy_entries_and_rejects_alias_conflicts(self):
        original = {
            "format_version": "1.0.0",
            "resource_pack_name": "TEST5 base",
            "texture_name": "atlas.items",
            "custom_metadata": {"keep": True},
            "texture_data": {
                "itemsadder.old_one": {"textures": "textures/items/old_one"},
                "minecraft:paper": {"textures": "textures/items/paper"},
            },
        }
        base_body = candidate.encode(original)
        additions = {"ia_port.icon_0123456789abcdef0123456789abcdef": {
            "textures": "textures/ia_port/source/0123456789abcdef0123456789abcdef"}}
        merged_body, report = candidate.merge_item_texture_atlas(base_body, additions)
        merged = json.loads(merged_body)
        self.assertEqual(merged["texture_data"]["itemsadder.old_one"], original["texture_data"]["itemsadder.old_one"])
        self.assertEqual(merged["texture_data"]["minecraft:paper"], original["texture_data"]["minecraft:paper"])
        self.assertEqual(merged["texture_data"][next(iter(additions))], next(iter(additions.values())))
        self.assertEqual(merged["custom_metadata"], original["custom_metadata"])
        self.assertEqual(report, {
            "base_entry_count": 2,
            "added_entry_count": 1,
            "merged_entry_count": 3,
            "base_entries_preserved": True,
        })
        self.assertEqual(json.loads(base_body), original)

        with self.assertRaisesRegex(ValueError, "aliases collide"):
            candidate.merge_item_texture_atlas(base_body, {
                "minecraft:paper": {"textures": "textures/ia_port/replacement"}})
        with self.assertRaisesRegex(ValueError, "contribution is malformed"):
            candidate.merge_item_texture_atlas(base_body, {"ia_port.bad": {"textures": 3}})

    def test_combined_pack_keeps_base_atlas_and_uses_target_bedrock_pack_version(self):
        manifest = {
            "format_version": 2,
            "header": {"name": "TEST5", "description": "base", "uuid": "143730c1-c43f-5637-98e2-906090a67d1a",
                       "version": [1, 58, 65], "min_engine_version": [1, 21, 0]},
            "modules": [{"type": "resources", "description": "base", "uuid": "af87da8b-ece0-524b-9625-e7569fc1735a",
                         "version": [1, 58, 65]}],
        }
        base_atlas = {
            "format_version": "1.0.0", "resource_pack_name": "TEST5", "texture_name": "atlas.items",
            "texture_data": {"itemsadder.existing": {"textures": "textures/items/existing"}},
        }
        base_entries = {
            "manifest.json": candidate.encode(manifest),
            "textures/item_texture.json": candidate.encode(base_atlas),
            "textures/items/existing.png": b"original-item-icon",
        }
        base_report = {"bytes": 100, "sha256": "a" * 64, "file": "base.mcpack", "entry_count": 3,
                       "uuid": manifest["header"]["uuid"], "module_uuid": manifest["modules"][0]["uuid"],
                       "version": [1, 58, 65]}
        icon = "ia_port.icon_0123456789abcdef0123456789abcdef"
        additions = {icon: {"textures": "textures/ia_port/source/0123456789abcdef0123456789abcdef"}}
        payloads = {"textures/ia_port/source/0123456789abcdef0123456789abcdef.png": b"candidate-icon"}
        with patch.object(candidate.actor, "_base_pack_entries",
                          side_effect=lambda _: (dict(base_entries), copy.deepcopy(base_report))):
            packed, report = candidate.build_combined_static_pack(
                Path("ignored.mcpack"), payloads, additions, "static-assets.mcpack")
        with zipfile.ZipFile(io.BytesIO(packed)) as archive:
            self.assertIsNone(archive.testzip())
            atlas = json.loads(archive.read("textures/item_texture.json"))
            self.assertEqual(atlas["texture_data"]["itemsadder.existing"],
                             base_atlas["texture_data"]["itemsadder.existing"])
            self.assertEqual(atlas["texture_data"][icon], additions[icon])
            self.assertEqual(archive.read("textures/items/existing.png"), b"original-item-icon")
            self.assertEqual(archive.read(payloads.keys().__iter__().__next__()), b"candidate-icon")
            checked_manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(checked_manifest["header"]["version"], [1, 58, 66])
            self.assertEqual(checked_manifest["modules"][0]["version"], [1, 58, 66])
        self.assertTrue(report["item_texture_atlas_merge"]["base_entries_preserved"])
        self.assertEqual(report["reviewed_base_resource_updates"][0]["existing_entries_preserved"], 1)

    @staticmethod
    def _write_source_zip(path: Path):
        node = {"type": "model", "model": "test:paper_variant", "tints": []}
        following = {"type": "model", "model": "minecraft:paper", "tints": []}
        graph = {
            "model": {
                "type": "range_dispatch",
                "property": "custom_model_data",
                "index": 0,
                "scale": 1,
                "entries": [
                    {"threshold": 1.0, "model": node},
                    {"threshold": 2.0, "model": following},
                ],
            }
        }
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("assets/minecraft/items/paper.json", candidate.encode(graph))
            archive.writestr("assets/minecraft/items/stone.json", candidate.encode(graph))
        return node

    @staticmethod
    def _base_mapping() -> dict:
        return {
            "format_version": 2,
            "items": {
                "minecraft:paper": [
                    {
                        "type": "legacy",
                        "bedrock_identifier": "itemsadder:old_paper_1",
                        "custom_model_data": 1,
                        "bedrock_options": {"icon": "old_paper_icon", "allow_offhand": True},
                        "components": {"minecraft:equippable": {"slot": "head"}},
                    },
                    {
                        "type": "legacy",
                        "bedrock_identifier": "itemsadder:paper_3",
                        "custom_model_data": 3,
                        "bedrock_options": {"icon": "paper_3_icon", "allow_offhand": True},
                    },
                ],
                "minecraft:stone": [
                    {
                        "type": "legacy",
                        "bedrock_identifier": "itemsadder:old_stone_1",
                        "custom_model_data": 1,
                        "bedrock_options": {"icon": "old_stone_icon", "allow_offhand": True},
                        "components": {"minecraft:equippable": {"slot": "head"}},
                    },
                    {
                        "type": "legacy",
                        "bedrock_identifier": "itemsadder:stone_2",
                        "custom_model_data": 2,
                        "bedrock_options": {"icon": "stone_2_icon", "allow_offhand": True},
                    },
                ],
                "minecraft:quartz": [
                    {
                        "type": "legacy",
                        "bedrock_identifier": "itemsadder:old_generated_100",
                        "custom_model_data": 100,
                        "bedrock_options": {"icon": "old_generated_icon", "allow_offhand": True},
                        "components": {"minecraft:equippable": {"slot": "head"}},
                    },
                    {
                        "type": "legacy",
                        "bedrock_identifier": "itemsadder:quartz_101",
                        "custom_model_data": 101,
                        "bedrock_options": {"icon": "quartz_101_icon", "allow_offhand": True},
                    },
                ],
            },
        }

    def _prior_context(self, node: dict, *, context_id="a" * 32, graph="stone", occurrences=None):
        return {
            "id": context_id,
            "status": "EXPERIMENTAL_LINKED_ATTACHABLE_NOT_REGISTERED",
            "native_identifier_candidate": "ia_port:a_" + context_id,
            "occurrences": occurrences if occurrences is not None else [{
                "graph": "assets/minecraft/items/" + graph + ".json",
                "pointer": "/model/entries/0/model",
                "node_sha256": candidate.digest(candidate.encode(node)),
            }],
            "signature": {"model": "test:paper_variant", "tints": []},
        }

    def _build_mapping_with_temporary_contract(self, mapping_path: Path, source_path: Path,
                                               prior_contexts: list[dict], generated_contracts: list[dict],
                                               icon_keys: set[str], *,
                                               expected_prior: int, expected_holds: int):
        patches = (
            patch.object(candidate.actor, "_checked_input", side_effect=lambda path, expected: Path(path)),
            patch.object(candidate.actor, "validate_base_mapping", return_value={
                "mapping_types": {"legacy": 6, "definition": 0}}),
            patch.multiple(candidate,
                EXPECTED_MAPPING_CARRIERS=3,
                EXPECTED_MAPPING_ROWS=6,
                EXPECTED_SAFE_PRIOR_REBINDS=expected_prior,
                EXPECTED_GENERATED_ICONS=1,
                EXPECTED_TOTAL_REBINDS=expected_prior + 1,
                EXPECTED_UNMAPPED_PRIOR=expected_holds),
        )
        with patches[0], patches[1], patches[2]:
            return candidate.build_mapping_candidate(
                mapping_path, source_path, prior_contexts, generated_contracts, icon_keys)

    def test_conservative_mapping_rebind_keeps_all_other_legacy_fields_and_holds_conflicts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_path = root / "source.zip"
            node = self._write_source_zip(source_path)
            mapping_path = root / "mapping.json"
            original = self._base_mapping()
            original_bytes = candidate.encode(original)
            mapping_path.write_bytes(original_bytes)
            old_stone = copy.deepcopy(original["items"]["minecraft:stone"][0])
            old_generated = copy.deepcopy(original["items"]["minecraft:quartz"][0])
            generated_id = "c" * 32
            generated_contracts = [{
                "bedrock_identifier": "ia_port:a_" + generated_id,
                "java_item": "minecraft:quartz",
                "lower_inclusive": 100.0,
                "upper_exclusive": 101.0,
                "icon": "ia_port.icon_" + generated_id,
            }]
            contexts = [
                self._prior_context(node, context_id="a" * 32, graph="stone"),
                self._prior_context(node, context_id="b" * 32, graph="paper"),
                self._prior_context(node, context_id="d" * 32, occurrences=[]),
            ]
            body, result = self._build_mapping_with_temporary_contract(
                mapping_path, source_path, contexts, generated_contracts,
                {"ia_port.icon_" + generated_id}, expected_prior=1, expected_holds=2)
            updated = json.loads(body)

            rebound_stone = updated["items"]["minecraft:stone"][0]
            expected_stone = copy.deepcopy(old_stone)
            expected_stone["bedrock_identifier"] = "ia_port:a_" + "a" * 32
            self.assertEqual(rebound_stone, expected_stone)
            rebound_generated = updated["items"]["minecraft:quartz"][0]
            expected_generated = copy.deepcopy(old_generated)
            expected_generated["bedrock_identifier"] = "ia_port:a_" + generated_id
            expected_generated["bedrock_options"]["icon"] = "ia_port.icon_" + generated_id
            self.assertEqual(rebound_generated, expected_generated)
            self.assertEqual(updated["items"]["minecraft:paper"], original["items"]["minecraft:paper"])
            self.assertEqual(updated["items"]["minecraft:stone"][1], original["items"]["minecraft:stone"][1])
            self.assertEqual(sum(map(len, updated["items"].values())), 6)
            self.assertEqual(len({row["bedrock_identifier"] for rows in updated["items"].values() for row in rows}), 6)
            self.assertEqual(mapping_path.read_bytes(), original_bytes, "source mapping must remain untouched")
            self.assertEqual(result["report"]["rows_rebound_to_static_candidate_attachables"], 1)
            self.assertEqual(result["report"]["generated_icon_rows_rebound_and_icon_updated"], 1)
            self.assertEqual(result["report"]["unmapped_prior_candidate_reasons"], {
                "multiple_or_unsupported_source_occurrence": 1,
                "sidecar_interval_boundary_mismatch": 1,
            })

    def test_generated_registration_with_unresolved_interval_conflict_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_path = root / "source.zip"
            self._write_source_zip(source_path)
            mapping_path = root / "mapping.json"
            original_bytes = candidate.encode(self._base_mapping())
            mapping_path.write_bytes(original_bytes)
            generated_id = "e" * 32
            contract = {
                "bedrock_identifier": "ia_port:a_" + generated_id,
                "java_item": "minecraft:quartz",
                "lower_inclusive": 100.0,
                "upper_exclusive": 999.0,
                "icon": "ia_port.icon_" + generated_id,
            }
            with self.assertRaisesRegex(ValueError, "exact exclusive mapping interval"):
                self._build_mapping_with_temporary_contract(
                    mapping_path, source_path, [], [contract], {contract["icon"]},
                    expected_prior=0, expected_holds=0)
            self.assertEqual(mapping_path.read_bytes(), original_bytes)

    def test_mapping_row_match_requires_unique_legacy_lower_and_next_upper_threshold(self):
        mapping = self._base_mapping()
        row, reason = candidate._match_mapping_row(mapping, "minecraft:stone", 1.0, 2.0, set())
        self.assertIsNone(reason)
        self.assertEqual(row["bedrock_identifier"], "itemsadder:old_stone_1")
        self.assertIsNone(candidate._match_mapping_row(mapping, "minecraft:stone", 1.0, 3.0, set())[0])
        mapping["items"]["minecraft:stone"].append(copy.deepcopy(mapping["items"]["minecraft:stone"][0]))
        duplicate, duplicate_reason = candidate._match_mapping_row(mapping, "minecraft:stone", 1.0, 2.0, set())
        self.assertIsNone(duplicate)
        self.assertEqual(duplicate_reason, "no_unique_legacy_row")


if __name__ == "__main__":
    unittest.main()
