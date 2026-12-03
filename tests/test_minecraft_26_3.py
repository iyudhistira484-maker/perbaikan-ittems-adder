from __future__ import annotations

from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_itemsadder as check
import migrate_26_3 as migration
import modern_pack as modern


def metadata(low=(97, 1), high=(97, 1)):
    return {"pack": {"description": "test", "pack_format": 97,
                     "min_format": list(low), "max_format": list(high)}}


def leaf(model="minecraft:item/paper"):
    return {"type": "minecraft:model", "model": model}


def minimal_assets():
    return {"pack.mcmeta": migration.encode_json(metadata()),
            "assets/test/items/example.json": migration.encode_json({"model": leaf()})}


def error_codes(report):
    return {entry["code"] for entry in report.errors}


class ModernMetadataTests(unittest.TestCase):
    def validate(self, document):
        report = check.Report("test", "generated_zip", "26.3")
        check.check_metadata(migration.encode_json(document), "pack.mcmeta", report)
        return report

    def test_exact_release_format_is_97_1_not_game_version(self):
        pinned = check.load_json((migration.PROFILE / "reference/version.json").read_bytes())
        self.assertEqual(pinned["id"], "26.3")
        self.assertEqual((pinned["resource_pack_version"], pinned["resource_pack_version_minor"]), (97, 1))
        self.assertEqual(self.validate(metadata()).errors, [])

    def test_optional_legacy_major_is_not_required(self):
        document = metadata()
        document["pack"].pop("pack_format")
        self.assertEqual(self.validate(document).errors, [])

    def test_minor_version_cannot_be_dropped(self):
        self.assertIn("pack_format", error_codes(self.validate(metadata((97, 0), (97, 0)))))

    def test_bare_max_major_covers_minor_versions(self):
        document = metadata()
        document["pack"]["min_format"] = 97
        document["pack"]["max_format"] = 97
        self.assertEqual(self.validate(document).errors, [])

    def test_decimal_97_1_is_not_an_integer_pack_format(self):
        document = metadata()
        document["pack"]["pack_format"] = 97.1
        self.assertIn("pack_format", error_codes(self.validate(document)))

    def test_missing_bounds_are_not_guessed(self):
        document = {"pack": {"pack_format": 97, "description": "changed number only"}}
        self.assertIn("pack_metadata", error_codes(self.validate(document)))

    def test_invalid_bounds_fail_without_crash(self):
        for value in (True, 97.1, [97, 1, 0], [97, False], [-1, 1], "97.1"):
            with self.subTest(value=value):
                document = metadata()
                document["pack"]["min_format"] = value
                self.assertTrue(self.validate(document).errors)

    def test_reversed_bounds_fail(self):
        self.assertIn("pack_metadata", error_codes(self.validate(metadata((98, 0), (97, 1)))))

    def test_modern_only_pack_cannot_keep_supported_formats(self):
        document = metadata()
        document["pack"]["supported_formats"] = [15, 97]
        self.assertIn("pack_format", error_codes(self.validate(document)))

    def test_original_1_20_1_validation_is_unchanged(self):
        report = check.Report("old", "generated_zip")
        check.check_metadata(b'{"pack":{"pack_format":15,"description":"old"}}', "pack.mcmeta", report)
        self.assertEqual(report.errors, [])
        self.assertEqual(report.as_dict()["minecraft_target"], "Java 1.20.1")


