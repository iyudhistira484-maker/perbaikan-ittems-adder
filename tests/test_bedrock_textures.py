import contextlib
from copy import deepcopy
import gzip
import io
from pathlib import Path
import shutil
import socket
import struct
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zlib

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import bedrock_textures as tx


def png(image):
    stream = io.BytesIO(); image.save(stream, format="PNG"); return stream.getvalue()


def png16_rgba():
    def chunk(kind, body):
        return struct.pack("!I", len(body)) + kind + body + struct.pack("!I", zlib.crc32(kind + body))
    header = struct.pack("!IIBBBBB", 1, 1, 16, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(b"\0" + struct.pack("!HHHH", 0x1234, 0x5678, 0x9abc, 0xdef0))) + chunk(b"IEND", b"")


def toy_model(parts=1):
    return {"model": "demo:object", "native_geometry_document_sha256": "synthetic-test-only",
            "native_client_validation_flags": {"signed_cube_sizes": True, "uv_outside_source_sprite": True},
            "material_parts": [{"geometry": f"geometry.demo_{i}", "sprite": "demo:art", "tintindex": i - 1,
                                "force_translucent": i == 1, "shade": i != 2} for i in range(parts)]}


def java_tick_keys(record, cycles=1):
    """Independent discrete state-machine oracle (not native-client execution)."""
    p = record["plan"]
    if not p["animation_enabled"]:
        return ["f_00000"] * cycles
    frames = p["declared_schedule"]
    position, subframe, result = 0, 0, []
    f32 = lambda x: struct.unpack("!f", struct.pack("!f", x))[0]
    for _ in range(sum(f["time"] for f in frames) * cycles):
        current = frames[position]
        following = frames[(position + 1) % len(frames)]["index"]
        progress = int(f32(f32(f32(subframe) / f32(current["time"])) * 1000)) if p["interpolate"] else 0
        key = f"f_{current['index']:05d}"
        if progress and current["index"] != following:
            key = f"m_{current['index']:05d}_{following:05d}_{progress:03d}"
        result.append(key)
        subframe += 1
        if subframe == current["time"]:
            subframe = 0
            position = (position + 1) % len(frames)
    return result


class TextureReferenceTests(unittest.TestCase):
    def test_pinned_java26_rgba_not_legacy_rgb_only_interpolation(self):
        with patch.object(socket, "socket", side_effect=AssertionError("network")):
            r = tx.references()
        facts = r["java26_3_animation_facts"]
        self.assertEqual(facts["shader_mix_channels"], ["r", "g", "b", "a"])
        self.assertEqual(facts["progress_denominator"], 1000)
        self.assertTrue(facts["mip_levels_blended_separately_by_java"])
        self.assertFalse(r["port_policy"]["gpu_rounding_and_mipmap_parity_tested"])
        self.assertTrue(all(not f.get("body_bundled") for f in r["files"]))

    def test_reference_or_geometry_index_tampering_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "texture-references.json").write_bytes((tx.target.PROFILE / "texture-references.json").read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "reference identity"):
                tx.references(folder)
            p = folder / "model-index.json.gz"; p.write_bytes(tx.GEOMETRY_INDEX.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "index identity"):
                tx.geometry_index(p)

    def test_geometry_index_is_exact_source_not_item_registration(self):
        r = tx.geometry_index()
        self.assertEqual(len(r["models"]), 2174)
        self.assertEqual(r["source"], tx.target.read_profile()["source"])
        self.assertFalse(r["release_gate"]["geyser_mapping_created"])


