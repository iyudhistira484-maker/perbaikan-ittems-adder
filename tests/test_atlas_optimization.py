from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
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
import audit_client_1_21_11 as item_audit
import optimize_atlases_1_21_11 as opt
from client_stage_fixtures import historical_stages, optimized_v1
from recover_client_1_21_11 import encode, load

ARCHIVED_RECEIPT = ROOT / "reports/optimized-v1/ItemsAdder-CLIENT-OPTIMIZED-1.21.11.zip.report.json"
OUTPUT_SHA256 = "f9f95aa3781f747352e5ce9dec478b53af4108e8d41497317ab64167a49c2744"


def model(name, document):
    return {f"assets/test/models/{name}.json": encode(document)}


class AtlasConsumerTraversalTests(unittest.TestCase):
    def test_all_variant_weighted_and_multipart_applications_are_included(self):
        vanilla = {"assets/minecraft/blockstates/test.json": encode({"variants": {
            "": [{"model": "test:first", "weight": 1}, {"model": "test:second", "weight": 5}]}})}
        pack = {"assets/test/blockstates/other.json": encode({"multipart": [
            {"when": {"unknown_property": "not_evaluated"}, "apply": {"model": "test:third"}},
            {"apply": [{"model": "test:fourth"}, {"model": "test:fifth"}]}]})}
        roots, paths = opt.block_roots(pack, vanilla)
        self.assertEqual(roots, {"test:first", "test:second", "test:third", "test:fourth", "test:fifth"})
        self.assertEqual(len(paths), 2)

    def test_pack_override_replaces_vanilla_definition_not_merges_variants(self):
        path = "assets/minecraft/blockstates/test.json"
        roots, _ = opt.block_roots({path: encode({"variants": {"": {"model": "test:new"}}})},
                                  {path: encode({"variants": {"": {"model": "test:old"}}})})
        self.assertEqual(roots, {"test:new"})

    def test_unknown_and_empty_blockstate_shapes_fail_closed(self):
        for document in ({"unknown": {}}, {"variants": {}}, {"multipart": []},
                         {"multipart": [{"apply": {"model": "test:x"}, "loader": "unknown"}]}):
            with self.subTest(document=document), self.assertRaises(ValueError):
                opt.block_roots({"assets/test/blockstates/x.json": encode(document)}, {})

    def test_parent_declarations_and_literal_faces_are_protected_conservatively(self):
        assets = {**model("parent", {"textures": {"a": "test:parent_image", "particle": "test:dust"}}),
                  **model("child", {"parent": "test:parent", "textures": {"a": "test:child_image", "b": "#a"},
                                    "elements": [{"faces": {"north": {"texture": "test:direct_face"}, "south": {"texture": "#b"}}}]})}
        sprites, closure = opt.consumer_sprites({"test:child"}, assets, {})
        self.assertEqual(sprites, {"test:parent_image", "test:dust", "test:child_image", "test:direct_face"})
        self.assertEqual(closure, {"test:parent", "test:child"})

    def test_pack_parent_overrides_pinned_vanilla_parent(self):
        vanilla = {**model("parent", {"textures": {"a": "test:old"}}), **model("child", {"parent": "test:parent"})}
        sprites, _ = opt.consumer_sprites({"test:child"}, model("parent", {"textures": {"a": "test:new"}}), vanilla)
        self.assertEqual(sprites, {"test:new"})

    def test_missing_parent_and_parent_cycle_are_not_guessed(self):
        with self.assertRaisesRegex(ValueError, "Missing"):
            opt.consumer_sprites({"test:child"}, model("child", {"parent": "test:absent"}), {})
        with self.assertRaisesRegex(ValueError, "Cyclic"):
            opt.consumer_sprites({"test:child"}, {**model("child", {"parent": "test:parent"}),
                                                 **model("parent", {"parent": "test:child"})}, {})

    def test_unknown_model_loader_and_nonstring_bindings_fail_closed(self):
        for document in ({"loader": "unknown"}, {"textures": {"a": {"texture": "test:new_syntax"}}},
                         {"elements": "not_an_array"}, {"textures": []}):
            with self.subTest(document=document), self.assertRaises(ValueError):
                opt.consumer_sprites({"test:root"}, model("root", document), {})

    def test_legacy_override_field_requires_explicit_review(self):
        body = {"textures": {"particle": "test:base"}, "overrides": [{"model": "test:unavailable_old_target"}]}
        assets = model("root", body)
        with self.assertRaisesRegex(ValueError, "Unreviewed"):
            opt.consumer_sprites({"test:root"}, assets, {})
        sprites, _ = opt.consumer_sprites({"test:root"}, assets, {}, inactive_legacy_paths=set(assets))
        self.assertEqual(sprites, {"test:base"})  # Modern item graph, not stale overrides, selects branches.

    def test_known_builtins_do_not_require_fictitious_model_files(self):
        sprites, closure = opt.consumer_sprites({"minecraft:builtin/entity", "minecraft:builtin/generated"}, {}, {})
        self.assertEqual(sprites, set())
        self.assertEqual(closure, set())

    def test_reviewed_special_types_protect_every_base(self):
        assets = {"assets/test/items/test.json": encode({"model": {"type": "composite", "models": [
            {"type": "special", "base": "test:player", "model": {"type": "player_head"}},
            {"type": "special", "base": "test:shield", "model": {"type": "shield"}},
            {"type": "special", "base": "test:skull", "model": {"type": "head", "kind": "skeleton"}}]}})}
        roots, kinds = opt.special_bases(assets)
        self.assertEqual(roots, {"test:player", "test:shield", "test:skull"})
        self.assertEqual(sum(kinds.values()), 3)

    def test_unreviewed_special_type_or_texture_parameter_is_not_ignored(self):
        for special in ({"type": "test:custom"}, {"type": "shield", "texture": "test:dynamic"},
                        {"type": "head", "kind": "dragon"}):
            with self.subTest(special=special), self.assertRaises(ValueError):
                opt.special_bases({"assets/test/items/a.json": encode({"model": {
                    "type": "special", "base": "test:base", "model": special}})})


