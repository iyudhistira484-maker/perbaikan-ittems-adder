from __future__ import annotations

from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import audit_texture_links as audit


def png():
    output = io.BytesIO()
    Image.new("RGBA", (16, 16), (100, 50, 200, 255)).save(output, format="PNG")
    return output.getvalue()


def data(document):
    return json.dumps(document).encode()


def model_with_face(texture="#0", textures=None, parent=None):
    result = {"textures": {"0": "test:item/ok"} if textures is None else textures,
              "elements": [{"from": [0, 0, 0], "to": [16, 16, 16], "faces": {"north": {"texture": texture}}}]}
    if parent:
        result["parent"] = parent
    return result


def codes(problems):
    return {key[0] for key in problems}


class TextureResolutionTests(unittest.TestCase):
    def test_complete_face_texture_resolves(self):
        checker = audit.Auditor({"assets/test/models/example.json": data(model_with_face()),
                                 "assets/test/textures/item/ok.png": png()})
        self.assertEqual(checker.model("test:example")["problems"], set())

    def test_missing_literal_model_file_fails(self):
        self.assertIn("missing_model", codes(audit.Auditor({}).model("test:no_model")["problems"]))

    def test_minecraft_namespace_does_not_hide_nonvanilla_resource(self):
        checker = audit.Auditor({"assets/test/models/example.json": data(model_with_face(textures={"0": "minecraft:item/base/blank"}))})
        self.assertIn("missing_texture", codes(checker.model("test:example")["problems"]))

    def test_actual_vanilla_texture_is_not_reported_missing(self):
        checker = audit.Auditor({"assets/test/models/example.json": data(model_with_face(textures={"0": "minecraft:item/paper"}))},
                                vanilla_files={"assets/minecraft/textures/item/paper.png"})
        self.assertEqual(checker.model("test:example")["problems"], set())

    def test_vanilla_model_body_is_not_assumed_verified_from_path_only(self):
        checker = audit.Auditor({}, vanilla_files={"assets/minecraft/models/item/example.json"})
        self.assertIn("vanilla_model_body_not_audited", codes(checker.model("minecraft:item/example")["problems"]))

    def test_missing_slot_is_detected_even_when_all_pngs_exist(self):
        checker = audit.Auditor({"assets/test/models/example.json": data(model_with_face(texture="#missing")),
                                 "assets/test/textures/item/ok.png": png()})
        self.assertIn("unresolved_texture_variable", codes(checker.model("test:example")["problems"]))

    def test_texture_alias_chain_is_resolved(self):
        checker = audit.Auditor({"assets/test/models/example.json": data(model_with_face(texture="#a", textures={"a": "#b", "b": "test:item/ok"})),
                                 "assets/test/textures/item/ok.png": png()})
        self.assertEqual(checker.model("test:example")["problems"], set())

    def test_alias_cycles_are_detected(self):
        checker = audit.Auditor({"assets/test/models/example.json": data(model_with_face(texture="#a", textures={"a": "#b", "b": "#a"}))})
        self.assertIn("texture_alias_cycle", codes(checker.model("test:example")["problems"]))

    def test_child_texture_override_applies_to_parent_faces(self):
        checker = audit.Auditor({"assets/test/models/parent.json": data(model_with_face(textures={"0": "test:not_present"})),
                                 "assets/test/models/child.json": data({"parent": "test:parent", "textures": {"0": "test:item/ok"}}),
                                 "assets/test/textures/item/ok.png": png()})
        self.assertEqual(checker.model("test:child")["problems"], set())

    def test_missing_parent_is_an_item_dependency_failure(self):
        checker = audit.Auditor({"assets/test/models/child.json": data(model_with_face(parent="test:no_parent")),
                                 "assets/test/textures/item/ok.png": png()})
        self.assertIn("missing_model", codes(checker.model("test:child")["problems"]))

    def test_parent_cycles_are_detected(self):
        checker = audit.Auditor({"assets/test/models/a.json": data({"parent": "test:b"}),
                                 "assets/test/models/b.json": data({"parent": "test:a"})})
        self.assertIn("model_parent_cycle", codes(checker.model("test:a")["problems"]))

    def test_generated_layers_are_required_without_explicit_faces(self):
        checker = audit.Auditor({"assets/test/models/icon.json": data({"parent": "minecraft:item/generated", "textures": {"layer0": "test:missing"}})},
                                vanilla_models={"assets/minecraft/models/item/generated.json": data({"parent": "builtin/generated"})})
        self.assertIn("missing_texture", codes(checker.model("test:icon")["problems"]))

    def test_json_texture_extensions_are_not_silently_stripped(self):
        checker = audit.Auditor({"assets/test/models/example.json": data(model_with_face(textures={"0": "test:item/ok.png"})),
                                 "assets/test/textures/item/ok.png": png()})
        result = checker.model("test:example")
        self.assertTrue(any(key[1].endswith("ok.png.png") for key in result["problems"]))

    def test_all_states_are_audited_not_just_normal_view(self):
        checker = audit.Auditor({"assets/test/items/example.json": data({"model": {
            "type": "minecraft:condition", "property": "minecraft:using_item",
            "on_false": {"type": "minecraft:model", "model": "test:normal"},
            "on_true": {"type": "minecraft:model", "model": "test:missing_pulling_state"}}}),
            "assets/test/models/normal.json": data(model_with_face()),
            "assets/test/textures/item/ok.png": png()})
        self.assertIn("missing_model", codes(checker.definition("test:example")["problems"]))

    def test_invalid_png_and_animation_are_blocking_findings(self):
        for payload, meta in ((b"not a png", None), (png(), {"animation": {"frames": [99]}})):
            with self.subTest(meta=meta):
                assets = {"assets/test/models/example.json": data(model_with_face()), "assets/test/textures/item/ok.png": payload}
                if meta:
                    assets["assets/test/textures/item/ok.png.mcmeta"] = data(meta)
                checker = audit.Auditor(assets)
                self.assertIn("invalid_png_or_animation", codes(checker.model("test:example")["problems"]))

    def test_font_bitmap_names_include_extension(self):
        path = "assets/test/font/default.json"
        checker = audit.Auditor({path: data({"providers": [{"type": "bitmap", "file": "test:item/ok.png", "ascent": 8, "chars": ["A"]}]}),
                                 "assets/test/textures/item/ok.png": png()})
        self.assertEqual(checker.font(path), set())

    def test_missing_font_bitmap_is_not_skipped(self):
        path = "assets/test/font/default.json"
        checker = audit.Auditor({path: data({"providers": [{"type": "bitmap", "file": "char/black.png", "ascent": 8, "chars": ["A"]}]})})
        self.assertIn("missing_font_bitmap", codes(checker.font(path)))

    def test_equipment_resolves_its_own_texture_directory(self):
        path = "assets/test/equipment/armor.json"
        checker = audit.Auditor({path: data({"layers": {"humanoid": [{"texture": "test:armor"}]}}),
                                 "assets/test/textures/entity/equipment/humanoid/armor.png": png()})
        self.assertEqual(checker.equipment("test:armor"), set())

    def test_vanilla_paletted_sprites_are_not_false_missing_textures(self):
        index, models, sprites = audit.load_vanilla_reference()
        checker = audit.Auditor({}, index["files"], models, sprites)
        self.assertEqual(checker.texture("minecraft:trims/items/helmet_trim_amethyst", "test"), set())
        self.assertIn("assets/minecraft/textures/palettes/trim/amethyst.png", sprites["assets/minecraft/textures/trims/items/helmet_trim_amethyst.png"])

    def test_generated_sprite_requires_real_palette_dependencies(self):
        sprite = "assets/test/textures/generated/red.png"
        checker = audit.Auditor({}, virtual_sprites={sprite: ["assets/test/textures/palettes/missing.png"]})
        self.assertIn("missing_atlas_source", codes(checker.texture("test:generated/red", "test")))

    def test_unused_model_does_not_mark_unrelated_item_broken(self):
        checker = audit.Auditor({"assets/test/models/good.json": data(model_with_face()),
                                 "assets/test/models/unused.json": data(model_with_face(texture="#missing")),
                                 "assets/test/textures/item/ok.png": png(),
                                 "assets/test/items/good.json": data({"model": {"type": "minecraft:model", "model": "test:good"}})})
        graph = checker.definition("test:good")
        checker.assign(graph["problems"], "items", "test:good")
        checker.model("test:unused")
        self.assertEqual(graph["problems"], set())
        self.assertTrue(checker.issues)
        self.assertTrue(all(not issue["items"] for issue in checker.issues.values()))


class DeliveredBundleAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = ROOT / "deliverables/ItemsAdder-SERVER-FILES-26.3.zip"
        cls.before = hashlib.sha256(cls.bundle.read_bytes()).hexdigest()
        cls.report = audit.audit_bundle(cls.bundle)

    def test_audit_is_against_the_exact_unchanged_deliverable(self):
        self.assertEqual(self.report["input_sha256"], self.before)
        self.assertEqual(hashlib.sha256(self.bundle.read_bytes()).hexdigest(), self.before)

    def test_pack_does_not_pass_no_missing_texture_acceptance(self):
        self.assertEqual(self.report["result"], "FAIL")
        self.assertFalse(self.report["all_textures_verified_loaded"])
        self.assertFalse(self.report["minecraft_client_tested"])
        self.assertFalse(self.report["generated_zip_available"])
        self.assertEqual(self.report["summary"]["ia_items"], 1055)
        self.assertEqual(self.report["summary"]["ia_items_with_broken_dependencies"], 145)

    def test_raw_png_integrity_is_distinct_from_dependency_completeness(self):
        self.assertEqual(self.report["summary"]["pack_png_files_decoded"], 2110)
        self.assertEqual(self.report["summary"]["invalid_png_or_animation"], 0)
        self.assertEqual(self.report["summary"]["findings_by_code"]["missing_texture"], 27)

    def test_repaired_paladin_and_still_broken_surthar_are_distinguished(self):
        items = {entry["item"]: entry for entry in self.report["items"]}
        self.assertFalse(items["paladin:holy_wings_clean_5"]["problems"])
        lookup = {entry["id"]: entry for entry in self.report["findings"]}
        self.assertTrue(any(lookup[key]["code"] == "unresolved_texture_variable"
                            for key in items["surthar:hellrider_slash_1"]["problems"]))

    def test_native_armor_wear_layers_pass_while_missing_icons_do_not(self):
        self.assertEqual(self.report["summary"]["native_equipment_sets_with_broken_dependencies"], 0)
        items = {entry["item"]: entry for entry in self.report["items"]}
        self.assertTrue(items["starlight:starlighthelmet"]["problems"])
        self.assertTrue(items["draculaset:draculahelmet"]["problems"])

    def test_strict_cli_returns_failure_and_writes_actionable_reports(self):
        with tempfile.TemporaryDirectory() as temp, redirect_stdout(io.StringIO()):
            code = audit.main([str(self.bundle), "--output-dir", temp])
            self.assertEqual(code, 1)
            self.assertTrue((Path(temp) / "affected-items-26.3.csv").is_file())
            self.assertTrue((Path(temp) / "missing-assets-26.3.csv").is_file())
            result = json.loads((Path(temp) / "texture-audit-26.3.json").read_text())
            self.assertEqual(result["result"], "FAIL")


if __name__ == "__main__":
    unittest.main()
