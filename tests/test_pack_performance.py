from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import audit_pack_performance_1_21_11 as performance
from client_stage_fixtures import historical_stages


def encode(value):
    return json.dumps(value).encode()


def png(width=16, height=16):
    target = io.BytesIO()
    Image.new("RGBA", (width, height), (40, 80, 100, 255)).save(target, format="PNG")
    return target.getvalue()


def fixture():
    return {"pack.mcmeta": encode({"pack": {"pack_format": 75, "min_format": [75, 0], "max_format": [75, 0], "description": "Test"}}),
            "assets/test/textures/fx.png": png(16, 32),
            "assets/test/textures/fx.png.mcmeta": encode({"animation": {"frametime": 2}}),
            "assets/test/models/parent.json": encode({"elements": [{"faces": {"north": {"texture": "#layer"}}}]}),
            "assets/test/models/child.json": encode({"parent": "test:parent", "overrides": [{"model": "test:legacy_not_active"}]}),
            "assets/test/items/test.json": encode({"model": {"type": "minecraft:model", "model": "test:child"}}),
            **{f"assets/minecraft/atlases/{atlas}.json": encode({"sources": [{"type": "single", "resource": "test:fx"}]})
               for atlas in ("blocks", "items")}}


def analyze(assets):
    return performance.analyze_assets(assets, {"files": []}, {}, {"blocks": {"sources": []}, "items": {"sources": []}})


def pack(path, assets):
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, body in assets.items():
            archive.writestr(name, body)


class PerformanceArithmeticTests(unittest.TestCase):
    def test_static_rectangle_uses_whole_image_not_square_frame(self):
        result = performance.animation_metrics(16, 32, {})
        self.assertEqual((result["frame_width"], result["frame_height"]), (16, 32))
        self.assertFalse(result["animation_declared"])
        self.assertEqual(result["scheduled_base_rgba_upload_bytes_per_second_20tps"], 0)

    def test_animation_sheet_is_not_atlas_frame_area(self):
        result = performance.animation_metrics(16, 64, {"animation": {"frametime": 2}})
        self.assertEqual(result["frame_pixels"], 256)
        self.assertEqual(result["sheet_frame_slots"], 4)
        self.assertEqual(result["cycle_ticks"], 8)
        self.assertEqual(result["scheduled_uploads_per_second_20tps"], 10)
        self.assertEqual(result["scheduled_base_rgba_upload_bytes_per_second_20tps"], 10240)

    def test_explicit_rectangular_frames_use_both_axes(self):
        result = performance.animation_metrics(32, 16, {"animation": {"width": 16, "height": 8}})
        self.assertEqual(result["sheet_frame_slots"], 4)
        self.assertEqual(result["frame_pixels"], 128)

    def test_single_scheduled_frame_does_not_tick(self):
        result = performance.animation_metrics(16, 64, {"animation": {"frames": [2], "interpolate": True}})
        self.assertEqual(result["sheet_frame_slots"], 4)
        self.assertEqual(result["distinct_scheduled_frames"], 1)
        self.assertEqual(result["scheduled_uploads_per_second_20tps"], 0)

    def test_repeated_frame_indices_and_wrap_are_counted_correctly(self):
        result = performance.animation_metrics(16, 32, {"animation": {"frames": [0, 0, 1, 1]}})
        self.assertEqual(result["frame_changes_per_cycle"], 2)
        self.assertEqual(result["scheduled_uploads_per_second_20tps"], 10)

    def test_per_frame_times_and_interpolation_are_distinguished(self):
        animation = {"frames": [{"index": 0, "time": 3}, {"index": 1, "time": 5}]}
        plain = performance.animation_metrics(16, 32, {"animation": animation})
        smooth = performance.animation_metrics(16, 32, {"animation": {**animation, "interpolate": True}})
        self.assertEqual(plain["cycle_ticks"], 8)
        self.assertEqual(plain["scheduled_uploads_per_second_20tps"], 5)
        self.assertEqual(smooth["intermediate_uploads_per_cycle"], 6)
        self.assertEqual(smooth["scheduled_uploads_per_second_20tps"], 20)

    def test_invalid_schedule_not_silently_estimated(self):
        for animation in ({"frames": [2]}, {"frametime": 0}, {"frames": [True]}, {"interpolate": "true"}):
            with self.subTest(animation=animation), self.assertRaises(ValueError):
                performance.animation_metrics(16, 32, {"animation": animation})

    def test_capacity_bound_is_not_a_predicted_square_atlas(self):
        result = performance.area_bounds(100_516_686)
        self.assertEqual(result["sprite_rgba8_bytes"], 402_066_744)
        self.assertEqual(result["power_of_two_area_floor_pixels"], 16384 * 8192)
        self.assertEqual(result["minimum_possible_max_side_if_power_of_two"], 16384)
        self.assertEqual(result["power_of_two_rgba8_level0_floor_bytes"], 512 * 1024 ** 2)
        self.assertEqual(result["power_of_two_rgba8_levels_0_to_4_ideal_floor_bytes"], 715_128_832)
        self.assertEqual(performance.area_bounds(0)["power_of_two_area_floor_pixels"], 0)


