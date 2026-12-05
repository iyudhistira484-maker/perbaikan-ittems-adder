import contextlib
from copy import deepcopy
import gzip
import io
from pathlib import Path
import shutil
import socket
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import bedrock_attachables as link


def png(image):
    stream = io.BytesIO(); image.save(stream, format="PNG"); return stream.getvalue()


def document(display=None, parent=None):
    result = {}
    if display is not None: result["display"] = display
    if parent is not None: result["parent"] = parent
    return result


def pose(display=None):
    return link.resolve_display("demo:m", {"assets/demo/models/m.json": document(display)})


class BindingReferenceTests(unittest.TestCase):
    def test_source_pins_include_item_cutout_and_local_fallback_facts(self):
        with patch.object(socket, "socket", side_effect=AssertionError("network")):
            refs = link.references(); index = link.texture_index()
        self.assertEqual(index["summary"]["authored_geometry_sprites_resolved"], 1405)
        self.assertIn("left-to-right", refs["java_facts"]["display_inheritance"])
        self.assertEqual(refs["java_facts"]["item_alpha_cutoff"], 0.1)
        self.assertIn("including alpha-opaque", refs["java_facts"]["item_render_routing"])
        self.assertFalse(refs["conversion_policy"]["native_alpha_cutoff_matches_java"])
        self.assertTrue(all(not row["body_bundled"] for row in refs["files"]))

    def test_reference_or_prior_texture_index_tampering_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "binding-references.json").write_bytes((link.tx.target.PROFILE / "binding-references.json").read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "reference identity"): link.references(root)
            p = root / "textures.json.gz"; p.write_bytes(link.TEXTURE_INDEX.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "index identity"): link.texture_index(p)


class SourceContextTests(unittest.TestCase):
    def test_graph_paths_cover_every_range_condition_select_and_special_leaf(self):
        leaf = {"type": "minecraft:model", "model": "demo:m"}
        special = {"type": "minecraft:special", "base": "demo:base", "model": {"type": "minecraft:shield"}}
        graph = {"type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data", "entries": [{"threshold": 2, "model": {"type": "minecraft:condition", "on_true": leaf, "on_false": special}}], "fallback": {"type": "minecraft:select", "cases": [{"when": "a", "model": leaf}], "fallback": leaf}}
        leaves = list(link.graph_leaves(graph))
        self.assertEqual(len(leaves), 4)
        self.assertEqual(leaves[0][0], "/model/entries/0/model/on_true")
        assets = {"assets/minecraft/items/paper.json": link.encode({"model": graph})}
        contexts, pending = link.source_contexts(assets)
        self.assertEqual(len(contexts), 1); self.assertEqual(len(contexts[0]["occurrences"]), 3)
        self.assertEqual(len(pending), 1); self.assertEqual(pending[0]["status"], "PENDING_SPECIAL_RENDERER")

    def test_same_model_different_tint_contract_gets_distinct_identity(self):
        assets = {f"assets/minecraft/items/{name}.json": link.encode({"model": {"type": "minecraft:model", "model": "demo:m", "tints": t}})
                  for name, t in (("paper", []), ("leather_horse_armor", [{"type": "minecraft:dye", "default": -6265536}]))}
        contexts, _ = link.source_contexts(assets)
        self.assertEqual(len(contexts), 2)
        self.assertEqual(len({r["id"] for r in contexts}), 2)
        self.assertTrue(all(r["signature"]["model"] == "demo:m" for r in contexts))

    def test_unknown_graph_or_leaf_transform_is_not_silently_dropped(self):
        with self.assertRaisesRegex(ValueError, "graph node"):
            list(link.graph_leaves({"type": "minecraft:unknown"}))
        with self.assertRaisesRegex(ValueError, "deep"):
            list(link.graph_leaves({"type": "minecraft:model", "model": "demo:m"}, depth=65))
        assets = {"assets/minecraft/items/paper.json": link.encode({"model": {"type": "minecraft:model", "model": "demo:m", "transformation": {}}})}
        with self.assertRaisesRegex(ValueError, "transformation"): link.source_contexts(assets)

    def test_unprovided_layer_is_white_not_implicitly_dye_colored(self):
        for index, providers in ((-1, []), (0, []), (2, [{"type": "minecraft:dye", "default": -6265536}])):
            result = link.tint_plan(index, providers)
            self.assertTrue(result["resolved"]); self.assertEqual(result["argb"], -1)
            self.assertEqual(result["rgba"], [1, 1, 1, 1])

    def test_dynamic_dye_and_potion_defaults_remain_requirements_not_painted_colors(self):
        for provider, component, rgb in (({"type": "minecraft:dye", "default": -6265536}, "minecraft:dyed_color", [160, 101, 64]),
                                         ({"type": "minecraft:potion", "default": -13083194}, "minecraft:potion_contents", [56, 93, 198])):
            result = link.tint_plan(0, [provider])
            self.assertFalse(result["resolved"]); self.assertNotIn("rgba", result)
            self.assertEqual(result["runtime_component"], component); self.assertEqual(result["default_rgb"], rgb)
            self.assertTrue(result["default_not_substituted_for_runtime_color"])

    def test_unknown_tints_boolean_indices_and_invalid_defaults_refused(self):
        for index, providers in ((True, []), (-2, []), (0, [{"type": "minecraft:unknown"}]),
                                 (0, [{"type": "minecraft:dye"}]), (0, [{"type": "minecraft:dye", "default": True}]),
                                 (0, [{"type": "minecraft:potion", "default": 2**32}])):
            with self.subTest(index=index, providers=providers), self.assertRaises(ValueError): link.tint_plan(index, providers)


