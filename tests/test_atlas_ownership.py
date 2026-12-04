from __future__ import annotations

from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import gzip
import hashlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import audit_atlas_ownership_1_21_11 as audit
import fix_atlas_ownership_1_21_11 as fix
from audit_client_1_21_11 import read_pack
from client_stage_fixtures import optimized_v1
from optimize_atlases_1_21_11 import load_reference
from recover_client_1_21_11 import encode, load

OUTPUT = ROOT / "deliverables/ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip"
OUTPUT_SHA256 = "bfc13e1843f22e7f48fcdfdc6c021307d806043b3e6fdbfc46781094892951fe"
RUNTIME = ROOT / "tests/fixtures/client-atlas-runtime-1.21.11.json"


def model(name, doc):
    return {f"assets/test/models/{name}.json": encode(doc)}


def cube(textures=None, **extra):
    return {"textures": textures or {"all": "test:block"},
            "elements": [{"from": [0, 0, 0], "to": [16, 16, 16],
                          "faces": {"north": {"texture": "#all"}}}], **extra}


def registries():
    return {"blocks": {"test:block": ["assets/test/textures/block.png"]},
            "items": {"test:item": ["assets/test/textures/item.png"]}}


class RuntimeQuadSemanticsTests(unittest.TestCase):
    def test_item_first_lookup_detects_the_bug_even_when_block_binding_exists(self):
        regs = registries()
        regs["items"]["test:block"] = regs["blocks"]["test:block"]
        self.assertEqual(audit.model_atlas("test:block", regs), "items")
        usage = audit.QuadResolver(model("root", cube()), {}).usage("test:root")
        self.assertEqual(audit.model_row("test:root", usage, regs)["quad_atlases"], ["items"])

    def test_a_block_only_texture_is_legal_for_an_item_leaf(self):
        usage = audit.QuadResolver(model("root", cube()), {}).usage("test:root")
        row = audit.model_row("test:root", usage, registries())
        self.assertEqual(row["quad_atlases"], ["blocks"])
        self.assertEqual(row["missing_quad_sprites"], [])

    def test_other_atlases_are_not_searched_for_normal_model_textures(self):
        regs = {**registries(), "signs": {"test:sign": ["sign.png"]}}
        self.assertIsNone(audit.model_atlas("test:sign", regs))

    def test_no_hash_face_reference_names_a_slot_not_a_sprite(self):
        doc = cube()
        doc["elements"][0]["faces"]["north"]["texture"] = "all"
        self.assertEqual(audit.QuadResolver(model("root", doc), {}).usage("test:root")["sprites"], ["test:block"])

    def test_child_binding_resolves_parent_alias_after_inheritance(self):
        assets = {**model("parent", cube({"all": "#color", "color": "test:block"})),
                  **model("child", {"parent": "test:parent", "textures": {"color": "test:item"}})}
        self.assertEqual(audit.QuadResolver(assets, {}).usage("test:child")["sprites"], ["test:item"])

    def test_pack_model_replaces_vanilla_parent_with_same_resource_id(self):
        vanilla = model("parent", cube())
        assets = {**model("parent", cube({"all": "test:item"})), **model("child", {"parent": "test:parent"})}
        self.assertEqual(audit.QuadResolver(assets, vanilla).usage("test:child")["sprites"], ["test:item"])

    def test_empty_elements_replace_parent_geometry(self):
        assets = {**model("parent", cube()), **model("child", {"parent": "test:parent", "elements": []})}
        self.assertEqual(audit.QuadResolver(assets, {}).usage("test:child")["sprites"], [])

    def test_explicit_elements_replace_generated_geometry(self):
        doc = cube({"all": "test:block", "layer0": "test:item"}, parent="minecraft:builtin/generated")
        self.assertEqual(audit.QuadResolver(model("root", doc), {}).usage("test:root")["sprites"], ["test:block"])

    def test_empty_elements_replace_generated_geometry(self):
        doc = {"parent": "minecraft:builtin/generated", "textures": {"layer0": "test:item"}, "elements": []}
        self.assertEqual(audit.QuadResolver(model("root", doc), {}).usage("test:root")["sprites"], [])

    def test_generated_layers_stop_at_first_unresolved_slot(self):
        doc = {"parent": "minecraft:builtin/generated", "textures": {"layer0": "test:item", "layer2": "test:block"}}
        usage = audit.QuadResolver(model("root", doc), {}).usage("test:root")
        self.assertEqual(usage["sprites"], ["test:item"])
        self.assertEqual(usage["particle"], "test:item")

    def test_generated_two_atlas_layers_are_detected(self):
        doc = {"parent": "minecraft:builtin/generated", "textures": {"layer0": "test:item", "layer1": "test:block"}}
        usage = audit.QuadResolver(model("root", doc), {}).usage("test:root")
        self.assertEqual(audit.model_row("test:root", usage, registries())["quad_atlases"], ["blocks", "items"])

    def test_particle_is_not_included_in_quad_atlas_homogeneity(self):
        usage = audit.QuadResolver(model("root", cube({"all": "test:block", "particle": "test:item"})), {}).usage("test:root")
        self.assertEqual(usage["particle"], "test:item")
        self.assertEqual(audit.model_row("test:root", usage, registries())["quad_atlases"], ["blocks"])

    def test_missing_particle_is_reportable_without_inventing_a_quad_failure(self):
        usage = audit.QuadResolver(model("root", cube()), {}).usage("test:root")
        self.assertIsNone(usage["particle"])
        self.assertEqual(usage["unresolved_face_slots"], [])

    def test_unused_texture_declaration_does_not_change_quad_atlas(self):
        usage = audit.QuadResolver(model("root", cube({"all": "test:block", "unused": "test:item"})), {}).usage("test:root")
        self.assertEqual(usage["sprites"], ["test:block"])

    def test_zero_thickness_plane_omits_side_faces_but_keeps_normal_faces(self):
        doc = cube({"all": "test:block", "side": "test:item"})
        doc["elements"][0].update({"from": [0, 0, 1], "to": [16, 16, 1], "faces": {
            "north": {"texture": "#all"}, "east": {"texture": "#side"}}})
        self.assertEqual(audit.QuadResolver(model("root", doc), {}).usage("test:root")["sprites"], ["test:block"])

    def test_two_collapsed_dimensions_produce_no_quads(self):
        doc = cube()
        doc["elements"][0]["to"] = [0, 16, 0]
        self.assertEqual(audit.QuadResolver(model("root", doc), {}).usage("test:root")["sprites"], [])

    def test_alias_cycle_and_missing_slot_are_not_guessed(self):
        for textures in ({"all": "#a", "a": "#all"}, {"all": "#absent"}):
            with self.subTest(textures=textures):
                usage = audit.QuadResolver(model("root", cube(textures)), {}).usage("test:root")
                self.assertEqual(usage["unresolved_face_slots"], ["#all"])

    def test_missing_face_uses_block_missing_fallback_and_can_mix_with_items(self):
        usage = {"sprites": ["test:item", "test:absent"], "unresolved_face_slots": [], "particle": None}
        row = audit.model_row("test:root", usage, registries())
        self.assertEqual(row["quad_atlases"], ["blocks", "items"])
        self.assertEqual(row["missing_quad_sprites"], ["test:absent"])

    def test_missing_parent_and_parent_cycle_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "Missing model"):
            audit.QuadResolver(model("root", {"parent": "test:no_file"}), {}).usage("test:root")
        with self.assertRaisesRegex(ValueError, "Cyclic"):
            audit.QuadResolver(model("root", {"parent": "test:root"}), {}).usage("test:root")

    def test_unknown_loader_or_nonstring_texture_binding_fail_closed(self):
        for doc in ({"loader": "test:custom"}, {"textures": {"x": {"future": "syntax"}}}):
            with self.subTest(doc=doc), self.assertRaises(ValueError):
                audit.QuadResolver(model("root", doc), {}).usage("test:root")

    def test_literal_namespace_defaults_to_minecraft_but_faces_still_name_slots(self):
        self.assertEqual(audit.resolve_slot("all", {"all": "block/stone"}), "minecraft:block/stone")
        self.assertIsNone(audit.resolve_slot("test:block", {"all": "test:block"}))

    def test_composite_leaf_atlases_are_not_combined_into_a_false_error(self):
        definition = {"assets/test/items/a.json": encode({"model": {"type": "minecraft:composite", "models": [
            {"type": "minecraft:model", "model": "test:a"}, {"type": "minecraft:model", "model": "test:b"}]}})}
        regular, special, _, _ = audit.item_roots(definition, {})
        self.assertEqual(set(regular), {"test:a", "test:b"})
        self.assertEqual(special, {})
        resolver = audit.QuadResolver({**model("a", cube()), **model("b", cube({"all": "test:item"}))}, {})
        self.assertTrue(all(len(audit.model_row(r, resolver.usage(r), registries())["quad_atlases"]) == 1 for r in regular))

    def test_all_item_conditional_branches_and_special_bases_are_visited(self):
        leaf = lambda n: {"type": "model", "model": "test:" + n}
        graph = {"type": "condition", "property": "test:any", "on_false": leaf("false"), "on_true": {
            "type": "range_dispatch", "property": "test:any", "entries": [{"threshold": 1, "model": leaf("range")}],
            "fallback": {"type": "select", "property": "test:any", "cases": [{"when": "x", "model": leaf("case")}],
                         "fallback": {"type": "special", "base": "test:base", "model": {"type": "shield"}}}}}
        regular, special, kinds, _ = audit.item_roots({"assets/test/items/a.json": encode({"model": graph})}, {})
        self.assertEqual(set(regular), {"test:false", "test:range", "test:case"})
        self.assertEqual(set(special), {"test:base"})
        self.assertEqual(kinds, {"minecraft:shield": 1})


