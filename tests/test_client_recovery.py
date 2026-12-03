from __future__ import annotations

from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zipfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import recover_client_1_21_11 as recovery
from hotfix_client_shaders import TARGETS


def row(cmd, model, **states):
    return {"predicate": {"custom_model_data": cmd, **states}, "model": model}


def float32(value):
    return struct.unpack("!f", struct.pack("!f", value))[0]


def neighbor(value, direction):
    if value == 0 and direction < 0:
        return -1.0
    bits = struct.unpack("!I", struct.pack("!f", value))[0]
    return struct.unpack("!f", struct.pack("!I", bits + direction))[0]


def evaluate(node, cmd=0, active=False, pull=0, trim=None):
    """Independent evaluator for the emitted nodes; NOT Minecraft/GPU emulation."""
    kind = node["type"].removeprefix("minecraft:")
    if kind in ("model", "special"):
        return node["model"] if kind == "model" else node["base"]
    if kind == "condition":
        assert node["property"] in ("minecraft:using_item", "minecraft:fishing_rod/cast")
        return evaluate(node["on_true" if active else "on_false"], cmd, active, pull, trim)
    if kind == "select":
        assert node["property"] == "minecraft:trim_material"
        chosen = node["fallback"]
        for case in node["cases"]:
            if trim == case["when"] or isinstance(case["when"], list) and trim in case["when"]:
                chosen = case["model"]
        return evaluate(chosen, cmd, active, pull, trim)
    if kind == "range_dispatch":
        prop = node["property"]
        if prop == "minecraft:custom_model_data":
            assert node.get("index", 0) == 0
            value = float32(cmd)
        else:
            assert prop == "minecraft:use_duration" and node["scale"] == 0.05
            value = float32(pull)
        chosen = node["fallback"]
        for entry in node["entries"]:
            if value >= float32(entry["threshold"]):
                chosen = entry["model"]
        return evaluate(chosen, cmd, active, pull, trim)
    raise AssertionError(f"Unexpected graph type: {kind}")


def compile_rows(material, rows, entities=()):
    return recovery.compile_definition(material, rows, recovery.vanilla_definition(material), entities)["model"]


def minimal_assets():
    image = io.BytesIO()
    Image.new("RGBA", (2, 2), (10, 20, 30, 255)).save(image, format="PNG")
    return {
        "pack.mcmeta": recovery.encode({"pack": {"pack_format": 15, "description": "Synthetic test"}}),
        "assets/minecraft/models/item/paper.json": recovery.encode({
            "parent": "minecraft:item/generated", "textures": {"layer0": "minecraft:item/paper"},
            "overrides": [row(1, "test:example"), row(2, "item/paper")]}),
        "assets/test/models/example.json": recovery.encode({"parent": "item/generated", "textures": {"layer0": "test:example"}}),
        "assets/test/textures/example.png": image.getvalue(),
        "assets/test/font/example.json": recovery.encode({"providers": [{"type": "bitmap", "file": "test:example.png",
            "chars": ["A"], "height": -3, "ascent": -5000}]}),
        **{name: b"synthetic legacy shader" for name in TARGETS},
    }


