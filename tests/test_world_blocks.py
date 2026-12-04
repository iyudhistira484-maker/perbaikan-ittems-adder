from __future__ import annotations

from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import audit_client_1_21_11 as audit
import fallback_client_1_21_11 as fallback
import fix_world_blocks_1_21_11 as world
import recover_client_1_21_11 as recovery
from test_client_fallback import assets_fixture, write_zip


def world_fixture():
    assets, _ = fallback.prepare_fallback(assets_fixture())
    for block in world.BLOCKS:
        path = world.block_path(block)
        assets[path] = (world.REFERENCE / "legacy-input" / path).read_bytes()
        if block != "fire":
            assets[f"assets/minecraft/models/block/original/{block}.json"] = recovery.encode({
                "parent": "block/cube_all", "textures": {"all": "minecraft:block/stone"}})
    atlas = recovery.load(assets["assets/minecraft/atlases/items.json"])
    atlas["sources"].append({"type": "single", "resource": "minecraft:block/stone"})
    assets["assets/minecraft/atlases/items.json"] = recovery.encode(atlas)
    return assets


class BlockstateSelectionTests(unittest.TestCase):
    def test_pinned_domains_cover_1918_combinations(self):
        _, domains = world.load_reference()
        counts = {name: len(world.all_states(values)) for name, values in domains.items()}
        self.assertEqual(counts, {"brown_mushroom_block": 64, "chorus_plant": 64, "fire": 512,
                                  "mushroom_stem": 64, "note_block": 1150, "red_mushroom_block": 64})
        self.assertEqual(sum(counts.values()), 1918)
        self.assertEqual(len(domains["note_block"]["instrument"]), 23)

    def test_partial_variant_selector_does_not_cover_other_instruments(self):
        _, domains = world.load_reference()
        states = world.all_states(domains["note_block"])
        self.assertEqual(sum(world.variant_matches("instrument=harp", state, domains["note_block"]) for state in states), 50)
        self.assertTrue(all(world.variant_matches("", state, domains["note_block"]) for state in states))

    def test_overlapping_variants_are_reported_not_silently_selected(self):
        doc = {"variants": {"": {"model": "block/a"}, "up=true": {"model": "block/b"}}}
        selected, ambiguous = world.state_models(doc, {"up": "true"}, {"up": ["true", "false"]})
        self.assertEqual(selected, ["minecraft:block/a", "minecraft:block/b"])
        self.assertTrue(ambiguous)

    def test_multipart_multiple_faces_are_expected_not_ambiguous(self):
        doc = {"multipart": [{"apply": {"model": "block/a"}},
                             {"when": {"up": "true"}, "apply": {"model": "block/b"}}]}
        self.assertEqual(world.state_models(doc, {"up": "true"}, {"up": ["true", "false"]}),
                         (["minecraft:block/a", "minecraft:block/b"], False))

    def test_all_weighted_alternatives_are_audited(self):
        self.assertEqual(world.application_models([{"model": "block/a", "weight": 1}, {"model": "block/missing", "weight": 9}]),
                         ["minecraft:block/a", "minecraft:block/missing"])

    def test_or_and_and_value_alternatives(self):
        domains = {"up": ["true", "false"], "north": ["true", "false"]}
        state = {"up": "true", "north": "false"}
        self.assertTrue(world.condition_matches({"OR": [{"up": "false"}, {"north": "false"}]}, state, domains))
        self.assertFalse(world.condition_matches({"AND": [{"up": "true"}, {"north": "true"}]}, state, domains))
        self.assertTrue(world.condition_matches({"up": "true|false"}, state, domains))
        self.assertTrue(world.condition_matches({}, state, domains))

    def test_invalid_selectors_cannot_hide_behind_boolean_short_circuit(self):
        domains, state = {"up": ["true", "false"]}, {"up": "true"}
        for condition in ({"OR": [{"up": "true"}, {"unknown": "true"}]},
                          {"AND": [{"up": "false"}, {"up": "invalid"}]},
                          {"up": "false", "unknown": "true"}, {"OR": []},
                          {"OR": [{"up": "true"}], "up": "true"}):
            with self.subTest(condition=condition), self.assertRaises(ValueError):
                world.condition_matches(condition, state, domains)

    def test_duplicate_malformed_and_unknown_variant_properties_fail(self):
        for selector in ("up=true,up=false", "up", "up=true=oops", "unknown=true", "up=other", "up=true|false"):
            with self.subTest(selector=selector), self.assertRaises(ValueError):
                world.variant_matches(selector, {"up": "true"}, {"up": ["true", "false"]})

    def test_invalid_applications_and_unknown_shapes_fail_closed(self):
        for application in ([], {"model": "block/a", "weight": 0}, {"model": "block/a", "x": 45},
                            {"model": "block/a", "uvlock": "true"}, {"model": "block/a", "unknown": 1}):
            with self.subTest(application=application), self.assertRaises(ValueError):
                world.application_models(application)
        with self.assertRaises(ValueError):
            world.state_models({"variants": {}, "multipart": []}, {}, {})

    def test_vanilla_mushrooms_map_all_six_faces_for_every_state(self):
        _, domains = world.load_reference()
        for block in ("brown_mushroom_block", "mushroom_stem", "red_mushroom_block"):
            document = recovery.load((world.REFERENCE / world.block_path(block)).read_bytes())
            for state in world.all_states(domains[block]):
                refs, ambiguous = world.state_models(document, state, domains[block])
                self.assertEqual(len(refs), 6)
                self.assertFalse(ambiguous)
                expected_inside = sum(value == "false" for value in state.values())
                self.assertEqual(refs.count("minecraft:block/mushroom_block_inside"), expected_inside)

    def test_vanilla_chorus_and_note_cover_every_combination(self):
        _, domains = world.load_reference()
        for block in ("chorus_plant", "note_block"):
            document = recovery.load((world.REFERENCE / world.block_path(block)).read_bytes())
            for state in world.all_states(domains[block]):
                refs, ambiguous = world.state_models(document, state, domains[block])
                self.assertTrue(refs)
                self.assertFalse(ambiguous)

    def test_old_fire_already_covers_every_age_and_direction(self):
        _, domains = world.load_reference()
        old = recovery.load((world.REFERENCE / "legacy-input" / world.block_path("fire")).read_bytes())
        for state in world.all_states(domains["fire"]):
            refs, ambiguous = world.state_models(old, state, domains["fire"])
            self.assertTrue(refs)
            self.assertFalse(ambiguous)


class WorldPatchSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = world_fixture()
        cls.fixed, cls.report = world.plan_world_fix(cls.assets)

    def test_regression_item_dependencies_can_pass_while_world_has_1169_holes(self):
        checker = fallback.checker_for(self.assets)
        self.assertFalse(audit.graph_problems(checker, recovery.load(self.assets["assets/minecraft/items/paper.json"])["model"]))
        self.assertEqual(self.report["block_audit_before"]["summary"]["unmapped_states"], 1169)

    def test_exact_five_pinned_definitions_plus_label_change_only(self):
        self.assertEqual(set(self.assets), set(self.fixed))
        modified = {name for name in self.assets if self.assets[name] != self.fixed[name]}
        self.assertEqual(modified, {world.block_path(block) for block in world.FIX_BLOCKS} | {"pack.mcmeta"})
        self.assertEqual(self.fixed[world.block_path("fire")], self.assets[world.block_path("fire")])
        self.assertEqual(self.report["block_audit_after"]["summary"]["unmapped_states"], 0)
        self.assertEqual(self.report["block_audit_after"]["summary"]["states_with_dependency_findings"], 0)
        for block in world.FIX_BLOCKS:
            path = world.block_path(block)
            self.assertEqual(self.fixed[path], (world.REFERENCE / path).read_bytes())

    def test_custom_binding_is_never_overwritten_by_filename_guessing(self):
        assets = dict(self.assets)
        path = world.block_path("note_block")
        assets[path] = recovery.encode({"variants": {"instrument=harp": {"model": "custom:real_custom_block"}}})
        original = dict(assets)
        with self.assertRaisesRegex(ValueError, "possibly custom"):
            world.plan_world_fix(assets)
        self.assertEqual(assets, original)

    def test_already_fixed_or_missing_mapping_requires_review(self):
        for assets in (dict(self.fixed), {name: value for name, value in self.assets.items() if name != world.block_path("note_block")}):
            with self.assertRaises(ValueError):
                world.plan_world_fix(assets)

    def test_unexpected_blockstate_families_do_not_get_false_coverage_pass(self):
        assets = dict(self.assets)
        assets["assets/minecraft/blockstates/stone.json"] = b'{"variants":{}}'
        with self.assertRaisesRegex(ValueError, "Unexpected custom"):
            world.audit_world_assets(assets)

    def test_block_atlas_is_not_confused_with_item_atlas(self):
        checker = world.BlockAuditor({}, {"assets/test/textures/icon.png"}, item_sprites={})
        problems = checker.texture("test:icon", "test:block_model")
        self.assertIn(("missing_block_atlas_sprite", "test:icon"), problems)
        self.assertNotIn(("missing_item_atlas_sprite", "test:icon"), problems)

    def test_every_world_reference_matches_its_pinned_digest(self):
        manifest, _ = world.load_reference()
        self.assertEqual(len(manifest["files"]), 42)
        self.assertEqual(manifest["fallback_v1_sha256"], "a4771db56b6a613cad3de706feb43bebba5bf890c922319e7abce554d58d1f53")
        self.assertEqual(manifest["asset_commit"], audit.ASSET_COMMIT)

    def test_no_agent_rendering_or_live_deployment_success_claim(self):
        for key in ("world_files_modified", "server_modified", "hosting_updated", "minecraft_client_tested"):
            self.assertFalse(self.report[key])
        self.assertFalse(self.report["block_audit_after"]["all_world_rendering_certified"])


