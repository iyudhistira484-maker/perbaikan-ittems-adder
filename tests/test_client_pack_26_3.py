from __future__ import annotations

from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import gzip
import hashlib
import io
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import client_pack_26_3 as port
from audit_client_1_21_11 import read_pack
from audit_pack_performance_1_21_11 import graph_nodes
from recover_client_1_21_11 import encode, load

NAME = "ItemsAdder-CLIENT-TEST1-26.3.zip"
SHA256 = "4c1851d5d273f65b16698e2cc0b7a2c6195c5faca7e521472af49044bf18dc70"
SHA1 = "bab2b95d9986128d00e9bb69029955063b9ab1a7"


def cube(texture):
    return {"textures": {"all": texture}, "elements": [{"from": [0, 0, 0], "to": [16, 16, 16],
             "faces": {"north": {"texture": "#all"}}}]}


def model(name, doc):
    return {f"assets/test/models/{name}.json": encode(doc)}


def regs():
    return {"items": {"test:item": ["item.png"]}, "blocks": {"test:block": ["block.png"]}}


class TargetMaterialSemanticsTests(unittest.TestCase):
    def test_normal_sprite_lookup_is_still_item_first(self):
        values = regs()
        values["items"]["test:block"] = values["blocks"]["test:block"]
        self.assertEqual(port.model_atlas("test:block", values), "items")

    def test_explicit_missingno_changed_to_blocks_in_26_3(self):
        values = regs()
        values["items"]["minecraft:missingno"] = ["sentinel"]
        self.assertEqual(port.model_atlas("minecraft:missingno", values), "blocks")
        row = port.model_row("test:r", {"sprites": ["minecraft:missingno", "test:item"], "unresolved_face_slots": []}, values)
        self.assertEqual(row["quad_atlases"], ["blocks", "items"])

    def test_other_atlases_are_not_model_fallbacks(self):
        self.assertIsNone(port.model_atlas("test:head", {**regs(), "chests": {"test:head": ["head.png"]}}))

    def test_full_material_force_translucent_does_not_change_sprite_owner(self):
        resolver = port.QuadResolver(model("r", cube({"sprite": "test:item", "force_translucent": True})), {})
        self.assertEqual(resolver.usage("test:r")["sprites"], ["test:item"])
        self.assertEqual(resolver.full_material_slots, 1)

    def test_full_material_default_flag(self):
        resolver = port.QuadResolver(model("r", cube({"sprite": "test:item"})), {})
        self.assertEqual(resolver.usage("test:r")["sprites"], ["test:item"])

    def test_full_material_alias_resolves_after_child_override(self):
        values = {**model("parent", cube("#replacement")), **model("child", {
            "parent": "test:parent", "textures": {"replacement": {"sprite": "test:item", "force_translucent": True}}})}
        self.assertEqual(port.QuadResolver(values, {}).usage("test:child")["sprites"], ["test:item"])

    def test_unreviewed_material_fields_and_nonboolean_flags_fail(self):
        for material in ({"sprite": "test:item", "atlas": "items"}, {"sprite": "test:item", "force_translucent": 1},
                         {"sprite": ""}, {"force_translucent": True}):
            with self.subTest(material=material), self.assertRaises(ValueError):
                port.QuadResolver(model("r", cube(material)), {})

    def test_no_obsolete_builtin_entity_exception(self):
        with self.assertRaisesRegex(ValueError, "builtin/entity"):
            port.QuadResolver(model("r", {"parent": "builtin/entity"}), {}).usage("test:r")

    def test_explicit_empty_elements_override_inheritance(self):
        values = {**model("parent", cube("test:block")), **model("child", {"parent": "test:parent", "elements": []})}
        self.assertEqual(port.QuadResolver(values, {}).usage("test:child")["sprites"], [])

    def test_generated_material_layers_stop_at_gap(self):
        doc = {"parent": "builtin/generated", "textures": {
            "layer0": {"sprite": "test:item", "force_translucent": True}, "layer2": "test:block"}}
        self.assertEqual(port.QuadResolver(model("r", doc), {}).usage("test:r")["sprites"], ["test:item"])

    def test_26_3_palette_directory_is_not_1_21_11_directory(self):
        document = {"sources": [{"type": "minecraft:paletted_permutations", "textures": ["test:base"],
                                 "palette_key": "test:key", "permutations": {"gold": "test:gold"}}]}
        self.assertEqual(port.atlas_registry([document], []), {"test:base_gold": [
            "assets/test/textures/base.png", "assets/test/textures/palettes/key.png", "assets/test/textures/palettes/gold.png"]})

    def test_unknown_atlas_source_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "explicit target support"):
            port.atlas_registry([{"sources": [{"type": "minecraft:future"}]}], [])

    def test_unknown_atlas_fields_fail_closed(self):
        with self.assertRaises(ValueError):
            port.atlas_registry([{"sources": [{"type": "single", "resource": "test:r", "future": True}]}], [])

    def test_range_collision_after_float32_rounding_is_rejected(self):
        d = {"model": {"type": "range_dispatch", "property": "custom_model_data", "entries": [
            {"threshold": n, "model": {"type": "empty"}} for n in (16777216, 16777217)]}}
        with self.assertRaisesRegex(ValueError, "float32"):
            port.graph_check({"assets/test/items/r.json": encode(d)})

    def test_nonfinite_or_boolean_thresholds_rejected(self):
        for number in (float("inf"), float("nan"), True):
            with self.subTest(number=number), self.assertRaises(ValueError):
                port.f32(number)


class TargetReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = port.load_reference()

    def test_complete_target_not_relabelled_old_reference(self):
        self.assertEqual(len(self.ref["vanilla"]), 7318)
        self.assertEqual(len(self.ref["runtime"]), 27)
        self.assertEqual(self.ref["manifest"]["folders"]["atlases"], 12)
        self.assertEqual(self.ref["manifest"]["folders"]["models"], 4192)
        self.assertEqual(self.ref["manifest"]["folders"]["items"], 1658)
        reuse = self.ref["manifest"]["reuse_from_client_1_21_11"]
        self.assertEqual(reuse["paths"], 6083)
        self.assertEqual(reuse["new_or_changed_bodies"], 1235)

    def test_source_evidence_for_new_missingno_and_palettes(self):
        source = self.ref["runtime"]["net/minecraft/client/resources/model/sprite/MaterialBaker.java"].decode()
        self.assertIn("material.sprite().equals(MissingTextureAtlasSprite.getLocation())", source)
        self.assertIn("return this.replacementForMissingMaterial(material);", source)
        palette = self.ref["runtime"]["net/minecraft/client/resources/palette/Palette.java"].decode()
        self.assertIn('"textures/palettes"', palette)

    def test_target_new_note_instruments_not_old_domains(self):
        props = self.ref["properties"]["note_block"]
        self.assertEqual(len(props["instrument"]), 27)
        self.assertIn("trumpet_oxidized", props["instrument"])
        self.assertEqual(sum(len(port.all_states(p)) for p in self.ref["properties"].values()), 2118)

    def test_reference_tamper_detected_without_network(self):
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / "reference"
            shutil.copytree(port.REFERENCE, destination)
            path = destination / "vanilla-consumers.json.gz"
            path.write_bytes(path.read_bytes() + b"unexpected")
            with self.assertRaisesRegex(ValueError, "identity mismatch"):
                port.load_reference(destination)

    def test_unexpected_extra_atlas_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown pack atlas"):
            port.atlas_sets({"assets/test/atlases/extra.json": b'{"sources":[]}'}, self.ref)

    def test_wrong_reference_version_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / "reference"
            shutil.copytree(port.REFERENCE, destination)
            doc = load((destination / "sources.json").read_bytes())
            doc["version"] = "1.21.11"
            (destination / "sources.json").write_bytes(encode(doc))
            with self.assertRaisesRegex(ValueError, "pinned 26.3"):
                port.load_reference(destination)


class ActualStandalonePortTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = port.load_reference()
        cls.before = read_pack(port.INPUT)
        cls.planned, cls.plan_report, cls.audit = port.plan_port(cls.before, reference=cls.ref)
        cls.temporary = tempfile.TemporaryDirectory(prefix="client26-3-tests-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.path = Path(cls.temporary.name) / NAME
        cls.receipt = port.build_pack(port.INPUT, cls.path)
        cls.after = read_pack(cls.path)

    def test_rebuild_exact_published_bytes_offline(self):
        self.assertEqual(port.sha_file(self.path), {"sha1": SHA1, "sha256": SHA256})
        self.assertEqual(self.path.stat().st_size, 20433137)
        self.assertEqual(self.after, self.planned)

    def test_original_input_immutable(self):
        self.assertEqual(port.sha_file(port.INPUT)["sha256"], port.INPUT_SHA256)
        self.assertTrue(self.receipt["input_bytes_unchanged"])

    def test_only_five_reviewed_original_files_changed(self):
        changes = {p for p in self.before if self.before[p] != self.after[p]}
        self.assertEqual(changes, port.ALLOWED_CHANGES)
        self.assertEqual(len(changes), 5)
        self.assertFalse(set(self.before) - set(self.after))

    def test_every_source_art_model_frame_sound_font_shader_identical(self):
        protected = {p for p in self.before if p not in port.ALLOWED_CHANGES}
        self.assertEqual(len(protected), 5656)
        for p in protected:
            self.assertEqual(self.before[p], self.after[p], p)
        counts = self.receipt["unchanged_original_component_counts"]
        self.assertEqual(counts["png_files"], 2644)
        self.assertEqual(counts["model_json_files"], 2252)
        self.assertEqual(counts["animation_metadata_files"], 182)
        self.assertEqual(counts["png_metadata_files"], 183)
        self.assertEqual(counts["ogg_files"], 296)

    def test_image_integrity_after_archive_write(self):
        self.assertEqual(self.receipt["image_integrity"]["fully_decoded_pngs_including_pack_icon"], 2652)
        self.assertTrue(self.receipt["crc_and_all_member_payloads_verified"])

    def test_8_new_rabbit_images_are_copies_not_replacements(self):
        added = set(self.after) - set(self.before)
        self.assertEqual(added, set(self.ref["compatibility"]))
        self.assertEqual(len(added), 8)
        for p in added:
            self.assertEqual(self.after[p], self.ref["compatibility"][p])

    def test_72_relocations_keep_every_original_sprite_name(self):
        old = load(self.before[port.BLOCK_ATLAS])["sources"]
        new = load(self.after[port.BLOCK_ATLAS])["sources"]
        self.assertEqual([s["sprite"] for s in old], [s["sprite"] for s in new])
        changes = [(a, b) for a, b in zip(old, new) if a != b]
        self.assertEqual(len(changes), 72)
        records = {r["sprite"]: r for r in self.ref["transitions"]["transitions"]}
        for a, b in changes:
            r = records[a["sprite"]]
            self.assertEqual(r["old_git_blob"], r["target_git_blob"])
            self.assertEqual(port.resource(b["resource"], "textures", ".png"), r["to_path"])
        self.assertEqual(self.before["assets/minecraft/atlases/items.json"], self.after["assets/minecraft/atlases/items.json"])

    def test_30_item_graphs_and_2316_cmd_thresholds_identical(self):
        self.assertEqual(port.graph_check(self.before), port.graph_check(self.after))
        self.assertEqual(self.audit["summary"]["pack_item_definitions"], 30)
        self.assertEqual(self.audit["summary"]["pack_cmd_ranges"], 2316)

    def test_only_special_nodes_get_new_transforms(self):
        # Independent recursive stripping/equality, not the builder's counts.
        def strip(doc):
            if isinstance(doc, list):
                return [strip(v) for v in doc]
            if not isinstance(doc, dict):
                return doc
            return {k: strip(v) for k, v in doc.items() if k != "transformation"}
        for p in port.SPECIAL_ITEMS:
            old, new = load(self.before[p]), load(self.after[p])
            self.assertEqual(strip(new), old)
            for node in graph_nodes(new["model"]):
                if "transformation" in node:
                    self.assertEqual(node["type"], "minecraft:special")

    def test_target_basis_for_all_player_heads_including_custom_display_bases(self):
        nodes = [n for n in graph_nodes(load(self.after["assets/minecraft/items/player_head.json"])["model"])
                 if n["type"] == "minecraft:special"]
        target = load(self.ref["vanilla"]["assets/minecraft/items/player_head.json"])["model"]["transformation"]
        self.assertEqual(len(nodes), 16)
        self.assertEqual({n["base"] for n in nodes}, port.PLAYER_HEAD_BASES)
        self.assertTrue(all(n["transformation"] == target for n in nodes))

    def test_shield_basis_once_at_each_special_leaf_not_whole_cmd_graph(self):
        graph = load(self.after["assets/minecraft/items/shield.json"])["model"]
        target = load(self.ref["vanilla"]["assets/minecraft/items/shield.json"])["model"]["transformation"]
        self.assertNotIn("transformation", graph)
        special = 0
        for node in graph_nodes(graph):
            if node["type"] == "minecraft:special":
                self.assertEqual(node["transformation"], target)
                special += 1
            else:
                self.assertNotIn("transformation", node)
        self.assertEqual(special, 5)

    def test_unreviewed_special_base_not_blindly_rewritten(self):
        d = {"model": {"type": "minecraft:special", "base": "other:custom", "model": {"type": "minecraft:player_head"}}}
        with self.assertRaisesRegex(ValueError, "Unreviewed"):
            port.port_special_renderers(encode(d), "player_head", self.ref["vanilla"])

    def test_existing_transform_not_doubled(self):
        p = "assets/minecraft/items/shield.json"
        with self.assertRaisesRegex(ValueError, "existing/unreviewed"):
            port.port_special_renderers(self.after[p], "shield", self.ref["vanilla"])

    def test_real_target_atlas_world_and_all_item_branch_coverage(self):
        s = self.audit["summary"]
        for field in ("cross_atlas_colliding_sprite_ids", "missing_atlas_sources", "rejected_block_model_roots",
                      "mixed_atlas_item_model_roots", "roots_with_missing_quad_dependencies"):
            self.assertEqual(s[field], 0, field)
        self.assertEqual(s["known_atlases"], 12)
        self.assertEqual(s["unique_model_roots_examined"], 6125)
        self.assertEqual(s["full_material_object_slots_parsed"], 163)
        self.assertEqual(self.audit["world_states"]["state_count"], 2118)
        self.assertEqual(self.audit["world_states"]["failed_state_count"], 0)

    def test_metadata_only_copy_detects_80_missing_sources(self):
        audit = port.audit_assets(self.before, reference=self.ref, check_metadata=False)
        self.assertEqual(audit["result"], "FAIL")
        self.assertEqual(audit["summary"]["missing_atlas_sources"], 80)

    def test_regressing_item_first_bug_is_caught_on_target(self):
        values = dict(self.after)
        p = "assets/minecraft/atlases/items.json"
        d = load(values[p])
        d["sources"].append({"type": "minecraft:single", "resource": "minecraft:block/note_block", "sprite": "minecraft:block/note_block"})
        values[p] = encode(d)
        audit = port.audit_assets(values, reference=self.ref)
        self.assertEqual(audit["result"], "FAIL")
        self.assertGreater(audit["summary"]["rejected_block_model_roots"], 0)

    def test_existing_particle_warnings_not_hidden_or_repaired_by_fake_pixels(self):
        previous = load(gzip.decompress((ROOT / "deliverables/ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip.atlas-audit.json.gz").read_bytes()))["after"]
        self.assertEqual(self.audit["particle_warnings"], previous["particle_warnings"])
        self.assertEqual(len(self.audit["particle_warnings"]), 1244)

    def test_shader_bytes_kept_but_no_false_effect_acceptance(self):
        self.assertEqual(self.audit["shaders"]["retained_legacy_paths"], sorted(port.LEGACY_SHADER_FILES))
        self.assertFalse(self.audit["shaders"]["custom_armor_emote_shader_port_complete"])
        self.assertFalse(self.audit["shaders"]["shader_compilation_tested"])
        self.assertFalse(self.receipt["full_component_runtime_acceptance"])
        self.assertFalse(self.receipt["minecraft_client_tested"])
        self.assertFalse(self.receipt["server_modified"])
        self.assertFalse(self.receipt["panel_access_performed"])

    def test_blind_entity_shader_rename_is_rejected(self):
        values = {**self.after, "assets/minecraft/shaders/core/entity.vsh": b"#version 150\n"}
        with self.assertRaisesRegex(ValueError, "Unreviewed shader"):
            port.shader_inventory(values, self.ref)

    def test_metadata_refuses_decimal_format_bool_components_and_overlay(self):
        for changes in ({"pack_format": 97.1}, {"min_format": [97, True]}, {"max_format": [104, 0]}):
            values = dict(self.after)
            doc = load(values["pack.mcmeta"])
            doc["pack"].update(changes)
            values["pack.mcmeta"] = encode(doc)
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "97.1"):
                port.audit_assets(values, reference=self.ref)
        values = dict(self.after)
        d = load(values["pack.mcmeta"])
        d["overlays"] = {"entries": [{"directory": "fake", "min_format": [97, 1], "max_format": [97, 1]}]}
        values["pack.mcmeta"] = encode(d)
        with self.assertRaisesRegex(ValueError, "root-only"):
            port.audit_assets(values, reference=self.ref)

    def test_built_sidecar_audit_matches_fresh_archive_audit(self):
        saved = load(gzip.decompress(port.output_paths(self.path)["audit"].read_bytes()))
        self.assertEqual(saved, port.audit_assets(self.after, reference=self.ref))

    def test_hash_sidecars_are_correct(self):
        for kind, value in (("sha1", SHA1), ("sha256", SHA256)):
            self.assertEqual(port.output_paths(self.path)[kind].read_text(), f"{value}  {NAME}\n")

    def test_existing_output_and_input_never_overwritten(self):
        for path in (self.path, port.INPUT):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "never overwritten"):
                port.build_pack(port.INPUT, path)
        self.assertEqual(port.sha_file(self.path)["sha256"], SHA256)

    def test_existing_sidecar_prevents_any_output(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / NAME
            port.output_paths(path)["sha1"].write_text("keep")
            with self.assertRaisesRegex(ValueError, "never overwritten"):
                port.build_pack(port.INPUT, path)
            self.assertFalse(path.exists())
            self.assertEqual(port.output_paths(path)["sha1"].read_text(), "keep")

    def test_wrong_input_and_source_symlink_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            fake = root / "fake.zip"
            fake.write_bytes(b"not the reviewed v2")
            with self.assertRaisesRegex(ValueError, "exact reviewed"):
                port.build_pack(fake, root / NAME)
            link = root / "source.zip"
            link.symlink_to(port.INPUT)
            with self.assertRaisesRegex(ValueError, "bounded regular"):
                port.build_pack(link, root / NAME)
            self.assertFalse((root / NAME).exists())

    def test_failed_planning_publishes_no_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch.object(port, "plan_port", side_effect=ValueError("failed candidate")):
                with self.assertRaisesRegex(ValueError, "failed candidate"):
                    port.build_pack(port.INPUT, root / NAME)
            self.assertEqual(list(root.iterdir()), [])

    def test_cli_rejects_server_source_bundle(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            result = port.main(["build", "--input", str(ROOT / "deliverables/ItemsAdder-SERVER-FILES-26.3.zip"),
                                "--output", str(Path(folder) / NAME)])
            self.assertEqual(result, 1)
            self.assertEqual(list(Path(folder).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