class AtlasRemovalSelectionTests(unittest.TestCase):
    def setUp(self):
        self.png = "assets/test/textures/fx.png"
        self.assets = {self.png: b"unchanged PNG placeholder; no decoding in this pure selection helper"}
        self.blocks = {"test:fx": [self.png]}
        self.items = {"test:fx": [self.png]}

    def test_identical_pack_backed_unprotected_registration_is_eligible(self):
        self.assertEqual(opt.choose_removals(self.blocks, self.items, {}, set(), self.assets), {"test:fx"})

    def test_block_and_special_consumers_protect_the_sprite(self):
        self.assertEqual(opt.choose_removals(self.blocks, self.items, {}, {"test:fx"}, self.assets), set())

    def test_whole_vanilla_registry_is_protected_even_if_not_in_model_graph(self):
        self.assertEqual(opt.choose_removals(self.blocks, self.items, self.blocks, set(), self.assets), set())

    def test_block_only_registration_is_never_pruned(self):
        self.assertEqual(opt.choose_removals(self.blocks, {}, {}, set(), self.assets), set())

    def test_vanilla_only_png_registration_is_never_pruned(self):
        self.assertEqual(opt.choose_removals(self.blocks, self.items, {}, set(), {}), set())

    def test_same_png_with_different_sprite_id_is_not_a_replacement(self):
        self.assertEqual(opt.choose_removals(self.blocks, {"test:alias": [self.png]}, {}, set(), self.assets), set())

    def test_same_sprite_id_with_different_physical_png_is_not_equivalent(self):
        self.assertEqual(opt.choose_removals(self.blocks, {"test:fx": ["assets/test/textures/other.png"]}, {}, set(), self.assets), set())

    def test_generated_multidependency_sprite_is_not_pruned(self):
        registry = {"test:fx": [self.png, "assets/test/textures/palette.png"]}
        self.assertEqual(opt.choose_removals(registry, registry, {}, set(), self.assets), set())

    def test_explicit_sources_preserve_physical_aliases_and_vanilla_defaults(self):
        vanilla = {"minecraft:block/stone": ["assets/minecraft/textures/block/stone.png"]}
        desired = {**vanilla, "test:alias": [self.png], "test:other_alias": [self.png]}
        document = opt.explicit_sources(desired, vanilla)
        self.assertEqual(len(document["sources"]), 2)
        self.assertTrue(all(s["resource"] == "test:fx" for s in document["sources"]))
        base = {"sources": [{"type": "single", "resource": "minecraft:block/stone"}]}
        self.assertEqual(opt.atlas_registry([base, document], set()), desired)

    def test_source_conversion_cannot_silently_flatten_palette_or_wrong_directory(self):
        for dependencies in ([self.png, "palette"], ["assets/test/models/fx.png"]):
            with self.subTest(dependencies=dependencies), self.assertRaises(ValueError):
                opt.explicit_sources({"test:fx": dependencies}, {})