class AnimationPlanTests(unittest.TestCase):
    def test_no_metadata_uses_whole_rectangular_image_not_square_first_frame(self):
        p = tx.animation_plan(4, 12, {})
        self.assertEqual(p["frame_size"], [4, 12]); self.assertEqual(p["frame_slots"], 1)
        self.assertFalse(p["has_animation_metadata"]); self.assertFalse(p["animation_enabled"])

    def test_default_vertical_and_horizontal_square_frame_grid(self):
        for size, grid in (((4, 12), [1, 3]), ((12, 4), [3, 1])):
            with self.subTest(size=size):
                p = tx.animation_plan(*size, {"animation": {}})
                self.assertEqual(p["frame_size"], [4, 4]); self.assertEqual(p["grid"], grid)
                self.assertEqual(p["declared_schedule"], [{"index": i, "time": 1} for i in range(3)])

    def test_one_explicit_dimension_uses_full_other_dimension(self):
        for a, size in (({"width": 2}, [2, 6]), ({"height": 3}, [8, 3]), ({"width": 2, "height": 3}, [2, 3])):
            with self.subTest(a=a): self.assertEqual(tx.animation_plan(8, 6, {"animation": a})["frame_size"], size)

    def test_explicit_empty_and_single_schedules_disable_animation_at_origin(self):
        absent = tx.animation_plan(2, 6, {"animation": {}})
        self.assertTrue(absent["animation_enabled"])
        for frames in ([], [2], [{"index": 1, "time": 4}]):
            p = tx.animation_plan(2, 6, {"animation": {"frames": frames, "interpolate": True}})
            self.assertTrue(p["frames_list_explicit"]); self.assertFalse(p["animation_enabled"])
            self.assertEqual(p["static_origin_frame_when_disabled"], 0)
            self.assertEqual(p["playback_cycle_ticks"], 1)
            self.assertEqual(p["unused_frame_indices"], [1, 2])

    def test_schedule_order_repeats_and_per_entry_duration_retained(self):
        p = tx.animation_plan(2, 8, {"animation": {"frametime": 2, "frames": [3, {"index": 0, "time": 5}, 3]}})
        self.assertEqual(p["declared_schedule"], [{"index": 3, "time": 2}, {"index": 0, "time": 5}, {"index": 3, "time": 2}])
        self.assertEqual(p["declared_cycle_ticks"], 9); self.assertEqual(p["unused_frame_indices"], [1, 2])

    def test_zero_negative_float_boolean_or_oversize_numbers_refused(self):
        for field in ("width", "height", "frametime"):
            for value in (0, -1, 1.5, True, "2", 2147483648):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    tx.animation_plan(4, 8, {"animation": {field: value}})
        for index in (-1, 2, False, 1.0):
            with self.subTest(index=index), self.assertRaises(ValueError):
                tx.animation_plan(4, 8, {"animation": {"frames": [index]}})
        for time in (0, -1, True, 2.5):
            with self.subTest(time=time), self.assertRaises(ValueError):
                tx.animation_plan(4, 8, {"animation": {"frames": [{"index": 0, "time": time}]}})

    def test_unknown_fields_null_wrong_types_and_partial_frames_fail_closed(self):
        for metadata in ([], {"animation": None}, {"animation": []}, {"animation": {"interpolate": 1}},
                         {"animation": {"frames": "0"}}, {"animation": {"frames": [{"time": 2}]}},
                         {"animation": {"frames": [{"index": 0, "extra": 1}]}}, {"animation": {"custom": 1}},
                         {"custom": {}}, {"texture": None}, {"texture": {"blur": 1}},
                         {"texture": {"mipmap_strategy": "custom"}}):
            with self.subTest(metadata=metadata), self.assertRaises(ValueError):
                tx.animation_plan(4, 8, metadata)
        with self.assertRaisesRegex(ValueError, "exact multiples"):
            tx.animation_plan(5, 8, {"animation": {}})

    def test_sampler_flags_preserved_as_intent_not_claimed_native_material(self):
        p = tx.animation_plan(4, 8, {"texture": {"blur": True, "clamp": False}})
        self.assertEqual(p["sampler_metadata"], {"blur": True, "clamp": False})
        self.assertFalse(p["animation_enabled"])

    def test_limits_refuse_expansion_never_truncate_animation_or_resize(self):
        with self.assertRaisesRegex(ValueError, "pixel budget"):
            tx.animation_plan(32768, 32768, {})
        with self.assertRaisesRegex(ValueError, "frame budget"):
            tx.animation_plan(512, 512, {"animation": {"width": 1, "height": 1}})
        with self.assertRaisesRegex(ValueError, "tick budget"):
            tx.animation_plan(1, 2, {"animation": {"frametime": 40000}})


class InterpolationTests(unittest.TestCase):
    def test_float32_progress_is_quantized_before_shader_not_continuous(self):
        self.assertEqual([tx.progress_millis(i, 3) for i in range(3)], [0, 333, 666])
        self.assertEqual([tx.progress_millis(i, 6) for i in range(6)], [0, 166, 333, 500, 666, 833])
        self.assertEqual(tx.progress_millis(0, 1), 0)
        for subframe, duration in ((-1, 3), (3, 3), (False, 3), (0, 0)):
            with self.assertRaises(ValueError): tx.progress_millis(subframe, duration)

    def test_rgba_including_alpha_mixed_and_not_gamma_corrected(self):
        self.assertEqual(tx.interpolate_rgba(bytes([0, 255, 0, 0]), bytes([255, 0, 255, 255]), 500), bytes([128, 128, 128, 128]))
        self.assertEqual(tx.interpolate_rgba(bytes([0, 0, 0, 0]), bytes([255, 255, 255, 255]), 333), bytes([85] * 4))
        self.assertEqual(tx.interpolate_rgba(bytes([0, 0, 0, 0]), bytes([255, 255, 255, 255]), 666), bytes([170] * 4))

    def test_alpha_zero_does_not_erase_hidden_original_rgb(self):
        source = bytes([215, 87, 43, 0, 7, 8, 9, 255])
        self.assertEqual(tx.interpolate_rgba(source, bytes([0] * 8), 0), source)
        self.assertEqual(tx.interpolate_rgba(bytes([200, 100, 50, 0]), bytes([0, 0, 0, 0]), 500), bytes([100, 50, 25, 0]))

    def test_lut_identical_colors_and_endpoint_zero_preserve_all_channel_values(self):
        for progress in (0, 250, 333, 500, 666, 750, 833, 999):
            table = tx.mix_lut(progress)
            self.assertEqual(len(table), 65536)
            self.assertEqual(bytes(table[(n << 8) | n] for n in range(256)), bytes(range(256)))
        table = tx.mix_lut(0)
        self.assertEqual(bytes(table[(n << 8) | (255 - n)] for n in range(256)), bytes(range(256)))

    def test_malformed_frame_and_progress_inputs_are_not_blended(self):
        for a, b, weight in ((b"a", b"a", 500), (b"1234", b"", 500), (b"1234", b"5678", -1),
                             (b"1234", b"5678", 1000), (b"1234", b"5678", True)):
            with self.assertRaises(ValueError): tx.interpolate_rgba(a, b, weight)


class TextureArtifactTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.store = tx.Artifacts(Path(self.temp.name) / "artifacts")
        self.path = "assets/demo/textures/art.png"

    def convert(self, image, metadata=None):
        self.assets = {self.path: png(image)}
        if metadata is not None: self.assets[self.path + ".mcmeta"] = tx.encode(metadata)
        return tx.convert_texture(self.path, self.assets, self.store)

    def test_static_png_is_byte_identical_even_palette_and_transparency(self):
        image = Image.new("P", (2, 1)); image.putpalette([120, 20, 42, 7, 8, 9] + [0] * 762)
        image.putdata([0, 1]); image.info["transparency"] = bytes([0, 255])
        r = self.convert(image)
        self.assertEqual(self.store.read(r["original_copy"]), self.assets[self.path])
        self.assertEqual(len(self.store.files), 1)
        self.assertEqual(tx.rgba_image(self.store.read(r["original_copy"])).tobytes(), bytes([120, 20, 42, 0, 7, 8, 9, 255]))

    def test_two_dimensional_row_major_crops_have_exact_pixels_no_flip_or_resize(self):
        image = Image.new("RGBA", (4, 4))
        image.putdata([(x * 40, y * 40, x + y, (x + y) * 25) for y in range(4) for x in range(4)])
        r = self.convert(image, {"animation": {"width": 2, "height": 2}})
        for i, f in enumerate(r["authored_frames"]):
            x, y = (i % 2) * 2, (i // 2) * 2
            self.assertEqual(f["source_rectangle"], [x, y, x + 2, y + 2])
            decoded = tx.rgba_image(self.store.read(f["path"]))
            self.assertEqual(decoded.size, (2, 2)); self.assertEqual(decoded.tobytes(), image.crop((x, y, x + 2, y + 2)).tobytes())
        self.assertEqual(r["tick_frame_keys"], [f"f_{i:05d}" for i in range(4)])

    def test_reordered_schedule_and_unscheduled_art_are_preserved(self):
        image = Image.new("RGBA", (1, 4)); image.putdata([(i, i, i, 255) for i in range(4)])
        r = self.convert(image, {"animation": {"frames": [{"index": 2, "time": 2}, 0, 2]}})
        self.assertEqual(len(r["authored_frames"]), 4)
        self.assertEqual(r["tick_frame_keys"], ["f_00002", "f_00002", "f_00000", "f_00002"])
        self.assertEqual(r["plan"]["unused_frame_indices"], [1, 3])
        self.assertEqual(self.store.read(r["metadata_copy"]), self.assets[self.path + ".mcmeta"])

    def test_disabled_one_entry_uses_origin_even_if_frame_two_is_named(self):
        r = self.convert(Image.new("RGBA", (1, 3)), {"animation": {"frames": [2]}})
        self.assertEqual(r["tick_frame_keys"], ["f_00000"])
        self.assertEqual(len(r["authored_frames"]), 3)

    def test_interpolation_wraparound_tick_frames_and_durations_follow_java_state(self):
        image = Image.new("RGBA", (1, 2)); image.putdata([(0, 10, 20, 0), (255, 210, 220, 255)])
        r = self.convert(image, {"animation": {"frames": [{"index": 1, "time": 3}, {"index": 0, "time": 2}], "interpolate": True}})
        self.assertEqual(r["tick_frame_keys"], ["f_00001", "m_00001_00000_333", "m_00001_00000_666", "f_00000", "m_00000_00001_500"])
        self.assertEqual(java_tick_keys(r, cycles=3), r["tick_frame_keys"] * 3)
        self.assertEqual(len(r["intermediate_frames"]), 3)
        mixed = next(f for f in r["intermediate_frames"] if f["progress_millis"] == 500)
        self.assertEqual(tx.rgba_image(self.store.read(mixed["path"])).tobytes(), bytes([128, 110, 120, 128]))

    def test_one_tick_interpolation_creates_no_invented_in_between_frame(self):
        r = self.convert(Image.new("RGBA", (1, 3)), {"animation": {"interpolate": True, "frametime": 1}})
        self.assertEqual(r["intermediate_frames"], [])
        self.assertEqual(r["tick_frame_keys"], ["f_00000", "f_00001", "f_00002"])

    def test_identical_adjacent_frame_index_does_not_create_spurious_transition(self):
        r = self.convert(Image.new("RGBA", (1, 2)), {"animation": {"interpolate": True, "frametime": 2, "frames": [1, 1, 0]}})
        self.assertEqual(r["tick_frame_keys"][:2], ["f_00001", "f_00001"])
        self.assertEqual(len(r["intermediate_frames"]), 2)
        self.assertEqual(r["tick_frame_keys"], java_tick_keys(r))

    def test_fractional_alpha_and_fully_transparent_art_not_repaired_to_opaque(self):
        r = self.convert(Image.new("RGBA", (2, 3), (35, 46, 57, 0)))
        self.assertEqual(r["source_alpha_class"], "fully_transparent_original")
        self.assertEqual(tx.rgba_image(self.store.read(r["original_copy"])).tobytes(), bytes([35, 46, 57, 0]) * 6)
        self.assertEqual(tx.alpha_class(Image.new("RGBA", (1, 1), (1, 2, 3, 128))), "fractional_alpha")
        image = Image.new("RGBA", (2, 1)); image.putdata([(1, 2, 3, 0), (1, 2, 3, 255)])
        self.assertEqual(tx.alpha_class(image), "binary_alpha")

    def test_invalid_codec_truncated_high_bit_depth_and_apng_are_rejected(self):
        with self.assertRaises((ValueError, OSError)): tx.rgba_image(b"not an image")
        body = png(Image.new("RGBA", (1, 1)))
        with self.assertRaises((ValueError, OSError)): tx.rgba_image(body[:30])
        with self.assertRaisesRegex(ValueError, "High-bit-depth"):
            tx.rgba_image(png(Image.new("I;16", (1, 1))))
        apng = io.BytesIO()
        Image.new("RGBA", (1, 1), "red").save(apng, format="PNG", save_all=True, append_images=[Image.new("RGBA", (1, 1), "blue")])
        with self.assertRaisesRegex(ValueError, "ordinary PNG"): tx.rgba_image(apng.getvalue())

    def test_16bit_truecolor_is_copied_exactly_never_reencoded_from_diagnostic_view(self):
        source = png16_rgba()
        record = tx.convert_texture(self.path, {self.path: source}, self.store)
        self.assertEqual(self.store.read(record["original_copy"]), source)
        self.assertEqual(record["source_png_bit_depth"], 16)
        self.assertEqual(record["decoded_rgba_view_bit_depth"], 8)
        self.assertEqual(tx.rgba_image(source).tobytes(), bytes([0x12, 0x56, 0x9a, 0xde]))
        self.assertEqual(len(self.store.files), 1)
        self.assertEqual(record["authored_frames"][0]["path"], record["original_copy"])

    def test_16bit_animation_refused_instead_of_lossy_frame_derivation(self):
        assets = {self.path: png16_rgba(), self.path + ".mcmeta": tx.encode({"animation": {}})}
        with self.assertRaisesRegex(ValueError, "no 8-bit derivation"):
            tx.convert_texture(self.path, assets, self.store)
        self.assertEqual(self.store.files, {})

    def test_intermediate_pixel_budget_refuses_instead_of_skipping_frames(self):
        with patch.object(tx, "MAX_DERIVED_PIXELS", 0), self.assertRaisesRegex(ValueError, "pixel budget"):
            self.convert(Image.new("RGBA", (1, 2)), {"animation": {"interpolate": True, "frametime": 2}})

    def test_artifacts_refuse_traversal_duplicate_names_and_hash_tampering(self):
        for path in ("../evil", "/absolute", "a//b", "a/./b", "a\\b", "a/../b", ""):
            with self.subTest(path=path), self.assertRaises(ValueError): self.store.write(path, b"x")
        self.store.write("a/data", b"one")
        with self.assertRaises(ValueError): self.store.write("a/data", b"two")
        (self.store.directory / "a/data").write_bytes(b"two")
        with self.assertRaisesRegex(ValueError, "hash differs"): self.store.read("a/data")

    def test_tar_is_deterministic_sorted_bounded_regular_files_and_zero_mtime(self):
        self.store.write("z.txt", b"z"); self.store.write("a.txt", b"a")
        a, b = Path(self.temp.name) / "a.tar.gz", Path(self.temp.name) / "b.tar.gz"
        tx.pack_artifacts(self.store, a); tx.pack_artifacts(self.store, b)
        self.assertEqual(a.read_bytes(), b.read_bytes())
        with tarfile.open(a, "r:gz") as archive:
            self.assertEqual(archive.getnames(), ["a.txt", "z.txt"])
            self.assertTrue(all(m.isfile() and m.mtime == 0 and m.mode == 0o644 for m in archive))
        with patch.object(tx, "MAX_UNPACKED", 2), self.assertRaisesRegex(ValueError, "budget"):
            self.store.write("too-large", b"12")


class BindingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.store = tx.Artifacts(self.temp.name)
        self.path = "assets/demo/textures/art.png"
        assets = {self.path: png(Image.new("RGBA", (2, 6))), self.path + ".mcmeta": tx.encode({"animation": {"frames": [2, {"index": 0, "time": 3}], "interpolate": True}})}
        self.record = tx.convert_texture(self.path, assets, self.store)
        self.textures = {self.path: self.record}
        self.sprites = {"demo:art": {"atlas": "items", "source_png": self.path}}
        self.model = toy_model(3)
        self.binding = tx.model_binding(self.model, self.sprites, self.textures)

    def test_native_controllers_bind_each_geometry_not_first_texture_only(self):
        fragment = self.binding["description_fragment"]
        self.assertEqual(len(fragment["geometry"]), 3)
        self.assertEqual(set(fragment["geometry"].values()), {"geometry.demo_0", "geometry.demo_1", "geometry.demo_2"})
        controllers = self.binding["controller_document"]["render_controllers"]
        self.assertEqual(len(controllers), 3)
        self.assertEqual(set(controllers), set(fragment["render_controllers"]))
        for controller in controllers.values():
            sequence = next(iter(controller["arrays"]["textures"].values()))
            self.assertEqual(sequence, [f"texture.ia_port_t_{self.record['id']}_{key}" for key in self.record["tick_frame_keys"]])
            self.assertIn(controller["geometry"].removeprefix("geometry."), fragment["geometry"])
        self.assertEqual(tx.audit_binding(self.binding, self.model, self.sprites, self.textures, self.store)["parts_checked"], 3)

    def test_multisprite_models_retain_distinct_paths_and_animation_clocks(self):
        path = "assets/demo/textures/other.png"
        record = tx.convert_texture(path, {path: png(Image.new("RGBA", (4, 4), "blue"))}, self.store)
        textures = {**self.textures, path: record}
        sprites = {**self.sprites, "demo:other": {"atlas": "blocks", "source_png": path}}
        model = deepcopy(self.model); model["material_parts"][1]["sprite"] = "demo:other"
        binding = tx.model_binding(model, sprites, textures)
        controllers = list(binding["controller_document"]["render_controllers"].values())
        self.assertNotIn("arrays", controllers[1]); self.assertIn("arrays", controllers[0])
        self.assertIn(tx.texture_stem(record["original_copy"]), binding["description_fragment"]["textures"].values())
        tx.audit_binding(binding, model, sprites, textures, self.store)

    def test_clock_initialized_and_advanced_once_per_shared_png_not_per_part(self):
        scripts = self.binding["description_fragment"]["scripts"]
        self.assertEqual(len(scripts["initialize"]), 1); self.assertEqual(len(scripts["pre_animation"]), 1)
        self.assertIn(" = 0.0;", scripts["initialize"][0])
        self.assertIn("math.mod(", scripts["pre_animation"][0])
        self.assertIn("query.delta_time", scripts["pre_animation"][0])
        self.assertNotIn("query.life_time", str(scripts)); self.assertNotIn("query.time_stamp", str(scripts))
        self.assertFalse(self.binding["clock_global_phase_and_pause_parity_verified"])

    def test_tint_translucency_shade_and_uv_risks_remain_explicit_not_guessed_material(self):
        requirements = list(self.binding["external_material_requirements"].values())
        self.assertEqual([r["tintindex"] for r in requirements], [-1, 0, 1])
        self.assertTrue(requirements[1]["force_translucent"]); self.assertFalse(requirements[2]["shade"])
        self.assertTrue(all(not r["native_material_selected"] and not r["tint_provider_bound"] for r in requirements))
        self.assertNotIn("materials", self.binding["description_fragment"])
        self.assertFalse(self.binding["complete_render_binding"]); self.assertFalse(self.binding["attachable_or_entity_emitted"])
        self.assertTrue(self.binding["native_client_validation_flags"]["uv_outside_source_sprite"])

    def test_alias_schedule_geometry_and_intent_tampering_fails_audit(self):
        for field in ("geometry", "textures", "materials", "arrays"):
            altered = deepcopy(self.binding)
            next(iter(altered["controller_document"]["render_controllers"].values()))[field] = "broken"
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "changed"):
                tx.audit_binding(altered, self.model, self.sprites, self.textures, self.store)
        altered = deepcopy(self.binding)
        next(iter(altered["external_material_requirements"].values()))["shade"] = False
        with self.assertRaisesRegex(ValueError, "changed"):
            tx.audit_binding(altered, self.model, self.sprites, self.textures, self.store)

    def test_missing_target_image_or_changed_frame_dimensions_fails_audit(self):
        # A multi-frame original sheet is not bound directly; remove a
        # specific authored crop instead so this tests an active alias.
        active = self.record["authored_frames"][0]["path"]
        info = self.store.files.pop(active)
        with self.assertRaisesRegex(ValueError, "Unresolved target PNG"):
            tx.audit_binding(self.binding, self.model, self.sprites, self.textures, self.store)
        self.store.files[active] = info
        record = deepcopy(self.record); record["authored_frames"][0]["size"] = [1, 1]
        textures = {self.path: record}
        binding = tx.model_binding(self.model, self.sprites, textures)
        with self.assertRaisesRegex(ValueError, "dimensions"):
            tx.audit_binding(binding, self.model, self.sprites, textures, self.store)

    def test_java26_atlas_resolution_uses_registered_alias_and_item_first(self):
        model_path = "assets/demo/models/object.json"
        assets = {model_path: b"model", self.path: b"png", "assets/demo/textures/block.png": b"other"}
        model = {**toy_model(1), "source_model_sha256": tx.digest(b"model")}
        registry = {"items": {"demo:art": [self.path]}, "blocks": {"demo:art": ["assets/demo/textures/block.png"]}}
        with patch.object(tx.geo.java, "atlas_sets", return_value=({}, registry)) as call:
            sprites = tx.resolve_sprites(assets, {"models": [model]}, {"test": "reference"})
        self.assertEqual(sprites, self.sprites); call.assert_called_once_with(assets, {"test": "reference"})

    def test_missing_synthesized_vanilla_dependency_and_changed_model_refused(self):
        model_path = "assets/demo/models/object.json"
        assets = {model_path: b"model", self.path: b"png"}
        model = {**toy_model(1), "source_model_sha256": tx.digest(b"model")}
        for dependencies in (None, [], [self.path, "palette.png"], ["assets/vanilla.png"]):
            registry = {"items": {"demo:art": dependencies} if dependencies is not None else {}, "blocks": {}}
            with self.subTest(dependencies=dependencies), patch.object(tx.geo.java, "atlas_sets", return_value=({}, registry)), self.assertRaises(ValueError):
                tx.resolve_sprites(assets, {"models": [model]}, {})
        with patch.object(tx.geo.java, "atlas_sets", return_value=({}, {})), self.assertRaisesRegex(ValueError, "Source model"):
            tx.resolve_sprites({model_path: b"different"}, {"models": [model]}, {})


