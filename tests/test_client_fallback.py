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

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import audit_client_1_21_11 as audit
import fallback_client_1_21_11 as fallback
import recover_client_1_21_11 as recovery
from hotfix_client_shaders import TARGETS


PAPER = "assets/minecraft/items/paper.json"


def leaf(model):
    return {"type": "minecraft:model", "model": model}


def assets_fixture():
    output = io.BytesIO()
    Image.new("RGBA", (16, 16), (40, 100, 30, 255)).save(output, format="PNG")
    return {
        "pack.mcmeta": recovery.encode({"pack": {"pack_format": 75, "min_format": [75, 0], "max_format": [75, 0], "description": [{"text": "original"}]}}),
        PAPER: recovery.encode({"hand_animation_on_swap": False, "model": {
            "type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data", "index": 0,
            "entries": [{"threshold": 1, "model": leaf("test:good")},
                        {"threshold": 2, "model": leaf("test:missing")},
                        {"threshold": 3, "model": leaf("minecraft:item/paper")}],
            "fallback": leaf("minecraft:item/paper")}}),
        "assets/minecraft/models/item/paper.json": recovery.encode({"parent": "item/generated", "textures": {"layer0": "item/paper"}}),
        "assets/test/models/good.json": recovery.encode({"parent": "item/generated", "textures": {"layer0": "test:good"}}),
        "assets/test/textures/good.png": output.getvalue(),
        "assets/test/textures/good.png.mcmeta": b'{"animation": {"frametime": 2}}',
        "assets/minecraft/atlases/items.json": recovery.encode({"sources": [{"type": "single", "resource": "test:good"}]}),
        "assets/test/font/test.json": recovery.encode({"providers": [{"type": "bitmap", "file": "test:good.png", "chars": ["A"], "height": 8, "ascent": 7}]}),
        "assets/test/sounds/test.ogg": b"test opaque audio bytes",
    }


def write_zip(path, assets):
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.comment = b"test archive comment"
        archive.writestr("assets/", b"")
        for name, data in assets.items():
            archive.writestr(name, data)


def invoke(source, output):
    return fallback.create_fallback(source, output, accept_vanilla_fallback=True)


