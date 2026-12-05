from __future__ import annotations

from bisect import bisect_right
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
import csv
import gzip
import io
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import restore_envy_portals as fix
import client_bake_fix_26_3 as bake
import client_pack_26_3 as port
from audit_client_1_21_11 import read_pack
from fallback_client_1_21_11 import checker_for
from recover_client_1_21_11 import encode, load

OUTPUTS = {
    "1.21.11": ("ItemsAdder-CLIENT-ENVYFIX-1.21.11.zip", 20426810,
                "be54ae2a4ae6d18c338b4465e31e08d40e295d961143dd2f7fa5422f9ae1cd56",
                "a97b40b801d17689f69eec556ca24b029c0fd621"),
    "26.3": ("ItemsAdder-CLIENT-TEST3-26.3.zip", 20433836,
             "5a8e1a16946174e42c60b11d0a23ccff7df150f151f6b282d3addcf9e3760ee2",
             "66a882953e83a8aff5b489472598586462a4497a"),
}


def selected(assets, value):
    root = load(assets[fix.PAPER])["model"]
    if value is None:
        return root["fallback"]
    value = struct.unpack(">f", struct.pack(">f", value))[0]
    n = bisect_right([e["threshold"] for e in root["entries"]], value) - 1
    return root["entries"][n]["model"] if n >= 0 else root["fallback"]


def previous_f32(value):
    bits = struct.unpack(">I", struct.pack(">f", value))[0]
    return struct.unpack(">f", struct.pack(">I", bits - 1))[0]


class PortalReferenceTests(unittest.TestCase):
    def test_pinned_original_seven_identities(self):
        review = fix.load_review()
        self.assertEqual([r["cmd"] for r in review["portals"]], list(range(61011, 61072, 10)))
        self.assertEqual([r["entry_index"] for r in review["portals"]], list(range(734, 741)))
        self.assertEqual(review["paper_definition"], fix.PAPER)
        self.assertEqual(review["legacy_paper_model"], fix.LEGACY)

    def test_both_source_bodies_skip_collapsed_sides_before_texture_lookup(self):
        review = fix.load_review()
        old = gzip.decompress((fix.REVIEW.parent / "geometry-1.21.11.java.gz").read_bytes()).decode()
        record = review["geometry_reference"]["26.3"]
        new = port.load_reference()["runtime"][record["path"]].decode()
        self.assertLess(old.index("if (from.z() == to.z())"), old.index("if (shouldDrawFace)"))
        self.assertLess(old.index("if (shouldDrawFace)"), old.index(".resolveSlot("))
        self.assertLess(new.index("if (from.z() == to.z())"), new.index("if (!(shouldDrawFace"))
        self.assertLess(new.index("}))) continue;"), new.index(".resolveSlot("))
        self.assertEqual(port.digest(new.encode()), record["sha256"])
        for source in (old, new):
            self.assertIn("drawXFaces = false;", source)
            self.assertIn("drawYFaces = false;", source)

    def test_manifest_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "review.json"
            out.write_bytes(fix.REVIEW.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "evidence identity"):
                fix.load_review(out)

    def test_geometry_bundle_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            shutil.copyfile(fix.REVIEW, folder / fix.REVIEW.name)
            (folder / "geometry-1.21.11.java.gz").write_bytes(b"invalid")
            with self.assertRaisesRegex(ValueError, "source bundle identity"):
                fix.load_review(folder / fix.REVIEW.name)

    def test_owner_log_is_partial_evidence_not_a_post_fix_visual_test(self):
        fixture = load((ROOT / fix.load_review()["owner_fixture"]).read_bytes())
        self.assertFalse(fixture["test2_model_bake_bounds_exceptions_in_supplied_log"])
        self.assertFalse(fixture["skill_item_material_and_cmd_observed_in_log"])
        self.assertFalse(fixture["new_1_21_11_client_log_supplied"])
        self.assertFalse(fixture["post_portal_restore_game_test_available"])
        self.assertFalse(fixture["full_component_runtime_acceptance"])
        self.assertTrue(fixture["selected_retained_warning"]["warning_is_not_proof_of_vanilla_paper_dispatch"])


class ActualPortalRepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.review = fix.load_review()
        cls.before = {"1.21.11": read_pack(port.INPUT)}
        ported, _, _ = port.plan_port(cls.before["1.21.11"])
        cls.before["26.3"], _, _ = bake.plan_fix(ported)
        cls.temporary = tempfile.TemporaryDirectory(prefix="test-envy-portals-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.paths, cls.reports, cls.after, cls.audits = {}, {}, {}, {}
        for version, (name, _, _, _) in OUTPUTS.items():
            path = Path(cls.temporary.name) / version / name
            # No supplied source for 26.3: prove exact TEST2 reconstruction from
            # the retained v2 without network, a build/ cache or Git history.
            with patch("socket.socket", side_effect=AssertionError("No network permitted")):
                cls.reports[version] = fix.build_pack(path, version)
            cls.paths[version] = path
            cls.after[version] = read_pack(path)
            cls.audits[version] = load(gzip.decompress(fix.output_paths(path)["audit"].read_bytes()))

    def test_actual_v2_and_test2_select_paper_for_all_seven_portals(self):
        for version, assets in self.before.items():
            for row in self.review["portals"]:
                self.assertEqual(selected(assets, row["cmd"]), fix.VANILLA, (version, row["cmd"]))
            self.assertEqual(self.audits[version]["before"]["summary"]["restored_portal_ranges"], 0)

    def test_original_legacy_overrides_and_recovery_match_restored_mapping(self):
        with zipfile.ZipFile(ROOT / "deliverables/ItemsAdder-CLIENT-RECOVERY-1.21.11.zip") as z:
            original = load(z.read(fix.PAPER))["model"]["entries"]
        legacy = load(self.before["1.21.11"][fix.LEGACY])["overrides"]
        for row in self.review["portals"]:
            expected = {"type": "minecraft:model", "model": row["model"]}
            self.assertEqual(original[row["entry_index"]]["model"], expected)
            self.assertEqual("minecraft:" + legacy[row["entry_index"]]["model"], row["model"])

    def test_historical_fallback_csv_identifies_false_positive_missing_side_slots(self):
        with (ROOT / self.review["historical_substitutions"]).open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        portals = [r for r in rows if r["original_model"].startswith("minecraft:envy_evo_model/dimensional_portal_")]
        self.assertEqual(len(rows), 161)
        self.assertEqual(len(portals), 7)
        self.assertEqual({r["problem_codes"] for r in portals}, {"unresolved_texture_variable"})
        self.assertTrue(all(r["resources"].endswith(".json#missing") for r in portals))

    def test_old_auditor_false_positive_is_retained_only_for_historical_rebuilds(self):
        checker = checker_for(self.before["1.21.11"])
        resolver = fix.ownership.QuadResolver(self.before["1.21.11"], {})
        for row in self.review["portals"]:
            self.assertEqual(checker.model(row["model"])["problems"],
                             {("unresolved_texture_variable", row["model_path"] + "#missing")})
            self.assertEqual(resolver.usage(row["model"])["unresolved_face_slots"], [])

    def test_portal_models_and_pngs_are_exact_repo_source_artwork(self):
        for row in self.review["portals"]:
            for version, assets in self.after.items():
                self.assertEqual(assets[row["model_path"]], (ROOT / row["source_model_path"]).read_bytes())
                png_source = row["source_model_path"].split("/assets/", 1)[0] + "/" + row["png_path"]
                self.assertEqual(assets[row["png_path"]], (ROOT / png_source).read_bytes(), version)

    def test_independent_surface_area_proof_of_only_zero_area_missing_slots(self):
        visible, missing_zero_area = 0, 0
        normal_axes = {"east": 0, "west": 0, "up": 1, "down": 1, "north": 2, "south": 2}
        for row in self.review["portals"]:
            doc = load(self.after["1.21.11"][row["model_path"]])
            for element in doc["elements"]:
                extents = [abs(b - a) for a, b in zip(element["from"], element["to"])]
                for direction, face in element["faces"].items():
                    a, b = [d for i, d in enumerate(extents) if i != normal_axes[direction]]
                    if a * b:
                        visible += 1
                        self.assertEqual(face["texture"], "#0")
                    else:
                        missing_zero_area += 1
                        self.assertEqual(face["texture"], "#missing")
        self.assertEqual((visible, missing_zero_area), (42, 84))

    def test_all_seven_exact_cmds_now_select_their_original_portal(self):
        for version, assets in self.after.items():
            for row in self.review["portals"]:
                self.assertEqual(selected(assets, row["cmd"]), {"type": "minecraft:model", "model": row["model"]}, version)
            self.assertEqual(self.audits[version]["after"]["summary"]["vanilla_paper_portal_ranges"], 0)

    def test_float32_interval_edges_and_seven_stage_order_preserved(self):
        for version, assets in self.after.items():
            for row in self.review["portals"]:
                expected = {"type": "minecraft:model", "model": row["model"]}
                for value in (row["cmd"], row["cmd"] + 1, previous_f32(row["next_threshold_exclusive"])):
                    self.assertEqual(selected(assets, value), expected, (version, value))
                self.assertNotEqual(selected(assets, row["next_threshold_exclusive"]), expected)

    def test_no_cmd_vanilla_and_neighboring_skill_selection_unchanged(self):
        for version in OUTPUTS:
            for value in (None, -1, 0, 1, 50003, 61010, previous_f32(61011), 100019, 100020, 200000):
                self.assertEqual(selected(self.before[version], value), selected(self.after[version], value), (version, value))

    def test_only_seven_leaves_change_not_thresholds_or_controls(self):
        for version in OUTPUTS:
            before, after = (load(a[version][fix.PAPER]) for a in (self.before, self.after))
            modified = [i for i, (a, b) in enumerate(zip(before["model"]["entries"], after["model"]["entries"])) if a != b]
            self.assertEqual(modified, list(range(734, 741)))
            self.assertEqual(len(after["model"]["entries"]), 839)
            for i in modified:
                after["model"]["entries"][i]["model"] = deepcopy(before["model"]["entries"][i]["model"])
            self.assertEqual(after, before)

    def test_only_paper_json_and_description_payloads_change(self):
        for version in OUTPUTS:
            before, after = self.before[version], self.after[version]
            self.assertEqual(set(before), set(after))
            self.assertEqual({p for p in before if before[p] != after[p]}, {fix.PAPER, "pack.mcmeta"})
            self.assertEqual(self.reports[version]["unchanged_entry_payloads"], len(before) - 2)
            fix.verify_preservation(before, after, version, self.review)

    def test_all_pngs_models_metadata_sounds_fonts_particles_and_shaders_unchanged(self):
        for version in OUTPUTS:
            for path, body in self.before[version].items():
                if path not in (fix.PAPER, "pack.mcmeta"):
                    self.assertEqual(self.after[version][path], body, (version, path))
            counts = self.reports[version]["unchanged_component_counts"]
            self.assertEqual(counts["model_json_files"], 2252)
            self.assertEqual(counts["animation_metadata_files"], 182)
            self.assertEqual(counts["ogg_files"], 296)
            self.assertEqual(counts["untouched_item_definition_files"], 29)
            self.assertEqual(counts["png_files"], 2644 if version == "1.21.11" else 2652)

    def test_envy_crossbow_and_modelengine_effect_graphs_are_not_redirected(self):
        for version in OUTPUTS:
            for material in ("stick", "leather_horse_armor"):
                path = f"assets/minecraft/items/{material}.json"
                self.assertEqual(self.before[version][path], self.after[version][path])
            models = [p for p in self.after[version] if "/models/envy_evo_" in p and p.endswith(".json")]
            self.assertEqual(len(models), 69)  # 8 minecraft models and 61 ModelEngine parts.
            self.assertEqual(sum(p.startswith("assets/modelengine/") for p in models), 61)
            self.assertTrue(all(self.before[version][p] == self.after[version][p] for p in models))

    def test_world_atlas_fixes_survive_both_versions(self):
        for version in OUTPUTS:
            render = self.audits[version]["after"]["render_validation"]
            atlas = render["atlas"] if version == "1.21.11" else render["atlas_and_world"]
            for key in ("cross_atlas_colliding_sprite_ids", "missing_atlas_sources", "rejected_block_model_roots",
                        "mixed_atlas_item_model_roots", "roots_with_missing_quad_dependencies"):
                self.assertEqual(atlas["summary"][key], 0)
            self.assertEqual(atlas["summary"]["pack_cmd_ranges"], 2316)
            if version == "1.21.11":
                world = render["world_states"]
                self.assertEqual(world["summary"]["state_count"], 1918)
                self.assertEqual(world["result"], "STATIC_BLOCKSTATE_DEPENDENCIES_PASS")
            else:
                self.assertEqual(atlas["world_states"]["state_count"], 2118)
                self.assertEqual(atlas["world_states"]["failed_state_count"], 0)

    def test_test2_ten_bake_faces_and_opaque_shortcut_unchanged(self):
        report = self.audits["26.3"]["after"]["render_validation"]["model_bake"]
        summary = report["summary"]
        self.assertEqual(summary["bake_failing_faces"], 0)
        self.assertEqual(summary["item_definitions_invalidated"], 0)
        self.assertEqual(summary["forced_translucent_outside_uv_faces"], 10)
        self.assertEqual(summary["opaque_image_short_circuits"], 20)
        self.assertEqual(summary["authored_rendered_faces_examined"], 91087)
        self.assertEqual(summary["geometry_roots_examined"], 6084)
        before = self.audits["26.3"]["before"]["render_validation"]["model_bake"]
        self.assertEqual(before["outside_uv_faces"], report["outside_uv_faces"])

    def test_particle_warnings_not_treated_as_paper_cause_or_hidden(self):
        for version in OUTPUTS:
            key = "atlas" if version == "1.21.11" else "atlas_and_world"
            old, new = (self.audits[version][k]["render_validation"][key]["particle_warnings"] for k in ("before", "after"))
            self.assertEqual(old, new)
            self.assertEqual(len(new), 1244)

    def test_paper_bug_is_detected_despite_successful_geometry_audits(self):
        for version in OUTPUTS:
            before, after = (self.audits[version][k] for k in ("before", "after"))
            self.assertNotEqual(before["render_validation"]["result"], "FAIL")
            self.assertEqual(before["result"], "FAIL")
            self.assertEqual(after["result"], "STATIC_ENVY_PORTAL_RESTORE_PASS_RUNTIME_PENDING")

    def test_exact_output_hashes_crc_and_offline_reconstruction(self):
        for version, (_, size, sha256, sha1) in OUTPUTS.items():
            path, report = self.paths[version], self.reports[version]
            self.assertEqual(fix.sha_file(path), {"sha256": sha256, "sha1": sha1})
            self.assertEqual(path.stat().st_size, size)
            self.assertEqual(report["input"]["sha256"], fix.INPUTS[version]["sha256"])
            self.assertEqual(report["offline_test2_reconstruction_used"], version == "26.3")
            with zipfile.ZipFile(path) as archive:
                self.assertIsNone(archive.testzip())
        self.assertEqual(fix.sha_file(port.INPUT)["sha256"], port.INPUT_SHA256)

    def test_resource_format_never_cross_contaminated(self):
        for version in OUTPUTS:
            before, after = (load(a[version]["pack.mcmeta"]) for a in (self.before, self.after))
            self.assertEqual(after["pack"]["min_format"], fix.INPUTS[version]["format"])
            self.assertEqual(after["pack"]["max_format"], fix.INPUTS[version]["format"])
            after["pack"]["description"] = before["pack"]["description"]
            self.assertEqual(before, after)

    def test_already_restored_or_mutated_paper_rejected(self):
        for version in OUTPUTS:
            with self.assertRaisesRegex(ValueError, "already restored"):
                fix.restored_paper(self.after[version], self.review)
        assets = dict(self.before["1.21.11"])
        assets[fix.PAPER] += b" "
        with self.assertRaisesRegex(ValueError, "dispatch differs"):
            fix.restored_paper(assets, self.review)

    def test_changed_or_missing_original_model_and_png_rejected(self):
        for key in ("model_path", "png_path"):
            assets = dict(self.before["1.21.11"])
            path = self.review["portals"][0][key]
            assets[path] += b" "
            with self.assertRaisesRegex(ValueError, "model/PNG identity"):
                fix.portal_inventory(assets, self.review)
            del assets[path]
            with self.assertRaises(KeyError):
                fix.portal_inventory(assets, self.review)

    def test_changed_legacy_evidence_or_new_metadata_rejected(self):
        assets = dict(self.before["1.21.11"])
        assets[fix.LEGACY] += b" "
        with self.assertRaisesRegex(ValueError, "Legacy paper mapping"):
            fix.portal_inventory(assets, self.review)
        assets = dict(self.before["1.21.11"])
        assets[self.review["portals"][0]["png_path"] + ".mcmeta"] = b'{"animation":{}}'
        with self.assertRaisesRegex(ValueError, "unreviewed PNG metadata"):
            fix.portal_inventory(assets, self.review)

    def test_threshold_index_and_root_control_guards(self):
        for field in ("threshold", "index", "scale", "fallback"):
            assets = dict(self.before["1.21.11"])
            doc = load(assets[fix.PAPER])
            if field == "threshold": doc["model"]["entries"][734][field] += 1
            else: doc["model"][field] = 2
            assets[fix.PAPER] = encode(doc)
            with self.subTest(field=field), self.assertRaises(ValueError):
                fix.mapping_rows(assets, self.review)

    def test_preservation_guard_rejects_unrelated_changes(self):
        for field in ("png", "atlas", "model", "paper_neighbor", "metadata", "add", "remove"):
            before, after = self.before["1.21.11"], dict(self.after["1.21.11"])
            if field == "png": after[self.review["portals"][0]["png_path"]] += b"x"
            if field == "atlas": after["assets/minecraft/atlases/items.json"] += b" "
            if field == "model": after[self.review["portals"][0]["model_path"]] += b" "
            if field == "paper_neighbor":
                doc = load(after[fix.PAPER]); doc["model"]["entries"][733]["model"] = fix.VANILLA
                after[fix.PAPER] = encode(doc)
            if field == "metadata":
                doc = load(after["pack.mcmeta"]); doc["pack"]["max_format"] = [97, 1]
                after["pack.mcmeta"] = encode(doc)
            if field == "add": after["arbitrary.txt"] = b"unreviewed"
            if field == "remove": del after[fix.LEGACY]
            with self.subTest(field=field), self.assertRaises(ValueError):
                fix.verify_preservation(before, after, "1.21.11", self.review)

    def test_existing_outputs_sidecars_and_dangling_symlinks_not_overwritten(self):
        for version in OUTPUTS:
            for suffix in ("", ".report.json", ".audit.json.gz", ".sha1", ".sha256"):
                with tempfile.TemporaryDirectory() as folder:
                    out = Path(folder) / "new.zip"
                    target = Path(str(out) + suffix); target.write_text("sentinel")
                    with self.assertRaisesRegex(ValueError, "never overwritten"):
                        fix.build_pack(out, version)
                    self.assertEqual(target.read_text(), "sentinel")
            with tempfile.TemporaryDirectory() as folder:
                out = Path(folder) / "new.zip"; out.symlink_to(Path(folder) / "absent")
                with self.assertRaisesRegex(ValueError, "never overwritten"):
                    fix.build_pack(out, version)

    def test_wrong_version_modified_and_symlink_inputs_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            for version, source in (("26.3", port.INPUT), ("1.21.11", self.paths["26.3"]),
                                    ("1.21.11", self.paths["1.21.11"])):
                with self.assertRaisesRegex(ValueError, "Only exact"):
                    fix.build_pack(folder / "out.zip", version, source)
            source = folder / "wrong.zip"; source.write_bytes(b"not a pack")
            with self.assertRaisesRegex(ValueError, "Only exact"):
                fix.build_pack(folder / "out.zip", "1.21.11", source)
            source.unlink(); source.symlink_to(port.INPUT)
            with self.assertRaisesRegex(ValueError, "regular input"):
                fix.build_pack(folder / "out.zip", "1.21.11", source)

    def test_invalid_output_suffix_and_version_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "zip output"):
                fix.build_pack(Path(folder) / "out.json", "26.3")
            with self.assertRaisesRegex(ValueError, "Supported versions"):
                fix.build_pack(Path(folder) / "out.zip", "26.4")

    def test_cli_uses_mapping_failure_not_only_render_failure(self):
        for version in OUTPUTS:
            for state, code in (("before", 1), ("after", 0)):
                with redirect_stdout(io.StringIO()), patch.object(fix, "audit_assets", return_value=self.audits[version][state]):
                    self.assertEqual(fix.main(["audit", str(self.paths[version]), "--version", version]), code)

    def test_cli_refuses_invalid_input_without_output(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stderr(io.StringIO()):
            out = Path(folder) / "new.zip"
            self.assertEqual(fix.main(["build", "--version", "26.3", "--input", str(out), "--output", str(out)]), 1)
            self.assertFalse(out.exists())

    def test_receipts_are_honest_about_runtime_and_no_live_changes(self):
        for report in self.reports.values():
            for field in ("minecraft_client_tested_after_restore", "full_component_runtime_acceptance",
                          "custom_armor_emote_shader_port_complete", "server_modified", "hosting_updated",
                          "panel_access_performed", "world_files_modified", "new_vanilla_fallbacks"):
                self.assertFalse(report[field])
            self.assertTrue(report["all_original_models_png_uvs_animation_particle_sound_shader_bytes_preserved"])
            self.assertTrue(report["world_atlas_fixes_and_26_3_test2_bake_workaround_preserved"])
            self.assertEqual(report["historical_fallback_ranges_not_restored"], 154)


if __name__ == "__main__":
    unittest.main()