class WorldPatchArchiveTests(unittest.TestCase):
    def test_input_and_all_untouched_member_bytes_and_comments_are_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            source, output = Path(temp) / "fallback.zip", Path(temp) / "worldfix.zip"
            write_zip(source, world_fixture())
            before = source.read_bytes()
            report = world.fix_world_pack(source, output)
            self.assertEqual(source.read_bytes(), before)
            self.assertTrue(report["crc_and_member_bytes_verified"])
            with zipfile.ZipFile(source) as old, zipfile.ZipFile(output) as new:
                self.assertEqual(old.namelist(), new.namelist())
                self.assertEqual(old.comment, new.comment)
                self.assertIsNone(new.testzip())
                for name in set(old.namelist()) - set(report["modified_entries"]):
                    self.assertEqual(old.read(name), new.read(name))
            for path in world.output_paths(output).values():
                self.assertTrue(path.is_file())

    def test_existing_output_sidecars_and_input_are_protected(self):
        with tempfile.TemporaryDirectory() as temp:
            source, output = Path(temp) / "fallback.zip", Path(temp) / "worldfix.zip"
            write_zip(source, world_fixture())
            for kind, path in world.output_paths(output).items():
                with self.subTest(kind=kind):
                    path.symlink_to(Path(temp) / "nonexistent")
                    with self.assertRaises(ValueError):
                        world.fix_world_pack(source, output)
                    self.assertTrue(path.is_symlink())
                    path.unlink()
            with self.assertRaises(ValueError):
                world.fix_world_pack(source, source)

    def test_publication_error_cleans_only_new_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            source, output = Path(temp) / "fallback.zip", Path(temp) / "worldfix.zip"
            write_zip(source, world_fixture())
            publish = world.publish_new
            calls = []
            def fail_second(staged, dest):
                calls.append(dest)
                if len(calls) == 2:
                    raise OSError("synthetic write failure")
                publish(staged, dest)
            with patch.object(world, "publish_new", side_effect=fail_second), self.assertRaises(OSError):
                world.fix_world_pack(source, output)
            self.assertTrue(source.is_file())
            self.assertTrue(all(not path.exists() for path in world.output_paths(output).values()))


class DeliveredWorldFixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.base = Path(cls.temp.name) / "fallback-v1.zip"
        fallback.create_fallback(ROOT / "deliverables/ItemsAdder-CLIENT-RECOVERY-1.21.11.zip", cls.base, accept_vanilla_fallback=True)
        cls.output = ROOT / "deliverables/ItemsAdder-CLIENT-WORLDFIX-1.21.11.zip"
        cls.before = audit.read_pack(cls.base)
        cls.after = audit.read_pack(cls.output)
        cls.receipt = recovery.load(world.output_paths(cls.output)["receipt"].read_bytes())
        cls.world_audit = world.audit_world_assets(cls.after)
        cls.item_audit = audit.audit_pack(cls.output)

    def test_exact_input_and_output_receipt_hashes(self):
        self.assertEqual(hashlib.sha256(self.base.read_bytes()).hexdigest(), "a4771db56b6a613cad3de706feb43bebba5bf890c922319e7abce554d58d1f53")
        self.assertEqual(self.receipt["input"]["sha256"], hashlib.sha256(self.base.read_bytes()).hexdigest())
        self.assertEqual(self.receipt["output"]["sha256"], hashlib.sha256(self.output.read_bytes()).hexdigest())

    def test_all_1918_states_and_block_atlas_dependencies_pass(self):
        self.assertEqual(self.world_audit["result"], "STATIC_BLOCKSTATE_DEPENDENCIES_PASS")
        self.assertEqual(self.world_audit["summary"], {"block_families": 6, "state_count": 1918, "unmapped_states": 0,
                                                      "ambiguous_states": 0, "states_with_dependency_findings": 0,
                                                      "vanilla_model_bodies_read": 29})
        self.assertEqual(self.world_audit["findings"], [])
        self.assertEqual(self.receipt["block_audit_before"]["summary"]["unmapped_states"], 1169)

    def test_fallback_item_graphs_and_raw_artwork_have_no_new_mutations(self):
        modified = {name for name in self.before if self.before[name] != self.after[name]}
        self.assertEqual(modified, set(self.receipt["modified_entries"]))
        self.assertEqual(len(modified), 6)
        self.assertEqual(set(self.before), set(self.after))
        self.assertEqual(len(self.after), 5661)
        for name in self.before:
            if name not in modified:
                self.assertEqual(self.before[name], self.after[name])
        self.assertEqual(self.item_audit["summary"]["cmd_ranges"], 2316)
        self.assertEqual(self.item_audit["summary"]["cmd_ranges_with_findings"], 0)
        self.assertEqual(self.item_audit["summary"]["unique_findings"], 44)
        self.assertEqual(self.item_audit["summary"]["png_files_decoded_including_pack_icon"], 2644)
        self.assertEqual(self.item_audit["result"], "FAIL")  # Unused inventory findings were not hidden.

    def test_merged_server_client_pack_rebuild_is_byte_identical(self):
        rebuilt = Path(self.temp.name) / "worldfix-rebuilt.zip"
        report = world.fix_world_pack(self.base, rebuilt)
        self.assertEqual(rebuilt.read_bytes(), self.output.read_bytes())
        self.assertTrue(report["input_bytes_unchanged"])
        self.assertFalse(report["minecraft_client_tested"])
        self.assertFalse(report["server_modified"])


if __name__ == "__main__":
    unittest.main()
