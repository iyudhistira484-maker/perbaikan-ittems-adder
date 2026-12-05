from __future__ import annotations

from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
import io
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import client_bake_fix_26_3 as fix
import client_pack_26_3 as port
from recover_client_1_21_11 import encode, load, resource
from audit_client_1_21_11 import read_pack

NAME = "ItemsAdder-CLIENT-TEST2-26.3.zip"
SHA256 = "03ddda7f5bad975a9baa2e726f9146018d4125a6c2698eaffa7e92bb33fe2779"
SHA1 = "88b9cffcef96e1a652f8081381bcb20e803bf747"


def png(size=(128, 128), alpha=0):
    stream = io.BytesIO()
    Image.new("RGBA", size, (0, 128, 255, alpha)).save(stream, format="PNG")
    return stream.getvalue()


def model(name, doc):
    return {f"assets/test/models/{name}.json": encode(doc)}


class BoundsTests(unittest.TestCase):
    def test_druid_log_rectangle_float32_and_reversed_uv(self):
        uv = [16.125, 0, 9.33553, 3.375]
        self.assertEqual(fix.pixel_rectangle(uv, [128, 128]), [74, 0, 129, 27])
        self.assertTrue(fix.transparency_bounds(uv, fix.sprite_info(png()))["would_throw"])

    def test_shadow_slash_exact_log_rectangle(self):
        uv = [0, -4, 16, 16]
        self.assertEqual(fix.pixel_rectangle(uv, [128, 128]), [0, -32, 128, 128])
        self.assertTrue(fix.transparency_bounds(uv, fix.sprite_info(png()))["would_throw"])

    def test_shark_not_visible_in_first_exception_is_detected(self):
        result = fix.transparency_bounds([16, 40, 19, 43], fix.sprite_info(png((64, 64))))
        self.assertEqual(result["pixel_rectangle"], [64, 160, 76, 172])
        self.assertTrue(result["would_throw"])

    def test_force_translucent_short_circuits_scan_without_clamping(self):
        uv = [0, -4, 16, 16]
        result = fix.transparency_bounds(uv, fix.sprite_info(png()), True)
        self.assertEqual(result["route"], "force_translucent_short_circuit")
        self.assertFalse(result["region_scan_invoked"])
        self.assertFalse(result["would_throw"])
        self.assertEqual(result["pixel_rectangle"], [0, -32, 128, 128])
        self.assertTrue(result["potential_image_bounds_failures"])
        self.assertEqual(uv, [0, -4, 16, 16])
        with self.assertRaisesRegex(ValueError, "flag"):
            fix.transparency_bounds(uv, fix.sprite_info(png()), 1)

    def test_opaque_sprite_bypasses_even_extreme_uvs(self):
        result = fix.transparency_bounds([20, 19, 21, 21], fix.sprite_info(png((32, 32), 255)))
        self.assertEqual(result["route"], "opaque_image_short_circuit")
        self.assertFalse(result["would_throw"])
        self.assertTrue(result["potential_image_bounds_failures"])

    def test_one_translucent_pixel_prevents_opaque_short_circuit(self):
        stream = io.BytesIO()
        image = Image.new("RGBA", (32, 32), (255, 255, 255, 255))
        image.putpixel((0, 0), (255, 255, 255, 254))
        image.save(stream, format="PNG")
        result = fix.transparency_bounds([20, 19, 21, 21], fix.sprite_info(stream.getvalue()))
        self.assertTrue(result["would_throw"])

    def test_full_sprite_and_reversed_full_sprite_use_summary(self):
        for uv in ([0, 0, 16, 16], [16, 16, 0, 0]):
            result = fix.transparency_bounds(uv, fix.sprite_info(png()))
            self.assertEqual(result["route"], "full_sprite_short_circuit")
            self.assertFalse(result["would_throw"])

    def test_tiny_double_overshoot_rounds_to_legal_java_float(self):
        result = fix.pixel_rectangle([0, 0, 16.00000000001, 16], [128, 128])
        self.assertEqual(result, [0, 0, 128, 128])

    def test_negative_subpixel_uses_floor_not_truncate(self):
        self.assertEqual(fix.pixel_rectangle([0, -0.001, 16, 16], [128, 128]), [0, -1, 128, 128])

    def test_float_nonfinite_boolean_and_wrong_vectors_rejected(self):
        for bad in ([0, 0, True, 16], [0, 0, float("nan"), 16], [0, 0, float("inf"), 16], [0, 0]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                fix.pixel_rectangle(bad, [128, 128])

    def test_native_image_bounds_not_only_frame_bounds(self):
        # Frame 0 overshoots into frame 1 but stays inside the original image.
        # Only scanning frame 1 crosses the actual NativeImage height.
        info = fix.sprite_info(png((32, 64)), {"animation": {}})
        result = fix.transparency_bounds([0, 0, 16, 20], info)
        self.assertEqual(info["frame_size"], [32, 32])
        self.assertEqual(result["potential_image_bounds_failures"], [{"frame": 1, "rectangle": [0, 32, 32, 72]}])

    def test_unused_frames_are_not_scanned_or_removed(self):
        metadata = {"animation": {"frames": [0, 0], "frametime": 2}}
        original = deepcopy(metadata)
        result = fix.transparency_bounds([0, 0, 16, 20], fix.sprite_info(png((32, 64)), metadata))
        self.assertFalse(result["would_throw"])
        self.assertEqual(metadata, original)

    def test_single_list_entry_is_not_an_animated_texture(self):
        info = fix.sprite_info(png((32, 64)), {"animation": {"frames": [1]}})
        self.assertEqual(info["unique_frames"], [0])
        self.assertFalse(fix.transparency_bounds([0, 0, 16, 20], info)["would_throw"])

    def test_animated_horizontal_grid_offsets(self):
        info = fix.sprite_info(png((64, 32)), {"animation": {}})
        result = fix.transparency_bounds([0, 0, 20, 16], info)
        self.assertEqual(result["potential_image_bounds_failures"], [{"frame": 1, "rectangle": [32, 0, 72, 32]}])

    def test_animation_frame_dimensions_and_unique_indices(self):
        info = fix.sprite_info(png((64, 64)), {"animation": {"width": 32, "height": 16,
                               "frames": [3, {"index": 3, "time": 2}, 7]}})
        self.assertEqual(info["frame_size"], [32, 16])
        self.assertEqual(info["unique_frames"], [3, 7])
        for section, expected in (({"width": 16}, [16, 64]), ({"height": 16}, [64, 16])):
            self.assertEqual(fix.sprite_info(png((64, 64)), {"animation": section})["frame_size"], expected)

    def test_invalid_animation_metadata_fails_closed(self):
        for section in ({"width": 0}, {"height": 15}, {"frames": [-1]}, {"frames": [99]},
                        {"frames": [True]}, {"frametime": 0}, {"interpolate": 1}, {"frames": "all"}):
            with self.subTest(section=section), self.assertRaises(ValueError):
                fix.sprite_info(png((32, 64)), {"animation": section})

    def test_rgb_png_without_alpha_is_opaque(self):
        output = io.BytesIO()
        Image.new("RGB", (8, 8), (12, 34, 56)).save(output, format="PNG")
        self.assertTrue(fix.sprite_info(output.getvalue())["opaque"])
        jpeg = io.BytesIO()
        Image.new("RGB", (8, 8)).save(jpeg, format="JPEG")
        with self.assertRaisesRegex(ValueError, "PNG"):
            fix.sprite_info(jpeg.getvalue())


class GeometryAndMaterialTests(unittest.TestCase):
    def test_explicit_uv_takes_precedence_over_coordinates(self):
        element = {"from": [0, 0, 0], "to": [32, 32, 32]}
        self.assertEqual(fix.face_uv(element, "north", {"uv": [0, 0, 16, 16]}), [0, 0, 16, 16])

    def test_all_default_uv_directions_follow_target(self):
        e = {"from": [1, 2, 3], "to": [11, 12, 13]}
        expected = {"down": [1, 3, 11, 13], "up": [1, 3, 11, 13], "north": [5, 4, 15, 14],
                    "south": [1, 4, 11, 14], "west": [3, 4, 13, 14], "east": [3, 4, 13, 14]}
        for direction, uv in expected.items():
            self.assertEqual(fix.face_uv(e, direction, {}), uv)

    def test_degenerate_side_faces_are_not_baked(self):
        e = {"from": [0, 0, 0], "to": [16, 0, 16], "faces": {d: {} for d in fix.common.AXES}}
        self.assertEqual({d for d, _ in fix.visible_faces(e)}, {"up", "down"})
        e["to"] = [16, 0, 0]
        self.assertEqual(fix.visible_faces(e), [])

    def test_degeneracy_is_compared_after_float32_rounding(self):
        e = {"from": [16, 0, 0], "to": [16.00000000001, 16, 16], "faces": {d: {} for d in fix.common.AXES}}
        self.assertEqual({d for d, _ in fix.visible_faces(e)}, {"west", "east"})

    def test_material_alias_preserves_force_flag(self):
        textures = {"one": "#two", "two": {"sprite": "test:image", "force_translucent": True}}
        self.assertEqual(fix.material_slot("one", textures), {"sprite": "test:image", "force_translucent": True})
        self.assertEqual(fix.material_slot("#one", textures), fix.material_slot("one", textures))

    def test_material_string_defaults_false(self):
        self.assertEqual(fix.material_slot("0", {"0": "item/stone_sword"}),
                         {"sprite": "minecraft:item/stone_sword", "force_translucent": False})

    def test_missing_cyclic_and_unknown_materials_rejected(self):
        for textures in ({}, {"0": "#1", "1": "#0"}, {"0": {"sprite": "test:i", "force_translucent": 1}},
                         {"0": {"sprite": "test:i", "unexpected": True}}):
            with self.subTest(textures=textures), self.assertRaises(ValueError):
                fix.material_slot("0", textures)

    def test_inherited_geometry_uses_child_materials(self):
        assets = {**model("parent", {"textures": {"0": "#replace"}, "elements": [{}]}),
                  **model("child", {"parent": "test:parent", "textures": {
                      "replace": {"sprite": "test:image", "force_translucent": True}}})}
        resolved = fix.GeometryResolver(assets, {}).resolve("test:child")
        self.assertEqual(resolved.owner, "assets/test/models/parent.json")
        self.assertTrue(fix.material_slot("0", resolved.textures)["force_translucent"])

    def test_explicit_empty_geometry_overrides_parent(self):
        assets = {**model("parent", {"elements": [{}]}),
                  **model("child", {"parent": "test:parent", "elements": []})}
        resolved = fix.GeometryResolver(assets, {}).resolve("test:child")
        self.assertEqual(resolved.elements, [])
        self.assertEqual(resolved.owner, "assets/test/models/child.json")

    def test_generated_and_explicit_geometry_distinguished(self):
        assets = {**model("generated", {"parent": "builtin/generated"}),
                  **model("explicit", {"parent": "test:generated", "elements": []})}
        resolver = fix.GeometryResolver(assets, {})
        self.assertTrue(resolver.resolve("test:generated").generated)
        self.assertFalse(resolver.resolve("test:explicit").generated)

    def test_missing_and_cyclic_parents_rejected(self):
        assets = {**model("a", {"parent": "test:b"}), **model("b", {"parent": "test:a"})}
        for root in ("test:missing", "test:a"):
            with self.assertRaises(ValueError):
                fix.GeometryResolver(assets, {}).resolve(root)


class BakeReferenceTests(unittest.TestCase):
    def test_reference_contains_actual_guard_order_and_failure_boundary(self):
        manifest, sources = fix.load_bake_reference()
        self.assertEqual(len(sources), 8)
        face = sources["net/minecraft/client/resources/model/cuboid/FaceBakery.java"].decode()
        self.assertLess(face.index("if (material.forceTranslucent())"), face.index("material.sprite().contents().computeTransparency"))
        native = sources["com/mojang/blaze3d/platform/NativeImage.java"].decode()
        self.assertIn("x0 < 0 || y0 < 0 || x1 > this.width || y1 > this.height", native)
        bakery = sources["net/minecraft/client/resources/model/ModelBakery.java"].decode()
        self.assertIn("clientInfo.model().bake", bakery)
        self.assertIn("Unable to bake item model", bakery)
        self.assertEqual(manifest["runtime_commit"], port.RUNTIME_COMMIT)

    def test_reference_tamper_detected(self):
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / "reference"
            shutil.copytree(port.REFERENCE, destination)
            path = destination / "bake-sources.json.gz"
            path.write_bytes(path.read_bytes() + b"tamper")
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                fix.load_bake_reference(destination)

    def test_owner_fixture_has_two_exact_material_failures(self):
        fixture = load(fix.FIXTURE.read_bytes())
        self.assertEqual({f["item_definition"] for f in fixture["failures"]},
                         {"minecraft:stone_sword", "minecraft:leather_horse_armor"})
        self.assertTrue(fixture["failures_precede_first_server_connection"])
        self.assertFalse(fixture["after_fix_client_test_available"])


class ActualPackBakeFixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = port.load_reference()
        cls.original, _, _ = port.plan_port(read_pack(port.INPUT), reference=cls.ref)
        cls.planned, cls.plan_report, cls.audits = fix.plan_fix(cls.original, reference=cls.ref)
        cls.temporary = tempfile.TemporaryDirectory(prefix="test-bake26-3-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.path = Path(cls.temporary.name) / NAME
        cls.receipt = fix.build_pack(cls.path)
        cls.after = read_pack(cls.path)

    def test_actual_input_fails_new_check_despite_passing_old_atlas_check(self):
        self.assertNotEqual(self.audits["before"]["atlas_and_world"]["result"], "FAIL")
        self.assertEqual(self.audits["before"]["result"], "FAIL")
        self.assertEqual(self.audits["before"]["model_bake"]["summary"]["bake_failing_faces"], 10)

    def test_two_log_rectangles_reproduced_from_actual_png_and_model(self):
        rows = self.audits["before"]["model_bake"]["failures"]
        for observed in load(fix.FIXTURE.read_bytes())["failures"]:
            path = resource(observed["item_definition"], "items", ".json")
            self.assertTrue(any(r["pixel_rectangle"] == observed["pixel_rectangle"]
                                and r["image_size"] == observed["image_size"] and path in r["item_definitions"] for r in rows))
        self.assertEqual(self.audits["before"]["model_bake"]["invalidated_item_definitions"],
                         ["assets/minecraft/items/leather_horse_armor.json", "assets/minecraft/items/stone_sword.json"])

    def test_hidden_third_model_also_repaired(self):
        before = self.audits["before"]["model_bake"]
        self.assertEqual({r["model"] for r in before["failures"]}, set(fix.REVIEWED))
        self.assertEqual(self.audits["after"]["model_bake"]["failures"], [])
        self.assertNotEqual(self.audits["after"]["result"], "FAIL")

    def test_all_outside_uvs_retained_and_only_ten_short_circuited(self):
        b, a = (self.audits[k]["model_bake"] for k in ("before", "after"))
        key = lambda r: (r["model"], r["element"], r["face"], r["uv"], r["sprite"], r["physical_png"])
        self.assertEqual([key(r) for r in b["outside_uv_faces"]], [key(r) for r in a["outside_uv_faces"]])
        self.assertEqual(a["summary"]["outside_uv_faces_retained"], 30)
        self.assertEqual(a["summary"]["forced_translucent_outside_uv_faces"], 10)
        self.assertEqual(a["summary"]["opaque_image_short_circuits"], 20)
        self.assertEqual(a["summary"]["authored_rendered_faces_examined"], 91045)

    def test_only_three_models_and_description_change(self):
        self.assertEqual(set(self.after), set(self.original))
        expected = {"pack.mcmeta"} | {resource(m, "models", ".json") for m in fix.REVIEWED}
        self.assertEqual({p for p in self.original if self.original[p] != self.after[p]}, expected)
        self.assertEqual(self.receipt["unchanged_entry_payloads"], 5665)
        self.assertEqual(self.receipt["unchanged_component_counts"]["unchanged_model_json_files"], 2249)

    def test_restore_only_face_material_aliases_recovers_original_model_semantics(self):
        fix.verify_preservation(self.original, self.after, self.receipt["changes"])
        for m, review in fix.REVIEWED.items():
            old = load(self.original[resource(m, "models", ".json")])
            new = load(self.after[resource(m, "models", ".json")])
            self.assertEqual({k: v for k, v in new["textures"].items() if k != fix.ALIAS}, old["textures"])
            for i, (oe, ne) in enumerate(zip(old["elements"], new["elements"])):
                for direction, face in oe["faces"].items():
                    for key, value in face.items():
                        if key != "texture" or (i, direction) not in review["faces"]:
                            self.assertEqual(ne["faces"][direction][key], value)

    def test_preservation_guard_rejects_uv_geometry_pixels_and_unaffected_material_tamper(self):
        path = resource("druid:druid_model/druid_staff", "models", ".json")
        for field in ("uv", "geometry", "material", "png"):
            after = dict(self.after)
            if field == "png":
                p = "assets/druid/textures/druid_texture/blood_0.png"
                after[p] = png()
            else:
                doc = load(after[path])
                if field == "uv": doc["elements"][21]["faces"]["east"]["uv"][0] = 16
                if field == "geometry": doc["elements"][0]["from"][0] += 1
                if field == "material": doc["textures"]["0"] = "minecraft:item/stone_sword"
                after[path] = encode(doc)
            with self.subTest(field=field), self.assertRaises(ValueError):
                fix.verify_preservation(self.original, after, self.receipt["changes"])

    def test_every_png_and_animation_and_sound_and_shader_unchanged(self):
        paths = [p for p in self.original if p.endswith((".png", ".png.mcmeta", ".ogg")) or "/shaders/" in p]
        self.assertEqual(sum(p.endswith(".png") for p in paths), 2652)
        for path in paths:
            self.assertEqual(self.original[path], self.after[path], path)
        self.assertEqual(self.receipt["unchanged_component_counts"]["animation_metadata_files"], 182)

    def test_item_graphs_ids_and_atlases_and_world_states_unchanged(self):
        for p in self.original:
            if any(marker in p for marker in ("/items/", "/atlases/", "/blockstates/", "/font/")):
                self.assertEqual(self.original[p], self.after[p], p)
        a = self.audits["after"]["atlas_and_world"]
        self.assertEqual(a["summary"]["pack_cmd_ranges"], 2316)
        self.assertEqual(a["world_states"]["state_count"], 2118)
        self.assertEqual(a["world_states"]["failed_state_count"], 0)
        self.assertEqual(a["summary"]["full_material_object_slots_parsed"], 166)

    def test_opaque_cosmetic_and_existing_particle_warnings_not_patched(self):
        p = "assets/magiccosmetics/models/item/topeng/ajul.json"
        self.assertEqual(self.original[p], self.after[p])
        self.assertEqual(self.audits["before"]["atlas_and_world"]["particle_warnings"],
                         self.audits["after"]["atlas_and_world"]["particle_warnings"])
        self.assertEqual(len(self.audits["after"]["atlas_and_world"]["particle_warnings"]), 1244)

    def test_exact_offline_build_and_crc(self):
        self.assertEqual(fix.sha_file(self.path), {"sha1": SHA1, "sha256": SHA256})
        self.assertEqual(self.path.stat().st_size, 20433791)
        self.assertEqual(self.planned, self.after)
        self.assertTrue(self.receipt["offline_test1_reconstruction_used"])
        with zipfile.ZipFile(self.path) as archive:
            self.assertIsNone(archive.testzip())
        self.assertEqual(fix.sha_file(port.INPUT)["sha256"], port.INPUT_SHA256)

    def test_existing_zip_and_sidecars_and_symlinks_never_overwritten(self):
        for suffix in ("", ".report.json", ".audit.json.gz", ".sha1", ".sha256"):
            with tempfile.TemporaryDirectory() as folder:
                out = Path(folder) / "new.zip"
                target = Path(str(out) + suffix)
                target.write_text("sentinel")
                with self.assertRaisesRegex(ValueError, "never overwritten"):
                    fix.build_pack(out)
                self.assertEqual(target.read_text(), "sentinel")
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "new.zip"
            out.symlink_to(Path(folder) / "absent")
            with self.assertRaisesRegex(ValueError, "never overwritten"):
                fix.build_pack(out)

    def test_modified_wrong_and_symlink_input_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            for input_path in (port.INPUT, self.path):
                with self.assertRaisesRegex(ValueError, "Only exact TEST1"):
                    fix.build_pack(folder / "new.zip", input_path)
            linked = folder / "input.zip"
            linked.symlink_to(self.path)
            with self.assertRaisesRegex(ValueError, "regular input"):
                fix.build_pack(folder / "new.zip", linked)

    def test_guard_rejects_changed_reviewed_model(self):
        changed = dict(self.original)
        p = resource("druid:druid_model/druid_staff", "models", ".json")
        doc = load(changed[p])
        doc["credit"] = "Different source must be reviewed"
        changed[p] = encode(doc)
        with self.assertRaisesRegex(ValueError, "identity/faces changed"):
            fix.plan_fix(changed, reference=self.ref)

    def test_cli_exits_nonzero_for_test1_and_zero_for_test2(self):
        with redirect_stdout(io.StringIO()), patch.object(fix, "read_pack", return_value=self.original):
            self.assertEqual(fix.main(["audit", "test1.zip"]), 1)
        with redirect_stdout(io.StringIO()), patch.object(fix, "read_pack", return_value=self.after):
            self.assertEqual(fix.main(["audit", "test2.zip"]), 0)

    def test_cli_invalid_input_returns_failure(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(fix.main(["build", "--input", "/nonexistent/input.zip", "--output", "build/unused-test2.zip"]), 1)

    def test_receipts_keep_runtime_shader_and_visual_limits_explicit(self):
        self.assertFalse(self.receipt["minecraft_client_tested_after_fix"])
        self.assertFalse(self.receipt["full_component_runtime_acceptance"])
        self.assertFalse(self.receipt["custom_armor_emote_shader_port_complete"])
        self.assertTrue(self.receipt["material_classification_changed"])
        self.assertTrue(self.receipt["outside_uv_sampling_risk_retained"])
        self.assertFalse(self.receipt["new_vanilla_fallbacks"])
        self.assertFalse(self.receipt["server_modified"])
        self.assertFalse(self.receipt["panel_access_performed"])


if __name__ == "__main__":
    unittest.main()
