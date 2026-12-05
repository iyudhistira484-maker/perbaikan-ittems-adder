import gzip
import hashlib
import io
from pathlib import Path
import shutil
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import repair_client_armor as armor
from audit_client_1_21_11 import read_pack
from recover_client_1_21_11 import encode, load

EXPECTED = {
    "1.21.11": {"filename": "ItemsAdder-CLIENT-ARMORFIX-1.21.11.zip", "bytes": 20459823,
                "sha256": "f02b09676569f6f2819e4da335ad6b07ac505d3ab230d8b2b261cb487faa9a1f",
                "sha1": "a8a1a22898928b6d8d8af19e99b1b7a5b317adfd"},
    "26.3": {"filename": "ItemsAdder-CLIENT-TEST5-26.3.zip", "bytes": 20467595,
             "sha256": "0465dd190079ea6d9547f7edd697ed06a5d7fa8c85cbc8e8416c8f66e9f68d81",
             "sha1": "2e4e8850d0d03d1963d47681f3536a3ece23c839"},
}


class ArmorEvidenceTests(unittest.TestCase):
    def test_owner_requested_both_but_only_available_artwork(self):
        review = armor.load_review()
        self.assertEqual(review["owner_decision"]["selected_option_id"], "both")
        self.assertIn("aset aslinya tersedia", review["owner_decision"]["description"])
        self.assertEqual(len(review["sets"]), 4)
        self.assertEqual(sum(r["available"] for r in review["icons"]), 8)
        self.assertEqual(len(review["icons"]), 16)
        self.assertTrue(all(r["frame_count"] == 1 and not r["use_color"] for r in review["sets"]))

    def test_evidence_tamper_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "review.json"
            p.write_bytes((armor.PROFILE / "review.json").read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "identity"):
                armor.load_review(p)

    def test_versions_have_separate_verified_interfaces(self):
        old = armor.load_reference("1.21.11")
        new = armor.load_reference("26.3")
        self.assertNotEqual(old[armor.CORE + "entity.vsh"], new[armor.CORE + "entity.vsh"])
        self.assertIn(b"#moj_import", old[armor.CORE + "entity.vsh"])
        self.assertIn(b"#include", new[armor.CORE + "entity.vsh"])
        self.assertNotEqual(old["assets/minecraft/shaders/include/dynamictransforms.glsl"], new["assets/minecraft/shaders/include/dynamictransforms.glsl"])
        with self.assertRaises(ValueError):
            armor.load_reference("26.4")

    def test_exact_shader_edits_reversible_to_vanilla(self):
        review = armor.load_review()
        for version in armor.VERSIONS:
            ref = armor.load_reference(version)
            changes = armor.shader_additions(version, ref, review)
            self.assertEqual(len(changes), 4)
            for path, edits in armor.shader_edits(version).items():
                text = changes[path].decode()
                for before, after in reversed(edits):
                    text = armor.once(text, after, before)
                self.assertEqual(text.encode(), ref[path])

    def test_patch_anchors_fail_closed(self):
        with self.assertRaises(ValueError):
            armor.once("x x", "x", "y")
        with self.assertRaises(ValueError):
            armor.once("x", "absent", "y")
        with self.assertRaises(ValueError):
            armor.shader_edits("1.20.1")

    def test_source_configs_still_corroborate_colors_and_layer_identity(self):
        for row in armor.load_review()["sets"]:
            self.assertEqual(hashlib.sha256((armor.ROOT / row["source_config"]).read_bytes()).hexdigest(), row["source_config_sha256"])
            self.assertEqual(int(row["color_hex"], 16), row["dyed_color"])
        searches = armor.load_review()["source_search"]
        self.assertEqual(len(searches), 3)
        self.assertTrue(all(not r["icon_name_matches"] for r in searches.values()))
        self.assertTrue(any("generated-1.zip" in p for p in searches))

    def test_helper_has_no_division_by_dye_or_new_uniform_sampler(self):
        helper = (armor.PROFILE / "shaders/armor_bridge.glsl").read_text()
        self.assertNotIn("uniform ", helper)
        self.assertNotIn("/ rawColor", helper)
        self.assertNotIn("GameTime", helper)
        self.assertIn("minecraft_mix_light_separate", helper)
        self.assertIn("layout(location = 8)", helper)
        self.assertIn("layout(location = 9)", helper)
        self.assertIn("vanillaColor.a", helper)
        for row in armor.load_review()["sets"]:
            rgb = ", ".join(map(str, row["rgb"]))
            self.assertIn(f"ivec3({rgb})))) return {row['tile']};", helper)


class ActualArmorPackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="armor-regressions-")
        cls.folder = Path(cls.temp.name)
        cls.review = armor.load_review()
        cls.before, cls.after, cls.outputs, cls.inputs, cls.reports, cls.audits = {}, {}, {}, {}, {}, {}
        cls.refs = {v: armor.load_reference(v) for v in armor.VERSIONS}
        real_build = armor.weapon.build_pack

        def capture_real_baseline(output, version, source=None):
            result = real_build(output, version, source)
            cls.before[version] = read_pack(output)
            target = cls.folder / ("baseline-" + version + ".zip")
            shutil.copyfile(output, target)
            cls.inputs[version] = target
            return result

        with patch.object(socket, "socket", side_effect=AssertionError("Offline test attempted network")), \
                patch.object(armor.weapon, "build_pack", side_effect=capture_real_baseline):
            for version in armor.VERSIONS:
                out = cls.folder / EXPECTED[version]["filename"]
                cls.reports[version] = armor.build_pack(out, version)
                cls.outputs[version] = out
                cls.after[version] = read_pack(out)
                cls.audits[version] = load(gzip.decompress(armor.output_paths(out)["audit"].read_bytes()))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_exact_offline_reconstruction_both_versions_without_git_or_network(self):
        for version, report in self.reports.items():
            self.assertTrue(report["offline_baseline_reconstruction_used"])
            self.assertEqual(report["output"], EXPECTED[version])
            self.assertEqual(armor.sha_file(self.inputs[version])["sha256"], self.review["inputs"][version]["sha256"])

    def test_explicit_input_matches_no_input_byte_for_byte(self):
        with patch.object(socket, "socket", side_effect=AssertionError("Unexpected network")):
            for version in armor.VERSIONS:
                output = self.folder / ("explicit-" + version + ".zip")
                result = armor.build_pack(output, version, self.inputs[version])
                self.assertFalse(result["offline_baseline_reconstruction_used"])
                self.assertEqual(output.read_bytes(), self.outputs[version].read_bytes())

    def test_only_nine_new_resources_and_pack_label_change(self):
        for version in armor.VERSIONS:
            old, new = self.before[version], self.after[version]
            self.assertEqual(set(old) - set(new), set())
            self.assertEqual({p for p in old if old[p] != new[p]}, {"pack.mcmeta"})
            added = set(new) - set(old)
            self.assertEqual(len(added), 9)
            self.assertEqual(sum(p.endswith(".png") for p in added), 4)
            self.assertEqual(sum("/shaders/" in p for p in added), 4)
            self.assertIn(armor.EQUIPMENT, added)

    def test_metadata_format_filter_overlay_unchanged(self):
        for version in armor.VERSIONS:
            old, new = load(self.before[version]["pack.mcmeta"]), load(self.after[version]["pack.mcmeta"])
            self.assertEqual(new["pack"]["description"], armor.LABELS[version])
            new["pack"]["description"] = old["pack"]["description"]
            self.assertEqual(new, old)

    def test_all_original_art_geometry_frames_sounds_particles_and_shaders_identical(self):
        for version in armor.VERSIONS:
            old, new = self.before[version], self.after[version]
            for p in old:
                if p != "pack.mcmeta":
                    self.assertEqual(new[p], old[p], p)
            counts = self.reports[version]["unchanged_components"]
            self.assertEqual(counts["original_pngs"], 2644 if version == "1.21.11" else 2652)
            self.assertEqual(counts["models"], 2252)
            self.assertEqual(counts["animation_metadata"], 182)
            self.assertEqual(counts["legacy_shader_files"], 6)
            self.assertEqual(counts["ogg_files"], 296)

    def test_complete_legacy_atlases_copied_without_resample_crop_or_metadata_loss(self):
        for version in armor.VERSIONS:
            for layer, row in zip(armor.LAYERS, self.review["original_atlases"]):
                carrier = armor.rgba(self.after[version][armor.carrier_path(layer)])
                old = armor.rgba(self.before[version][row["path"]])
                self.assertEqual(carrier.size, (832, 64))
                self.assertEqual(carrier.crop((0, 0, 768, 64)).tobytes(), old.tobytes())
                for i in range(6):
                    self.assertEqual(carrier.getpixel((i * 128, 0)), old.getpixel((i * 128, 0)))

    def test_original_control_pixels_mean_one_frame_not_silently_frozen_animation(self):
        for version in armor.VERSIONS:
            armor.verify_original_evidence(self.before[version], self.review)
            for record in self.review["original_atlases"]:
                image = armor.rgba(self.before[version][record["path"]])
                for row in self.review["sets"]:
                    self.assertEqual(image.getpixel((row["tile"] * 128 + 1, 0)), (1, 24, 0, 255))
                    self.assertEqual(image.getpixel((row["tile"] * 128 + 2, 0)), (0, 0, 0, 255))

    def test_all_custom_and_vanilla_pixels_route_to_original_pixels(self):
        for version in armor.VERSIONS:
            result = armor.pixel_audit(self.after[version], self.refs[version], self.review)
            self.assertEqual(result["copied_original_pixels_compared"], 106496)
            self.assertEqual(result["custom_set_pixels_routed"], 65536)
            self.assertEqual(result["vanilla_leather_pixels_routed"], 8192)
            self.assertEqual(result["baseline_outline_pixels_routed"], 8192)
            self.assertFalse(result["original_images_resampled_to_make_carriers"])

    def test_default_brown_and_other_dyes_keep_native_leather_not_legacy_base(self):
        for version in armor.VERSIONS:
            main = armor.rgba(self.after[version][armor.carrier_path("humanoid")])
            native = armor.rgba(self.refs[version]["assets/minecraft/textures/entity/equipment/humanoid/leather.png"])
            for color in ((160, 101, 64), (0, 0, 0), (0, 255, 0), (255, 255, 255), (148, 0, 122)):
                for point in ((10, 1), (20, 10), (40, 20)):
                    uv = ((point[0] + 0.5) / 64, (point[1] + 0.5) / 32)
                    self.assertEqual(armor.route_pixel(main, color, uv), (native.getpixel(point), False))

    def test_four_reserved_dye_keys_select_undyed_custom_not_cmd(self):
        main = armor.rgba(self.after["26.3"][armor.carrier_path("humanoid")])
        for row in self.review["sets"]:
            expected = main.getpixel((128 * row["tile"] + 40, 20))
            self.assertEqual(armor.route_pixel(main, row["rgb"], (40.5/128, 20.5/64)), (expected, True))
        self.assertIn("not worn-item CMD", self.review["routing"]["selector"])

    def test_overlay_suppressed_only_for_custom_sets_not_normal_leather(self):
        for version in armor.VERSIONS:
            overlay = armor.rgba(self.after[version][armor.carrier_path("humanoid", True)])
            for row in self.review["sets"]:
                self.assertEqual(armor.route_pixel(overlay, row["rgb"], (0.4, 0.3)), (None, True))
            self.assertEqual(armor.route_pixel(overlay, (160, 101, 64), (0.4, 0.3))[1], True)
            self.assertIsNotNone(armor.route_pixel(overlay, (0, 0, 0), (0.4, 0.3))[0])

    def test_glowing_outline_uses_vanilla_masks_not_carrier_mosaic(self):
        for version in armor.VERSIONS:
            main = armor.rgba(self.after[version][armor.carrier_path("humanoid")])
            overlay = armor.rgba(self.after[version][armor.carrier_path("humanoid", True)])
            for row in self.review["sets"]:
                uv = (20.5/64, 10.5/32)
                self.assertEqual(armor.route_pixel(main, row["rgb"], uv, outline=True)[0], main.getpixel((788, 10)))
                self.assertEqual(armor.route_pixel(overlay, row["rgb"], uv, outline=True)[0], overlay.getpixel((20, 10)))
            self.assertIn("set-specific", self.review["routing"]["outline"])

    def test_unrelated_untagged_textures_never_route_even_at_reserved_dyes(self):
        source = Image.new("RGBA", (64, 32), (12, 34, 56, 255))
        for row in self.review["sets"]:
            self.assertEqual(armor.route_pixel(source, row["rgb"], (0.4, 0.5)), ((12, 34, 56, 255), False))
        main = armor.rgba(self.after["26.3"][armor.carrier_path("humanoid")])
        main.putpixel((768, 32), (0, 0, 0, 0))
        self.assertFalse(armor.is_tagged(main, "primary"))
        self.assertEqual(armor.route_pixel(main, (148, 0, 123), (0.5, 0.5)), (main.getpixel((416, 32)), False))

    def test_uv_edges_never_sample_tag_padding_or_neighboring_tiles(self):
        main = armor.rgba(self.after["26.3"][armor.carrier_path("humanoid")])
        cover = armor.rgba(self.after["26.3"][armor.carrier_path("humanoid", True)])
        self.assertEqual(armor.route_pixel(main, (0, 0, 0), (1.0, 1.0))[0], main.getpixel((831, 31)))
        self.assertEqual(armor.route_pixel(cover, (0, 0, 0), (1.0, 0.0))[0], cover.getpixel((63, 0)))
        for row in self.review["sets"]:
            self.assertEqual(armor.route_pixel(main, row["rgb"], (1.0, 1.0))[0], main.getpixel((row["tile"] * 128 + 127, 63)))

    def test_equipment_keeps_native_horse_baby_and_two_layer_semantics(self):
        for version in armor.VERSIONS:
            original, fixed = load(self.refs[version][armor.EQUIPMENT]), load(self.after[version][armor.EQUIPMENT])
            for layer in original["layers"]:
                if layer not in armor.LAYERS:
                    self.assertEqual(original["layers"][layer], fixed["layers"][layer])
                else:
                    self.assertEqual(len(fixed["layers"][layer]), 2)
                    self.assertEqual(fixed["layers"][layer][0]["dyeable"], original["layers"][layer][0]["dyeable"])
                    self.assertEqual(fixed["layers"][layer][1]["dyeable"], original["layers"][layer][0]["dyeable"])
                    fixed["layers"][layer] = original["layers"][layer]
            self.assertEqual(fixed, original)

    def test_all_thirty_cmd_graphs_and_weapon_envy_leaves_unchanged(self):
        for version in armor.VERSIONS:
            paths = [p for p in self.before[version] if "/items/" in p and p.endswith(".json")]
            self.assertEqual(len(paths), 30)
            for p in paths:
                self.assertEqual(self.before[version][p], self.after[version][p])
            root = load(self.after[version]["assets/minecraft/items/diamond_hoe.json"])["model"]
            self.assertEqual(root["entries"][2]["model"]["model"], "minecraft:item/diamond_hoe")
            self.assertEqual(root["entries"][1]["model"]["model"], "reaper:reaper_model/avarice_scythe_evo")

    def test_available_icons_healthy_and_missing_eight_not_fabricated(self):
        for version in armor.VERSIONS:
            audit = armor.inventory_audit(self.after[version], self.review)
            self.assertEqual(audit["available_original_icons_retained"], 8)
            self.assertEqual(audit["absent_icon_fallbacks_retained"], 8)
            self.assertEqual(audit["restored_icon_fallbacks"], 0)
            for row in self.review["icons"]:
                self.assertEqual(row["texture_path"] in self.after[version], row["available"])

    def test_retained_model_atlas_world_and_26_3_bake_not_skipped(self):
        for version in armor.VERSIONS:
            retained = self.audits[version]["after"]["retained_model_audit_from_shader_excluded_projection"]
            self.assertEqual(retained["summary"]["repaired_and_selected_weapons"], 2)
            envy = retained["retained_envy_and_render_validation"]
            self.assertEqual(envy["summary"]["restored_portal_ranges"], 7)
            render = envy["render_validation"]
            self.assertNotEqual(render["result"], "FAIL")
            if version == "26.3":
                self.assertEqual(render["model_bake"]["summary"]["bake_failing_faces"], 0)
                self.assertEqual(render["model_bake"]["summary"]["item_definitions_invalidated"], 0)
                self.assertEqual(render["atlas_and_world"]["world_states"]["state_count"], 2118)
            else:
                self.assertEqual(render["world_states"]["summary"]["state_count"], 1918)

    def test_audit_baseline_fails_armor_but_keeps_healthy_icons(self):
        for version in armor.VERSIONS:
            before, after = self.audits[version]["before"], self.audits[version]["after"]
            self.assertEqual(before["result"], "FAIL")
            self.assertEqual(before["summary"]["worn_sets_routed"], 0)
            self.assertEqual(after["summary"]["worn_sets_routed"], 4)
            self.assertEqual(after["summary"]["equipped_slots_covered"], 16)
            self.assertEqual(after["summary"]["restored_inventory_icons"], 0)

    def test_receipts_disclose_unresolved_icons_emissive_outline_and_runtime(self):
        for version in armor.VERSIONS:
            audit = self.audits[version]["after"]
            self.assertFalse(audit["minecraft_client_tested"])
            self.assertFalse(audit["gpu_execution_tested"])
            self.assertFalse(audit["full_component_runtime_acceptance"])
            self.assertFalse(audit["shader_validation"]["glsl_compilation_performed_by_this_auditor"])
            text = " ".join(audit["limits"]).lower()
            for limitation in ("missing", "outline", "emissive", "eight", "not available", "no server"):
                self.assertIn(limitation, text)
            self.assertIn("Only the four exact", audit["projection_notice"])

    def test_original_payload_tamper_and_extra_assets_refused(self):
        source = self.before["26.3"]
        for path, value in [("assets/minecraft/items/paper.json", b"{}"), ("assets/new/textures/unreviewed.png", b"bad")]:
            bad = {**source, path: value}
            with self.assertRaises(ValueError):
                armor.plan_fix(bad, "26.3")

    def test_partial_or_changed_bridge_refused(self):
        source = self.after["26.3"]
        for key in (armor.HELPER, armor.EQUIPMENT, armor.CORE + "entity.vsh", armor.carrier_path("humanoid")):
            bad = dict(source)
            bad.pop(key)
            with self.assertRaises(ValueError):
                armor.audit_assets(bad, "26.3")
            bad = {**source, key: source[key] + b" "}
            with self.assertRaises(ValueError):
                armor.audit_assets(bad, "26.3")

    def test_artwork_witness_and_animation_tamper_refused(self):
        source = self.before["26.3"]
        for path in (self.review["original_atlases"][0]["path"], self.review["sets"][0]["layers"][0]["source_path"]):
            image = armor.rgba(source[path])
            image.putpixel((1, 0), (2, 24, 0, 255))
            with self.assertRaises(ValueError):
                armor.verify_original_evidence({**source, path: armor.png(image)}, self.review)

    def test_missing_icon_addition_is_not_silently_accepted(self):
        row = next(r for r in self.review["icons"] if not r["available"])
        image = armor.png(Image.new("RGBA", (16, 16), (255, 255, 255, 255)))
        with self.assertRaisesRegex(ValueError, "icon artwork"):
            armor.inventory_audit({**self.before["26.3"], row["texture_path"]: image}, self.review)

    def test_double_patch_refused(self):
        with self.assertRaises(ValueError):
            armor.plan_fix(self.after["26.3"], "26.3")

    def test_wrong_missing_and_symlink_input_refused(self):
        out = self.folder / "bad-build.zip"
        wrong = self.folder / "wrong.zip"
        wrong.write_bytes(b"not the exact input")
        link = self.folder / "linked.zip"
        link.symlink_to(self.inputs["26.3"])
        for source in (wrong, self.folder / "absent.zip", link):
            with self.assertRaises(ValueError):
                armor.build_pack(out, "26.3", source)
        self.assertFalse(out.exists())

    def test_output_extension_collision_sidecar_and_source_alias_refused(self):
        for target in (self.outputs["26.3"], self.inputs["26.3"], self.folder / "bad.txt"):
            with self.assertRaises(ValueError):
                armor.build_pack(target, "26.3", self.inputs["26.3"])
        target = self.folder / "occupied.zip"
        armor.output_paths(target)["sha1"].write_text("sentinel")
        with self.assertRaises(ValueError):
            armor.build_pack(target, "26.3", self.inputs["26.3"])
        self.assertEqual(armor.output_paths(target)["sha1"].read_text(), "sentinel")
        self.assertFalse(target.exists())

    def test_crc_sidecars_and_all_preserved_member_metadata(self):
        for version, path in self.outputs.items():
            with zipfile.ZipFile(path) as result, zipfile.ZipFile(self.inputs[version]) as source:
                self.assertIsNone(result.testzip())
                self.assertEqual(result.comment, source.comment)
                for old in source.infolist():
                    new = result.getinfo(old.filename)
                    for field in ("date_time", "compress_type", "external_attr", "create_system"):
                        self.assertEqual(getattr(new, field), getattr(old, field), old.filename + "/" + field)
            sidecars = armor.output_paths(path)
            for key in ("sha1", "sha256"):
                self.assertEqual(sidecars[key].read_text(), EXPECTED[version][key] + "  " + path.name + "\n")
            self.assertEqual(load(sidecars["receipt"].read_bytes())["output"], EXPECTED[version])

    def test_build_rejects_unsupported_version_and_keeps_sources_unchanged(self):
        with self.assertRaises(ValueError):
            armor.build_pack(self.folder / "wrong-version.zip", "26.4", self.inputs["26.3"])
        for version in armor.VERSIONS:
            self.assertEqual(armor.sha_file(self.inputs[version])["sha256"], self.review["inputs"][version]["sha256"])


if __name__ == "__main__":
    unittest.main()
