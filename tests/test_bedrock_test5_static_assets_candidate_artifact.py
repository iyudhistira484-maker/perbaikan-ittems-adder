from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import re
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "deliverables/ItemsAdder-TEST5-26.3-geyser-static-assets-candidate.mcpack"
EXTENSION = ROOT / "deliverables/ItemsAdder-TEST5-26.3-geyser-static-assets-candidate-extension.jar"
MAPPING = ROOT / "deliverables/ItemsAdder-TEST5-26.3-items_v2-static-assets-candidate.json"
BASE_PACK = ROOT / "deliverables/ItemsAdder-TEST5-26.3.mcpack"
BASE_MAPPING = ROOT / "deliverables/ItemsAdder-TEST5-26.3-items_v2.json"
REPORT = ROOT / "reports/bedrock-test5-geyser-static-assets-candidate.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class StaticAssetCandidateArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        required = (PACK, EXTENSION, MAPPING, BASE_PACK, BASE_MAPPING, REPORT)
        if any(not path.is_file() for path in required):
            raise unittest.SkipTest("Build the explicit TEST5 static-assets candidate before artifact tests")
        cls.report = json.loads(REPORT.read_text())
        cls.mapping = json.loads(MAPPING.read_text())
        cls.base_mapping = json.loads(BASE_MAPPING.read_text())

    def test_candidate_artifact_hashes_and_gates_match_the_build_report(self):
        for path, record in (
            (PACK, self.report["combined_pack"]),
            (EXTENSION, self.report["geyser_extension"]),
            (MAPPING, self.report["geyser_mapping_file"]),
        ):
            self.assertEqual(path.stat().st_size, record["bytes"])
            self.assertEqual(sha256(path), record["sha256"])
        self.assertEqual(self.report["result"], "BUILT_TEST5_STATIC_ASSET_CANDIDATE_NOT_FULL_RUNTIME_PORT")
        self.assertFalse(self.report["release_gate"]["full_conversion_complete"])
        self.assertTrue(self.report["release_gate"]["combined_static_resource_candidate_built"])
        self.assertFalse(self.report["release_gate"]["candidate_mapping_installed_or_loaded"])
        self.assertFalse(self.report["release_gate"]["bedrock_client_visual_acceptance"])
        self.assertFalse(self.report["release_gate"]["automatic_modelengine_runtime_bridge"])
        self.assertFalse(self.report["runtime_acceptance"]["staging_server_modified_by_build"])

    def test_candidate_pack_preserves_base_payloads_and_merges_only_reviewed_atlas_additions(self):
        report = self.report
        with zipfile.ZipFile(BASE_PACK) as base, zipfile.ZipFile(PACK) as candidate:
            self.assertIsNone(base.testzip())
            self.assertIsNone(candidate.testzip())
            base_names = set(base.namelist())
            candidate_names = set(candidate.namelist())
            self.assertEqual(len(candidate_names), len(candidate.namelist()))
            self.assertEqual(len(candidate_names), report["combined_pack"]["entry_count"])
            self.assertEqual(len(candidate_names) - len(base_names), report["combined_pack"]["new_resource_entries"])
            self.assertTrue(base_names.issubset(candidate_names))

            manifest = json.loads(candidate.read("manifest.json"))
            self.assertEqual(manifest["header"]["uuid"], report["combined_pack"]["header_uuid"])
            self.assertEqual(manifest["header"]["version"], [1, 58, 66])
            self.assertEqual(manifest["modules"][0]["version"], [1, 58, 66])

            for name in sorted(base_names - {"manifest.json", "textures/item_texture.json"}):
                self.assertEqual(candidate.read(name), base.read(name), f"Base resource changed: {name}")
            old_atlas = json.loads(base.read("textures/item_texture.json"))
            new_atlas = json.loads(candidate.read("textures/item_texture.json"))
            old_entries = old_atlas["texture_data"]
            new_entries = new_atlas["texture_data"]
            icon_additions = {
                change["new_icon"] for change in self.report["geyser_mapping_changes"]
                if change["icon_changed"]
            }
            self.assertEqual(len(icon_additions), 15)
            self.assertEqual(set(new_entries) - set(old_entries), icon_additions)
            for key, value in old_entries.items():
                self.assertEqual(new_entries[key], value, f"Existing atlas entry changed: {key}")
            for change in self.report["geyser_mapping_changes"]:
                if change["icon_changed"]:
                    self.assertIn(change["new_icon"], new_entries)
                    texture = new_entries[change["new_icon"]]["textures"] + ".png"
                    self.assertIn(texture, candidate_names)

            actor_entities = [name for name in candidate_names
                              if name.startswith("entity/ia_port/displays/") and name.endswith(".entity.json")]
            self.assertEqual(len(actor_entities), 1075)
            self.assertEqual(report["actor_stage"]["summary"]["whole_actor_holds"], 49)
            self.assertEqual(report["equipment_stage"]["summary"]["combined_regular_attachable_candidates"], 938)
            self.assertEqual(report["equipment_stage"]["summary"]["pending_regular_contexts"], 1270)

    def test_mapping_sidecar_changes_only_the_892_exact_reviewed_legacy_rows(self):
        changes = self.report["geyser_mapping_changes"]
        self.assertEqual(len(changes), 892)
        mapping_changes = {(row["java_item"], row["custom_model_data"]): row for row in changes}
        self.assertEqual(len(mapping_changes), 892)
        self.assertEqual(self.report["geyser_mapping_candidate"]["rows_rebound_to_static_candidate_attachables"], 877)
        self.assertEqual(self.report["geyser_mapping_candidate"]["generated_icon_rows_rebound_and_icon_updated"], 15)
        self.assertEqual(self.report["geyser_mapping_candidate"]["unmapped_prior_candidate_reasons"], {
            "multiple_or_unsupported_source_occurrence": 21,
            "no_unique_legacy_row": 2,
            "sidecar_interval_boundary_mismatch": 23,
        })

        self.assertEqual(self.mapping["format_version"], self.base_mapping["format_version"])
        self.assertEqual(set(self.mapping["items"]), set(self.base_mapping["items"]))
        changed = set()
        for java_item, original_rows in self.base_mapping["items"].items():
            candidate_rows = self.mapping["items"][java_item]
            self.assertEqual(len(candidate_rows), len(original_rows))
            for original, current in zip(original_rows, candidate_rows):
                key = (java_item, original.get("custom_model_data")) if original.get("type") == "legacy" else None
                change = mapping_changes.get(key) if key is not None else None
                if change is None:
                    self.assertEqual(current, original, f"Unreviewed mapping row changed: {java_item} {key}")
                    continue
                changed.add(key)
                expected = copy.deepcopy(original)
                self.assertEqual(expected["bedrock_identifier"], change["old_bedrock_identifier"])
                expected["bedrock_identifier"] = change["new_bedrock_identifier"]
                if change["icon_changed"]:
                    self.assertEqual(expected["bedrock_options"]["icon"], change["old_icon"])
                    expected["bedrock_options"]["icon"] = change["new_icon"]
                self.assertEqual(current, expected, f"Non-target mapping fields changed: {java_item} {key}")
        self.assertEqual(changed, set(mapping_changes))
        identifiers = [row["bedrock_identifier"] for rows in self.mapping["items"].values() for row in rows]
        self.assertEqual(len(identifiers), 2350)
        self.assertEqual(len(set(identifiers)), 2350)
        self.assertFalse(self.report["geyser_mapping_file"]["loaded_by_extension"])

    def test_candidate_extension_matches_pack_and_does_not_claim_runtime_parity(self):
        with zipfile.ZipFile(EXTENSION) as archive:
            self.assertIsNone(archive.testzip())
            names = archive.namelist()
            self.assertEqual(len(names), len(set(names)))
            self.assertFalse(any(name.startswith(("org/geysermc/", "org/bukkit/", "com/ticxo/", "org/joml/"))
                                 for name in names))
            descriptor = archive.read("extension.yml").decode("ascii")
            extension_name = next(line.split(":", 1)[1].strip()
                                  for line in descriptor.splitlines() if line.startswith("name:"))
            self.assertRegex(extension_name, r"^[A-Za-z_.-]+$")
            contract = json.loads(archive.read("META-INF/ia-port-test5-actor-candidate-contract.json"))
            self.assertEqual(contract["result"], self.report["result"])
            self.assertEqual(contract["resource_pack"]["sha256"], self.report["combined_pack"]["sha256"])
            self.assertEqual(contract["resource_pack"]["file"], PACK.name)
            self.assertFalse(contract["release_gates"]["full_conversion_complete"])
            self.assertFalse(contract["release_gates"]["runtime_modelengine_connected"])
            class_entries = [archive.read(name) for name in names if name.endswith(".class")]
            self.assertGreater(len(class_entries), 2)
            self.assertTrue(all(body[:4] == b"\xca\xfe\xba\xbe" and int.from_bytes(body[6:8], "big") == 61
                                for body in class_entries))


if __name__ == "__main__":
    unittest.main()