class TextureSafetyTests(unittest.TestCase):
    def test_mcpack_zip_and_wrong_suffix_outputs_refused(self):
        for path in ("full.mcpack", "stage.zip", "stage.tar.gz", "stage.json.gz"):
            with self.subTest(path=path), self.assertRaises(ValueError): tx.paths_for(path)

    def test_existing_output_any_sidecar_and_broken_symlink_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "stage.texture-stage.tar.gz"
            for path in tx.paths_for(out).values():
                path.write_bytes(b"owner data")
                with self.assertRaisesRegex(ValueError, "exists"): tx.build_stage(out)
                self.assertEqual(path.read_bytes(), b"owner data"); path.unlink()
            out.symlink_to(Path(temp) / "absent")
            with self.assertRaisesRegex(ValueError, "exists"): tx.build_stage(out)

    def test_wrong_or_symlink_source_refused_without_publishing(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "wrong.zip"; source.write_bytes(b"not TEST5")
            output = Path(temp) / "stage.texture-stage.tar.gz"
            with self.assertRaisesRegex(ValueError, "exact TEST5"): tx.build_stage(output, source)
            link = Path(temp) / "linked.zip"; link.symlink_to(source)
            with self.assertRaisesRegex(ValueError, "regular source"): tx.build_stage(output, link)
            self.assertFalse(output.exists())

    def test_exit_two_is_stage_only_and_errors_do_not_claim_pack_success(self):
        report = {"result": tx.STAGE, "summary": {}, "release_gate": {"full_conversion_complete": False}}
        with patch.object(tx, "build_stage", return_value=report), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(tx.main(["--output", "stage.texture-stage.tar.gz"]), 2)
        with patch.object(tx, "build_stage", side_effect=ValueError("bad")), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(tx.main(["--output", "bad.mcpack"]), 1)


class ActualTextureStageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="bedrock-texture-tests-"); cls.folder = Path(cls.temp.name)
        cls.addClassCleanup(cls.temp.cleanup)
        cls.input = cls.folder / "TEST5.zip"
        cls.output = cls.folder / "offline/stage.texture-stage.tar.gz"
        cls.explicit = cls.folder / "explicit/stage.texture-stage.tar.gz"
        real_build = tx.geo.armor.build_pack
        def capture_source(output, version, source=None):
            result = real_build(output, version, source); shutil.copyfile(output, cls.input); return result
        with patch.object(socket, "socket", side_effect=AssertionError("Network in offline texture build")), \
                patch.object(tx.geo.armor, "build_pack", side_effect=capture_source):
            cls.report = tx.build_stage(cls.output)
            cls.second = tx.build_stage(cls.explicit, cls.input)
        with tarfile.open(cls.output, "r:gz") as archive:
            cls.files = {entry.name: archive.extractfile(entry).read() for entry in archive}
        cls.ledger = tx.load(cls.files["stage.json"])
        cls.textures = {r["source_path"]: r for r in cls.ledger["textures"]}
        cls.assets = tx.read_pack(cls.input)
        cls.geometry = {m["model"]: m for m in tx.geometry_index()["models"]}

    @classmethod
    def tearDownClass(cls): cls.temp.cleanup()

    def test_explicit_source_and_offline_reconstruction_byte_identical(self):
        self.assertEqual(tx.sha_file(self.input)["sha256"], tx.target.read_profile()["source"]["sha256"])
        self.assertEqual(self.output.read_bytes(), self.explicit.read_bytes())
        self.assertEqual(self.report, self.second)
        for key in ("report", "index"):
            self.assertEqual(tx.paths_for(self.output)[key].read_bytes(), tx.paths_for(self.explicit)[key].read_bytes())
        self.assertEqual(tx.sha_file(self.output)["sha256"], self.report["internal_archive"]["sha256"])

    def test_all_2656_original_pngs_and_183_metadata_files_preserved_byte_for_byte(self):
        self.assertEqual(len(self.textures), 2656)
        copied = set()
        for path, r in self.textures.items():
            self.assertEqual(self.files[r["original_copy"]], self.assets[path])
            self.assertEqual(tx.digest(self.files[r["original_copy"]]), r["source_sha256"])
            if r["metadata_copy"]:
                self.assertEqual(self.files[r["metadata_copy"]], self.assets[r["source_metadata_path"]])
                copied.add(r["source_metadata_path"])
        for row in self.ledger["unbound_source_metadata"]:
            self.assertEqual(self.files[row["copy"]], self.assets[row["source_path"]]); copied.add(row["source_path"])
        self.assertEqual(copied, {p for p in self.assets if p.endswith(".png.mcmeta")})
        self.assertEqual(len(copied), 183)
        self.assertEqual(self.ledger["source_payload_sha256"], {p: tx.digest(b) for p, b in self.assets.items()})

    def test_every_authored_animation_frame_exactly_matches_original_crop_rgba(self):
        checked = 0
        for r in self.textures.values():
            if not r["plan"]["has_animation_metadata"]: continue
            image = tx.rgba_image(self.assets[r["source_path"]])
            for frame in r["authored_frames"]:
                decoded = tx.rgba_image(self.files[frame["path"]])
                expected = image.crop(frame["source_rectangle"])
                self.assertEqual(decoded.size, tuple(r["plan"]["frame_size"]))
                self.assertEqual(decoded.tobytes(), expected.tobytes())
                self.assertEqual(tx.digest(decoded.tobytes()), frame["rgba_sha256"])
                checked += 1
        self.assertEqual(checked, 1375)

    def test_all_declared_ticks_and_cycle_wraps_match_independent_java_state_machine(self):
        active = 0
        for r in self.textures.values():
            if r["plan"]["has_animation_metadata"]:
                self.assertEqual(java_tick_keys(r, cycles=2), r["tick_frame_keys"] * 2)
            if r["plan"]["animation_enabled"]: active += len(r["tick_frame_keys"])
        self.assertEqual(active, 3129)
        summary = self.report["summary"]
        self.assertEqual(summary["declared_animation_schedule_entries"], 1370)
        self.assertEqual(summary["declared_animation_ticks"], 3141)
        self.assertEqual(summary["effective_animated_textures"], 180)
        self.assertEqual(summary["disabled_single_or_empty_schedule_textures"], 2)

    def test_all_148_rgba_intermediates_are_written_at_original_resolution(self):
        count = 0
        for r in self.textures.values():
            if not r["intermediate_frames"]: continue
            source = tx.rgba_image(self.assets[r["source_path"]])
            frames = {f["index"]: source.crop(f["source_rectangle"]).tobytes() for f in r["authored_frames"]}
            for frame in r["intermediate_frames"]:
                decoded = tx.rgba_image(self.files[frame["path"]])
                expected = tx.interpolate_rgba(frames[frame["from_index"]], frames[frame["to_index"]], frame["progress_millis"])
                self.assertEqual(decoded.tobytes(), expected)
                self.assertEqual(decoded.size, tuple(r["plan"]["frame_size"]))
                self.assertEqual(tx.digest(decoded.tobytes()), frame["rgba_sha256"])
                count += 1
        self.assertEqual(count, 148)
        self.assertEqual(self.report["summary"]["interpolate_true_metadata_sections"], 12)
        self.assertEqual(self.report["summary"]["interpolated_textures_with_duration_one_no_extra_blends"], 4)

    def test_source_sprite_bindings_all_resolve_without_vanilla_or_missingno_substitution(self):
        sprites = self.ledger["sprites"]
        self.assertEqual(len(sprites), 1405)
        self.assertEqual(len({r["source_png"] for r in sprites.values()}), 1405)
        self.assertTrue(all(r["source_png"] in self.assets for r in sprites.values()))
        self.assertNotIn("minecraft:missingno", sprites)
        self.assertEqual(self.report["summary"]["unresolved_geometry_sprite_pngs"], 0)
        self.assertEqual(self.report["summary"]["geometry_bound_animated_pngs"], 125)
        self.assertEqual(self.report["summary"]["geometry_bound_interpolated_pngs"], 8)

    def test_2832_native_controllers_have_exact_7031_texture_alias_targets_and_material_intent(self):
        ids, alias_count, forced, tinted, unshaded = set(), 0, 0, 0, 0
        for model in self.ledger["models"]:
            fragment = tx.load(self.files[model["fragment_path"]])
            controllers = tx.load(self.files[model["controller_path"]])
            expected = tx.model_binding(self.geometry[model["model"]], self.ledger["sprites"], self.textures)
            self.assertEqual(controllers, expected.pop("controller_document")); self.assertEqual(fragment, expected)
            alias_count += len(fragment["description_fragment"]["textures"])
            for path in fragment["description_fragment"]["textures"].values():
                self.assertIn("resource_pack/" + path + ".png", self.files)
            for material in fragment["external_material_requirements"].values():
                forced += material["force_translucent"]; tinted += material["tintindex"] >= 0; unshaded += not material["shade"]
                self.assertFalse(material["native_material_selected"])
            for identifier in controllers["render_controllers"]:
                self.assertNotIn(identifier, ids); ids.add(identifier)
        self.assertEqual(len(ids), 2832); self.assertEqual(alias_count, 7031)
        self.assertEqual((forced, tinted, unshaded), (3, 1268, 50))
        self.assertEqual(len(self.ledger["models"]), 2118)

    def test_no_frame_resizes_or_painted_pixels_in_seventeen_transparent_originals(self):
        rows = [r for r in self.textures.values() if r["source_alpha_class"] == "fully_transparent_original"]
        self.assertEqual(len(rows), 17)
        for r in rows:
            image = tx.rgba_image(self.files[r["original_copy"]])
            self.assertEqual(image.getchannel("A").getextrema(), (0, 0))
            self.assertEqual(list(image.size), r["source_size"])
            self.assertEqual(image.tobytes(), tx.rgba_image(self.assets[r["source_path"]]).tobytes())
        self.assertEqual(self.report["summary"]["original_png_pixels"], 209524744)
        self.assertEqual(self.report["summary"]["source_resizing_or_repainting"], 0)

    def test_twenty_one_16bit_hud_images_retain_every_original_byte_and_bit_depth(self):
        rows = [r for r in self.textures.values() if r["source_png_bit_depth"] == 16]
        self.assertEqual(len(rows), 21)
        self.assertEqual(self.report["summary"]["original_16bit_pngs_preserved_without_reencoding"], 21)
        for row in rows:
            original, output = self.assets[row["source_path"]], self.files[row["original_copy"]]
            self.assertEqual(original, output); self.assertEqual(output[24], 16)
            self.assertFalse(row["plan"]["has_animation_metadata"])
            self.assertEqual(row["authored_frames"][0]["path"], row["original_copy"])
            self.assertTrue(row["high_bit_depth_original_preserved_native_sampling_unverified"])
        self.assertFalse({r["source_path"] for r in rows} & {r["source_png"] for r in self.ledger["sprites"].values()})

    def test_source_stale_glint_sampler_metadata_is_disclosed_not_guessed_texture(self):
        rows = self.ledger["unbound_source_metadata"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source_path"], "assets/minecraft/textures/misc/enchanted_item_glint.png.mcmeta")
        self.assertFalse(rows[0]["png_in_vanilla_reference_index"])
        self.assertEqual(rows[0]["metadata"], {"texture": {"blur": False}})
        self.assertNotIn(rows[0]["source_path"][:-7], self.textures)

    def test_index_artifact_hashes_pending_models_and_no_false_full_pack_claim(self):
        index_body = tx.paths_for(self.output)["index"].read_bytes()
        self.assertEqual(tx.digest(index_body), self.report["texture_index"]["sha256"])
        self.assertEqual(tx.load(gzip.decompress(index_body)), tx.compact_index(self.ledger))
        self.assertEqual(len(self.ledger["pending_geometry_models"]), 56)
        self.assertEqual(set(self.ledger["artifacts_excluding_this_ledger"]), set(self.files) - {"stage.json"})
        for path, record in self.ledger["artifacts_excluding_this_ledger"].items():
            self.assertEqual(record, {"bytes": len(self.files[path]), "sha256": tx.digest(self.files[path])})
        for field, value in self.report["release_gate"].items():
            if field != "remaining": self.assertIs(value, False, field)
        self.assertFalse(any(p.endswith((".mcpack", "manifest.json")) or "/attachables/" in p for p in self.files))
        self.assertIn("INTERNAL-STAGE-NOT-A-PACK.txt", self.files)

    def test_existing_weapon_portal_graphs_and_original_java_payloads_untouched(self):
        self.assertEqual(tx.sha_file(self.input)["sha256"], tx.target.read_profile()["source"]["sha256"])
        names = {m["model"] for m in self.ledger["models"]}
        self.assertTrue({f"minecraft:envy_evo_model/dimensional_portal_{i}" for i in range(1, 8)} <= names)
        self.assertIn("doombringer_axe:doombringer_axe_model/doombringer_axe_ultimate", names)
        self.assertIn("reaper:reaper_model/avarice_scythe_evo", names)
        graph = tx.load(self.assets["assets/minecraft/items/diamond_hoe.json"])["model"]
        self.assertEqual(next(r for r in graph["entries"] if r["threshold"] == 3)["model"], {"type": "minecraft:model", "model": "minecraft:item/diamond_hoe"})
        self.assertFalse(any("avarice_evo2" in name for name in names))

    def test_failed_publication_rolls_back_new_outputs_preserves_competing_owner_file(self):
        output = self.folder / "atomic/stage.texture-stage.tar.gz"
        real_publish = tx.publish_new
        calls = []
        def fail_second(source, dest):
            calls.append(dest)
            if len(calls) == 2:
                dest.write_bytes(b"concurrent owner data")
            return real_publish(source, dest)
        def small_compile(assets, artifacts):
            artifacts.write("test-only.txt", b"test")
            return deepcopy(self.report), {"test_only": True}
        with patch.object(tx, "compile_stage", side_effect=small_compile), patch.object(tx, "compact_index", return_value={"test_only": True}), \
                patch.object(tx, "publish_new", side_effect=fail_second):
            with self.assertRaises(FileExistsError): tx.build_stage(output, self.input)
        self.assertFalse(output.exists()); self.assertFalse(tx.paths_for(output)["index"].exists())
        self.assertEqual(tx.paths_for(output)["report"].read_bytes(), b"concurrent owner data")

    def test_changed_source_during_stage_is_detected_before_any_publication(self):
        source = self.folder / "change-during-build.zip"; shutil.copyfile(self.input, source)
        output = self.folder / "mutated/stage.texture-stage.tar.gz"
        def mutate(assets, artifacts):
            source.write_bytes(b"simulated concurrent mutation")
            return deepcopy(self.report), {"test_only": True}
        with patch.object(tx, "compile_stage", side_effect=mutate), self.assertRaisesRegex(ValueError, "Source changed"):
            tx.build_stage(output, source)
        self.assertTrue(all(not p.exists() for p in tx.paths_for(output).values()))


if __name__ == "__main__":
    unittest.main()
