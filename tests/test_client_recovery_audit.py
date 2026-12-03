from __future__ import annotations

from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import audit_client_1_21_11 as audit
import recover_client_1_21_11 as recovery
from hotfix_client_shaders import TARGETS, VANILLA_IMPORTS


def png():
    output = io.BytesIO()
    Image.new("RGBA", (16, 16), (20, 30, 40, 255)).save(output, format="PNG")
    return output.getvalue()


class ClientAtlasAuditTests(unittest.TestCase):
    def test_version_pinned_reference_bytes_match_provenance_manifest(self):
        manifest = recovery.load((recovery.REFERENCE.parent / "sources.json").read_bytes())
        self.assertEqual(manifest["vanilla_asset_commit"], audit.ASSET_COMMIT)
        self.assertEqual(manifest["resource_format"], [75, 0])
        for name, record in manifest["files"].items():
            with self.subTest(name=name):
                data = (recovery.REFERENCE / name).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), record["sha256"])
                if "github_blob" in record:
                    self.assertEqual(hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest(), record["github_blob"])

    def test_pinned_palettes_use_1_21_11_paths_not_26_3_paths(self):
        index, models, atlases = audit.reference_data()
        registry = audit.atlas_registry([atlases["items"]], index["files"])
        dependencies = registry["minecraft:trims/items/helmet_trim_amethyst"]
        self.assertIn("assets/minecraft/textures/trims/color_palettes/amethyst.png", dependencies)
        self.assertTrue(all(path in index["files"] for path in dependencies))
        self.assertTrue(models)

    def test_directory_sources_include_custom_namespaces_and_prefixes(self):
        registry = audit.atlas_registry([{"sources": [{"type": "directory", "source": "icons", "prefix": "custom/"}]}],
                                        {"assets/example/textures/icons/weapon.png", "assets/example/textures/unrelated.png"})
        self.assertEqual(registry, {"example:custom/weapon": ["assets/example/textures/icons/weapon.png"]})

    def test_single_alias_uses_physical_file_not_nonexistent_sprite_filename(self):
        physical = "assets/test/textures/physical.png"
        registry = audit.atlas_registry([{"sources": [{"type": "single", "resource": "test:physical", "sprite": "test:alias"}]}], {physical})
        checker = audit.ClientAuditor({physical: png()}, item_sprites=registry)
        self.assertEqual(checker.texture("test:alias", "test:model"), set())
        self.assertIn(physical, checker.reached_textures)

    def test_source_order_can_replace_a_sprite(self):
        docs = [{"sources": [{"type": "single", "resource": "test:first", "sprite": "test:alias"}]},
                {"sources": [{"type": "single", "resource": "test:second", "sprite": "test:alias"}]}]
        self.assertEqual(audit.atlas_registry(docs, ())["test:alias"], ["assets/test/textures/second.png"])

    def test_existing_texture_without_item_atlas_entry_is_a_failure(self):
        checker = audit.ClientAuditor({"assets/test/textures/icon.png": png()})
        problems = checker.texture("test:icon", "test:model")
        self.assertEqual({code for code, _ in problems}, {"missing_item_atlas_sprite"})

    def test_vanilla_file_index_does_not_imply_item_atlas_inclusion(self):
        checker = audit.ClientAuditor({}, {"assets/minecraft/textures/block/stone.png"})
        problems = checker.texture("minecraft:block/stone", "test:model")
        self.assertIn("missing_item_atlas_sprite", {code for code, _ in problems})

    def test_generated_sprite_requires_its_palette_dependency(self):
        registry = {"test:trim_red": ["assets/test/textures/trim.png", "assets/test/textures/palette.png"]}
        checker = audit.ClientAuditor({"assets/test/textures/trim.png": png()}, item_sprites=registry)
        problems = checker.texture("test:trim_red", "test:model")
        self.assertIn(("missing_atlas_source", "assets/test/textures/palette.png"), problems)

    def test_fonts_load_bitmaps_directly_without_item_atlas(self):
        checker = audit.ClientAuditor({"assets/test/textures/font.png": png()})
        self.assertEqual(checker.texture("test:font.png", "test:font", bitmap=True), set())

    def test_unknown_atlas_types_are_not_silently_accepted(self):
        with self.assertRaisesRegex(ValueError, "not audited"):
            audit.atlas_registry([{"sources": [{"type": "unknown"}]}], ())

    def test_every_interactive_branch_is_audited(self):
        checker = audit.ClientAuditor({"assets/test/models/good.json": b"{}"})
        node = {"type": "minecraft:condition", "property": "minecraft:using_item",
                "on_false": {"type": "minecraft:model", "model": "test:good"},
                "on_true": {"type": "minecraft:model", "model": "test:missing"}}
        self.assertIn(("missing_model", "assets/test/models/missing.json"), audit.graph_problems(checker, node))

    def test_float32_collisions_in_modern_thresholds_fail(self):
        node = {"type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data", "index": 0,
                "fallback": {"type": "minecraft:empty"}, "entries": [
                    {"threshold": 222957767, "model": {"type": "minecraft:empty"}},
                    {"threshold": 222957768, "model": {"type": "minecraft:empty"}}]}
        with self.assertRaises(ValueError):
            audit.graph_problems(audit.ClientAuditor({}), node)


class DeliveredClientRecoveryAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack = ROOT / "deliverables/ItemsAdder-CLIENT-RECOVERY-1.21.11.zip"
        cls.report = audit.audit_pack(cls.pack)

    def test_exact_deliverable_identity_not_server_source_bundle(self):
        self.assertEqual(self.report["input"]["sha256"], "ae84a8282fa656926fdc384f2de50f6250f20b4f8258af71ae5dafac64bcabdd")
        self.assertEqual(self.report["input_kind"], "generated_client_recovery_zip")
        self.assertEqual(self.report["target_client"], "1.21.11")

    def test_known_reload_causes_and_empty_model_path_removed(self):
        with zipfile.ZipFile(self.pack) as archive:
            paths = set(archive.namelist())
            self.assertFalse(paths & (TARGETS | VANILLA_IMPORTS))
            self.assertNotIn("assets/modelengine/models/fx_compassion_circle_blue/.json", paths)
            self.assertIn("assets/modelengine/models/fx_compassion_circle_blue/root.json", paths)
            self.assertEqual(len(paths), 5661)
            self.assertIsNone(archive.testzip())

    def test_no_false_complete_or_client_rendering_success(self):
        self.assertEqual(self.report["result"], "FAIL")
        self.assertFalse(self.report["all_textures_verified_loaded"])
        self.assertFalse(self.report["minecraft_client_tested"])
        self.assertFalse(self.report["hosted_download_verified"])
        summary = self.report["summary"]
        self.assertEqual(summary["cmd_ranges"], 2316)
        self.assertEqual(summary["cmd_ranges_with_findings"], 161)
        self.assertEqual(summary["unique_findings"], 172)
        self.assertEqual(summary["findings_by_code"], {"missing_model": 129, "missing_texture": 23, "unresolved_texture_variable": 20})

    def test_all_vanilla_parent_bodies_and_existing_sprites_are_audited(self):
        summary = self.report["summary"]
        self.assertEqual(summary["vanilla_model_bodies_read"], 57)
        self.assertEqual(summary["item_atlas_missing_sprite_findings"], 0)
        self.assertEqual(summary["png_files_decoded_including_pack_icon"], 2644)
        self.assertEqual(summary["invalid_png_or_animation"], 0)
        self.assertNotIn("vanilla_model_body_not_audited", summary["findings_by_code"])
        self.assertNotIn("missing_atlas_source", summary["findings_by_code"])

    def test_active_findings_and_unused_template_findings_are_distinct(self):
        self.assertEqual(sum(bool(issue["cmd_ranges"]) for issue in self.report["findings"]), 161)
        self.assertEqual(len(self.report["omitted_unbound_vanilla_parent_template_slots"]), 7)
        for issue in self.report["findings"]:
            if issue["resource"].endswith("sac_a_dos.json"):
                self.assertFalse(issue["cmd_ranges"])

    def test_strict_cli_returns_failure_with_actionable_output(self):
        with tempfile.TemporaryDirectory() as temp, redirect_stdout(io.StringIO()):
            self.assertEqual(audit.main([str(self.pack), "--output-dir", temp]), 1)
            self.assertTrue((Path(temp) / "client-recovery-audit-1.21.11.json").is_file())
            self.assertTrue((Path(temp) / "client-recovery-affected-cmd-1.21.11.csv").is_file())
            self.assertTrue((Path(temp) / "client-recovery-missing-assets-1.21.11.csv").is_file())


if __name__ == "__main__":
    unittest.main()