class FallbackGraphTests(unittest.TestCase):
    def test_only_broken_leaf_and_description_change(self):
        original = assets_fixture()
        snapshot = deepcopy(original)
        result, report = fallback.prepare_fallback(original)
        self.assertEqual(original, snapshot)
        self.assertEqual(set(result), set(original))
        self.assertEqual(set(report["modified_entries"]), {PAPER, "pack.mcmeta"})
        before, after = recovery.load(original[PAPER]), recovery.load(result[PAPER])
        self.assertEqual(after["hand_animation_on_swap"], False)
        self.assertEqual(after["model"]["fallback"], before["model"]["fallback"])
        self.assertEqual(after["model"]["entries"][0], before["model"]["entries"][0])
        self.assertEqual(after["model"]["entries"][2], before["model"]["entries"][2])
        self.assertEqual(after["model"]["entries"][1], {"threshold": 2, "model": recovery.vanilla_definition("paper")["model"]})
        for name in original.keys() - {PAPER, "pack.mcmeta"}:
            self.assertEqual(result[name], original[name])
        self.assertEqual(report["summary"]["substituted_cmd_ranges"], 1)
        self.assertEqual(report["pack_description_after"], fallback.PACK_LABEL)

    def test_missing_texture_and_undefined_slot_are_intentional_fallback_reasons(self):
        models = [({"parent": "item/generated", "textures": {"layer0": "test:not_present"}}, "missing_texture"),
                  ({"elements": [{"faces": {"north": {"texture": "#missing"}}}]}, "unresolved_texture_variable")]
        for model, code in models:
            with self.subTest(code=code):
                assets = assets_fixture()
                assets["assets/test/models/missing.json"] = recovery.encode(model)
                result, report = fallback.prepare_fallback(assets)
                reasons = report["substitutions"][0]["replaced_leaves"][0]["reasons"]
                self.assertIn(code, {reason["code"] for reason in reasons})
                self.assertEqual(result["assets/test/models/missing.json"], assets["assets/test/models/missing.json"])

    def test_healthy_sibling_and_every_control_flow_field_are_preserved(self):
        assets = assets_fixture()
        vanilla = recovery.vanilla_definition("paper")["model"]
        node = {"type": "minecraft:condition", "property": "minecraft:using_item",
                "on_false": leaf("test:good"), "on_true": {"type": "minecraft:range_dispatch", "property": "minecraft:use_duration",
                    "scale": 0.05, "entries": [{"threshold": 0.65, "model": leaf("test:missing")}], "fallback": leaf("test:good")}}
        result, changes = fallback.replace_broken_leaves(node, fallback.checker_for(assets), vanilla)
        self.assertEqual(result["on_false"], node["on_false"])
        self.assertEqual(result["on_true"]["fallback"], node["on_true"]["fallback"])
        self.assertEqual(result["on_true"]["scale"], 0.05)
        self.assertEqual(result["on_true"]["entries"][0], {"threshold": 0.65, "model": vanilla})
        self.assertEqual(changes[0]["json_pointer"], "/model/on_true/entries/0/model")
        self.assertEqual(len(changes), 1)

    def test_composite_and_select_replacements_do_not_remove_good_children(self):
        assets = assets_fixture()
        vanilla = recovery.vanilla_definition("paper")["model"]
        node = {"type": "minecraft:composite", "models": [leaf("test:good"),
            {"type": "minecraft:select", "property": "minecraft:display_context", "cases": [
                {"when": ["gui", "ground"], "model": leaf("test:missing")}], "fallback": leaf("test:good")} ]}
        result, changes = fallback.replace_broken_leaves(node, fallback.checker_for(assets), vanilla)
        self.assertEqual(result["models"][0], node["models"][0])
        self.assertEqual(result["models"][1]["cases"][0]["when"], ["gui", "ground"])
        self.assertEqual(result["models"][1]["cases"][0]["model"], vanilla)
        self.assertEqual(result["models"][1]["fallback"], node["models"][1]["fallback"])
        self.assertEqual(len(changes), 1)

    def test_full_leather_trim_and_dye_graph_is_used_not_a_flat_icon(self):
        assets = assets_fixture()
        assets["assets/minecraft/models/item/leather_helmet.json"] = recovery.encode({"parent": "item/generated", "textures": {"layer0": "item/leather_helmet", "layer1": "item/leather_helmet_overlay"}})
        vanilla = recovery.vanilla_definition("leather_helmet")["model"]
        result, changes = fallback.replace_broken_leaves(leaf("test:missing"), fallback.checker_for(assets), vanilla)
        self.assertEqual(result, vanilla)
        self.assertEqual(result["type"], "minecraft:select")
        self.assertEqual(result["fallback"]["tints"][0]["type"], "minecraft:dye")
        self.assertEqual(len(changes), 1)

    def test_full_vanilla_bow_graph_preserves_use_and_draw_states(self):
        assets = assets_fixture()
        assets["assets/minecraft/models/item/bow.json"] = recovery.encode({"parent": "item/generated", "textures": {"layer0": "item/bow"}})
        vanilla = recovery.vanilla_definition("bow")["model"]
        result, changes = fallback.replace_broken_leaves(leaf("test:missing"), fallback.checker_for(assets), vanilla)
        self.assertEqual(result, vanilla)
        self.assertEqual(result["on_true"]["property"], "minecraft:use_duration")
        self.assertEqual(len(changes), 1)

    def test_special_renderer_uses_pinned_head_graph(self):
        assets = assets_fixture()
        atlas = recovery.load(assets["assets/minecraft/atlases/items.json"])
        atlas["sources"].append({"type": "single", "resource": "minecraft:block/soul_sand"})
        assets["assets/minecraft/atlases/items.json"] = recovery.encode(atlas)
        vanilla = recovery.vanilla_definition("player_head")["model"]
        node = {"type": "minecraft:special", "base": "test:missing", "model": {"type": "minecraft:player_head"}}
        result, changes = fallback.replace_broken_leaves(node, fallback.checker_for(assets), vanilla)
        self.assertEqual(result, vanilla)
        self.assertEqual(changes[0]["original_model"], "test:missing")

    def test_empty_and_bundle_selected_item_nodes_are_not_rewritten(self):
        checker = fallback.checker_for(assets_fixture())
        for kind in ("minecraft:empty", "minecraft:bundle/selected_item"):
            node = {"type": kind}
            self.assertEqual(fallback.replace_broken_leaves(node, checker, leaf("minecraft:item/paper")), (node, []))

    def test_bad_vanilla_fallback_refuses_instead_of_recursing_or_concealing(self):
        assets = assets_fixture()
        assets["assets/minecraft/models/item/paper.json"] = recovery.encode({"parent": "item/generated", "textures": {"layer0": "test:no_vanilla_either"}})
        with self.assertRaisesRegex(ValueError, "fallback is damaged"):
            fallback.prepare_fallback(assets)

    def test_incomplete_vanilla_body_audit_is_not_treated_as_missing_artwork(self):
        assets = assets_fixture()
        document = recovery.load(assets[PAPER])
        document["model"]["entries"][1]["model"] = leaf("minecraft:item/diamond")
        assets[PAPER] = recovery.encode(document)
        with self.assertRaisesRegex(ValueError, "incomplete/invalid audit"):
            fallback.prepare_fallback(assets)

    def test_atlas_gap_or_invalid_png_is_not_disguised_as_missing_artwork(self):
        for name, body in (("assets/minecraft/atlases/items.json", b'{"sources": []}'),
                           ("assets/test/textures/good.png", b"not png")):
            with self.subTest(name=name):
                assets = assets_fixture()
                assets[name] = body
                with self.assertRaisesRegex(ValueError, "incomplete/invalid audit"):
                    fallback.prepare_fallback(assets)

    def test_wrong_versions_shaders_and_custom_namespaced_items_fail_closed(self):
        changes = [("pack.mcmeta", recovery.encode({"pack": {"pack_format": 15}})),
                   (next(iter(TARGETS)), b"legacy shader"),
                   ("assets/test/items/paper.json", assets_fixture()[PAPER])]
        for name, body in changes:
            with self.subTest(name=name):
                assets = assets_fixture()
                assets[name] = body
                with self.assertRaises(ValueError):
                    fallback.prepare_fallback(assets)

    def test_unknown_nodes_and_modified_root_scale_fail_closed(self):
        for node in ({"type": "minecraft:future_type"}, {"type": "minecraft:model"}):
            with self.subTest(node=node), self.assertRaises((ValueError, KeyError)):
                fallback.replace_broken_leaves(node, fallback.checker_for(assets_fixture()), leaf("minecraft:item/paper"))
        assets = assets_fixture()
        document = recovery.load(assets[PAPER])
        document["model"]["scale"] = 10
        assets[PAPER] = recovery.encode(document)
        with self.assertRaisesRegex(ValueError, "unscaled"):
            fallback.prepare_fallback(assets)

    def test_duplicate_or_unsorted_float32_thresholds_are_rejected(self):
        for threshold in (0, 1, 222957768):
            assets = assets_fixture()
            document = recovery.load(assets[PAPER])
            if threshold == 222957768:
                document["model"]["entries"][0]["threshold"] = 222957767
            document["model"]["entries"][1]["threshold"] = threshold
            assets[PAPER] = recovery.encode(document)
            with self.subTest(threshold=threshold), self.assertRaises(ValueError):
                fallback.prepare_fallback(assets)

    def test_repeat_application_is_a_noop_refusal_not_another_lossy_rewrite(self):
        result, _ = fallback.prepare_fallback(assets_fixture())
        with self.assertRaisesRegex(ValueError, "No broken reachable"):
            fallback.prepare_fallback(result)

    def test_csv_records_exact_model_reason_range_and_replacement(self):
        _, report = fallback.prepare_fallback(assets_fixture())
        text = fallback.substitutions_csv(report).decode("utf-8-sig")
        self.assertIn("test:missing,minecraft:paper,missing_model,assets/test/models/missing.json", text)
        self.assertIn("minecraft:paper,2,3,", text)
        self.assertNotIn("\r", text)