class DisplayTransformTests(unittest.TestCase):
    def test_absent_transform_centers_model_without_invented_hand_offsets(self):
        p = pose()
        self.assertEqual(set(p), set(link.CONTEXTS))
        for row in p.values():
            self.assertEqual(row["rotation"], [0, 0, 0]); self.assertEqual(row["translation_pixels"], [0, 0, 0]); self.assertEqual(row["scale"], [1, 1, 1])
        self.assertEqual(link.source_pose_point([8, 8, 8], p["head"]), [0, 0, 0])
        self.assertEqual(link.native_pose_point([0, 8, 0], link.pose_bones(p["head"])), [0, 0, 0])

    def test_left_fallback_is_local_before_parent_left_transform(self):
        docs = {"assets/demo/models/m.json": document({"thirdperson_righthand": {"translation": [2, 3, 4], "rotation": [10, 20, 30]}}, "demo:parent"),
                "assets/demo/models/parent.json": document({"thirdperson_lefthand": {"translation": [50, 60, 70]}, "firstperson_righthand": {"translation": [1, 2, 3]}})}
        p = link.resolve_display("demo:m", docs)
        left = p["thirdperson_lefthand"]
        self.assertEqual(left["owner"], "demo:m"); self.assertEqual(left["source_context"], "thirdperson_righthand")
        self.assertEqual(left["translation_pixels"], [-2, 3, 4]); self.assertEqual(left["rotation"], [10, -20, -30])
        self.assertEqual(p["firstperson_lefthand"]["owner"], "demo:parent")

    def test_explicit_empty_left_transform_stops_inheritance_and_fallback(self):
        docs = {"assets/demo/models/m.json": document({"firstperson_lefthand": {}, "firstperson_righthand": {"scale": [3, 3, 3]}}, "demo:parent"),
                "assets/demo/models/parent.json": document({"firstperson_lefthand": {"scale": [2, 2, 2]}})}
        result = link.resolve_display("demo:m", docs)["firstperson_lefthand"]
        self.assertEqual(result["scale"], [1, 1, 1]); self.assertEqual(result["source_context"], "firstperson_lefthand")

    def test_translation_and_scale_clamps_match_java_and_do_not_mutate_source(self):
        raw = {"gui": {"translation": [160, -96, 0.5], "scale": [6, -7, 2]}}
        original = deepcopy(raw); p = pose(raw)["gui"]
        self.assertEqual(p["translation_pixels"], [80, -80, 0.5]); self.assertEqual(p["scale"], [4, -4, 2])
        self.assertTrue(p["source_translation_clamped"]); self.assertTrue(p["source_scale_clamped"]); self.assertEqual(raw, original)

    def test_manual_rotation_order_golden_point_and_mirrored_left_hand(self):
        transform = pose({"head": {"rotation": [90, 90, 0], "translation": [2, 3, 4], "scale": [1, 2, 3]}})["head"]
        point = link.source_pose_point([9, 8, 8], transform)
        for actual, expected in zip(point, [-2, 4, 4]): self.assertAlmostEqual(actual, expected)
        bones = link.pose_bones(transform)
        self.assertEqual(bones["ia_rx"]["rotation"], [-90, 0, 0]); self.assertEqual(bones["ia_ry"]["rotation"], [0, -90, 0])
        self.assertLessEqual(link.audit_pose(transform, bones), 1e-6)

    def test_all_axes_nonuniform_scale_left_and_zero_scale_round_trip_locally(self):
        raw = {c: {"rotation": [22.5, -60, 135], "translation": [1.125, -3.5, 9], "scale": [0.5, 0, 3]} for c in link.CONTEXTS}
        for transform in pose(raw).values(): self.assertLessEqual(link.audit_pose(transform, link.pose_bones(transform)), 1e-6)

    def test_pose_hierarchy_prevents_unknown_multi_axis_euler_order(self):
        bones = link.wrapped_bones([])
        self.assertEqual([b["name"] for b in bones], ["ia_anchor", "ia_display", "ia_rx", "ia_ry", "ia_rz", "ia_scale", "ia_center", "root"])
        self.assertEqual(bones[0]["binding"], "query.item_slot_to_bone_name(context.item_slot)")
        self.assertEqual(bones[-1]["pivot"], [0, 8, 0])
        for parent, child in zip(bones, bones[1:]): self.assertEqual(child["parent"], parent["name"])

    def test_cyclic_invalid_or_nonfinite_display_does_not_emit_guessed_transform(self):
        with self.assertRaisesRegex(ValueError, "Cyclic"):
            link.resolve_display("demo:m", {"assets/demo/models/m.json": document({}, "demo:m")})
        for display in ({"unknown": {}}, {"gui": {"pivot": [0, 0, 0]}}, {"head": {"scale": [True, 1, 1]}}, {"gui": {"rotation": [float("inf"), 0, 0]}}):
            with self.subTest(display=display), self.assertRaises(ValueError): pose(display)

    def test_tampered_translation_rotation_scale_or_center_rejected(self):
        transform = pose()["head"]
        for bone, field in (("ia_display", "position"), ("ia_rx", "rotation"), ("ia_scale", "scale"), ("ia_center", "position")):
            modified = link.pose_bones(transform); modified[bone][field][0] += 1
            with self.subTest(bone=bone), self.assertRaisesRegex(ValueError, "differs"): link.audit_pose(transform, modified)


class MaterialAndCandidateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.store = link.tx.Artifacts(self.temp.name)
        self.path = "assets/demo/textures/art.png"
        image = Image.new("RGBA", (4, 2)); image.putdata([(10, 20, 30, a) for _ in range(2) for a in (255, 0, 128, 255)])
        self.assets = {self.path: png(image)}
        self.record = link.tx.convert_texture(self.path, self.assets, self.store)
        self.textures = {self.path: self.record}; self.sprites = {"demo:art": {"atlas": "items", "source_png": self.path}}
        self.sampler = link.AlphaSampler(self.assets, self.textures, self.sprites)
        self.model_doc = {"textures": {"a": "demo:art"}, "elements": [{"from": [0, 0, 0], "to": [16, 16, 16], "faces": {
            "north": {"texture": "#a", "uv": [0, 0, 4, 16], "rotation": 90},
            "east": {"texture": "#a", "uv": [4, 0, 8, 16]},
            "south": {"texture": "#a", "uv": [8, 0, 12, 16], "rotation": 270}}}]}
        self.model = self.convert(self.model_doc)
        self.context = {"id": "synthetic", "signature": {"model": "demo:m", "tints": []}, "occurrences": []}
        self.display = pose()
        self.refined = link.split_materials(self.model, self.sampler)

    @staticmethod
    def convert(doc):
        resolver = link.geo.bake.GeometryResolver({"assets/demo/models/m.json": link.encode(doc)}, {})
        return link.geo.convert_model("demo:m", resolver)

    def test_per_face_alpha_scan_not_whole_sheet_material_guess(self):
        part = self.model["parts"][0]
        for uv, kind in (([0, 0, 4, 16], "opaque"), ([4, 0, 8, 16], "cutout"), ([8, 0, 12, 16], "translucent")):
            result = self.sampler.face(part, uv)
            self.assertEqual(result["alpha_class"], kind); self.assertEqual(result["route"], "native_image_region_scan")
        self.assertEqual(self.sampler.face(part, [0, 0, 16, 16])["route"], "full_sprite_short_circuit")

    def test_forced_translucent_short_circuits_outside_sprite_without_clamping(self):
        part = {**self.model["parts"][0], "force_translucent": True}
        result = self.sampler.face(part, [-16, 0, 32, 16])
        self.assertEqual(result["route"], "force_translucent_short_circuit"); self.assertEqual(result["alpha_class"], "translucent")
        self.assertEqual(result["pixel_rectangle"], [-4, 0, 8, 2])
        with self.assertRaisesRegex(ValueError, "out of image bounds"):
            self.sampler.face(self.model["parts"][0], [-16, 0, 32, 16])

    def test_opaque_and_binary_faces_share_cutout_pipeline_without_duplicate_draw(self):
        self.assertEqual(len(self.refined), 2)
        cutout = next(p for p in self.refined if p["render_class"] == "cutout")
        self.assertEqual({f["direction"] for f in cutout["faces"]}, {"north", "east"})
        self.assertEqual({f["alpha_scan"]["alpha_class"] for f in cutout["faces"]}, {"opaque", "cutout"})
        self.assertEqual(link.BASE_MATERIALS["cutout"], "entity_alphatest")
        self.assertNotIn("entity", link.BASE_MATERIALS.values())

    def test_original_cube_and_uv_rotation_not_changed_by_material_refinement(self):
        self.assertEqual(link.audit_split(self.model, self.refined), 3)
        faces = {side: uv for p in self.refined for cube in p["cubes"] for side, uv in cube["uv"].items()}
        self.assertEqual(faces["north"]["uv_rotation"], 90); self.assertEqual(faces["south"]["uv_rotation"], 270)
        self.assertTrue(all(c["size"] == [16, 16, 16] for p in self.refined for c in p["cubes"]))

    def test_material_split_audit_rejects_missing_duplicate_or_modified_faces(self):
        altered = deepcopy(self.refined); altered[0]["cubes"][0]["size"][0] = 8
        with self.assertRaisesRegex(ValueError, "shape changed"): link.audit_split(self.model, altered)
        with self.assertRaisesRegex(ValueError, "Missing"): link.audit_split(self.model, self.refined[:1])
        with self.assertRaisesRegex(ValueError, "Duplicate"): link.audit_split(self.model, self.refined + self.refined)
        altered = deepcopy(self.refined); altered[0]["faces"][0]["alpha_scan"]["alpha_class"] = "translucent"
        with self.assertRaisesRegex(ValueError, "alpha witness"): link.audit_split(self.model, altered)

    def test_animation_region_scan_uses_scheduled_frames_but_full_sprite_uses_sheet_alpha(self):
        path = "assets/demo/textures/animated.png"
        image = Image.new("RGBA", (2, 4), (1, 2, 3, 255))
        for y in (2, 3):
            for x in (0, 1): image.putpixel((x, y), (1, 2, 3, 128))
        assets = {path: png(image), path + ".mcmeta": link.encode({"animation": {"frames": [0, 0], "interpolate": True, "frametime": 3}})}
        record = link.tx.convert_texture(path, assets, self.store)
        sampler = link.AlphaSampler(assets, {path: record}, {"demo:art": {"source_png": path}})
        part = self.model["parts"][0]
        self.assertEqual(sampler.face(part, [0, 0, 8, 16])["alpha_class"], "opaque")
        self.assertEqual(sampler.face(part, [0, 0, 16, 16])["alpha_class"], "translucent")

    def test_native_documents_link_materials_geometry_textures_animations_and_glint(self):
        docs = link.candidate_documents(self.context, self.refined, self.display, self.textures, self.sprites)
        audit = link.audit_candidate(docs, self.context, self.refined, self.display, self.textures, self.sprites, self.store)
        self.assertEqual(audit["parts_linked"], 2); self.assertFalse(audit["native_slot_alignment_verified"])
        desc = docs["attachable"]["minecraft:attachable"]["description"]
        self.assertEqual(desc["identifier"], "ia_port:a_synthetic")
        self.assertEqual(set(desc["geometry"].values()), {g["description"]["identifier"] for g in docs["geometry"]["minecraft:geometry"]})
        self.assertEqual(set(desc["animations"].values()), set(docs["animations"]["animations"]))
        self.assertEqual(len(desc["scripts"]["animate"]), 5)
        self.assertIn(link.GLINT_TEXTURE, desc["textures"].values())
        for rc in docs["controllers"]["render_controllers"].values():
            self.assertIn("variable.is_enchanted", rc["materials"][0]["*"])
            self.assertEqual(rc["color"], {"r": 1, "g": 1, "b": 1, "a": 1})
            self.assertEqual(rc["textures"][-1], "texture.enchanted")
        self.assertEqual(link.MATERIAL_DOCUMENT["materials"]["ia_port_blend_glint:entity_alphablend"], {"+defines": ["GLINT"]})

    def test_dynamic_tint_and_shade_false_refuse_whole_candidate_not_one_missing_part(self):
        doc = deepcopy(self.model_doc); doc["elements"][0]["faces"]["north"]["tintindex"] = 0
        model = self.convert(doc); refined = link.split_materials(model, self.sampler)
        context = deepcopy(self.context); context["signature"]["tints"] = [{"type": "minecraft:dye", "default": -6265536}]
        self.assertIn("PENDING_RUNTIME_DYE", link.pending_reasons(model, context, self.display))
        with self.assertRaisesRegex(ValueError, "unresolved tint/shade"):
            link.candidate_documents(context, refined, self.display, self.textures, self.sprites)
        doc["elements"][0]["shade"] = False; model = self.convert(doc)
        self.assertIn("PENDING_SHADE_FALSE_LIGHTING", link.pending_reasons(model, context, self.display))
        with self.assertRaises(ValueError): link.candidate_documents(self.context, link.split_materials(model, self.sampler), self.display, self.textures, self.sprites)

    def test_signed_size_outside_uv_negative_scale_remain_pending_without_repair(self):
        m = deepcopy(self.model); m["native_client_validation_flags"]["signed_cube_sizes"] = True; m["native_client_validation_flags"]["uv_outside_source_sprite"] = True
        p = pose({"gui": {"scale": [-1, 1, 1]}})
        self.assertEqual(link.pending_reasons(m, self.context, p), ["PENDING_NEGATIVE_DISPLAY_SCALE", "PENDING_OUTSIDE_SPRITE_SAMPLING", "PENDING_SIGNED_CUBE_NATIVE_VALIDATION"])

    def test_candidate_audit_rejects_bad_resource_pose_material_or_slot_condition(self):
        docs = link.candidate_documents(self.context, self.refined, self.display, self.textures, self.sprites)
        for field in ("materials", "geometry", "textures", "animations", "render_controllers"):
            altered = deepcopy(docs); altered["attachable"]["minecraft:attachable"]["description"][field] = {}
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "altered"):
                link.audit_candidate(altered, self.context, self.refined, self.display, self.textures, self.sprites, self.store)
        path = self.record["original_copy"]; self.store.files.pop(path)
        with self.assertRaisesRegex(ValueError, "Unresolved candidate PNG"):
            link.audit_candidate(docs, self.context, self.refined, self.display, self.textures, self.sprites, self.store)

    def test_pose_bounds_enclose_transformed_corners_in_every_candidate_slot(self):
        display = pose({"head": {"rotation": [45, 10, 65], "translation": [70, -50, 10], "scale": [4, 1, 2]}})
        cubes = self.refined[0]["cubes"]; bounds = link.posed_bounds(cubes, display)
        center = [v * 16 for v in bounds["visible_bounds_offset"]]
        radii = [bounds["visible_bounds_width"] * 8, bounds["visible_bounds_height"] * 8, bounds["visible_bounds_width"] * 8]
        for cube in cubes:
            for p in __import__('itertools').product(*[(o, o + s) for o, s in zip(cube["origin"], cube["size"])]):
                for context in link.SLOT_CONDITIONS:
                    transformed = link.native_pose_point(p, link.pose_bones(display[context]))
                    self.assertTrue(all(abs(v - c) <= r for v, c, r in zip(transformed, center, radii)))