class CanonicalRegistrationTests(unittest.TestCase):
    def setUp(self):
        self.png = "assets/test/textures/block/a.png"
        self.source = {"type": "minecraft:single", "resource": "test:block/a", "sprite": "test:alias"}
        self.canonical = {"test:alias": {"blocks": [self.png]}}
        self.effective = {"blocks": {"test:alias": [self.png]}, "items": {"test:alias": [self.png]}}

    def test_removes_only_same_sprite_same_physical_binding_in_wrong_atlas(self):
        doc, rows = fix.prune_noncanonical_sources({"sources": [self.source]}, "items", self.canonical, self.effective)
        self.assertEqual(doc, {"sources": []})
        self.assertEqual(rows[0]["canonical_atlas"], "blocks")
        self.assertEqual(rows[0]["physical_png"], self.png)

    def test_canonical_registration_is_preserved(self):
        doc, rows = fix.prune_noncanonical_sources({"sources": [self.source]}, "blocks", self.canonical, self.effective)
        self.assertEqual(doc["sources"], [self.source])
        self.assertEqual(rows, [])

    def test_unowned_custom_registration_is_preserved(self):
        doc, rows = fix.prune_noncanonical_sources({"sources": [self.source]}, "items", {}, self.effective)
        self.assertEqual(doc["sources"], [self.source])
        self.assertEqual(rows, [])

    def test_ambiguous_canonical_owner_is_rejected(self):
        canonical = {"test:alias": {"items": [self.png], "blocks": [self.png]}}
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            fix.prune_noncanonical_sources({"sources": [self.source]}, "items", canonical, self.effective)

    def test_different_physical_artwork_may_not_be_pruned(self):
        source = {**self.source, "resource": "test:different"}
        with self.assertRaisesRegex(ValueError, "not identical"):
            fix.prune_noncanonical_sources({"sources": [source]}, "items", self.canonical, self.effective)

    def test_missing_canonical_effective_binding_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "not identical"):
            fix.prune_noncanonical_sources({"sources": [self.source]}, "items", self.canonical, {"blocks": {}})

    def test_unknown_source_kind_is_not_blindly_removed(self):
        for source in ({"type": "minecraft:filter"}, {"type": "minecraft:directory", "source": "block", "prefix": "block/"},
                       {**self.source, "new_field": True}):
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, "explicit single"):
                fix.prune_noncanonical_sources({"sources": [source]}, "items", self.canonical, self.effective)

    def test_same_png_with_distinct_sprite_ids_is_not_a_cross_atlas_collision(self):
        owners = audit.sprite_owners({"items": {"test:a": [self.png]}, "blocks": {"test:b": [self.png]}})
        self.assertTrue(all(len(v) == 1 for v in owners.values()))


class ActualAtlasOwnershipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = optimized_v1()
        cls.before_assets = read_pack(cls.source)
        cls.after_assets = read_pack(OUTPUT)
        cls.reference = load_reference()
        cls.before = audit.audit_assets(cls.before_assets, reference=cls.reference)
        cls.after = audit.audit_assets(cls.after_assets, reference=cls.reference)
        cls.receipt = load(fix.output_paths(OUTPUT)["receipt"].read_bytes())
        cls.runtime = load(RUNTIME.read_bytes())
        cls.defaults, cls.old_regs = audit.atlas_sets(cls.before_assets, *cls.reference[:2])
        _, cls.new_regs = audit.atlas_sets(cls.after_assets, *cls.reference[:2])

    def test_reproduces_all_35_log_reported_rejected_models_with_exact_offending_sprites(self):
        expected = {root: group["sprite"] for group in self.runtime["rejected_block_groups"] for root in group["models"]}
        actual = {r["model"]: [b["sprite"] for b in r["quad_sprite_bindings"] if b["atlas"] != "blocks"]
                  for r in self.before["rejected_block_models"]}
        self.assertEqual(len(expected), 35)
        self.assertEqual(actual, {k: [v] for k, v in expected.items()})

    def test_reproduces_both_logged_mixed_atlas_item_failures(self):
        paths = {p for r in self.before["mixed_atlas_item_models"] for p in r["item_definitions"]}
        expected = {"assets/minecraft/items/" + ref.split(":", 1)[1] + ".json" for ref in self.runtime["failed_item_definitions"]}
        self.assertEqual(paths, expected)
        self.assertEqual(self.before["summary"]["mixed_atlas_item_model_roots"], 2)

    def test_new_audit_fails_old_pack_instead_of_hiding_its_360_passing_tests(self):
        self.assertEqual(self.before["result"], "FAIL")
        self.assertEqual(self.before["summary"]["cross_atlas_colliding_sprite_ids"], 204)
        self.assertEqual(self.receipt["before"], self.before["summary"])

    def test_fixed_pack_has_zero_collisions_rejections_mixed_leaves_or_missing_quad_dependencies(self):
        self.assertNotEqual(self.after["result"], "FAIL")
        for key in ("cross_atlas_colliding_sprite_ids", "missing_atlas_sources", "rejected_block_model_roots",
                    "mixed_atlas_item_model_roots", "item_definitions_with_mixed_atlas_leaves", "roots_with_missing_quad_dependencies"):
            self.assertEqual(self.after["summary"][key], 0, key)
        self.assertEqual(self.receipt["after"], self.after["summary"])

    def test_whole_vanilla_and_custom_regular_model_scope_is_checked(self):
        expected = {"known_atlases": 15, "effective_blockstate_definitions": 1168, "block_model_roots": 2136,
                    "effective_item_definitions": 1505, "regular_item_model_roots": 4014, "special_base_roots": 64,
                    "unique_model_roots_examined": 5622, "pack_item_definitions": 30, "pack_cmd_ranges": 2316}
        for key, value in expected.items():
            self.assertEqual(self.after["summary"][key], value, key)

    def test_only_two_atlases_and_description_change_all_5658_other_payloads_identical(self):
        self.assertEqual(set(self.before_assets), set(self.after_assets))
        changed = {p for p in self.before_assets if self.before_assets[p] != self.after_assets[p]}
        self.assertEqual(changed, fix.ALLOWED_CHANGES)
        self.assertEqual(len(self.after_assets) - len(changed), 5658)
        before_meta = load(self.before_assets["pack.mcmeta"])
        before_meta["pack"]["description"] = fix.LABEL
        self.assertEqual(before_meta, load(self.after_assets["pack.mcmeta"]))
        self.assertEqual(fix.payload_digest(self.before_assets), fix.payload_digest(self.after_assets))

    def test_artwork_geometry_uvs_animation_sound_and_cmd_counts_preserved(self):
        self.assertEqual(self.receipt["unchanged_component_counts"], {
            "png_files": 2644, "model_json_files": 2252, "png_metadata_files": 183,
            "animation_metadata_files": 182, "ogg_files": 296, "font_json_files": 3, "item_definition_files": 30})
        self.assertFalse(self.receipt["geometry_uv_resolution_frame_timing_and_cmd_ids_changed"])
        self.assertTrue(self.receipt["all_models_pngs_animations_particles_fonts_sounds_shaders_and_item_graph_bytes_preserved"])

    def test_all_png_bodies_fully_decode_and_animation_metadata_validate(self):
        self.assertEqual(fix.verify_pngs(self.after_assets), {"fully_decoded_pngs_including_pack_icon": 2644, "png_metadata_files_checked": 182})

    def test_all_5639_sprite_ids_and_physical_dependencies_remain(self):
        before = audit.sprite_owners(self.old_regs)
        after = audit.sprite_owners(self.new_regs)
        self.assertEqual(len(after), 5639)
        self.assertEqual(set(before), set(after))
        for sprite, owners in before.items():
            self.assertEqual({tuple(d) for d in owners.values()}, {tuple(d) for d in after[sprite].values()}, sprite)
            self.assertEqual(len(after[sprite]), 1, sprite)

    def test_every_canonical_registration_in_all_15_atlases_is_retained(self):
        for atlas, reg in self.defaults.items():
            for sprite, dependencies in reg.items():
                self.assertEqual(self.new_regs[atlas][sprite], dependencies, (atlas, sprite))

    def test_nine_block_textures_resolve_to_blocks_after_the_fix(self):
        for sprite in fix.BLOCK_SPRITES:
            self.assertEqual(audit.model_atlas(sprite, self.old_regs), "items")
            self.assertEqual(audit.model_atlas(sprite, self.new_regs), "blocks")
            self.assertNotIn(sprite, self.new_regs["items"])

    def test_spawner_particle_and_transparent_armor_layer_keep_item_owner(self):
        sprite = "minecraft:item/empty"
        self.assertNotIn(sprite, self.new_regs["blocks"])
        self.assertEqual(self.new_regs["items"][sprite], self.old_regs["items"][sprite])
        resolver = audit.QuadResolver(self.after_assets, self.reference[1])
        usage = resolver.usage("minecraft:block/spawner")
        self.assertEqual(usage["particle"], sprite)
        self.assertEqual(audit.model_row("minecraft:block/spawner", usage, self.new_regs)["quad_atlases"], ["blocks"])
        usage = resolver.usage("null_armor:ia_auto_gen/null_helmet")
        self.assertEqual(audit.model_row("test:armor", usage, self.new_regs)["quad_atlases"], ["items"])

    def test_old_1369_optimization_removals_are_not_reintroduced(self):
        old_receipt = load((ROOT / "reports/optimized-v1/ItemsAdder-CLIENT-OPTIMIZED-1.21.11.zip.report.json").read_bytes())
        self.assertEqual(len(old_receipt["removed_block_registrations"]), 1369)
        for row in old_receipt["removed_block_registrations"]:
            sprite = row["sprite"]
            self.assertNotIn(sprite, self.new_regs["blocks"])
            self.assertEqual(self.new_regs["items"][sprite], self.old_regs["items"][sprite])
        for sprite in old_receipt["retained_pack_block_only_registrations"]:
            self.assertEqual(self.new_regs["blocks"][sprite], self.old_regs["blocks"][sprite])

    def test_204_removed_registration_rows_have_the_reviewed_distribution(self):
        rows = self.receipt["removed_registrations"]
        self.assertEqual(len(rows), 204)
        self.assertEqual(Counter(r["from_atlas"] for r in rows), {"blocks": 195, "items": 9})
        self.assertEqual(Counter(r["canonical_atlas"] for r in rows), {
            "blocks": 9, "items": 1, "banner_patterns": 44, "beds": 16, "chests": 22,
            "decorated_pot": 25, "shield_patterns": 45, "shulker_boxes": 18, "signs": 24})

    def test_missing_particle_slots_are_retained_as_warnings_not_silenced(self):
        self.assertEqual(self.before["particle_warnings"], self.after["particle_warnings"])
        self.assertEqual(len(self.after["particle_warnings"]), 1244)
        self.assertTrue(all(r["code"] == "missing_particle_slot" for r in self.after["particle_warnings"]))
        self.assertIn("10 missing sound file references", self.runtime["other_observed_warnings_not_fixed_by_this_patch"])

    def test_worldfix_state_coverage_is_still_1918_with_no_holes(self):
        summary = self.receipt["world_state_check"]["summary"]
        self.assertEqual(summary["state_count"], 1918)
        for key in ("unmapped_states", "ambiguous_states", "states_with_dependency_findings"):
            self.assertEqual(summary[key], 0)

    def test_published_identities_and_archived_input_are_pinned(self):
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), fix.INPUT_SHA256)
        self.assertEqual(hashlib.sha256(OUTPUT.read_bytes()).hexdigest(), OUTPUT_SHA256)
        self.assertEqual(OUTPUT.stat().st_size, 20426800)
        self.assertEqual(self.receipt["output"]["sha256"], OUTPUT_SHA256)
        self.assertEqual(self.receipt["output"]["sha1"], "2392388018eaf10f5b011989e28acac0bcaa8243")

    def test_compressed_audit_receipt_matches_fresh_computation(self):
        recorded = load(gzip.decompress(fix.output_paths(OUTPUT)["audit"].read_bytes()))
        self.assertEqual(recorded, {"before": self.before, "after": self.after})

    def test_no_after_runtime_or_deployment_claims(self):
        for key in ("minecraft_client_tested_after_fix", "gpu_rendering_tested_after_fix", "runtime_world_rendering_confirmed_fixed",
                    "runtime_performance_gain_measured", "server_modified", "hosting_updated", "world_files_modified"):
            self.assertFalse(self.receipt[key], key)
        self.assertFalse(self.runtime["v2_runtime_log_supplied"])

    def test_new_or_filtered_or_overlaid_pack_requires_separate_review(self):
        with self.assertRaisesRegex(ValueError, "Unknown atlas"):
            audit.audit_assets({**self.after_assets, "assets/test/atlases/extra.json": encode({"sources": []})}, reference=self.reference)
        for key in ("filter", "overlays"):
            metadata = load(self.after_assets["pack.mcmeta"])
            metadata[key] = {"unsupported": True}
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "root-only"):
                audit.audit_assets({**self.after_assets, "pack.mcmeta": encode(metadata)}, reference=self.reference)


class OwnershipPublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = optimized_v1()

    def test_cli_rebuild_is_byte_identical_and_preserves_archive_metadata(self):
        initial = self.source.read_bytes()
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "again.zip"
            stream = io.StringIO()
            with redirect_stdout(stream):
                self.assertEqual(fix.main([str(self.source), "--output", str(output)]), 0)
            self.assertEqual(output.read_bytes(), OUTPUT.read_bytes())
            self.assertEqual(self.source.read_bytes(), initial)
            self.assertFalse(load(stream.getvalue())["minecraft_client_tested_after_fix"])
            with zipfile.ZipFile(self.source) as old, zipfile.ZipFile(output) as new:
                self.assertEqual(old.namelist(), new.namelist())
                self.assertEqual(old.comment, new.comment)
                self.assertIsNone(new.testzip())
                for member in old.infolist():
                    other = new.getinfo(member.filename)
                    for field in ("date_time", "compress_type", "external_attr", "internal_attr", "comment", "extra", "create_system"):
                        self.assertEqual(getattr(member, field), getattr(other, field), (member.filename, field))

    def test_input_and_every_existing_sidecar_are_never_overwritten(self):
        with self.assertRaisesRegex(ValueError, "never overwritten"):
            fix.fix_pack(self.source, self.source)
        for kind in fix.output_paths(Path("x.zip")):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as folder:
                output = Path(folder) / "out.zip"
                blocker = fix.output_paths(output)[kind]
                blocker.write_bytes(b"keep me")
                with self.assertRaisesRegex(ValueError, "never overwritten"):
                    fix.fix_pack(self.source, output)
                self.assertEqual(blocker.read_bytes(), b"keep me")
                self.assertEqual(list(Path(folder).iterdir()), [blocker])

    def test_dangling_symlink_output_or_sidecar_is_not_followed(self):
        for kind in ("zip", "audit"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as folder:
                output = Path(folder) / "out.zip"
                blocker = fix.output_paths(output)[kind]
                blocker.symlink_to(Path(folder) / "absent")
                with self.assertRaisesRegex(ValueError, "never overwritten"):
                    fix.fix_pack(self.source, output)
                self.assertTrue(blocker.is_symlink())
                self.assertFalse((Path(folder) / "absent").exists())

    def test_unknown_or_already_fixed_pack_is_refused_before_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            unknown = Path(folder) / "unknown.zip"
            unknown.write_bytes(b"not the pinned input")
            for source in (unknown, OUTPUT):
                with self.subTest(source=source), self.assertRaisesRegex(ValueError, "exact reviewed"):
                    fix.fix_pack(source, Path(folder) / "out.zip")
            self.assertFalse((Path(folder) / "out.zip").exists())

    def test_concurrent_file_is_kept_and_only_our_newly_published_outputs_are_removed(self):
        publish = fix.publish_new
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "out.zip"
            paths = fix.output_paths(output)
            calls = []
            def race(source, destination):
                calls.append(destination)
                if len(calls) == 3:
                    destination.write_text("concurrent owner")
                publish(source, destination)
            with patch.object(fix, "publish_new", side_effect=race), self.assertRaises(FileExistsError):
                fix.fix_pack(self.source, output)
            self.assertEqual(paths["audit"].read_text(), "concurrent owner")
            self.assertTrue(all(not p.exists() for k, p in paths.items() if k != "audit"))
            self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), fix.INPUT_SHA256)

    def test_cli_refuses_bad_input_without_pack_output(self):
        with tempfile.TemporaryDirectory() as folder:
            stream = io.StringIO()
            with redirect_stderr(stream):
                self.assertEqual(fix.main([str(OUTPUT), "--output", str(Path(folder) / "out.zip")]), 1)
            self.assertIn("exact reviewed", stream.getvalue())
            self.assertFalse(list(Path(folder).iterdir()))

    def test_audit_cli_is_readonly_and_old_fail_new_pass(self):
        with tempfile.TemporaryDirectory() as folder:
            for name, source, expected in (("before", self.source, 1), ("after", OUTPUT, 0)):
                initial = source.read_bytes()
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(audit.main([str(source), "--output", str(Path(folder) / (name + ".json"))]), expected)
                self.assertEqual(source.read_bytes(), initial)

    def test_audit_cli_will_not_replace_input_or_existing_report(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(audit.main([str(OUTPUT), "--output", str(OUTPUT)]), 2)
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "report.json"
            p.write_bytes(b"existing")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(audit.main([str(OUTPUT), "--output", str(p)]), 2)
            self.assertEqual(p.read_bytes(), b"existing")