class FallbackArchiveTests(unittest.TestCase):
    def test_archive_roundtrip_preserves_source_members_and_comment(self):
        with tempfile.TemporaryDirectory() as temp:
            source, dest = Path(temp) / "input.zip", Path(temp) / "fallback.zip"
            assets = assets_fixture()
            write_zip(source, assets)
            before = source.read_bytes()
            report = invoke(source, dest)
            self.assertEqual(source.read_bytes(), before)
            self.assertTrue(report["zip_crc_and_preserved_member_bytes_verified"])
            self.assertFalse(report["minecraft_client_tested"])
            self.assertFalse(report["custom_appearance_restored"])
            self.assertEqual(report["output_audit_summary"]["cmd_ranges_with_findings"], 0)
            with zipfile.ZipFile(source) as original, zipfile.ZipFile(dest) as modified:
                self.assertEqual(original.namelist(), modified.namelist())
                self.assertEqual(original.comment, modified.comment)
                self.assertIsNone(modified.testzip())
                for path in set(original.namelist()) - {PAPER, "pack.mcmeta"}:
                    self.assertEqual(original.read(path), modified.read(path))
            for name, path in fallback.output_paths(dest).items():
                self.assertTrue(path.is_file(), name)
            receipt = json.loads(fallback.output_paths(dest)["receipt"].read_text())
            self.assertEqual(receipt, report)
            rebuilt = Path(temp) / "rebuilt.zip"
            invoke(source, rebuilt)
            self.assertEqual(dest.read_bytes(), rebuilt.read_bytes())

    def test_explicit_appearance_consent_is_required(self):
        with tempfile.TemporaryDirectory() as temp:
            source, dest = Path(temp) / "input.zip", Path(temp) / "fallback.zip"
            write_zip(source, assets_fixture())
            with self.assertRaisesRegex(ValueError, "explicitly accept"):
                fallback.create_fallback(source, dest)
            self.assertFalse(dest.exists())

    def test_existing_destinations_including_broken_symlinks_are_not_overwritten(self):
        for kind in ("zip", "receipt", "audit", "changes", "sha1", "sha256"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as temp:
                source, dest = Path(temp) / "input.zip", Path(temp) / "fallback.zip"
                write_zip(source, assets_fixture())
                occupied = fallback.output_paths(dest)[kind]
                occupied.symlink_to(Path(temp) / "nonexistent-target")
                with self.assertRaisesRegex(ValueError, "never overwritten"):
                    invoke(source, dest)
                self.assertTrue(occupied.is_symlink())
                self.assertFalse((Path(temp) / "nonexistent-target").exists())

    def test_input_output_collision_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "input.zip"
            write_zip(source, assets_fixture())
            before = source.read_bytes()
            with self.assertRaises(ValueError):
                invoke(source, source)
            self.assertEqual(source.read_bytes(), before)

    def test_missing_directory_or_oversized_input_is_rejected_before_hashing(self):
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "fallback.zip"
            for source in (Path(temp) / "missing.zip", Path(temp)):
                with self.subTest(source=source), patch.object(fallback, "sha_file") as hash_file:
                    with self.assertRaisesRegex(ValueError, "regular pack file"):
                        invoke(source, dest)
                    hash_file.assert_not_called()
            source = Path(temp) / "input.zip"
            write_zip(source, assets_fixture())
            with patch.object(fallback, "MAX_ZIP", 1), patch.object(fallback, "sha_file") as hash_file:
                with self.assertRaisesRegex(ValueError, "size limit"):
                    invoke(source, dest)
                hash_file.assert_not_called()

    def test_partial_publication_rolls_back_only_new_files(self):
        with tempfile.TemporaryDirectory() as temp:
            source, dest = Path(temp) / "input.zip", Path(temp) / "fallback.zip"
            write_zip(source, assets_fixture())
            publish = fallback.publish_new
            calls = []
            def fail_third(staged, destination):
                calls.append(destination)
                if len(calls) == 3:
                    raise OSError("synthetic publication error")
                publish(staged, destination)
            with patch.object(fallback, "publish_new", side_effect=fail_third), self.assertRaises(OSError):
                invoke(source, dest)
            self.assertTrue(source.is_file())
            self.assertTrue(all(not path.exists() for path in fallback.output_paths(dest).values()))

    def test_unsafe_zip_is_rejected_before_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            source, dest = Path(temp) / "input.zip", Path(temp) / "fallback.zip"
            write_zip(source, assets_fixture())
            with zipfile.ZipFile(source, "a") as archive:
                archive.writestr("../unsafe", b"x")
            with self.assertRaises(ValueError):
                invoke(source, dest)
            self.assertFalse(dest.exists())

    def test_cli_requires_consent_and_reports_limits_on_success(self):
        with tempfile.TemporaryDirectory() as temp:
            source, dest = Path(temp) / "input.zip", Path(temp) / "fallback.zip"
            write_zip(source, assets_fixture())
            with redirect_stderr(io.StringIO()):
                self.assertEqual(fallback.main([str(source), "--output", str(dest)]), 1)
            stream = io.StringIO()
            with redirect_stdout(stream):
                self.assertEqual(fallback.main([str(source), "--output", str(dest), "--accept-vanilla-fallback"]), 0)
            self.assertIn("NOT tested", stream.getvalue())


class RebuiltFallbackStageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The public v1 ZIP remains pinned at commit e580acea. The current tree
        # ships the superseding OPTIMIZED ZIP rather than another 20 MB duplicate.
        # Rebuild v1 offline here, also proving it remains reproducible.
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.source = ROOT / "deliverables/ItemsAdder-CLIENT-RECOVERY-1.21.11.zip"
        cls.output = Path(cls.temporary.name) / "ItemsAdder-CLIENT-FALLBACK-1.21.11.zip"
        invoke(cls.source, cls.output)
        cls.before_assets = audit.read_pack(cls.source)
        cls.after_assets = audit.read_pack(cls.output)
        cls.before_audit = audit.audit_pack(cls.source)
        cls.after_audit = audit.audit_pack(cls.output)
        cls.report = recovery.load(fallback.output_paths(cls.output)["receipt"].read_bytes())

    def test_exact_recovery_input_is_unchanged(self):
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), "ae84a8282fa656926fdc384f2de50f6250f20b4f8258af71ae5dafac64bcabdd")
        self.assertEqual(self.report["input"]["sha256"], "ae84a8282fa656926fdc384f2de50f6250f20b4f8258af71ae5dafac64bcabdd")
        self.assertEqual(hashlib.sha256(self.output.read_bytes()).hexdigest(), self.report["output"]["sha256"])
        self.assertEqual(self.report["output"]["sha256"], "a4771db56b6a613cad3de706feb43bebba5bf890c922319e7abce554d58d1f53")
        self.assertTrue(self.report["explicit_vanilla_fallback_accepted"])

    def test_exact_161_broken_ranges_use_fallback_and_2155_healthy_ranges_are_untouched(self):
        expected = {(entry["material"], entry["threshold"]) for entry in self.before_audit["cmd_ranges"] if entry["problems"]}
        actual = {(entry["material"], entry["cmd_threshold"]) for entry in self.report["substitutions"]}
        self.assertEqual(expected, actual)
        self.assertEqual(len(actual), 161)
        untouched = 0
        for name, body in self.before_assets.items():
            if not fallback.ITEM_PATH.fullmatch(name):
                continue
            material = "minecraft:" + Path(name).stem
            before = recovery.load(body)
            after = recovery.load(self.after_assets[name])
            self.assertEqual(before["model"]["fallback"], after["model"]["fallback"])
            self.assertEqual([x["threshold"] for x in before["model"]["entries"]], [x["threshold"] for x in after["model"]["entries"]])
            for old, new in zip(before["model"]["entries"], after["model"]["entries"]):
                if (material, old["threshold"]) not in expected:
                    self.assertEqual(old, new)
                    untouched += 1
                else:
                    self.assertEqual(new["model"], recovery.vanilla_definition(Path(name).stem)["model"])
        self.assertEqual(untouched, 2155)

    def test_all_reachable_item_states_are_dependency_clean_but_not_render_certified(self):
        summary = self.after_audit["summary"]
        self.assertEqual(summary["modern_material_definitions"], 30)
        self.assertEqual(summary["cmd_ranges"], 2316)
        self.assertEqual(summary["cmd_ranges_with_findings"], 0)
        self.assertEqual(summary["material_definitions_with_findings"], 0)
        self.assertEqual(summary["invalid_png_or_animation"], 0)
        self.assertTrue(all(not entry["fallback_problems"] for entry in self.after_audit["materials"]))
        self.assertFalse(self.report["minecraft_client_tested"])
        self.assertFalse(self.report["all_textures_verified_loaded"])
        self.assertFalse(self.report["custom_appearance_restored"])

    def test_unused_original_broken_assets_still_report_fail_not_false_full_pass(self):
        self.assertEqual(self.after_audit["result"], "FAIL")
        self.assertEqual(self.report["all_assets_inventory_result"], "FAIL")
        self.assertGreater(self.after_audit["summary"]["unique_findings"], 0)
        self.assertTrue(all(not issue["cmd_ranges"] and not issue["raw_item_definitions"] for issue in self.after_audit["findings"]))

    def test_only_10_material_definitions_and_explicit_description_label_changed(self):
        self.assertEqual(set(self.before_assets), set(self.after_assets))
        changed = {name for name in self.before_assets if self.before_assets[name] != self.after_assets[name]}
        self.assertEqual(changed, set(self.report["modified_entries"]))
        self.assertEqual(len(changed), 11)
        for name in changed - {"pack.mcmeta"}:
            self.assertIsNotNone(fallback.ITEM_PATH.fullmatch(name))
        for name in self.before_assets.keys() - changed:
            self.assertEqual(self.before_assets[name], self.after_assets[name])
        self.assertEqual(sum(name.endswith(".png") for name in self.after_assets), 2644)
        self.assertEqual(recovery.load(self.after_assets["pack.mcmeta"])["pack"]["description"], fallback.PACK_LABEL)

    def test_build_is_byte_reproducible_and_does_not_deploy(self):
        with tempfile.TemporaryDirectory() as temp:
            rebuilt = Path(temp) / "rebuilt.zip"
            report = invoke(self.source, rebuilt)
            self.assertEqual(rebuilt.read_bytes(), self.output.read_bytes())
            self.assertFalse(report["live_server_modified"])
            self.assertFalse(report["hosting_updated"])


if __name__ == "__main__":
    unittest.main()
