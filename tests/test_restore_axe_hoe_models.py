from __future__ import annotations

from bisect import bisect_right
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
import gzip
import io
from pathlib import Path
import struct
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import restore_axe_hoe_models as fix
from audit_client_1_21_11 import read_pack
from recover_client_1_21_11 import encode, load

OUTPUTS = {
    "1.21.11": ("ItemsAdder-CLIENT-WEAPONFIX-1.21.11.zip", 20430119,
                "697296e626bb2a11e966d49a2d99f12b456f3c36a5e154f37c990be9dc415c03",
                "8e9e7137f6f363e1fffb76f37d3556f1a6c0fe96"),
    "26.3": ("ItemsAdder-CLIENT-TEST4-26.3.zip", 20437148,
             "57c624dbec0838f36b4976bd1d34f32178736261ba98103af7f7d4b6acc36736",
             "d2a399c27f9c7496d750e2419049dec9efe72457"),
}


def selected(assets, material, value):
    root = load(assets[f"assets/minecraft/items/{material}.json"])["model"]
    if value is None:
        return root["fallback"]
    value = struct.unpack(">f", struct.pack(">f", value))[0]
    index = bisect_right([e["threshold"] for e in root["entries"]], value) - 1
    return root["entries"][index]["model"] if index >= 0 else root["fallback"]


def previous_f32(value):
    bits = struct.unpack(">I", struct.pack(">f", value))[0]
    return struct.unpack(">f", struct.pack(">I", bits - 1))[0]


class WeaponEvidenceTests(unittest.TestCase):
    def test_exact_scope_and_owner_choice(self):
        review = fix.load_review()
        self.assertEqual(review["owner_decision"]["selected_option_id"], "repair_available_only")
        self.assertEqual([(r["material"], r["cmd"]) for r in review["models"]],
                         [("minecraft:diamond_axe", 2), ("minecraft:diamond_hoe", 2)])
        self.assertEqual(review["blocked"]["cmd"], 3)
        self.assertTrue(review["blocked"]["copy_of_evolution_1_not_authorized"])

    def test_review_tamper_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "review.json"; out.write_bytes(fix.REVIEW.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "evidence identity"):
                fix.load_review(out)

    def test_same_shape_accepts_only_translation_and_authored_rounding(self):
        a = {"from": [1, 2, 3], "to": [2, 4, 6], "rotation": {"angle": 0, "axis": "y"}}
        b = {"from": [2, 4, 6], "to": [3, 6.00001, 9], "rotation": {"angle": 0, "axis": "y"}}
        self.assertTrue(fix.same_shape(a, b))
        b["to"][1] = 6.001
        self.assertFalse(fix.same_shape(a, b))
        b["to"][1] = 6; b["rotation"]["axis"] = "x"
        self.assertFalse(fix.same_shape(a, b))

    def test_missing_variant_absent_in_retained_original_archive(self):
        with tarfile.open(ROOT / "archive-2026-12-03T153809Z.tar.gz", "r:gz") as archive:
            names = [m.name for m in archive if m.isfile()]
        self.assertFalse(any(n.endswith(("/avarice_scythe_evo_2.json", "/avarice_scythe_evo_2.bbmodel")) for n in names))
        review = fix.load_review()["archive_search"]
        self.assertFalse(review["evolution_2_model_or_bbmodel_found"])
        self.assertEqual(review["latest_main_commit"], "82034e9781889e7fa9c1e5578e27278ceb6ecd2d")
        self.assertEqual(len(names), review["original"]["files"])


class ActualWeaponRepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.review = fix.load_review()
        cls.temporary = tempfile.TemporaryDirectory(prefix="test-axe-hoe-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.before, cls.after, cls.paths, cls.reports, cls.audits = {}, {}, {}, {}, {}
        real_plan = fix.plan_fix
        def record_input(assets, version):
            cls.before[version] = dict(assets)
            return real_plan(assets, version)  # Record actual bytes; do not stub the planner.
        for version, (name, _, _, _) in OUTPUTS.items():
            out = Path(cls.temporary.name) / version / name
            with patch.object(fix, "plan_fix", side_effect=record_input), \
                    patch("socket.socket", side_effect=AssertionError("Offline builds must not use network")):
                cls.reports[version] = fix.build_pack(out, version)
            cls.paths[version] = out
            cls.after[version] = read_pack(out)
            cls.audits[version] = load(gzip.decompress(fix.output_paths(out)["audit"].read_bytes()))

    def test_baselines_have_two_vanilla_fallbacks_and_real_visible_slot_damage(self):
        for version, assets in self.before.items():
            for material in ("diamond_axe", "diamond_hoe"):
                self.assertEqual(selected(assets, material, 2), {"type": "minecraft:model", "model": "minecraft:item/" + material})
            summary = self.audits[version]["before"]["summary"]
            self.assertEqual(summary["repaired_and_selected_weapons"], 0)
            self.assertEqual(summary["unresolved_rendered_faces"], 26)
            self.assertEqual(summary["reviewed_rendered_faces"], 1892)
            self.assertEqual(self.audits[version]["before"]["result"], "FAIL")
            self.assertNotEqual(self.audits[version]["before"]["retained_envy_and_render_validation"]["result"], "FAIL")

    def test_axe_witness_differs_in_encoding_but_pixels_are_identical(self):
        records = self.review["axe_evidence"]["textures"]
        assets = self.before["1.21.11"]
        first, second = (assets[r["path"]] for r in records)
        self.assertNotEqual(first, second)
        with Image.open(io.BytesIO(first)) as a, Image.open(io.BytesIO(second)) as b:
            self.assertEqual(a.size, (512, 512))
            self.assertEqual(a.convert("RGBA").tobytes(), b.convert("RGBA").tobytes())

    def test_axe_all_six_uvs_match_healthy_sibling_on_four_congruent_parts(self):
        assets = self.before["1.21.11"]
        damaged = load(assets[self.review["models"][0]["path"]])
        witness = load(assets[self.review["axe_evidence"]["healthy_model"]])
        for target, source in ((58, 94), (59, 95), (60, 97), (61, 98)):
            a, b = damaged["elements"][target], witness["elements"][source]
            self.assertTrue(fix.same_shape(a, b))
            for direction, face in a["faces"].items():
                self.assertEqual(face["texture"], "#missing")
                self.assertEqual(b["faces"][direction]["texture"], "#3")
                self.assertEqual(face["uv"], b["faces"][direction]["uv"])

    def test_only_24_axe_bindings_change_all_uv_geometry_and_display_unchanged(self):
        row = self.review["models"][0]
        for version in OUTPUTS:
            old, new = (load(a[version][row["path"]]) for a in (self.before, self.after))
            changed = []
            for i, (a, b) in enumerate(zip(old["elements"], new["elements"])):
                for direction, face in a["faces"].items():
                    if face != b["faces"][direction]:
                        changed.append((i, direction))
                        self.assertEqual(b["faces"][direction]["texture"], "#5")
                        b["faces"][direction]["texture"] = "#missing"
            self.assertEqual({i for i, _ in changed}, {58, 59, 60, 61})
            self.assertEqual(len(changed), 24)
            self.assertEqual(old, new)

    def test_six_degenerate_axe_missing_slots_left_untouched_not_blanketed(self):
        row = self.review["models"][0]
        for version in OUTPUTS:
            old, new = (load(a[version][row["path"]]) for a in (self.before, self.after))
            self.assertEqual(old["elements"][0], new["elements"][0])
            self.assertEqual(fix.bake.visible_faces(new["elements"][0]), [])
            self.assertEqual(sum(f["texture"] == "#missing" for f in new["elements"][0]["faces"].values()), 6)
            self.assertEqual(old["textures"], new["textures"])
            self.assertNotIn("missing", new["textures"])

    def test_scythe_uses_identical_same_model_shaft_not_arbitrary_first_texture(self):
        doc = load(self.before["1.21.11"][self.review["models"][1]["path"]])
        healthy, damaged = doc["elements"][23], doc["elements"][24]
        self.assertTrue(fix.same_shape(healthy, damaged))
        for direction in ("north", "east", "south", "west"):
            self.assertEqual(healthy["faces"][direction], damaged["faces"][direction])
        for direction in ("up", "down"):
            self.assertEqual(healthy["faces"][direction]["texture"], "#3")
            self.assertEqual(damaged["faces"][direction]["texture"], "#missing")
            self.assertNotEqual(healthy["faces"][direction]["uv"], damaged["faces"][direction]["uv"])

    def test_only_two_scythe_cap_bindings_and_two_uv_rectangles_change(self):
        row = self.review["models"][1]
        for version in OUTPUTS:
            old, new = (load(a[version][row["path"]]) for a in (self.before, self.after))
            changed = [(i, direction) for i, (a, b) in enumerate(zip(old["elements"], new["elements"]))
                       for direction, face in a["faces"].items() if face != b["faces"][direction]]
            self.assertEqual(set(changed), {(24, "up"), (24, "down")})
            for direction in ("up", "down"):
                self.assertEqual(new["elements"][24]["faces"][direction], old["elements"][23]["faces"][direction])
                self.assertEqual(new["elements"][24]["faces"][direction]["uv"], [8.09375, 3.46875, 7.90625, 3.28125])
                new["elements"][24]["faces"][direction] = deepcopy(old["elements"][24]["faces"][direction])
            self.assertEqual(new, old)

    def test_reconstructed_caps_sample_opaque_original_art_not_transparency(self):
        assets = self.after["1.21.11"]
        png = "assets/reaper/textures/reaper_texture/main.png"
        with Image.open(io.BytesIO(assets[png])) as image:
            self.assertEqual(image.size, (512, 512))
            self.assertEqual(image.convert("RGBA").crop((253, 105, 259, 111)).getchannel("A").getextrema(), (255, 255))

    def test_both_cmd_two_leaves_restore_original_models(self):
        for version, assets in self.after.items():
            for row in self.review["models"]:
                material = row["material"].split(":")[1]
                expected = {"type": "minecraft:model", "model": row["model"]}
                for value in (2, 2.5, previous_f32(3)):
                    self.assertEqual(selected(assets, material, value), expected, (version, material, value))

    def test_no_cmd_neighbors_vanilla_resets_and_cmd_three_preserved(self):
        for version in OUTPUTS:
            for material in ("diamond_axe", "diamond_hoe"):
                for value in (None, -1, 0, 1, previous_f32(2), 3, 4, 1524, 1525, 200000):
                    self.assertEqual(selected(self.before[version], material, value), selected(self.after[version], material, value))

    def test_missing_evo2_stays_hoe_and_no_model_alias_is_created(self):
        blocked = self.review["blocked"]
        for version, assets in self.after.items():
            self.assertNotIn(blocked["missing_path"], assets)
            self.assertEqual(selected(assets, "diamond_hoe", 3), blocked["retained_node"])
            self.assertEqual(self.audits[version]["after"]["summary"]["missing_evolution_2_fallbacks_intentionally_retained"], 1)

    def test_graph_control_thresholds_and_every_unrelated_leaf_unchanged(self):
        for version in OUTPUTS:
            for row in self.review["models"]:
                a, b = (load(x[version][row["item_definition"]]) for x in (self.before, self.after))
                b["model"]["entries"][1]["model"] = deepcopy(a["model"]["entries"][1]["model"])
                self.assertEqual(a, b)

    def test_exactly_five_payloads_change_no_additions_or_removals(self):
        expected = {"pack.mcmeta"} | {r[k] for r in self.review["models"] for k in ("path", "item_definition")}
        for version in OUTPUTS:
            before, after = self.before[version], self.after[version]
            self.assertEqual(set(before), set(after))
            self.assertEqual({p for p in before if before[p] != after[p]}, expected)
            fix.verify_preservation(before, after, version, self.review)
            self.assertEqual(self.reports[version]["unchanged_entry_payloads"], len(before) - 5)

    def test_all_pngs_animations_effects_shaders_sounds_and_other_models_byte_identical(self):
        for version in OUTPUTS:
            modified = set(self.reports[version]["modified_entries"])
            for path, body in self.before[version].items():
                if path not in modified:
                    self.assertEqual(body, self.after[version][path], path)
            counts = self.reports[version]["unchanged_component_counts"]
            self.assertEqual(counts["png_files"], 2644 if version == "1.21.11" else 2652)
            self.assertEqual(counts["unchanged_model_json_files"], 2250)
            self.assertEqual(counts["animation_metadata_files"], 182)
            self.assertEqual(counts["untouched_item_definition_files"], 28)
            self.assertEqual(counts["ogg_files"], 296)
            self.assertEqual(counts["shader_files"], 6)

    def test_metadata_changes_only_description_not_version(self):
        for version in OUTPUTS:
            before, after = (load(x[version]["pack.mcmeta"]) for x in (self.before, self.after))
            self.assertEqual(after["pack"]["min_format"], fix.INPUTS[version]["format"])
            self.assertEqual(after["pack"]["description"], fix.LABELS[version])
            after["pack"]["description"] = before["pack"]["description"]
            self.assertEqual(before, after)

    def test_previous_envy_portal_and_atlas_world_fixes_survive(self):
        for version in OUTPUTS:
            retained = self.audits[version]["after"]["retained_envy_and_render_validation"]
            self.assertEqual(retained["summary"]["restored_portal_ranges"], 7)
            self.assertEqual(self.before[version][fix.envy.PAPER], self.after[version][fix.envy.PAPER])
            rendering = retained["render_validation"]
            atlas = rendering["atlas" if version == "1.21.11" else "atlas_and_world"]
            self.assertEqual(atlas["summary"]["pack_cmd_ranges"], 2316)
            for key in ("cross_atlas_colliding_sprite_ids", "missing_atlas_sources", "rejected_block_model_roots",
                        "mixed_atlas_item_model_roots", "roots_with_missing_quad_dependencies"):
                self.assertEqual(atlas["summary"][key], 0)
            if version == "1.21.11":
                self.assertEqual(rendering["world_states"]["summary"]["state_count"], 1918)
            else:
                self.assertEqual(atlas["world_states"]["state_count"], 2118)
                self.assertEqual(atlas["world_states"]["failed_state_count"], 0)

    def test_test2_material_bypasses_and_all_outside_uvs_still_unchanged(self):
        before, after = (self.audits["26.3"][k]["retained_envy_and_render_validation"]["render_validation"]["model_bake"] for k in ("before", "after"))
        self.assertEqual(before["outside_uv_faces"], after["outside_uv_faces"])
        s = after["summary"]
        self.assertEqual(s["bake_failing_faces"], 0)
        self.assertEqual(s["item_definitions_invalidated"], 0)
        self.assertEqual(s["forced_translucent_outside_uv_faces"], 10)
        self.assertEqual(s["opaque_image_short_circuits"], 20)
        self.assertEqual(s["geometry_roots_examined"], 6086)
        self.assertEqual(s["authored_rendered_faces_examined"], 92979)

    def test_particle_warnings_retained_not_hidden(self):
        for version in OUTPUTS:
            key = "atlas" if version == "1.21.11" else "atlas_and_world"
            before, after = (self.audits[version][k]["retained_envy_and_render_validation"]["render_validation"][key]["particle_warnings"] for k in ("before", "after"))
            self.assertEqual(before, after)
            self.assertEqual(len(after), 1244)

    def test_final_validation_distinguishes_two_fixed_and_one_unavailable(self):
        for version in OUTPUTS:
            after = self.audits[version]["after"]
            self.assertEqual(after["result"], "STATIC_TWO_WEAPONS_REPAIRED_WITH_EVO2_FALLBACK_RUNTIME_PENDING")
            self.assertEqual(after["summary"]["repaired_and_selected_weapons"], 2)
            self.assertEqual(after["summary"]["unresolved_rendered_faces"], 0)
            self.assertEqual(after["summary"]["missing_evolution_2_fallbacks_intentionally_retained"], 1)

    def test_offline_exact_build_hashes_crc_input_immutability(self):
        for version, (_, size, sha256, sha1) in OUTPUTS.items():
            path = self.paths[version]
            self.assertEqual(fix.sha_file(path), {"sha256": sha256, "sha1": sha1})
            self.assertEqual(path.stat().st_size, size)
            with zipfile.ZipFile(path) as archive:
                self.assertIsNone(archive.testzip())
            self.assertTrue(self.reports[version]["offline_baseline_reconstruction_used"])
            self.assertEqual(self.reports[version]["input"]["sha256"], fix.INPUTS[version]["sha256"])
        self.assertEqual(fix.sha_file(fix.port.INPUT)["sha256"], fix.port.INPUT_SHA256)

    def test_already_repaired_changed_model_or_graph_refused(self):
        for row in self.review["models"]:
            with self.assertRaisesRegex(ValueError, "already repaired"):
                fix.repair_model(self.after["1.21.11"][row["path"]], row)
            with self.assertRaisesRegex(ValueError, "identity"):
                fix.repair_model(self.before["1.21.11"][row["path"]] + b" ", row)
            with self.assertRaisesRegex(ValueError, "already repaired"):
                fix.restore_graph(self.after["1.21.11"][row["item_definition"]], row)

    def test_witness_png_and_animation_tamper_refused(self):
        candidates = [self.review["axe_evidence"]["healthy_model"], self.review["axe_evidence"]["textures"][1]["path"]]
        candidates += list(self.review["models"][0]["physical_textures"])
        candidates += [p + ".mcmeta" for p, r in self.review["models"][1]["physical_textures"].items() if r["metadata_sha256"]]
        for path in candidates:
            assets = dict(self.before["1.21.11"]); assets[path] += b" "
            with self.subTest(path=path), self.assertRaises(ValueError):
                fix.verify_evidence(assets, self.review)

    def test_absent_png_or_original_model_not_silently_substituted(self):
        for path in (self.review["models"][0]["path"], self.review["axe_evidence"]["textures"][0]["path"]):
            assets = dict(self.before["1.21.11"]); del assets[path]
            with self.assertRaises(KeyError):
                fix.verify_evidence(assets, self.review)

    def test_evo2_unauthorized_alias_or_added_model_rejected(self):
        blocked = self.review["blocked"]
        assets = dict(self.after["1.21.11"])
        doc = load(assets[blocked["item_definition"]])
        doc["model"]["entries"][2]["model"] = deepcopy(doc["model"]["entries"][1]["model"])
        assets[blocked["item_definition"]] = encode(doc)
        with self.assertRaisesRegex(ValueError, "fallback was changed"):
            fix.check_missing_evo2(assets, self.review)
        assets = dict(self.after["1.21.11"]); assets[blocked["missing_path"]] = b'{}'
        with self.assertRaisesRegex(ValueError, "Evolution 2 model"):
            fix.check_missing_evo2(assets, self.review)

    def test_preservation_guard_rejects_extra_uv_geometry_or_unrelated_asset_changes(self):
        row = self.review["models"][0]
        for kind in ("uv", "geometry", "slot", "png", "neighbor", "metadata", "added", "removed"):
            before, after = self.before["1.21.11"], dict(self.after["1.21.11"])
            if kind in ("uv", "geometry", "slot"):
                doc = load(after[row["path"]])
                if kind == "uv": doc["elements"][58]["faces"]["north"]["uv"][0] = 16
                if kind == "slot": doc["elements"][58]["faces"]["north"]["texture"] = "#6"
                if kind == "geometry": doc["elements"][58]["from"][0] += 1
                after[row["path"]] = encode(doc)
            if kind == "png": after[self.review["axe_evidence"]["textures"][0]["path"]] += b"x"
            if kind == "neighbor":
                doc = load(after[row["item_definition"]]); doc["model"]["entries"][0]["threshold"] = 0
                after[row["item_definition"]] = encode(doc)
            if kind == "metadata":
                doc = load(after["pack.mcmeta"]); doc["pack"]["min_format"] = [97, 1]
                after["pack.mcmeta"] = encode(doc)
            if kind == "added": after["arbitrary.txt"] = b"not allowed"
            if kind == "removed": del after[fix.envy.PAPER]
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                fix.verify_preservation(before, after, "1.21.11", self.review)

    def test_existing_output_sidecars_and_symlinks_not_overwritten(self):
        for version in OUTPUTS:
            for suffix in ("", ".report.json", ".audit.json.gz", ".sha1", ".sha256"):
                with tempfile.TemporaryDirectory() as folder:
                    out = Path(folder) / "new.zip"; target = Path(str(out) + suffix); target.write_text("sentinel")
                    with self.assertRaisesRegex(ValueError, "never overwritten"):
                        fix.build_pack(out, version)
                    self.assertEqual(target.read_text(), "sentinel")
            with tempfile.TemporaryDirectory() as folder:
                out = Path(folder) / "new.zip"; out.symlink_to(Path(folder) / "absent")
                with self.assertRaisesRegex(ValueError, "never overwritten"):
                    fix.build_pack(out, version)

    def test_wrong_modified_symlink_and_missing_inputs_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            for version in OUTPUTS:
                for source in (fix.port.INPUT, self.paths[version]):
                    with self.assertRaisesRegex(ValueError, "Only exact"):
                        fix.build_pack(folder / "new.zip", version, source)
            linked = folder / "linked.zip"; linked.symlink_to(fix.port.INPUT)
            for source in (linked, folder / "absent.zip"):
                with self.assertRaisesRegex(ValueError, "regular input"):
                    fix.build_pack(folder / "new.zip", "26.3", source)

    def test_invalid_version_or_suffix_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "Supported versions"):
                fix.build_pack(Path(folder) / "out.zip", "26.4")
            with self.assertRaisesRegex(ValueError, "zip output"):
                fix.build_pack(Path(folder) / "out.txt", "26.3")

    def test_cli_exit_codes_and_missing_input(self):
        for version in OUTPUTS:
            for state, code in (("before", 1), ("after", 0)):
                with redirect_stdout(io.StringIO()), patch.object(fix, "audit_assets", return_value=self.audits[version][state]):
                    self.assertEqual(fix.main(["audit", str(self.paths[version]), "--version", version]), code)
        with tempfile.TemporaryDirectory() as folder, redirect_stderr(io.StringIO()):
            out = Path(folder) / "missing.zip"
            self.assertEqual(fix.main(["build", "--version", "26.3", "--input", str(out), "--output", str(out)]), 1)
            self.assertFalse(out.exists())

    def test_receipts_disclose_two_uv_changes_missing_variant_and_runtime_limits(self):
        for report in self.reports.values():
            self.assertEqual(report["repaired_face_texture_bindings"], 26)
            self.assertEqual(report["intentionally_reconstructed_uv_rectangles"], 2)
            self.assertEqual(report["historical_fallback_ranges_remaining"], 152)
            self.assertEqual(report["blocked"]["cmd"], 3)
            for field in ("minecraft_client_tested_after_fix", "full_component_runtime_acceptance", "custom_armor_emote_shader_port_complete",
                          "server_modified", "hosting_updated", "panel_access_performed", "world_or_inventory_modified", "new_vanilla_fallbacks"):
                self.assertFalse(report[field])
            self.assertTrue(report["all_geometry_elements_faces_rotations_and_display_preserved"])
            self.assertTrue(self.review["scythe_evidence"]["is_inferred_consistent_repair_not_recovered_missing_original_author_binding"])


if __name__ == "__main__":
    unittest.main()