class PerformanceInventoryTests(unittest.TestCase):
    def test_two_atlases_count_registrations_but_unique_png_once(self):
        report, textures, _ = analyze(fixture())
        self.assertEqual(report["textures"]["unique_paths_in_audited_atlases"], 1)
        self.assertEqual(report["atlas_totals"]["pack_frame_pixels_per_registration"], 512)
        self.assertEqual(report["duplicates"]["paths_registered_in_both_atlases"], 1)
        self.assertEqual(report["atlas_totals"]["decoded_sheet_rgba8_bytes_per_registration_not_peak"], 4096)
        self.assertEqual(textures[0]["atlases"], ["blocks", "items"])
        self.assertEqual(report["animations"]["sprite_registrations"], 2)

    def test_repeated_source_for_same_sprite_does_not_double_count(self):
        assets = fixture()
        source = {"type": "single", "resource": "test:fx"}
        assets["assets/minecraft/atlases/blocks.json"] = encode({"sources": [source, source]})
        report, _, _ = analyze(assets)
        self.assertEqual(report["atlases"]["blocks"]["pack_source_count"], 2)
        self.assertEqual(report["atlases"]["blocks"]["pack_backed_sprites"], 1)

    def test_single_aliases_are_distinct_sprite_registrations(self):
        assets = fixture()
        assets["assets/minecraft/atlases/blocks.json"] = encode({"sources": [
            {"type": "single", "resource": "test:fx", "sprite": "test:first"},
            {"type": "single", "resource": "test:fx", "sprite": "test:second"}]})
        report, _, _ = analyze(assets)
        self.assertEqual(report["atlases"]["blocks"]["pack_backed_sprites"], 2)
        self.assertEqual(report["atlases"]["blocks"]["unique_pack_png_paths"], 1)
        self.assertEqual(report["atlases"]["blocks"]["pack_sprite_frame_pixels"], 512)

    def test_unregistered_big_png_not_blamed_for_atlas(self):
        assets = fixture()
        assets["assets/test/textures/not_in_these_atlases.png"] = png(128, 128)
        report, textures, _ = analyze(assets)
        self.assertEqual(report["textures"]["png_files"], 2)
        self.assertEqual(report["textures"]["unique_paths_in_audited_atlases"], 1)
        self.assertEqual(report["textures"]["largest_all_png_sheets"][0]["atlases"], [])
        self.assertEqual(report["textures"]["largest_atlas_backed_sheets"][0]["path"], "assets/test/textures/fx.png")
        self.assertNotIn("unused", textures[1])

    def test_duplicate_requires_same_metadata_not_just_png(self):
        assets = fixture()
        assets["assets/test/textures/copy.png"] = assets["assets/test/textures/fx.png"]
        report, _, _ = analyze(assets)
        self.assertEqual(report["duplicates"]["identical_png_and_metadata_groups"], 0)
        assets["assets/test/textures/copy.png.mcmeta"] = assets["assets/test/textures/fx.png.mcmeta"]
        report, _, _ = analyze(assets)
        self.assertEqual(report["duplicates"]["identical_png_and_metadata_groups"], 1)

    def test_font_counts_physical_sheet_not_animation_frame_and_preserves_negative_height(self):
        assets = fixture()
        provider = {"type": "bitmap", "file": "test:fx.png", "ascent": -4, "height": -5, "chars": ["x"]}
        assets["assets/test/font/test.json"] = encode({"providers": [provider, provider]})
        report, textures, _ = analyze(assets)
        self.assertEqual(report["fonts"]["unique_bitmap_sheet_pixels"], 512)
        self.assertEqual(report["fonts"]["provider_weighted_sheet_pixels"], 1024)
        self.assertEqual(textures[0]["bitmap_provider_uses"], 2)
        self.assertEqual(json.loads(assets["assets/test/font/test.json"])["providers"][0]["height"], -5)

    def test_modern_graph_parent_closure_excludes_old_override_table(self):
        report, _, models = analyze(fixture())
        summary = report["models"]
        self.assertEqual(summary["models_reached_from_modern_item_graph"], 2)
        self.assertEqual(summary["declared_elements"], 1)
        self.assertEqual(summary["declared_faces"], 1)
        self.assertEqual(summary["legacy_override_entries_stored_not_counted_as_modern_branches"], 1)
        self.assertEqual(summary["unresolved_reached_model_bodies"], [])
        self.assertTrue(all(m["reached_from_modern_item_graph"] for m in models))

    def test_parent_cycle_fails_instead_of_infinite_recursion(self):
        assets = fixture()
        assets["assets/test/models/parent.json"] = encode({"parent": "test:child"})
        with self.assertRaisesRegex(ValueError, "Cyclic"):
            analyze(assets)

    def test_unknown_item_graph_node_fails_closed(self):
        assets = fixture()
        assets["assets/test/items/test.json"] = encode({"model": {"type": "test:unknown"}})
        with self.assertRaisesRegex(ValueError, "Unsupported item"):
            analyze(assets)

    def test_unknown_or_additional_atlas_not_ignored(self):
        assets = fixture()
        assets["assets/minecraft/atlases/blocks.json"] = encode({"sources": [{"type": "test:unsupported"}]})
        with self.assertRaises(ValueError):
            analyze(assets)
        assets = fixture()
        assets["assets/test/atlases/new.json"] = b'{"sources":[]}'
        with self.assertRaisesRegex(ValueError, "Additional atlas"):
            analyze(assets)

    def test_pack_backed_paletted_sprite_requires_separate_audit(self):
        assets = fixture()
        assets["assets/minecraft/atlases/blocks.json"] = encode({"sources": [{"type": "paletted_permutations",
            "textures": ["test:fx"], "palette_key": "test:palette", "permutations": {"red": "test:red"}}]})
        with self.assertRaisesRegex(ValueError, "palette"):
            analyze(assets)

    def test_other_format_and_overlays_rejected(self):
        for meta in ({"pack": {"pack_format": 15}},
                     {"pack": {"pack_format": 75, "min_format": [75, 0], "max_format": [75, 0]}, "overlays": {"entries": [{}]}}):
            with self.subTest(meta=meta), self.assertRaisesRegex(ValueError, "format-75"):
                analyze({**fixture(), "pack.mcmeta": encode(meta)})

    def test_comparison_counts_changed_added_and_removed_bytes(self):
        before = fixture()
        after = dict(before)
        after["pack.mcmeta"] += b" "
        after["assets/test/textures/fx.png.mcmeta"] += b" "
        after["assets/test/textures/new.png"] = png()
        after.pop("assets/test/models/child.json")
        result = performance.compare_assets(before, after)
        self.assertEqual(len(result["changed_members"]), 2)
        self.assertEqual(len(result["added_members"]), 1)
        self.assertEqual(len(result["removed_members"]), 1)
        self.assertFalse(result["categories"]["png"]["all_paths_and_bytes_identical"])
        self.assertTrue(result["categories"]["atlases"]["all_paths_and_bytes_identical"])

    def test_particle_name_is_not_a_vanilla_particle_definition(self):
        assets = fixture()
        assets["assets/test/textures/particles/fx.png"] = png()
        report, _, _ = analyze(assets)
        self.assertEqual(report["other_components"]["standard_particle_json_definitions"], 0)
        self.assertEqual(report["other_components"]["particle_named_png_files"], 1)

    def test_transparent_canvas_still_counts_full_atlas_frame(self):
        assets = fixture()
        output = io.BytesIO()
        with Image.new("RGBA", (16, 32), (0, 0, 0, 0)) as image:
            image.putpixel((7, 9), (255, 20, 10, 1))
            image.save(output, format="PNG")
        assets["assets/test/textures/fx.png"] = output.getvalue()
        report, textures, _ = analyze(assets)
        sample = report["alpha_footprints"]["samples"][0]
        self.assertEqual(sample["nontransparent_pixels"], 1)
        self.assertEqual(sample["nontransparent_bbox_across_whole_sheet"], [7, 9, 8, 10])
        self.assertEqual(textures[0]["frame_pixels"], 256)
        self.assertEqual(report["atlases"]["blocks"]["pack_sprite_frame_pixels"], 256)

    def test_empty_alpha_bbox_does_not_discard_texture(self):
        assets = fixture()
        output = io.BytesIO()
        with Image.new("RGBA", (16, 32), (0, 0, 0, 0)) as image:
            image.save(output, format="PNG")
        assets["assets/test/textures/fx.png"] = output.getvalue()
        report, textures, _ = analyze(assets)
        self.assertIsNone(report["alpha_footprints"]["samples"][0]["nontransparent_bbox_across_whole_sheet"])
        self.assertEqual(report["textures"]["png_files"], 1)
        self.assertEqual(textures[0]["alpha_nonzero_pixels"], 0)


