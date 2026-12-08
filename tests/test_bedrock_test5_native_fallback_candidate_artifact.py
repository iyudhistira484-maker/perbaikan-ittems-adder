from __future__ import annotations

import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
MAPPING = ROOT / "deliverables/ItemsAdder-TEST5-26.3-items_v2-static-assets-native-fallback-candidate.json"
REPORT = ROOT / "reports/bedrock-test5-geyser-native-fallback-candidate.json"
BASE_MAPPING = ROOT / "deliverables/ItemsAdder-TEST5-26.3-items_v2.json"
STATIC_MAPPING = ROOT / "deliverables/ItemsAdder-TEST5-26.3-items_v2-static-assets-candidate.json"
STATIC_PACK = ROOT / "deliverables/ItemsAdder-TEST5-26.3-geyser-static-assets-candidate.mcpack"
STATIC_EXTENSION = ROOT / "deliverables/ItemsAdder-TEST5-26.3-geyser-static-assets-candidate-extension.jar"
ATTACHABLE_INDEX = ROOT / "reports/bedrock-attachable-index.json.gz"
EQUIPMENT_INDEX = ROOT / "reports/bedrock-equipment-index.json.gz"

sys.path.insert(0, str(ROOT / "tools"))
import bedrock_vanilla_delegation as vanilla  # noqa: E402
import validate_geyser_v2_mapping_candidate as validator  # noqa: E402


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class NativeFallbackCandidateArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        required = (MAPPING, REPORT, BASE_MAPPING, STATIC_MAPPING, STATIC_PACK, STATIC_EXTENSION,
                    ATTACHABLE_INDEX, EQUIPMENT_INDEX)
        if any(not path.is_file() for path in required):
            raise unittest.SkipTest("Build the explicit native-fallback sidecar before artifact tests")
        cls.mapping_bytes = MAPPING.read_bytes()
        cls.mapping = json.loads(cls.mapping_bytes)
        cls.report_bytes = REPORT.read_bytes()
        cls.report = json.loads(cls.report_bytes)

    def test_mapping_hash_diff_and_static_gates_match_the_report(self):
        record = self.report["geyser_mapping_candidate"]
        self.assertEqual(record["file"], MAPPING.name)
        self.assertEqual(record["bytes"], len(self.mapping_bytes))
        self.assertEqual(record["sha256"], hashlib.sha256(self.mapping_bytes).hexdigest())
        self.assertEqual(self.report["result"],
                         "BUILT_TEST5_STATIC_CANDIDATE_WITH_SOURCE_VERIFIED_VANILLA_FALLBACKS_RUNTIME_PENDING")
        self.assertEqual(self.mapping["items"]["minecraft:golden_apple"], [])
        self.assertEqual(record["mapping_rows"], 2347)
        self.assertEqual(record["native_vanilla_legacy_rows_omitted"], 3)
        self.assertEqual(record["unchanged_rows_preserved"], 1455)
        self.assertEqual(self.report["geyser_mapping_validation"]["candidate_diff"]["row_changes"], 892)
        self.assertEqual(self.report["geyser_mapping_validation"]["candidate_diff"]["row_omissions"], 3)
        self.assertEqual(self.report["geyser_mapping_validation"]["candidate_diff"]["icon_changes"], 15)
        self.assertEqual(self.report["geyser_mapping_validation"]["candidate_mapping"]["mapping_rows"], 2347)
        self.assertFalse(record["candidate_mapping_installed_or_loaded"])
        self.assertFalse(record["loaded_by_extension"])
        self.assertFalse(self.report["release_gate"]["full_conversion_complete"])
        self.assertFalse(self.report["runtime_acceptance"]["candidate_mapping_loaded_by_geyser"])
        self.assertFalse(self.report["runtime_acceptance"]["bedrock_client_visual_result_received"])
        self.assertFalse(self.report["runtime_acceptance"]["staging_server_modified_by_build"])

    def test_only_the_fully_native_golden_apple_mapping_is_removed(self):
        base = json.loads(BASE_MAPPING.read_text())
        static = json.loads(STATIC_MAPPING.read_text())
        comparison = validator.compare_candidate_documents(
            base,
            self.mapping,
            expected_row_changes=892,
            expected_icon_changes=15,
            expected_row_omissions={
                ("minecraft:golden_apple", 1000),
                ("minecraft:golden_apple", 1001),
                ("minecraft:golden_apple", 1002),
            },
        )
        self.assertEqual(comparison["row_omissions_by_type"], {"legacy": 3})
        self.assertEqual(comparison["preserved_row_count"], 1455)
        self.assertEqual(static["items"]["minecraft:golden_apple"], [
            row for row in base["items"]["minecraft:golden_apple"]
        ])
        self.assertEqual(len(static["items"]["minecraft:golden_apple"]), 3)
        self.assertEqual(self.mapping["items"]["minecraft:golden_apple"], [])

    def test_static_source_proof_keeps_all_other_vanilla_contexts_held(self):
        delegation = self.report["vanilla_delegation"]
        self.assertEqual(delegation["summary"]["pending_non_authored_vanilla_contexts"], 75)
        self.assertEqual(delegation["summary"]["native_vanilla_contexts_delegated"], 1)
        self.assertEqual(delegation["summary"]["native_vanilla_contexts_held"], 74)
        self.assertEqual(delegation["summary"]["fully_delegated_java_items"], ["minecraft:golden_apple"])
        self.assertEqual(len(delegation["mapping_rows_to_omit"]), 3)
        self.assertEqual(len(delegation["mapping_rows_held"]), 175)
        self.assertEqual(delegation["delegated_contexts"][0]["model"], "minecraft:item/golden_apple")
        self.assertFalse(delegation["summary"]["live_geyser_runtime_tested"])
        self.assertFalse(delegation["summary"]["bedrock_visual_acceptance"])
        self.assertTrue(self.report["geyser_mapping_validation"]["vanilla_fallback_source_review"][
            "legacy_custom_model_data_predicate_is_value_greater_or_equal_threshold"])
        self.assertTrue(self.report["geyser_mapping_validation"]["vanilla_fallback_source_review"][
            "safe_native_fallback_requires_removing_every_custom_mapping_row_for_that_java_item"])

    def test_vanilla_context_inventory_reconciles_with_equipment_stage(self):
        attachable = json.loads(gzip.decompress(ATTACHABLE_INDEX.read_bytes()))
        equipment = json.loads(gzip.decompress(EQUIPMENT_INDEX.read_bytes()))
        contexts = {row["id"]: row for row in attachable["contexts"]}
        self.assertEqual(len(contexts), len(attachable["contexts"]))
        self.assertEqual(Counter(row["status"] for row in contexts.values()), {
            "PENDING_CONTEXT_ADAPTER": 1195,
            "EXPERIMENTAL_LINKED_ATTACHABLE_NOT_REGISTERED": 923,
            "PENDING_NON_AUTHORED_CONTEXT": 90,
        })

        updates = equipment["context_updates"]
        update_by_id = {row["id"]: row for row in updates}
        self.assertEqual(len(updates), 15)
        self.assertEqual(len(update_by_id), 15)
        self.assertEqual({row["status"] for row in updates}, {
            "EXPERIMENTAL_GENERATED_ICON_ATTACHABLE_NOT_REGISTERED"
        })
        update_models = Counter(row["signature"]["model"].split(":", 1)[0] for row in updates)
        self.assertEqual(update_models, {"_iainternal": 7, "null_armor": 4, "darkness_armor": 4})
        for update in updates:
            prior = contexts[update["id"]]
            self.assertEqual(prior["status"], "PENDING_NON_AUTHORED_CONTEXT")
            self.assertIn("PENDING_GENERATED_LAYER_EXTRUSION_AND_GUI_ADAPTER", prior["reasons"])
            self.assertEqual(prior["signature"], update["signature"])
            self.assertFalse(update["geyser_registration_created"])
            self.assertFalse(update["native_client_tested"])

        pending_generated = equipment["pending_generated_contexts"]
        pending_ids = {row["context_id"] for row in pending_generated}
        self.assertEqual(len(pending_generated), 26)
        self.assertEqual(len(pending_ids), 26)
        self.assertFalse(pending_ids & set(update_by_id))
        for pending in pending_generated:
            prior = contexts[pending["context_id"]]
            self.assertEqual(pending["status"], "PENDING_VANILLA_GENERATED_DELEGATION")
            self.assertEqual(prior["status"], "PENDING_NON_AUTHORED_CONTEXT")
            self.assertEqual(prior["signature"]["model"], pending["model"])
            self.assertIn("PENDING_GENERATED_LAYER_EXTRUSION_AND_GUI_ADAPTER", prior["reasons"])

        # The equipment-stage updates advance 15 generated icon contexts from
        # the original 90 pending rows; 75 remain in the vanilla fallback audit.
        post_equipment_pending = [row for row in contexts.values()
                                  if row["status"] == "PENDING_NON_AUTHORED_CONTEXT"
                                  and row["id"] not in update_by_id]
        self.assertEqual(len(post_equipment_pending), 75)
        vanilla_models = [row for row in post_equipment_pending
                          if row["signature"]["model"].startswith(("minecraft:item/", "minecraft:block/"))]
        self.assertEqual(len(vanilla_models), 75)
        reference_contexts = [row for row in vanilla_models
                              if "PENDING_VANILLA_REFERENCE_MODEL" in row["reasons"]]
        generated_contexts = [row for row in vanilla_models
                              if "PENDING_GENERATED_LAYER_EXTRUSION_AND_GUI_ADAPTER" in row["reasons"]]
        self.assertEqual(len(reference_contexts), 49)
        self.assertEqual({row["id"] for row in generated_contexts}, pending_ids)

        analyzed = self.report["vanilla_delegation"]
        audited_ids = {row["context_id"] for row in analyzed["delegated_contexts"]}
        audited_ids.update(row["context_id"] for row in analyzed["held_contexts"])
        self.assertEqual(audited_ids, {row["id"] for row in vanilla_models})
        self.assertEqual(len(audited_ids), 75)
        self.assertEqual(len(analyzed["delegated_contexts"]), 1)
        self.assertEqual(len(analyzed["held_contexts"]), 74)

        contracts = equipment["registration_contracts"]
        self.assertEqual(len(contracts), 15)
        self.assertEqual({row["bedrock_identifier"] for row in contracts},
                         {row["native_identifier_candidate"] for row in updates})
        self.assertTrue(all(not row["registered_or_extension_loaded"]
                            and not row["live_component_compatibility_verified"]
                            for row in contracts))
        static_mapping = json.loads(STATIC_MAPPING.read_text())
        update_by_identifier = {row["native_identifier_candidate"]: row for row in updates}
        for contract in contracts:
            java_item = contract["java_item"]
            cmd = int(contract["lower_inclusive"])
            static_rows = [row for row in static_mapping["items"][java_item]
                           if row.get("type") == "legacy" and row.get("custom_model_data") == cmd]
            candidate_rows = [row for row in self.mapping["items"][java_item]
                              if row.get("type") == "legacy" and row.get("custom_model_data") == cmd]
            self.assertEqual(len(static_rows), 1)
            self.assertEqual(candidate_rows, static_rows)
            row = candidate_rows[0]
            self.assertEqual(row["bedrock_identifier"], contract["bedrock_identifier"])
            self.assertEqual(row["bedrock_options"]["icon"], contract["icon"])
            update = update_by_identifier[contract["bedrock_identifier"]]
            slot = update["worn_slot"]
            if slot is None:
                self.assertNotIn("components", row)
            else:
                geyser_slot = {"helmet": "head", "chestplate": "chest",
                               "leggings": "legs", "boots": "feet"}[slot]
                self.assertEqual(row["components"]["minecraft:equippable"]["slot"], geyser_slot)

    def test_reuses_the_unmodified_static_assets_pack_and_extension(self):
        reused = self.report["reused_static_assets_candidate"]
        pack = reused["resource_pack"]
        extension = reused["extension"]
        self.assertEqual(pack["sha256"], sha256(STATIC_PACK))
        self.assertEqual(extension["sha256"], sha256(STATIC_EXTENSION))
        self.assertTrue(pack["reused_static_assets_candidate"])
        self.assertFalse(extension["loads_this_mapping_sidecar"])
        self.assertEqual(reused["original_static_assets_mapping"]["sha256"], sha256(STATIC_MAPPING))
        self.assertFalse(self.report["release_gate"]["candidate_mapping_installed_or_loaded"])

    def test_source_allowlist_reconstructs_the_exact_golden_apple_row_set(self):
        keys = vanilla.mapping_deletion_keys(self.report["vanilla_delegation"])
        self.assertEqual(keys, {
            ("minecraft:golden_apple", 1000),
            ("minecraft:golden_apple", 1001),
            ("minecraft:golden_apple", 1002),
        })
        self.assertEqual(self.report["geyser_mapping_candidate"]["sha256"],
                         hashlib.sha256(MAPPING.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