class ModernZipTests(unittest.TestCase):
    def validate(self, assets):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "pack.zip"
            with zipfile.ZipFile(path, "w") as archive:
                for name, data in assets.items():
                    archive.writestr(name, data)
            return check.check_zip(path, "26.3")

    def test_modern_pack_structure_passes_without_client_claim(self):
        report = self.validate(minimal_assets())
        self.assertEqual(report.errors, [])
        self.assertEqual(report.as_dict()["minecraft_target"], "Java 26.3")
        self.assertFalse(report.as_dict()["minecraft_client_tested"])

    def test_bumping_metadata_does_not_convert_legacy_models(self):
        assets = {"pack.mcmeta": migration.encode_json(metadata()),
                  "assets/minecraft/models/item/paper.json": migration.encode_json({
                      "parent": "minecraft:item/generated", "overrides": [
                          {"predicate": {"custom_model_data": 1}, "model": "minecraft:item/diamond"}]})}
        report = self.validate(assets)
        self.assertIn("legacy_model_overrides", error_codes(report))
        self.assertIn("missing_modern_items", error_codes(report))

    def test_legacy_shader_is_rejected_for_target_client(self):
        assets = minimal_assets()
        assets["assets/minecraft/shaders/core/old.vsh"] = b"#version 150\n#moj_import <fog.glsl>"
        assets["assets/minecraft/shaders/core/old.json"] = b'{}'
        report = self.validate(assets)
        self.assertIn("legacy_shader_interface", error_codes(report))
        self.assertIn("legacy_shader_program", error_codes(report))

    def test_only_97_1_overlay_is_active_and_last_wins(self):
        assets = minimal_assets()
        document = metadata()
        document["overlays"] = {"entries": [
            {"directory": "old", "min_format": [15, 0], "max_format": [15, 0]},
            {"directory": "modern_a", "min_format": [97, 1], "max_format": [97, 1]},
            {"directory": "modern_b", "min_format": [97, 1], "max_format": [97, 1]}]}
        assets["pack.mcmeta"] = migration.encode_json(document)
        name = "assets/test/items/example.json"
        assets[name] = b'{"bad": "base should be replaced"}'
        assets["old/assets/minecraft/shaders/core/old.vsh"] = b"#version 150\n"
        assets["modern_a/" + name] = b'{"bad": "earlier overlay should be replaced"}'
        assets["modern_b/" + name] = migration.encode_json({"model": leaf()})
        report = self.validate(assets)
        self.assertEqual(report.errors, [])
        self.assertEqual(report.stats["active_overlays"], ["modern_a", "modern_b"])

    def test_invalid_active_overlay_definition_is_checked(self):
        assets = minimal_assets()
        document = metadata()
        document["overlays"] = {"entries": [{"directory": "modern", "min_format": [97, 1], "max_format": [97, 1]}]}
        assets["pack.mcmeta"] = migration.encode_json(document)
        assets["modern/assets/test/items/example.json"] = b'{"model":{"type":"not_a_real_type"}}'
        self.assertIn("invalid_modern_asset", error_codes(self.validate(assets)))

    def test_overlay_traversal_is_rejected(self):
        assets = minimal_assets()
        document = metadata()
        document["overlays"] = {"entries": [{"directory": "../bad", "min_format": 97, "max_format": 97}]}
        assets["pack.mcmeta"] = migration.encode_json(document)
        self.assertIn("invalid_overlays", error_codes(self.validate(assets)))

    def test_invalid_model_graph_is_not_silently_accepted(self):
        for node in ({"model": "test:missing_type"},
                     {"type": "minecraft:condition", "property": "minecraft:using_item", "on_true": leaf()},
                     {"type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data", "entries": "bad"},
                     {"type": "minecraft:unexpected_new_type"}):
            with self.subTest(node=node):
                assets = minimal_assets()
                assets["assets/test/items/example.json"] = migration.encode_json({"model": node})
                self.assertIn("invalid_modern_asset", error_codes(self.validate(assets)))

    def test_float32_threshold_collision_is_rejected(self):
        assets = minimal_assets()
        assets["assets/test/items/example.json"] = migration.encode_json({"model": {
            "type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data", "index": 0,
            "entries": [{"threshold": 16777216, "model": leaf()}, {"threshold": 16777217, "model": leaf()}]}})
        self.assertIn("invalid_modern_asset", error_codes(self.validate(assets)))

    def test_missing_original_model_remains_visible(self):
        assets = minimal_assets()
        assets["assets/test/items/example.json"] = migration.encode_json({"model": leaf("test:missing_artwork")})
        report = self.validate(assets)
        self.assertTrue(any(warning["code"] == "missing_modern_model" for warning in report.warnings))

    def test_cli_requires_explicit_modern_target(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "pack.zip"
            report = Path(temp) / "report.json"
            with zipfile.ZipFile(path, "w") as archive:
                for name, data in minimal_assets().items():
                    archive.writestr(name, data)
            with redirect_stdout(io.StringIO()):
                code = check.main(["zip", str(path), "--minecraft", "26.3", "--report", str(report)])
                legacy_code = check.main(["zip", str(path)])
            self.assertEqual(code, 0)
            self.assertEqual(legacy_code, 1)
            self.assertEqual(json.loads(report.read_text())["minecraft_target"], "Java 26.3")


class ConversionUnitTests(unittest.TestCase):
    def test_unknown_resource_option_is_not_dropped(self):
        item = {"resource": {"material": "PAPER", "generate": False, "model_path": "item/test", "unknown": True}}
        with self.assertRaises(ValueError):
            migration.convert_item("test", item, "test", {}, {}, "test.yml")

    def test_missing_bow_stage_is_not_silently_replaced(self):
        with self.assertRaisesRegex(ValueError, "pulling"):
            migration.interactive_model("BOW", "test:bow", {})

    def test_conflicting_raw_predicates_fail(self):
        tables = {"assets/minecraft/models/item/paper.json": [
            ({"predicate": {"custom_model_data": 1}, "model": "test:a"}, "a.json"),
            ({"predicate": {"custom_model_data": 1}, "model": "test:b"}, "b.json")]}
        with self.assertRaisesRegex(ValueError, "Conflicting raw override"):
            migration.convert_raw_overrides({}, tables, {"reference_fixes": [], "raw_override_tables": []})

    def test_unsupported_raw_predicate_fails(self):
        tables = {"assets/minecraft/models/item/paper.json": [
            ({"predicate": {"custom_model_data": 1, "damage": 0.2}, "model": "test:a"}, "a.json")]}
        with self.assertRaisesRegex(ValueError, "Unsupported override"):
            migration.convert_raw_overrides({}, tables, {})

    def test_unsupported_animated_equipment_is_not_downgraded(self):
        document = {"armors_rendering": {"animated": {"frames": 4, "layer_1": "one", "layer_2": "two"}}}
        with self.assertRaises(ValueError):
            migration.convert_equipment(document, "test", {}, {"equipment_sets": []})

    def test_equal_priority_asset_conflict_stops_migration(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "source"
            backup = Path(temp) / "backup"
            for name, contents in (("one", b'{"parent":"minecraft:item/generated"}'),
                                   ("two", b'{"parent":"minecraft:item/handheld"}')):
                path = source / f"contents/{name}/resourcepack/assets/test/models/model.json"
                path.parent.mkdir(parents=True)
                path.write_bytes(contents)
            with self.assertRaisesRegex(ValueError, "Ambiguous active asset"):
                migration.read_assets(source, backup, {"normalized_layouts": [], "deduplicated_assets": 0, "legacy_asset_conflicts": []})


class MigratedRepositoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.output = Path(cls.temp.name) / "migration"
        cls.original_hash = migration.fingerprint(ROOT / "ItemsAdder")
        cls.manifest = migration.build(ROOT / "ItemsAdder", cls.output)
        cls.plugin = cls.output / "ItemsAdder"
        cls.report = modern.check_modern_source(cls.plugin)
        cls.assets = cls.plugin / "contents" / migration.CONTENT_NAME / "resourcepack"
        cls.items = {}
        cls.source_items = {}
        for directory, result in ((cls.plugin, cls.items), (ROOT / "ItemsAdder", cls.source_items)):
            for path in (directory / "contents").rglob("*.yml"):
                document = check.load_yaml(path.read_text()) or {}
                ns = document.get("info", {}).get("namespace")
                for name, item in document.get("items", {}).items():
                    result[f"{ns}:{name}"] = item

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def json_asset(self, name):
        return check.load_json((self.assets / name).read_bytes())

    def test_baseline_sources_are_byte_identical(self):
        self.assertEqual(migration.fingerprint(ROOT / "ItemsAdder"), self.original_hash)
        self.assertTrue(self.manifest["source_tree_unchanged"])
        self.assertEqual(self.manifest["source_tree_sha256"], self.original_hash)

    def test_existing_or_overlapping_destination_is_never_overwritten(self):
        for output in (self.output, ROOT / "ItemsAdder", ROOT / "ItemsAdder/migrated", ROOT):
            with self.subTest(output=output), self.assertRaises(ValueError):
                migration.build(ROOT / "ItemsAdder", output)

    def test_all_items_and_semantic_nonvisual_settings_preserved(self):
        self.assertEqual(len(self.items), 1055)
        self.assertEqual(set(self.items), set(self.source_items))
        for key, old in self.source_items.items():
            new = self.items[key]
            self.assertNotIn("resource", new)
            self.assertEqual(new["material"], check.material_for(old), key)
            for field in ("permission", "enabled", "lore", "behaviours"):
                self.assertEqual(old.get(field), new.get(field), (key, field))
            self.assertEqual(new.get("name"), old.get("display_name"), key)
            self.assertTrue((self.assets / check.resource_file(new["item_model"], "items", ".json")).is_file(), key)

    def test_no_duplicate_named_model_ids(self):
        names = [item["item_model"] for item in self.items.values()]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(self.manifest["modern_item_definitions"], 1065)

    def test_armor_slots_materials_durability_and_stats_preserved(self):
        self.assertEqual(self.manifest["armor_items"], 16)
        self.assertEqual(len(self.manifest["equipment_sets"]), 4)
        for key, old in self.source_items.items():
            armor = old.get("specific_properties", {}).get("armor")
            if not armor:
                continue
            new = self.items[key]
            self.assertTrue(new["material"].startswith("LEATHER_"), key)
            expected = f"{key.split(':', 1)[0]}:{armor['custom_armor']}"
            self.assertEqual(new["equipment"]["id"], expected)
            self.assertEqual(new["equipment"].get("slot_attribute_modifiers", {}),
                             old.get("attribute_modifiers", {}).get(armor["slot"], {}))
            if old.get("durability"):
                self.assertEqual(new["durability"]["max_durability"], old["durability"]["max_custom_durability"])

    def test_native_equipment_uses_original_wear_textures(self):
        for key in self.manifest["equipment_sets"]:
            document = self.json_asset(check.resource_file(key, "equipment", ".json"))
            self.assertEqual(set(document["layers"]), {"humanoid", "humanoid_leggings"})
            for layer, entries in document["layers"].items():
                ns, name = check.resource_location(entries[0]["texture"])
                self.assertTrue((self.assets / f"assets/{ns}/textures/entity/equipment/{layer}/{name}.png").is_file())

    def test_all_seven_interactive_items_have_functional_state_graphs(self):
        self.assertEqual(len(self.manifest["interactive_items"]), 7)
        for key in self.manifest["interactive_items"]:
            item = self.items[key]
            definition = self.json_asset(check.resource_file(item["item_model"], "items", ".json"))["model"]
            self.assertEqual(definition["type"], "minecraft:condition")
            if item["material"] == "BOW":
                self.assertEqual(definition["property"], "minecraft:using_item")
                ranges = definition["on_true"]
                self.assertEqual(ranges["scale"], 0.05)
                self.assertEqual([entry["threshold"] for entry in ranges["entries"]], [0.65, 0.9])
                self.assertTrue(ranges["fallback"]["model"].endswith("_0"))
            elif item["material"] == "FISHING_ROD":
                self.assertEqual(definition["property"], "minecraft:fishing_rod/cast")
                self.assertTrue(definition["on_true"]["model"].endswith("_cast"))
            else:
                self.assertTrue(definition["on_true"]["model"].endswith("_blocking"))

    def test_cosmetic_dye_is_not_lost(self):
        item = self.items["magiccosmetics:brush"]
        definition = self.json_asset(check.resource_file(item["item_model"], "items", ".json"))
        self.assertEqual(definition["model"]["tints"][0]["type"], "minecraft:dye")

    def test_raw_cmd_tables_keep_full_vanilla_trim_and_dye_fallback(self):
        self.assertEqual(len(self.manifest["raw_override_tables"]), 10)
        for table in self.manifest["raw_override_tables"]:
            name = check.resource_file(table["item_model"], "items", ".json")
            document = self.json_asset(name)["model"]
            self.assertEqual(document["property"], "minecraft:custom_model_data")
            self.assertEqual(document["index"], 0)
            self.assertEqual(len(document["entries"]), table["entries"])
        helmet = self.json_asset("assets/minecraft/items/leather_helmet.json")["model"]
        vanilla = check.load_json((migration.PROFILE / "reference/items/leather_helmet.json").read_bytes())
        self.assertEqual(helmet["fallback"], vanilla["model"])

    def test_legacy_variants_are_archived_not_silently_destroyed(self):
        self.assertGreater(len(self.manifest["legacy_asset_conflicts"]), 0)
        for conflict in self.manifest["legacy_asset_conflicts"]:
            backup = self.output / "migration-backup" / conflict["archived"]
            original = ROOT / "ItemsAdder" / conflict["archived"]
            self.assertEqual(backup.read_bytes(), original.read_bytes())

    def test_shader_interface_port_keeps_custom_behavior(self):
        base = self.assets / "assets/minecraft/shaders/core/rendertype_leash"
        vertex = base.with_suffix(".vsh").read_text()
        fragment = base.with_suffix(".fsh").read_text()
        self.assertIn("#version 330", vertex)
        self.assertIn("#include <minecraft:dynamictransforms.glsl>", vertex)
        self.assertIn("float((gl_VertexID) % 100 > 1)", vertex)
        self.assertIn("vertexColor.a == 0.0", fragment)
        self.assertIn("apply_fog", fragment)
        self.assertFalse(base.with_suffix(".json").exists())
        self.assertFalse(self.manifest["shader_port"]["gpu_compile_tested"])

    def test_source_is_modern_but_unavailable_artwork_is_not_hidden(self):
        self.assertEqual(self.report.errors, [])
        codes = {warning["code"] for warning in self.report.warnings}
        self.assertIn("missing_modern_model", codes)
        self.assertIn("missing_model_dependency", codes)
        self.assertIn("fresh_config_required", codes)
        self.assertFalse(self.report.as_dict()["minecraft_client_tested"])

    def test_server_bundle_is_not_a_client_pack_and_excludes_old_runtime(self):
        first = Path(self.temp.name) / "one.zip"
        second = Path(self.temp.name) / "two.zip"
        self.assertEqual(migration.package(self.output, first), migration.package(self.output, second))
        self.assertEqual(first.read_bytes(), second.read_bytes())
        with zipfile.ZipFile(first) as archive:
            names = archive.namelist()
            self.assertFalse(any(name.startswith(("ItemsAdder/storage/", "ItemsAdder/output/")) for name in names))
            self.assertNotIn("ItemsAdder/config.yml", names)
            self.assertNotIn("pack.mcmeta", names)
            self.assertIn("README-26.3.md", names)
            self.assertIsNone(archive.testzip())

    def test_report_paths_do_not_depend_on_build_directory(self):
        report = deepcopy(self.report)
        document = migration.portable_report(report, self.plugin)
        self.assertEqual(document["target"], "ItemsAdder")
        self.assertNotIn(str(self.plugin), json.dumps(document))


if __name__ == "__main__":
    unittest.main()