class PerformancePublicationTests(unittest.TestCase):
    def test_cli_creates_only_reports_and_does_not_change_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.zip"
            pack(path, fixture())
            original = path.read_bytes()
            target = Path(directory) / "result.json"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(performance.main([str(path), "--report", str(target)]), 0)
            self.assertEqual(path.read_bytes(), original)
            report = json.loads(target.read_text())
            self.assertFalse(report["pack_modified"])
            self.assertEqual(report["input"]["sha256"], hashlib.sha256(original).hexdigest())
            self.assertEqual(report["input_sha256_after_audit"], report["input"]["sha256"])
            self.assertEqual({p.name for p in Path(directory).iterdir()}, {"input.zip", "result.json", "result.textures.csv", "result.models.csv"})
            for field in ("gpu_allocations_measured", "user_freeze_cause_proven", "minecraft_client_tested", "deployment_performed"):
                self.assertFalse(report[field])

    def test_publication_refuses_existing_sidecar_without_partial_report(self):
        report, textures, models = analyze(fixture())
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "result.json"
            sidecar = target.with_suffix(".textures.csv")
            sidecar.write_text("do not overwrite")
            with self.assertRaisesRegex(ValueError, "overwrite"):
                performance.write_reports(target, report, textures, models)
            self.assertEqual(sidecar.read_text(), "do not overwrite")
            self.assertFalse(target.exists())

    def test_output_cannot_be_zip_or_input(self):
        report, textures, models = analyze(fixture())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.zip"
            pack(path, fixture())
            original = path.read_bytes()
            with self.assertRaisesRegex(ValueError, "json"):
                performance.write_reports(Path(directory) / "new.zip", report, textures, models)
            with redirect_stderr(io.StringIO()):
                self.assertEqual(performance.main([str(path), "--report", str(path)]), 2)
            self.assertEqual(path.read_bytes(), original)

    def test_dangling_symlink_destination_not_followed(self):
        report, textures, models = analyze(fixture())
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "report.json"
            target.symlink_to(Path(directory) / "missing")
            with self.assertRaisesRegex(ValueError, "overwrite"):
                performance.write_reports(target, report, textures, models)
            self.assertTrue(target.is_symlink())
            self.assertFalse((Path(directory) / "missing").exists())

    def test_failed_sidecar_publication_cleans_only_new_files(self):
        report, textures, models = analyze(fixture())
        publish = performance.publish_new
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "result.json"
            calls = []

            def fail_second(source, destination):
                calls.append(destination)
                if len(calls) == 2:
                    raise OSError("test write failure")
                publish(source, destination)

            with patch.object(performance, "publish_new", side_effect=fail_second), self.assertRaises(OSError):
                performance.write_reports(target, report, textures, models)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_repeated_analysis_is_deterministic(self):
        first = analyze(fixture())
        second = analyze(fixture())
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))


class RebuiltWorldFixPerformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack = historical_stages()["worldfix"]
        cls.report, cls.textures, cls.models = performance.audit(
            cls.pack, [ROOT / "deliverables/ItemsAdder-CLIENT-RECOVERY-1.21.11.zip"])

    def test_delivered_zip_identity_and_all_assets_preserved(self):
        expected = "5306baf8fdbf0c83650f695883de6f8e0d1f5a2bc2ded11d8fa9b9ef6570c6b4"
        self.assertEqual(self.report["input"]["sha256"], expected)
        self.assertEqual(self.report["input_sha256_after_audit"], expected)
        self.assertEqual(self.report["input"]["entries"], 5661)
        self.assertEqual(len(self.textures), 2644)
        self.assertEqual(len(self.models), 2252)
        self.assertTrue(all(c["all_paths_and_bytes_identical"] for c in self.report["comparisons"][0]["categories"].values()))

    def test_exact_atlas_sizes_and_cross_atlas_registrations(self):
        atlas = self.report["atlases"]
        self.assertEqual(atlas["blocks"]["pack_backed_sprites"], 1547)
        self.assertEqual(atlas["items"]["pack_backed_sprites"], 1467)
        self.assertEqual(atlas["blocks"]["pack_sprite_frame_pixels"], 100516686)
        self.assertEqual(atlas["items"]["pack_sprite_frame_pixels"], 85544158)
        self.assertEqual(self.report["duplicates"]["paths_registered_in_both_atlases"], 1369)
        self.assertEqual(self.report["textures"]["unique_paths_in_audited_atlases"], 1645)
        self.assertEqual(self.report["atlas_totals"]["power_of_two_rgba8_level0_floor_bytes"], 1024 ** 3)

    def test_biggest_zip_image_is_not_automatically_an_atlas_consumer(self):
        rows = {r["path"]: r for r in self.textures}
        self.assertEqual(rows["assets/mage/textures/mage_texture/3.png"]["atlases"], [])
        self.assertEqual(rows["assets/minecraft/textures/envy_evo_texture/animasi_api.png"]["atlases"], ["blocks", "items"])
        self.assertEqual(rows["assets/wrath/textures/wrath_texture/satanno12.png"]["scheduled_base_rgba_upload_bytes_per_second_20tps"], 125 * 1024 ** 2)

    def test_tick_inventory_not_confused_with_number_of_mcmeta_files(self):
        self.assertEqual(self.report["textures"]["animation_metadata_files"], 182)
        self.assertEqual(self.report["animations"]["unique_atlas_backed_ticking_pngs"], 142)
        self.assertEqual(self.report["animations"]["sprite_registrations"], 259)
        self.assertEqual(self.report["models"]["declared_faces"], 83586)
        self.assertEqual(self.report["models"]["largest_models"][0]["declared_elements"], 1089)
        self.assertEqual(self.report["models"]["unresolved_reached_model_bodies"], [])