class DispatchConversionTests(unittest.TestCase):
    def test_finite_nonnegative_float32_only(self):
        for value in (True, False, None, "2", -1, float("nan"), float("inf"), 1e100):
            with self.subTest(value=value), self.assertRaises(ValueError):
                recovery.f32(value)
        self.assertEqual(recovery.f32(0.65), float32(0.65))

    def test_json_duplicates_and_nonfinite_values_are_rejected(self):
        for data in ('{"a":1,"a":2}', '{"a":NaN}', '{"a":Infinity}'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                recovery.load(data)

    def test_invalid_resource_locations_are_rejected(self):
        for name in (None, "example:", "ns:a/", "ns:/a", "ns:a//b", "ns:../b", "NS:x", "ns:a\\b"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                recovery.location(name)
        self.assertEqual(recovery.location("item/paper"), "minecraft:item/paper")

    def test_duplicate_cmd_keeps_last_matching_row(self):
        node = compile_rows("paper", [row(7, "test:first"), row(7, "test:last")])
        self.assertEqual(evaluate(node, 7), "test:last")
        self.assertEqual(len(node["entries"]), 1)

    def test_unsorted_overrides_preserve_order_not_numeric_priority(self):
        node = compile_rows("paper", [row(20, "test:first"), row(10, "test:last")])
        self.assertEqual(evaluate(node, 30), "test:last")

    def test_unregistered_gap_keeps_legacy_range_semantics(self):
        node = compile_rows("paper", [row(10, "test:a"), row(20, "test:b"), row(21, "item/paper")])
        self.assertEqual(evaluate(node, 19), "test:a")
        self.assertEqual(evaluate(node, 21), "minecraft:item/paper")
        self.assertEqual(evaluate(node, 0), "minecraft:item/paper")

    def test_zero_threshold_differs_from_below_range(self):
        node = compile_rows("paper", [row(0, "test:zero")])
        self.assertEqual(evaluate(node, 0), "test:zero")
        self.assertEqual(evaluate(node, -1), "minecraft:item/paper")

    def test_non_cmd_state_predicates_survive_below_first_cmd(self):
        node = compile_rows("bow", [{"predicate": {"pulling": 1}, "model": "test:draw"}, row(10, "test:custom")])
        self.assertEqual(evaluate(node, 0, True), "test:draw")
        self.assertEqual(evaluate(node, 10, True), "test:custom")

    def test_bow_draw_thresholds_and_vanilla_reset_preserve_states(self):
        rows = [row(10, "test:idle"), row(10, "test:draw0", pulling=1),
                row(10, "test:draw1", pulling=1, pull=0.65), row(10, "test:draw2", pulling=1, pull=0.9),
                row(11, "item/bow")]
        node = compile_rows("bow", rows)
        self.assertEqual(evaluate(node, 10, False, 1), "test:idle")
        self.assertEqual(evaluate(node, 10, True, 0.64), "test:draw0")
        self.assertEqual(evaluate(node, 10, True, 0.65), "test:draw1")
        self.assertEqual(evaluate(node, 10, True, 0.9), "test:draw2")
        self.assertEqual(evaluate(node, 11, True, 1), "minecraft:item/bow_pulling_2")

    def test_shield_and_fishing_conditions(self):
        for material, predicate in (("shield", "blocking"), ("fishing_rod", "cast")):
            with self.subTest(material=material):
                node = compile_rows(material, [row(10, "test:idle"), row(10, "test:active", **{predicate: 1})])
                self.assertEqual(evaluate(node, 10), "test:idle")
                self.assertEqual(evaluate(node, 10, True), "test:active")

    def test_partial_boolean_thresholds_and_impossible_states(self):
        node = compile_rows("shield", [row(10, "test:idle"), row(10, "test:active", blocking=0.5),
                                       row(10, "test:impossible", blocking=2)])
        self.assertEqual(evaluate(node, 10), "test:idle")
        self.assertEqual(evaluate(node, 10, True), "test:active")

    def test_tints_preserved_on_leather_and_potion(self):
        for material, tint in (("leather_helmet", "minecraft:dye"), ("potion", "minecraft:potion")):
            with self.subTest(material=material):
                node = compile_rows(material, [row(10, "test:custom")])
                self.assertEqual(node["entries"][0]["model"]["tints"][0]["type"], tint)

    def test_leather_reset_preserves_trim_and_dye_graph(self):
        node = compile_rows("leather_helmet", [row(10, "test:custom"), row(11, "item/leather_helmet")])
        vanilla = recovery.vanilla_definition("leather_helmet")["model"]
        self.assertEqual(node["entries"][-1]["model"], vanilla)
        self.assertEqual(evaluate(node, 11, trim="minecraft:quartz"), "minecraft:item/leather_helmet_quartz_trim")

    def test_head_special_renderer_uses_legacy_base_transform(self):
        node = compile_rows("player_head", [row(1, "test:head"), row(2, "item/player_head")], {"test:head"})
        special = node["entries"][0]["model"]
        self.assertEqual(special, {"type": "minecraft:special", "base": "test:head", "model": {"type": "minecraft:player_head"}})
        self.assertEqual(node["entries"][1]["model"], recovery.vanilla_definition("player_head")["model"])

    def test_unknown_special_renderer_is_not_guessed(self):
        with self.assertRaisesRegex(ValueError, "Unmapped builtin/entity"):
            compile_rows("paper", [row(1, "test:entity")], {"test:entity"})

    def test_unrecognized_override_fields_and_predicates_fail_closed(self):
        for rows in ([{"model": "test:x", "predicate": {"custom_model_data": 1}, "extra": 0}],
                     [{"model": "test:x", "predicate": {}}], [row(1, "test:x", damage=0.5)], "bad"):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                compile_rows("paper", rows)

    def test_distinct_real_ids_colliding_in_float32_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "collide in float32"):
            compile_rows("paper", [row(222957767, "test:a"), row(222957768, "test:b")])

    def test_only_the_synthetic_final_reset_boundary_is_adjusted(self):
        raw = [row(222957767, "test:a"), row(222957768, "item/paper")]
        rows, repairs = recovery.repair_reset_boundaries("paper", raw)
        self.assertEqual(raw[-1]["predicate"]["custom_model_data"], 222957768)
        self.assertEqual(rows[0], raw[0])
        self.assertEqual(rows[-1]["predicate"]["custom_model_data"], 222957776)
        self.assertEqual(len(repairs), 1)
        node = compile_rows("paper", rows)
        self.assertEqual(evaluate(node, 222957767), "test:a")
        self.assertEqual(evaluate(node, 222957776), "minecraft:item/paper")
        for wrong in ([row(222957767, "test:a"), row(222957768, "test:b")],
                      [row(222957767, "test:a"), row(222957769, "item/paper")],
                      [row(1, "test:a"), row(2, "item/paper")]):
            self.assertEqual(recovery.repair_reset_boundaries("paper", wrong), (wrong, []))


class ActualOverrideFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = recovery.load((recovery.REFERENCE / "legacy-override-fixture.json").read_bytes())
        cls.checked_combinations = 0

    def test_fixture_identity_and_complete_tables(self):
        self.assertEqual(self.fixture["input_sha256"], "7b1b6749ce0d457b61a1888a2912a2a26ebf148fc7c249fee32384ef8a6b18e6")
        self.assertEqual(len(self.fixture["tables"]), 30)
        self.assertEqual(len(self.fixture["legacy_builtin_entity_models"]), 16)

    def test_every_actual_boundary_neighbor_and_interactive_state(self):
        """All 30 supplied tables, before/at/after every representable boundary."""
        entities = set(self.fixture["legacy_builtin_entity_models"])
        count = 0
        for material, original in self.fixture["tables"].items():
            rows = recovery.replace_reference(original, recovery.BROKEN_MODEL, recovery.FIXED_MODEL)
            rows, _ = recovery.repair_reset_boundaries(material, rows)
            normalized = [(dict((k, float32(v)) for k, v in row["predicate"].items()),
                           recovery.location(row["model"])) for row in rows]
            bounds = {pred["custom_model_data"] for pred, _ in normalized if "custom_model_data" in pred}
            values = {0.0, *(neighbor(v, d) for v in bounds for d in (-1, 0, 1))}
            vanilla = recovery.vanilla_definition(material)
            graph = recovery.compile_definition(material, rows, vanilla, entities)["model"]
            states = [(False, 0.0)]
            if material == "bow":
                states += [(True, value) for value in (0, 0.64, 0.65, 0.89, 0.9, 1)]
            elif material in ("shield", "fishing_rod"):
                states += [(True, 0.0)]
            for cmd in sorted(values):
                for active, pull in states:
                    properties = {"custom_model_data": float32(cmd), "pulling": int(active), "pull": float32(pull),
                                  "blocking": int(active), "cast": int(active)}
                    selected = None
                    for predicate, model in normalized:
                        if all(properties.get(key, 0) >= threshold for key, threshold in predicate.items()):
                            selected = model
                    expected = selected
                    if selected in (None, f"minecraft:item/{material}"):
                        expected = evaluate(vanilla["model"], cmd, active, pull)
                    with self.subTest(material=material, cmd=cmd, active=active, pull=pull):
                        self.assertEqual(evaluate(graph, cmd, active, pull), expected)
                    count += 1
        self.assertGreater(count, 6000)
        type(self).checked_combinations = count

    def test_actual_duplicate_leather_helmet_selects_ia_generated_model(self):
        graph = compile_rows("leather_helmet", self.fixture["tables"]["leather_helmet"])
        self.assertEqual(evaluate(graph, 2007), "null_armor:ia_auto_gen/null_helmet")

    def test_actual_float32_reset_repairs_are_exactly_two(self):
        repairs = []
        for material, rows in self.fixture["tables"].items():
            _, fixes = recovery.repair_reset_boundaries(material, rows)
            repairs.extend(fixes)
        self.assertEqual({r["material"] for r in repairs}, {"paper", "netherite_axe"})
        self.assertEqual({r["new_reset_threshold"] for r in repairs}, {222957776, 20332326})


class PackRecoveryTests(unittest.TestCase):
    def test_archive_output_preserves_png_font_and_rollback_bytes(self):
        assets = minimal_assets()
        with tempfile.TemporaryDirectory() as temp:
            source, output = Path(temp) / "original.zip", Path(temp) / "recovery.zip"
            with zipfile.ZipFile(source, "w") as archive:
                archive.comment = b"unchanged comment"
                for name, data in assets.items():
                    archive.writestr(name, data)
            before = source.read_bytes()
            report = recovery.recover_pack(source, output)
            self.assertEqual(source.read_bytes(), before)
            self.assertTrue(report["all_original_png_bytes_preserved"])
            self.assertTrue(report["preserved_member_bytes_verified"])
            self.assertFalse(report["minecraft_client_tested"])
            self.assertFalse(report["missing_artwork_repaired"])
            with zipfile.ZipFile(output) as archive:
                self.assertFalse(TARGETS & set(archive.namelist()))
                self.assertEqual(archive.comment, b"unchanged comment")
                for name, data in assets.items():
                    if name.endswith((".png", "/font/example.json")):
                        self.assertEqual(archive.read(name), data)
                self.assertEqual(recovery.load(archive.read("pack.mcmeta"))["pack"]["min_format"], [75, 0])
                self.assertIn("assets/minecraft/items/paper.json", archive.namelist())
                self.assertIn("assets/minecraft/atlases/items.json", archive.namelist())
            self.assertEqual(report["output"]["sha256"], hashlib.sha256(output.read_bytes()).hexdigest())
            self.assertEqual(json.loads(output.with_name(output.name + ".report.json").read_text()), report)
            with self.assertRaises(ValueError):
                recovery.recover_pack(source, output)
            with self.assertRaises(ValueError):
                recovery.recover_pack(source, source)
            other = Path(temp) / "second.zip"
            recovery.recover_pack(source, other)
            self.assertEqual(output.read_bytes(), other.read_bytes())

    def test_empty_model_basename_is_renamed_with_identical_payload(self):
        assets = minimal_assets()
        old = "assets/modelengine/models/fx_compassion_circle_blue/.json"
        new = "assets/modelengine/models/fx_compassion_circle_blue/root.json"
        payload = b'{"textures": {}, "elements": []}\n'
        assets[old] = payload
        material = "assets/minecraft/models/item/paper.json"
        doc = recovery.load(assets[material])
        doc["overrides"] = [row(1017, recovery.BROKEN_MODEL)]
        assets[material] = recovery.encode(doc)
        result, report = recovery.convert(assets)
        self.assertNotIn(old, result)
        self.assertEqual(result[new], payload)
        self.assertEqual(report["model_path_repair"]["payload_sha256"], hashlib.sha256(payload).hexdigest())
        graph = recovery.load(result["assets/minecraft/items/paper.json"])["model"]
        self.assertEqual(evaluate(graph, 1017), recovery.FIXED_MODEL)

    def test_conflicting_root_rename_is_not_overwritten(self):
        assets = minimal_assets()
        assets["assets/modelengine/models/fx_compassion_circle_blue/.json"] = b"{}"
        assets["assets/modelengine/models/fx_compassion_circle_blue/root.json"] = b'{"elements": []}'
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            recovery.convert(assets)

    def test_existing_modern_data_or_wrong_version_is_not_overwritten(self):
        changes = [
            ("pack.mcmeta", {"pack": {"pack_format": 75}}),
            ("pack.mcmeta", {"pack": {"pack_format": True}}),
            ("assets/test/items/x.json", {"model": {"type": "minecraft:empty"}}),
            ("assets/minecraft/atlases/items.json", {"sources": []}),
        ]
        for name, doc in changes:
            assets = minimal_assets()
            assets[name] = recovery.encode(doc)
            with self.subTest(name=name), self.assertRaises(ValueError):
                recovery.convert(assets)

    def test_filters_and_overlays_are_not_silently_migrated(self):
        for key, value in (("filter", {"block": []}), ("overlays", {"entries": []})):
            assets = minimal_assets()
            meta = recovery.load(assets["pack.mcmeta"])
            meta[key] = value
            assets["pack.mcmeta"] = recovery.encode(meta)
            with self.subTest(key=key), self.assertRaises(ValueError):
                recovery.convert(assets)

    def test_builtin_entity_base_is_normalized_not_replaced_with_geometry(self):
        assets = minimal_assets()
        name = "assets/test/models/head.json"
        display = {"gui": {"scale": [2, 2, 2]}}
        assets[name] = recovery.encode({"parent": "builtin/entity", "display": display})
        result, report = recovery.convert(assets)
        self.assertEqual(recovery.load(result[name]), {"display": display})
        self.assertIn(name, report["builtin_entity_bases_normalized"])
        assets[name] = recovery.encode({"parent": "builtin/entity", "elements": [{"faces": {}}]})
        with self.assertRaises(ValueError):
            recovery.convert(assets)

    def test_inactive_namespaced_table_is_recorded_but_not_guessed_as_vanilla(self):
        assets = minimal_assets()
        path = "assets/test/models/item/stone_sword.json"
        assets[path] = recovery.encode({"overrides": [row(1, "test:alternate")]})
        result, report = recovery.convert(assets)
        self.assertEqual(result[path], assets[path])
        self.assertEqual(report["inactive_legacy_override_tables"], [path])
        self.assertNotIn("assets/minecraft/items/stone_sword.json", result)
        assets["assets/test/models/example.json"] = recovery.encode({"parent": "test:item/stone_sword"})
        with self.assertRaisesRegex(ValueError, "Referenced non-root"):
            recovery.convert(assets)

    def test_item_atlas_includes_real_custom_and_inherited_vanilla_sprites(self):
        assets = minimal_assets()
        assets["assets/minecraft/atlases/blocks.json"] = recovery.encode({"sources": [
            {"type": "single", "resource": "test:example", "sprite": "test:alias"},
            {"type": "single", "resource": "test:missing"}]})
        result, report = recovery.convert(assets)
        sources = recovery.load(result["assets/minecraft/atlases/items.json"])["sources"]
        sprites = {source["sprite"]: source["resource"] for source in sources}
        self.assertEqual(sprites["test:alias"], "test:example")
        self.assertEqual(sprites["test:example"], "test:example")
        self.assertEqual(sprites["minecraft:block/sea_lantern"], "minecraft:block/sea_lantern")
        self.assertNotIn("test:missing", sprites)
        self.assertEqual(report["item_atlas_sprites"], len(sources))

    def test_misplaced_flamos_png_is_aliased_without_inventing_artwork(self):
        assets = minimal_assets()
        source = "assets/flamos/models/armor/flamos_boots.png"
        dest = "assets/minecraft/textures/models/armor/flamos_boots.png"
        model = "assets/flamos/models/custom/armor/flamos_boots.json"
        assets[source] = assets["assets/test/textures/example.png"]
        assets[model] = recovery.encode({"parent": "item/generated", "textures": {"layer0": "models/armor/flamos_boots"}})
        result, report = recovery.convert(assets)
        self.assertEqual(result[source], assets[source])
        self.assertEqual(result[dest], assets[source])
        self.assertEqual(len(report["existing_artwork_path_aliases"]), 1)
        assets[dest] = b"different existing image must not be overwritten"
        with self.assertRaisesRegex(ValueError, "Conflicting artwork"):
            recovery.convert(assets)

    def test_unsafe_archive_is_refused_before_output(self):
        with tempfile.TemporaryDirectory() as temp:
            source, output = Path(temp) / "bad.zip", Path(temp) / "out.zip"
            with zipfile.ZipFile(source, "w") as archive:
                for name, data in minimal_assets().items():
                    archive.writestr(name, data)
                archive.writestr("../escape", b"not allowed")
            with self.assertRaises(ValueError):
                recovery.recover_pack(source, output)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
