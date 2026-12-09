from __future__ import annotations

import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/bedrock-test5-geyser-v2-java-reader.json"
HARNESS = ROOT / "tests/java/org/itemsadder/port/geyserv2/GeyserV2ReaderHarness.java"
REGISTRY_HARNESS = ROOT / "tests/java/org/itemsadder/port/geyserv2/GeyserV2RegistryConflictHarness.java"
RUNNER = ROOT / "tools/test_geyser_v2_java_reader.py"
SOURCE_EXTRACTOR = ROOT / "tools/registry_conflict_method_extractor.py"
FIXTURE_ROOT = ROOT / "tests/fixtures/geyser-v2-java-reader/java"
CANDIDATE = ROOT / "deliverables/ItemsAdder-TEST5-26.3-items_v2-static-assets-native-fallback-candidate.json"
RESULT = "PINNED_GEYSER_V2_JAVA_ITEM_MAPPINGS_READER_EXECUTED_WITH_TEST_API_PROVIDERS_NOT_LIVE_GEYSER"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class GeyserV2JavaReaderReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(REPORT.read_text(encoding="utf-8"))

    def test_receipt_is_bound_to_current_harness_fixtures_and_candidate(self):
        self.assertEqual(self.report["result"], RESULT)
        self.assertEqual(self.report["candidate"]["sha256"], sha256(CANDIDATE))
        self.assertEqual(self.report["candidate"]["sha256"],
                         "1f052831715402914ec4c71e4a41a49540a639c8d04de58234e00876e604d5a3")
        self.assertEqual(self.report["compilation"]["reader_harness_sha256"], sha256(HARNESS))
        self.assertEqual(self.report["compilation"]["registry_harness_sha256"], sha256(REGISTRY_HARNESS))
        self.assertEqual(self.report["compilation"]["python_runner_sha256"], sha256(RUNNER))
        self.assertEqual(self.report["compilation"]["registry_method_extractor_sha256"], sha256(SOURCE_EXTRACTOR))
        fixture_receipts = self.report["compilation"]["fixture_sha256"]
        fixture_paths = {path.relative_to(FIXTURE_ROOT).as_posix(): sha256(path)
                         for path in FIXTURE_ROOT.rglob("*.java")}
        self.assertEqual(fixture_receipts, fixture_paths)
        source_hashes = self.report["compilation"]["source_hashes"]
        self.assertEqual(source_hashes[
            "org/geysermc/geyser/registry/mappings/versions/item/ItemMappingsReader_v2.java"],
            "21ba1d1548377f1e069390240760be4fa4931745d7fd43eb151d60e0a63b785f")
        self.assertEqual(source_hashes[
            "org/geysermc/geyser/registry/populator/CustomItemRegistryPopulator.java"],
            "743abac2fbc15a094c2c51be6c175163429c5f1f6e644ea897bd04e99e844cad")
        self.assertEqual(source_hashes[
            "org/geysermc/geyser/registry/populator/ItemRegistryPopulator.java"],
            "d5c7b6e44a823427946bb53634cb3e6fc82de3db21f779594c1fc73bb7cd3368")
        self.assertEqual(source_hashes[
            "org/geysermc/geyser/translator/item/CustomItemTranslator.java"],
            "1ce33f377d58d04a7d7dd07813e1d92e872ccc1b48b03504e1961b549835ae4a")

    def test_reader_consumed_every_row_and_parsed_candidate_predicates_components(self):
        execution = self.report["java_reader_execution"]
        self.assertEqual(execution["parser_entrypoint"],
                         "org.geysermc.geyser.registry.mappings.versions.item.ItemMappingsReader_v2.read")
        self.assertEqual(execution["source_revision"], "dad26db885a0a5ef53f244a4e1b635b5f275d7a2")
        self.assertEqual(execution["input_carriers"], 30)
        self.assertEqual(execution["input_rows"], 2347)
        self.assertEqual(execution["parsed_callbacks"], 2347)
        self.assertEqual(execution["legacy_rows"], 2335)
        self.assertEqual(execution["definition_rows"], 12)
        self.assertEqual(execution["reader_logged_errors"], 0)
        self.assertEqual(execution["range_dispatch_predicates"], 2347)
        self.assertEqual(execution["trim_material_predicates"], 12)
        self.assertEqual(execution["equippable_components"], 33)
        self.assertEqual(execution["empty_carriers"], ["minecraft:golden_apple"])

    def test_pinned_registry_conflict_and_dispatch_source_probes(self):
        execution = self.report["registry_conflict_execution"]
        self.assertEqual(execution["result"],
                         "PINNED_GEYSER_CUSTOM_ITEM_CONFLICT_AND_DISPATCH_SOURCE_PROBES_PASSED_NOT_LIVE_REGISTRY")
        self.assertEqual(execution["candidate_carriers"], 4)
        self.assertEqual(execution["candidate_definition_rows"], 12)
        self.assertEqual(execution["candidate_definition_registry_acceptances"], 12)
        self.assertTrue(all(execution["conflict_cases"][key] is True for key in (
            "duplicate_identical_predicate_pair_rejected",
            "duplicate_bedrock_identifier_rejected",
            "two_unpredicated_definitions_rejected",
            "different_carrier_keys_are_independent",
            "distinct_overlapping_candidate_thresholds_accepted",
        )))
        self.assertEqual(execution["conflict_cases"]["warnings_captured_for_unpredicated_override_test"], 1)
        dispatch = execution["dispatch_cases"]
        self.assertEqual(dispatch["selection_cases"], 28)
        self.assertEqual(dispatch["non_quartz_no_match_cases"], 4)
        self.assertEqual(dispatch["v1_vanilla_model_fallback_cases"], 4)
        self.assertIn("does not mean the v2 candidate has V1 mappings", dispatch["v1_fallback_case_note"])
        self.assertEqual(dispatch["translator_early_exit_cases"], 4)
        self.assertEqual(dispatch["complete_source_extracted_translator_method_calls"], 40)
        self.assertIn("complete source-extracted CustomItemTranslator.getCustomItem body", dispatch["selection_method"])
        self.assertEqual(dispatch["cmd_samples"], [2007.99, 2008.0, 9999.99,
                                                  10000.0, 10000.5, 10001.0, 11000.0])
        self.assertEqual(len(dispatch["sort_order_bedrock_identifiers_by_carrier"]), 4)
        self.assertIn("all three candidate thresholds", execution["overlap_note"])
        extraction = self.report["compilation"]["registry_probe_source_extraction"]
        self.assertEqual(set(extraction), {
            "validateVanillaOverride", "checkPredicate", "CustomItemDefinitionComparator"})
        translator_extraction = self.report["compilation"]["translator_source_extraction"]
        self.assertEqual(translator_extraction["line"], 60)
        self.assertEqual(len(translator_extraction["source_sha256"]), 64)
        self.assertEqual(len(translator_extraction["compiled_adapted_sha256"]), 64)
        self.assertEqual(len(self.report["compilation"]["registry_probe_generated_sha256"]), 64)
        self.assertEqual(len(self.report["compilation"]["translator_probe_generated_sha256"]), 64)

    def test_receipt_does_not_promote_source_probes_to_runtime_acceptance(self):
        gates = self.report["runtime_acceptance"]
        self.assertTrue(all(value is False for value in gates.values()))
        scope_note = self.report["java_reader_execution"]["scope_note"]
        self.assertIn("component-dispatch registry", scope_note)
        self.assertIn("separate top-level registry_conflict_execution", scope_note)
        self.assertTrue(self.report["result"].endswith("_NOT_LIVE_GEYSER"))
        self.assertTrue(any("CustomItemRegistryPopulator.populate" in item
                            and "are not run" in item
                            for item in self.report["test_seams_and_exclusions"]))
        registry_scope = self.report["registry_conflict_execution"]["scope_note"]
        self.assertIn("complete getCustomItem method body", registry_scope)
        self.assertIn("no core bootstrap or live registration", registry_scope)


if __name__ == "__main__":
    unittest.main()
