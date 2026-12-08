from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "deliverables/ItemsAdder-TEST5-26.3-geyser-actor-candidate.mcpack"
EXTENSION = ROOT / "deliverables/ItemsAdder-TEST5-26.3-geyser-actor-candidate-extension.jar"
REPORT = ROOT / "reports/bedrock-test5-geyser-actor-candidate.json"
REGISTRATION = ROOT / "reports/bedrock-r406-geyser-registration.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class ActorCandidateArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        required = (PACK, EXTENSION, REPORT, REGISTRATION)
        if any(not path.is_file() for path in required):
            raise unittest.SkipTest("Rebuild the explicit TEST5 actor candidate before artifact acceptance tests")
        cls.report = json.loads(REPORT.read_text())
        cls.registration = json.loads(REGISTRATION.read_text())

    def test_combined_pack_and_extension_hashes_match_report(self):
        self.assertEqual(sha256(PACK), self.report["combined_pack"]["sha256"])
        self.assertEqual(PACK.stat().st_size, self.report["combined_pack"]["bytes"])
        self.assertEqual(sha256(EXTENSION), self.report["geyser_extension"]["sha256"])
        self.assertEqual(EXTENSION.stat().st_size, self.report["geyser_extension"]["bytes"])
        self.assertFalse(self.report["release_gate"]["full_conversion_complete"])
        self.assertTrue(self.report["release_gate"]["combined_resource_pack_candidate_built"])

    def test_candidate_pack_has_all_eligible_actor_resource_triples(self):
        with zipfile.ZipFile(PACK) as archive:
            self.assertIsNone(archive.testzip())
            names = archive.namelist()
            self.assertEqual(len(names), len(set(names)))
            self.assertEqual(len(names), self.report["combined_pack"]["entry_count"])
            manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(manifest["header"]["version"], [1, 58, 66])
            self.assertEqual(manifest["modules"][0]["version"], [1, 58, 66])
            self.assertIn("animations/ia_port/displays/pose.animation.json", names)
            self.assertIn("materials/ia_actor.material", names)
            animation_doc = json.loads(archive.read("animations/ia_port/displays/pose.animation.json"))
            animation_ids = set(animation_doc["animations"])
            material_doc = json.loads(archive.read("materials/ia_actor.material"))
            material_ids = {key.split(":", 1)[0] for key in material_doc["materials"] if ":" in key}
            contexts = sorted(
                name.removeprefix("entity/ia_port/displays/").removesuffix(".entity.json")
                for name in names if name.startswith("entity/ia_port/displays/") and name.endswith(".entity.json")
            )
            self.assertEqual(len(contexts), 1075)
            self.assertEqual(len(set(contexts)), 1075)
            for context in contexts:
                self.assertRegex(context, r"^[0-9a-f]{32}$")
                entity_path = f"entity/ia_port/displays/{context}.entity.json"
                geometry_path = f"models/entity/ia_port/displays/{context}.geo.json"
                controller_path = f"render_controllers/ia_port/displays/{context}.json"
                self.assertIn(geometry_path, names)
                self.assertIn(controller_path, names)
                entity = json.loads(archive.read(entity_path))
                description = entity["minecraft:client_entity"]["description"]
                self.assertEqual(description["identifier"], "ia_port:me4_" + context)
                self.assertTrue(set(description.get("animations", {}).values()).issubset(animation_ids))
                self.assertTrue({value.split(":", 1)[0] for value in description.get("materials", {}).values()}.issubset(material_ids))
                for texture in description.get("textures", {}).values():
                    path = texture if texture.endswith(".png") else texture + ".png"
                    self.assertIn(path, names)

                geometry = json.loads(archive.read(geometry_path))
                geometry_ids = {row.get("description", {}).get("identifier")
                                for row in geometry.get("minecraft:geometry", [])}
                geometry_aliases = set(description.get("geometry", {}))
                self.assertTrue(set(description.get("geometry", {}).values()).issubset(geometry_ids))
                material_aliases = set(description.get("materials", {}))
                texture_aliases = set(description.get("textures", {}))
                controller_doc = json.loads(archive.read(controller_path))["render_controllers"]
                for controller_ref in description.get("render_controllers", []):
                    controller_id = next(iter(controller_ref), None) if isinstance(controller_ref, dict) else controller_ref
                    controller = controller_doc.get(controller_id)
                    self.assertIsNotNone(controller)
                    geometry_ref = controller.get("geometry", "")
                    self.assertTrue(geometry_ref.startswith("geometry."))
                    self.assertIn(geometry_ref.removeprefix("geometry."), geometry_aliases)
                    for material_row in controller.get("materials", []):
                        for value in material_row.values():
                            self.assertTrue(value.startswith("material."))
                            self.assertIn(value.removeprefix("material."), material_aliases)
                    texture_arrays = controller.get("arrays", {}).get("textures", {})
                    for array_name, values in texture_arrays.items():
                        self.assertTrue(array_name.startswith("array."))
                        self.assertTrue(values)
                        for value in values:
                            self.assertTrue(value.startswith("texture."))
                            self.assertIn(value.removeprefix("texture."), texture_aliases)
                    for value in controller.get("textures", []):
                        if value.startswith("array."):
                            array_name, separator, expression = value.partition("[")
                            self.assertTrue(separator and expression.endswith("]"))
                            self.assertIn(array_name, texture_arrays)
                        else:
                            self.assertTrue(value.startswith("texture."))
                            self.assertIn(value.removeprefix("texture."), texture_aliases)

    def test_registration_catalog_keeps_source_holds_and_no_build_time_registration(self):
        counts = self.registration["counts"]
        self.assertEqual(counts["source_graph_entries"], 1135)
        self.assertEqual(counts["source_pieces"], 1124)
        self.assertEqual(counts["native_custom_entity_definitions"], 1075)
        self.assertEqual(counts["whole_holds"], 49)
        self.assertEqual(counts["registered_during_build"], 0)
        self.assertFalse(self.registration["gates"]["native_client_tested"])
        self.assertFalse(self.registration["gates"]["server_modified"])

    def test_extension_embeds_exact_pack_hash_and_is_not_shaded_with_host_apis(self):
        with zipfile.ZipFile(EXTENSION) as archive:
            self.assertIsNone(archive.testzip())
            names = archive.namelist()
            self.assertEqual(len(names), len(set(names)))
            self.assertFalse(any(name.startswith(("org/geysermc/", "org/bukkit/", "com/ticxo/", "org/joml/")) for name in names))
            descriptor = archive.read("extension.yml").decode()
            descriptor_name = next(line.split(":", 1)[1].strip() for line in descriptor.splitlines() if line.startswith("name:"))
            self.assertRegex(descriptor_name, r"^[A-Za-z_.-]+$")
            contract = json.loads(archive.read("META-INF/ia-port-test5-actor-candidate-contract.json"))
            self.assertEqual(contract["resource_pack"]["sha256"], self.report["combined_pack"]["sha256"])
            self.assertEqual(contract["actor_catalog"]["registered_actor_definitions"], 1075)
            self.assertEqual(contract["actor_catalog"]["whole_actor_holds"], 49)
            self.assertFalse(contract["release_gates"]["full_conversion_complete"])
            self.assertFalse(contract["release_gates"]["runtime_modelengine_connected"])
            self.assertTrue(any(name.endswith("Test5ActorCatalogExtension.class") for name in names))


if __name__ == "__main__":
    unittest.main()