class AtlasReferenceTests(unittest.TestCase):
    def test_all_6465_bodies_and_exact_directory_membership_match_pinned_provenance(self):
        index, bodies, manifest = opt.load_reference()
        self.assertEqual(len(bodies), 6465)
        self.assertEqual(manifest["folders"], {"atlases": 15, "blockstates": 1168, "items": 1505, "models": 3673, "particles": 104})
        self.assertEqual(manifest["asset_commit"], item_audit.ASSET_COMMIT)
        self.assertEqual(index["version"], "1.21.11")
        self.assertEqual(load(bodies["assets/minecraft/blockstates/spawner.json"])["variants"][""]["model"], "minecraft:block/spawner")

    def test_corrupted_reference_bundle_and_wrong_version_are_rejected(self):
        manifest = load((opt.REFERENCE / "sources.json").read_bytes())
        body = (opt.REFERENCE / "vanilla-consumers.json.gz").read_bytes()
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            (directory / "sources.json").write_bytes(encode(manifest))
            (directory / "vanilla-consumers.json.gz").write_bytes(body + b"corrupt")
            with self.assertRaisesRegex(ValueError, "provenance"):
                opt.load_reference(directory)
            manifest["version"] = "26.3"
            (directory / "sources.json").write_bytes(encode(manifest))
            (directory / "vanilla-consumers.json.gz").write_bytes(body)
            with self.assertRaisesRegex(ValueError, "1.21.11"):
                opt.load_reference(directory)


class ActualAtlasOptimizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = historical_stages()["worldfix"]
        cls.before = item_audit.read_pack(cls.source)
        cls.after, cls.plan = opt.plan_optimization(cls.before)
        cls.output = optimized_v1()
        cls.receipt = load(ARCHIVED_RECEIPT.read_bytes())
        cls.actual = item_audit.read_pack(cls.output)
        cls.index, cls.vanilla, _ = opt.load_reference()
        available = set(cls.index["files"]) | set(cls.before)
        defaults = load(cls.vanilla[opt.BLOCK_ATLAS])
        cls.default_registry = opt.atlas_registry([defaults], available)
        cls.old_registry = opt.atlas_registry([defaults, load(cls.before[opt.BLOCK_ATLAS])], available)
        cls.new_registry = opt.atlas_registry([defaults, load(cls.after[opt.BLOCK_ATLAS])], available)
        cls.items = opt.atlas_registry([load(cls.vanilla[opt.ITEM_ATLAS]), load(cls.after[opt.ITEM_ATLAS])], available)

    def test_exact_historical_input_and_delivered_output_identities(self):
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), opt.INPUT_SHA256)
        self.assertEqual(hashlib.sha256(self.output.read_bytes()).hexdigest(), OUTPUT_SHA256)
        self.assertEqual(self.receipt["input"]["sha256"], opt.INPUT_SHA256)
        self.assertEqual(self.receipt["output"]["sha256"], OUTPUT_SHA256)
        self.assertEqual(self.output.stat().st_size, 20428650)
        self.assertEqual(self.after, self.actual)

    def test_only_block_atlas_and_description_change_with_no_members_removed(self):
        self.assertEqual(set(self.before), set(self.after))
        changed = {p for p in self.before if self.before[p] != self.after[p]}
        self.assertEqual(changed, {opt.BLOCK_ATLAS, "pack.mcmeta"})
        self.assertEqual(len(self.after), 5661)
        self.assertEqual(self.plan["unchanged_entry_payloads"], 5659)
        old_meta, new_meta = load(self.before["pack.mcmeta"]), load(self.after["pack.mcmeta"])
        old_meta["pack"]["description"] = opt.LABEL
        self.assertEqual(old_meta, new_meta)

    def test_all_png_models_frames_uvs_shaders_fonts_sounds_and_item_definitions_are_byte_identical(self):
        checked = 0
        for path, body in self.before.items():
            if path in (opt.BLOCK_ATLAS, "pack.mcmeta"):
                continue
            self.assertEqual(self.after[path], body, path)
            checked += 1
        self.assertEqual(checked, 5659)
        self.assertEqual(sum(p.endswith(".png") for p in self.after), 2644)
        self.assertEqual(sum(bool(opt.MODEL_PATH.fullmatch(p)) for p in self.after), 2252)
        self.assertEqual(self.before[opt.ITEM_ATLAS], self.after[opt.ITEM_ATLAS])

    def test_1369_removed_registrations_keep_exact_item_atlas_bindings_and_pngs(self):
        removed = self.plan["removed_block_registrations"]
        self.assertEqual(len(removed), 1369)
        for row in removed:
            sprite = row["sprite"]
            self.assertNotIn(sprite, self.new_registry)
            self.assertEqual(self.old_registry[sprite], self.items[sprite])
            self.assertEqual(row["png_sha256"], hashlib.sha256(self.after[row["physical_png"]]).hexdigest())
        self.assertEqual(self.plan["block_registry_before"], 3273)
        self.assertEqual(self.plan["block_registry_after"], 1905)

    def test_all_vanilla_and_all_block_only_registrations_remain(self):
        for sprite, dependencies in self.default_registry.items():
            self.assertEqual(self.new_registry[sprite], dependencies)
        for sprite, dependencies in self.old_registry.items():
            if sprite not in self.items or dependencies[0] not in self.before:
                self.assertEqual(self.new_registry[sprite], dependencies)
        self.assertEqual(len(self.plan["retained_pack_block_only_registrations"]), 178)
        self.assertIn("modelengine:entity/pasted", self.plan["retained_pack_block_only_registrations"])
        self.assertIn("modelengine:entity/ps_ec_soul_demonic_vfx_1_e", self.plan["retained_pack_block_only_registrations"])

    def test_spawner_particle_uses_existing_png_without_changing_the_model(self):
        self.assertNotIn(opt.EMPTY_SPRITE, self.old_registry)
        self.assertEqual(self.new_registry[opt.EMPTY_SPRITE], [opt.EMPTY_PNG])
        self.assertEqual(self.after[opt.SPAWNER], self.before[opt.SPAWNER])
        self.assertEqual(self.after[opt.EMPTY_PNG], self.before[opt.EMPTY_PNG])
        self.assertEqual(len(self.plan["added_registrations"]), 1)

    def test_full_block_and_special_consumer_scope_is_not_limited_to_six_families(self):
        self.assertEqual(self.plan["blockstate_definitions_examined"], 1168)
        self.assertEqual(self.plan["all_variant_weighted_multipart_root_models"], 2136)
        self.assertEqual(self.plan["block_parent_model_closure"], 2307)
        self.assertEqual(self.plan["special_base_roots"], 17)
        self.assertEqual(self.plan["vanilla_default_sprite_registrations_preserved"], 1120)

    def test_generic_vanilla_baseline_findings_are_exposed_not_false_global_pass(self):
        before = self.plan["full_root_dependency_audit_before"]["findings"]
        after = self.plan["full_root_dependency_audit_after"]["findings"]
        self.assertEqual(len(before), 21)
        self.assertEqual(len(after), 20)
        removed = [row for row in before if row not in after]
        self.assertEqual(removed, [{"root": "minecraft:block/spawner", "code": "missing_block_atlas_sprite", "resource": opt.EMPTY_SPRITE}])
        self.assertEqual(self.plan["full_root_audit_result"], "NO_NEW_DEPENDENCY_FINDINGS_WITH_REVIEWED_SPAWNER_FIX")

    def test_repaired_world_coverage_and_modern_item_dependencies_remain_clean_in_scope(self):
        world = self.plan["exhaustive_world_audit_after"]
        self.assertEqual(world["result"], "STATIC_BLOCKSTATE_DEPENDENCIES_PASS")
        self.assertEqual(world["summary"]["state_count"], 1918)
        self.assertEqual(world["summary"]["unmapped_states"], 0)
        self.assertEqual(world["summary"]["states_with_dependency_findings"], 0)
        actual_items = item_audit.audit_pack(self.output)
        old_items = item_audit.audit_pack(self.source)
        for key in ("summary", "cmd_ranges", "materials", "findings", "item_atlas_metrics"):
            self.assertEqual(actual_items[key], old_items[key])
        self.assertEqual(actual_items["summary"]["cmd_ranges_with_findings"], 0)
        self.assertEqual(actual_items["summary"]["unique_findings"], 44)
        self.assertEqual(actual_items["result"], "FAIL")

    def test_actual_areas_decline_while_item_atlas_metrics_do_not_change(self):
        before, after = self.receipt["performance_before"], self.receipt["performance_after"]
        self.assertEqual(before["atlases"]["items"], after["atlases"]["items"])
        self.assertEqual(before["atlases"]["blocks"]["pack_sprite_frame_pixels"], 100516686)
        self.assertEqual(after["atlases"]["blocks"]["pack_sprite_frame_pixels"], 15689216)
        self.assertEqual(after["atlases"]["blocks"]["pack_backed_sprites"], 179)
        self.assertEqual(after["cross_atlas_shared_pack_png_paths"], 1)
        self.assertEqual(after["combined_frame_pixels"], 101233374)
        self.assertEqual(after["atlases"]["blocks"]["animated_sprite_registrations"], 8)

    def test_no_measured_speed_or_deployment_or_freeze_resolution_claim(self):
        for key in ("minecraft_client_tested", "gpu_memory_or_reload_time_measured", "runtime_freeze_resolved",
                    "server_modified", "hosting_updated", "block_only_or_vanilla_only_registration_pruning_performed"):
            self.assertFalse(self.receipt[key])
        self.assertEqual(self.receipt["added_entries"], [])
        self.assertEqual(self.receipt["removed_entries"], [])

    def test_unexpected_atlas_or_metadata_requires_new_review(self):
        extra = {**self.before, "assets/test/atlases/new.json": b'{"sources":[]}'}
        with self.assertRaisesRegex(ValueError, "atlas"):
            opt.plan_optimization(extra)
        meta = load(self.before["pack.mcmeta"])
        meta["overlays"] = {"entries": [{"directory": "future"}]}
        with self.assertRaisesRegex(ValueError, "root-only"):
            opt.plan_optimization({**self.before, "pack.mcmeta": encode(meta)})


class AtlasArchivePublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = historical_stages()["worldfix"]
        cls.output = optimized_v1()

    def test_cli_independent_rebuild_and_archive_metadata_are_identical(self):
        source_before = self.source.read_bytes()
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "rebuilt.zip"
            stream = io.StringIO()
            with redirect_stdout(stream):
                self.assertEqual(opt.main([str(self.source), "--output", str(output)]), 0)
            self.assertFalse(json.loads(stream.getvalue())["minecraft_client_tested"])
            self.assertEqual(output.read_bytes(), self.output.read_bytes())
            self.assertEqual(self.source.read_bytes(), source_before)
            report = load(opt.output_paths(output)["receipt"].read_bytes())
            self.assertTrue(report["crc_and_all_member_payloads_verified"])
            with zipfile.ZipFile(self.source) as old, zipfile.ZipFile(output) as new:
                self.assertEqual(old.namelist(), new.namelist())
                self.assertEqual(old.comment, new.comment)
                self.assertIsNone(new.testzip())
                for entry in old.infolist():
                    other = new.getinfo(entry.filename)
                    self.assertEqual((entry.date_time, entry.compress_type, entry.external_attr, entry.comment),
                                     (other.date_time, other.compress_type, other.external_attr, other.comment))

    def test_source_and_existing_sidecar_are_never_overwritten(self):
        with self.assertRaisesRegex(ValueError, "never overwritten"):
            opt.optimize_pack(self.source, self.source)
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "out.zip"
            receipt = opt.output_paths(output)["receipt"]
            receipt.write_text("do not overwrite")
            with self.assertRaisesRegex(ValueError, "never overwritten"):
                opt.optimize_pack(self.source, output)
            self.assertEqual(receipt.read_text(), "do not overwrite")
            self.assertFalse(output.exists())

    def test_dangling_symlink_output_is_never_followed(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "out.zip"
            output.symlink_to(Path(folder) / "missing")
            with self.assertRaisesRegex(ValueError, "never overwritten"):
                opt.optimize_pack(self.source, output)
            self.assertTrue(output.is_symlink())
            self.assertFalse((Path(folder) / "missing").exists())

    def test_unknown_or_already_optimized_archive_refused_before_publication(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "unknown.zip"
            source.write_bytes(b"not the reviewed input")
            for candidate in (source, self.output):
                with self.subTest(candidate=candidate), self.assertRaisesRegex(ValueError, "byte-reviewed"):
                    opt.optimize_pack(candidate, Path(folder) / "out.zip")
            self.assertFalse((Path(folder) / "out.zip").exists())

    def test_concurrent_sidecar_is_preserved_and_only_new_outputs_are_cleaned(self):
        publish = opt.publish_new
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "out.zip"
            paths = opt.output_paths(output)
            calls = []

            def race_on_third(source, destination):
                calls.append(destination)
                if len(calls) == 3:
                    destination.write_text("concurrent owner")
                publish(source, destination)

            with patch.object(opt, "publish_new", side_effect=race_on_third), self.assertRaises(FileExistsError):
                opt.optimize_pack(self.source, output)
            self.assertFalse(paths["zip"].exists())
            self.assertFalse(paths["receipt"].exists())
            self.assertEqual(paths["items"].read_text(), "concurrent owner")
            self.assertTrue(all(not p.exists() for k, p in paths.items() if k != "items"))
            self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), opt.INPUT_SHA256)

    def test_cli_reports_unreviewed_input_error_without_pack_output(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "out.zip"
            stream = io.StringIO()
            with redirect_stderr(stream):
                self.assertEqual(opt.main([str(self.output), "--output", str(output)]), 1)
            self.assertIn("byte-reviewed", stream.getvalue())
            self.assertFalse(output.exists())