class LinkerSafetyTests(unittest.TestCase):
    def test_mcpack_zip_or_generic_tar_refused(self):
        for output in ("a.mcpack", "a.zip", "a.tar.gz", "a.json.gz"):
            with self.subTest(output=output), self.assertRaises(ValueError): link.paths_for(output)

    def test_existing_output_sidecar_and_symlink_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "x.attachable-stage.tar.gz"
            for p in link.paths_for(output).values():
                p.write_bytes(b"owner")
                with self.assertRaisesRegex(ValueError, "exists"): link.build_stage(output)
                self.assertEqual(p.read_bytes(), b"owner"); p.unlink()
            output.symlink_to(Path(temp) / "absent")
            with self.assertRaisesRegex(ValueError, "exists"): link.build_stage(output)

    def test_wrong_source_and_symlink_source_refused_before_any_output(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "source.zip"; source.write_bytes(b"not TEST5")
            output = Path(temp) / "stage.attachable-stage.tar.gz"
            with self.assertRaisesRegex(ValueError, "exact TEST5"): link.build_stage(output, source)
            other = Path(temp) / "linked.zip"; other.symlink_to(source)
            with self.assertRaisesRegex(ValueError, "regular source"): link.build_stage(output, other)
            self.assertTrue(all(not p.exists() for p in link.paths_for(output).values()))

    def test_cli_exit_two_is_experimental_stage_not_full_pack_success(self):
        report = {"result": link.STAGE, "summary": {}, "release_gate": {"full_conversion_complete": False}}
        with patch.object(link, "build_stage", return_value=report), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(link.main(["--output", "x.attachable-stage.tar.gz"]), 2)
        with patch.object(link, "build_stage", side_effect=ValueError("bad")), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(link.main(["--output", "x.mcpack"]), 1)


class ActualAttachableStageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="bedrock-link-tests-"); cls.addClassCleanup(cls.temp.cleanup); cls.folder = Path(cls.temp.name)
        cls.source = cls.folder / "TEST5.zip"; cls.output = cls.folder / "offline/stage.attachable-stage.tar.gz"; cls.explicit = cls.folder / "explicit/stage.attachable-stage.tar.gz"
        real = link.geo.armor.build_pack
        def capture(output, version, source=None):
            r = real(output, version, source); shutil.copyfile(output, cls.source); return r
        with patch.object(socket, "socket", side_effect=AssertionError("network in offline build")), patch.object(link.geo.armor, "build_pack", side_effect=capture):
            cls.report = link.build_stage(cls.output)
            cls.second = link.build_stage(cls.explicit, cls.source)
        with tarfile.open(cls.output, "r:gz") as archive:
            cls.files = {m.name: archive.extractfile(m).read() for m in archive}
        cls.ledger = link.load(cls.files["stage.json"]); cls.assets = link.tx.read_pack(cls.source)
        cls.contexts = cls.ledger["contexts"]; cls.index = link.texture_index()
        cls.geo_index = {r["model"]: r for r in link.tx.geometry_index()["models"]}

    def test_explicit_and_offline_source_builds_are_identical(self):
        self.assertEqual(link.tx.sha_file(self.source)["sha256"], link.tx.target.read_profile()["source"]["sha256"])
        self.assertEqual(self.output.read_bytes(), self.explicit.read_bytes()); self.assertEqual(self.report, self.second)
        for key in ("report", "index"):
            self.assertEqual(link.paths_for(self.output)[key].read_bytes(), link.paths_for(self.explicit)[key].read_bytes())
        self.assertEqual(link.tx.sha_file(self.output)["sha256"], self.report["internal_archive"]["sha256"])

    def test_every_2527_graph_model_occurrence_and_23_specials_are_accounted_for(self):
        occurrences = [p for r in self.contexts for p in r["occurrences"]]
        self.assertEqual(len(occurrences), 2527); self.assertEqual(len(self.contexts), 2208)
        occurrences += self.ledger["special_occurrences"]
        self.assertEqual(len(self.ledger["special_occurrences"]), 23)
        self.assertEqual(len({(p["graph"], p["pointer"]) for p in occurrences}), 2550)
        for row in occurrences:
            value = link.load(self.assets[row["graph"]])
            for key in row["pointer"].split('/')[1:]: value = value[int(key)] if isinstance(value, list) else value[key]
            self.assertEqual(link.digest(link.encode(value)), row["node_sha256"])

    def test_all_faces_partitioned_once_and_test2_forced_routes_retained(self):
        count = 0; forced = 0
        for model, parts in self.ledger["material_face_partition"].items():
            keys = [(f["source_part"], f["source_cube"], f["direction"]) for p in parts for f in p["faces"]]
            self.assertEqual(len(keys), len(set(keys)))
            self.assertEqual(len(keys), self.geo_index[model]["visible_faces"])
            count += len(keys); forced += sum(f["alpha_scan"]["route"] == "force_translucent_short_circuit" for p in parts for f in p["faces"])
            for p in parts:
                self.assertTrue(all(("translucent" if f["alpha_scan"]["alpha_class"] == "translucent" else "cutout") == p["render_class"] for f in p["faces"]))
        self.assertEqual(count, 66682); self.assertEqual(forced, 10)
        self.assertEqual(self.report["summary"]["face_alpha_classes"], {"opaque": 36678, "cutout": 19460, "translucent": 10544})
        self.assertEqual(self.report["summary"]["authored_models_material_classified"], 2118)

    def test_923_real_native_candidates_link_every_geometry_texture_material_and_animation(self):
        candidates = [r for r in self.contexts if r["files"]]
        self.assertEqual(len(candidates), 923)
        ids = set(); controllers = 0
        material_doc = link.load(self.files['resource_pack/materials/ia_port.material'])
        self.assertEqual(material_doc, link.MATERIAL_DOCUMENT)
        for row in candidates:
            docs = {k: link.load(self.files[v["path"]]) for k, v in row["files"].items()}
            desc = docs["attachable"]["minecraft:attachable"]["description"]
            self.assertEqual(desc["identifier"], row["native_identifier_candidate"])
            self.assertNotIn(desc["identifier"], ids); ids.add(desc["identifier"])
            self.assertFalse(desc["identifier"].startswith('minecraft:'))
            self.assertEqual(set(desc["geometry"].values()), {g['description']['identifier'] for g in docs['geometry']['minecraft:geometry']})
            self.assertEqual(set(desc['animations'].values()), set(docs['animations']['animations']))
            controller_ids = {next(iter(d)) for d in desc['render_controllers']}
            self.assertEqual(controller_ids, set(docs['controllers']['render_controllers']))
            controllers += len(controller_ids)
            for alias, path in desc['textures'].items():
                if alias != 'enchanted': self.assertIn('resource_pack/'+path+'.png', self.files)
            self.assertTrue(set(desc['materials'].values()) <= set(link.BASE_MATERIALS.values()) | set(link.GLINT_MATERIALS.values()))
            self.assertEqual(row['reasons'], [])
        self.assertEqual(controllers, self.report['summary']['native_linked_part_controllers'])
        self.assertEqual(self.report['summary']['native_pose_animations'], 4615)

    def test_pending_dynamic_tints_and_risks_do_not_emit_partial_or_white_replacements(self):
        pending = [r for r in self.contexts if not r['files']]
        self.assertEqual(len(pending), 1285)
        reasons = self.report['summary']['pending_reason_counts_overlapping']
        self.assertEqual(reasons['PENDING_RUNTIME_DYE'], 1131); self.assertEqual(reasons['PENDING_RUNTIME_POTION'], 8)
        self.assertEqual(reasons['PENDING_SHADE_FALSE_LIGHTING'], 50); self.assertEqual(reasons['PENDING_SIGNED_CUBE_NATIVE_VALIDATION'], 51)
        self.assertEqual(reasons['PENDING_OUTSIDE_SPRITE_SAMPLING'], 4)
        for r in pending:
            self.assertTrue(r['reasons'])
            self.assertNotIn(f"resource_pack/attachables/ia_port/{r['id']}.json", self.files)
            self.assertFalse(r['item_conversion_complete'])

    def test_all_original_pngs_metadata_and_intermediate_frames_unchanged(self):
        copies = 0; frames = 0
        for row in self.index['textures']:
            self.assertEqual(self.files[row['original_copy']], self.assets[row['source_path']]); copies += 1
            if row['metadata_copy']: self.assertEqual(self.files[row['metadata_copy']], self.assets[row['source_metadata_path']])
            for frame in row['authored_frames'] + row['intermediate_frames']:
                self.assertEqual(link.digest(self.files[frame['path']]), frame['png_sha256']); frames += 1
            if row['source_png_bit_depth'] == 16: self.assertEqual(self.files[row['original_copy']][24], 16)
        self.assertEqual(copies, 2656); self.assertGreater(frames, 1375)
        for row in self.index['unbound_source_metadata']:
            self.assertEqual(self.files[row['copy']], self.assets[row['source_path']])
        self.assertEqual(self.ledger['source_payload_sha256'], {p: link.digest(b) for p, b in self.assets.items()})

    def test_source_local_display_applies_all_five_slots_and_retains_non_attachable_contexts(self):
        resolver = link.geo.bake.GeometryResolver(self.assets, link.geo.java.load_reference()['vanilla'])
        for row in self.contexts:
            if 'display' not in row: continue
            self.assertEqual(row['display'], link.resolve_display(row['signature']['model'], resolver.documents))
            self.assertTrue({'gui', 'ground', 'fixed', 'on_shelf'} <= set(row['display']))
            if row['files']:
                animations = link.load(self.files[row['files']['animations']['path']])['animations']
                for context in link.SLOT_CONDITIONS:
                    key = f"animation.ia_link_{row['id']}.{context}"
                    self.assertLessEqual(link.audit_pose(row['display'][context], animations[key]['bones']), 1e-6)
                self.assertFalse(row['audit']['native_slot_alignment_verified'])
        self.assertEqual(self.report['summary']['max_cpu_local_display_convention_error'], 0)

    def test_shared_animation_png_clock_not_advanced_once_per_refined_material(self):
        checked = 0
        for row in self.contexts:
            if not row['files']: continue
            desc = link.load(self.files[row['files']['attachable']['path']])['minecraft:attachable']['description']
            scripts = desc['scripts']; pre = scripts.get('pre_animation', [])
            if not pre: continue
            initialized = scripts['initialize']
            self.assertEqual(len(initialized), len(pre)); self.assertEqual(len(pre), len(set(pre)))
            self.assertEqual(len({s.split(' = ')[0] for s in pre}), len(pre))
            checked += 1
        self.assertGreater(checked, 0)

    def test_portal_faces_and_repaired_weapons_retained_and_evo2_not_aliased(self):
        contexts = {r['signature']['model']: r for r in self.contexts}
        portals = [contexts[f'minecraft:envy_evo_model/dimensional_portal_{i}'] for i in range(1, 8)]
        self.assertEqual(sum(r['source_visible_faces'] for r in portals), 42)
        self.assertTrue(all(r['files'] for r in portals))
        self.assertIn('doombringer_axe:doombringer_axe_model/doombringer_axe_ultimate', contexts)
        self.assertIn('reaper:reaper_model/avarice_scythe_evo', contexts)
        graph = link.load(self.assets['assets/minecraft/items/diamond_hoe.json'])['model']
        self.assertEqual(next(r for r in graph['entries'] if r['threshold']==3)['model'], {'type':'minecraft:model','model':'minecraft:item/diamond_hoe'})
        self.assertFalse(any('avarice_evo2' in p for p in contexts))

    def test_artifact_index_hashes_no_manifest_mapping_or_runtime_success_claim(self):
        raw = link.paths_for(self.output)['index'].read_bytes()
        self.assertEqual(link.digest(raw), self.report['binding_index']['sha256'])
        self.assertEqual(link.load(gzip.decompress(raw)), link.compact_index(self.ledger))
        self.assertEqual(set(self.files)-{'stage.json'}, set(self.ledger['artifacts_excluding_this_ledger']))
        for path, info in self.ledger['artifacts_excluding_this_ledger'].items():
            self.assertEqual(info, {'bytes':len(self.files[path]),'sha256':link.digest(self.files[path])})
        self.assertFalse(any(p.endswith('manifest.json') or '/mappings/' in p for p in self.files))
        for field, value in self.report['release_gate'].items():
            if field!='remaining': self.assertIs(value, False, field)

    def test_failed_publication_rolls_back_only_new_files(self):
        out = self.folder/'atomic/stage.attachable-stage.tar.gz'; real=link.tx.publish_new; calls=[]
        def publish(source, dest):
            calls.append(dest)
            if len(calls)==2: dest.write_bytes(b'concurrent owner file')
            return real(source,dest)
        def compile_small(assets, artifacts):
            artifacts.write('test-only.txt',b'test');return deepcopy(self.report), {'test_only':True}
        with patch.object(link,'compile_stage',side_effect=compile_small), patch.object(link,'compact_index',return_value={'test_only':True}), patch.object(link.tx,'publish_new',side_effect=publish):
            with self.assertRaises(FileExistsError): link.build_stage(out,self.source)
        self.assertFalse(out.exists());self.assertFalse(link.paths_for(out)['index'].exists())
        self.assertEqual(link.paths_for(out)['report'].read_bytes(),b'concurrent owner file')

    def test_concurrent_source_change_refused_before_any_output(self):
        source=self.folder/'mutable.zip';shutil.copyfile(self.source,source);out=self.folder/'mutated/stage.attachable-stage.tar.gz'
        def mutate(assets, artifacts): source.write_bytes(b'changed');return deepcopy(self.report),{'test_only':True}
        with patch.object(link,'compile_stage',side_effect=mutate),self.assertRaisesRegex(ValueError,'Source changed'):link.build_stage(out,source)
        self.assertTrue(all(not p.exists() for p in link.paths_for(out).values()))


if __name__ == '__main__':
    unittest.main()
