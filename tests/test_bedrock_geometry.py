import contextlib
from copy import deepcopy
import gzip
import io
import json
import math
from pathlib import Path
import shutil
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import bedrock_geometry as geo
import bedrock_target as target
from audit_client_1_21_11 import read_pack


def element(**fields):
    return {"from": [0, 0, 0], "to": [16, 16, 16],
            "faces": {"north": {"texture": "#a", "uv": [0, 0, 16, 16]}}, **fields}


def convert(elements, textures=None, **fields):
    doc = {"textures": textures or {"a": "demo:art"}, "elements": elements, **fields}
    resolver = geo.bake.GeometryResolver({"assets/demo/models/test.json": geo.encode(doc)}, {})
    return geo.convert_model("demo:test", resolver)


class TargetTests(unittest.TestCase):
    def test_owner_versions_recorded_without_reasking_family(self):
        p = target.read_profile()
        self.assertEqual(p["owner_reported"]["bedrock_client_version"], "26.66")
        self.assertEqual(p["owner_reported"]["geyser_distribution"], "Geyser-Spigot")
        self.assertEqual(p["owner_reported"]["geyser_version_label"], "2.12.1-SNAPSHOT")
        self.assertIsNone(p["owner_reported"]["geyser_build_number_or_commit"])
        self.assertIsNone(p["owner_reported"]["device_and_graphics_mode"])
        self.assertFalse(p["reference_target"]["device_information_required_for_this_geometry_stage"])
        self.assertFalse(p["constraints"]["live_installation_authorized"])

    def test_exact_version_explicitly_registered_in_pinned_source(self):
        r = target.verify_target()
        self.assertEqual(r["bedrock_version_explicitly_registered"], "26.66")
        self.assertEqual(r["codec_class"], "Bedrock_v2225")
        self.assertEqual(r["reviewed_source_version_label"], "2.12.1-SNAPSHOT")
        self.assertEqual(r["sample_min_engine_version"], [1, 26, 60])
        self.assertFalse(r["installed_jar_identity_verified"])
        self.assertFalse(r["client_login_tested"])
        self.assertFalse(r["full_conversion_complete"])

    def test_protocol_parser_not_substring_match_or_interval_guess(self):
        text = 'register(Bedrock_v42.CODEC, "26.60", "26.66"); // "26.67"\n/* register(Bedrock_v1.CODEC, "26.69"); */'
        versions = target.protocol_versions(text)
        self.assertEqual(versions, {"26.60": "Bedrock_v42", "26.66": "Bedrock_v42"})
        self.assertNotIn("26.61", versions)
        self.assertNotIn("26.67", versions)
        with self.assertRaises(ValueError):
            target.protocol_versions('/* register(Bedrock_v1.CODEC, "26.66"); */')

    def test_reference_body_hashes_and_license_verified_offline(self):
        with patch.object(socket, "socket", side_effect=AssertionError("network")):
            manifest, bodies = target.references()
        self.assertIn(target.GEYSER + "LICENSE", bodies)
        self.assertEqual(len(bodies), sum(r["body_bundled"] for r in manifest["files"]))
        self.assertFalse(any(key.startswith("Mojang/") for key in bodies))
        self.assertEqual(manifest["bedrock_format_facts"]["uv_rotation_degrees"], [0, 90, 180, 270])

    def test_tampered_profile_and_bundle_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            for name in ("target.json", "references.json", "target-references.json.gz"):
                shutil.copyfile(target.PROFILE / name, temp / name)
            p = temp / "target.json"; p.write_bytes(p.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "Owner target changed"):
                target.read_profile(temp)
            b = temp / "target-references.json.gz"; b.write_bytes(b.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "bundle identity"):
                target.references(temp)

    def test_same_snapshot_label_never_certifies_installed_binary(self):
        profile = target.read_profile()
        profile["owner_reported"]["geyser_build_number_or_commit"] = "owner-reported-unknown-build"
        with patch.object(target, "read_profile", return_value=profile):
            self.assertFalse(target.verify_target()["installed_jar_identity_verified"])

    def test_unregistered_client_and_other_version_label_refused(self):
        for field, value in (("bedrock_client_version", "26.660"), ("geyser_version_label", "2.12.2-SNAPSHOT")):
            profile = target.read_profile(); profile["owner_reported"][field] = value
            with self.subTest(field=field), patch.object(target, "read_profile", return_value=profile), self.assertRaises(ValueError):
                target.verify_target()


class GeometryUnitTests(unittest.TestCase):
    def test_simple_cube_has_expected_native_coordinates(self):
        r = convert([element()]); c = r["bedrock_document"]["minecraft:geometry"][0]["bones"][0]["cubes"][0]
        self.assertEqual(c["origin"], [-8, 0, -8])
        self.assertEqual(c["size"], [16, 16, 16])
        self.assertEqual(c["pivot"], [0, 8, 0])
        self.assertEqual(c["uv"]["north"], {"uv": [0, 0], "uv_size": [16, 16], "uv_rotation": 0})
        self.assertEqual(r["cpu_roundtrip"]["maximum_numeric_roundtrip_error"], 0)

    def test_each_rotation_axis_and_pivot_roundtrips(self):
        for axis, vector in (("x", [-22.5, 0, 0]), ("y", [0, -22.5, 0]), ("z", [0, 0, 22.5])):
            e = element(rotation={"axis": axis, "angle": 22.5, "origin": [4, 6, 12]})
            r = convert([e]); c = r["bedrock_document"]["minecraft:geometry"][0]["bones"][0]["cubes"][0]
            self.assertEqual(c["rotation"], vector)
            self.assertEqual(c["pivot"], [4, 6, 4])
            self.assertEqual(geo.decode_cube(c)["pivot"], [4, 6, 12])

    def test_source_single_axis_xyz_is_supported_but_unknown_order_is_not(self):
        r = convert([element(rotation={"x": 0, "y": 0, "z": -90, "origin": [7.75, 7.75, 8]})])
        self.assertEqual(r["faces"][0]["source_rotation"], [0, 0, -90])
        with self.assertRaisesRegex(ValueError, "Multi-axis"):
            convert([element(rotation={"x": 10, "y": 20, "origin": [8, 8, 8]})])

    def test_rescale_never_silently_ignored(self):
        for value in (True, "false"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                convert([element(rotation={"axis": "x", "angle": 45, "origin": [8, 8, 8], "rescale": value})])

    def test_signed_size_retained_instead_of_abs_or_clamp(self):
        e = element(**{"from": [10, 0, 4], "to": [2, 8, 4]})
        r = convert([e]); c = r["bedrock_document"]["minecraft:geometry"][0]["bones"][0]["cubes"][0]
        self.assertEqual(c["size"], [-8, 8, 0])
        self.assertEqual(geo.decode_cube(c)["from"], [10, 0, 4])
        self.assertTrue(r["native_client_validation_flags"]["signed_cube_sizes"])

    def test_uv_rotation_is_kept_for_all_six_directions(self):
        for direction in geo.common.AXES:
            for rotation in (0, 90, 180, 270):
                with self.subTest(direction=direction, rotation=rotation):
                    out = geo.face_uv(direction, [2, 3, 7, 11], rotation)
                    self.assertEqual(geo.decode_face(direction, out), ([2, 3, 7, 11], rotation))
                    self.assertEqual(out["uv"], [7, 11] if direction in {"up", "down"} else [2, 3])
                    self.assertEqual(out["uv_size"], [-5, -8] if direction in {"up", "down"} else [5, 8])

    def test_outside_sprite_uv_explicitly_flagged_not_repaired_by_guess(self):
        r = convert([element(faces={"north": {"texture": "#a", "uv": [-1, 0, 17, 16], "rotation": 90}})])
        self.assertEqual(r["faces"][0]["source_uv"], [-1, 0, 17, 16])
        self.assertEqual(r["faces"][0]["bedrock_uv"]["uv"], [-1, 0])
        self.assertTrue(r["native_client_validation_flags"]["uv_outside_source_sprite"])

    def test_texture_tint_and_material_splitting_does_not_flatten_faces(self):
        faces = {"north": {"texture": "#a", "uv": [0, 0, 16, 16]},
                 "south": {"texture": "#b", "uv": [0, 0, 16, 16], "tintindex": 0},
                 "up": {"texture": "#c", "uv": [0, 0, 16, 16]}}
        textures = {"a": "demo:one", "b": "demo:two", "c": {"sprite": "demo:one", "force_translucent": True}}
        r = convert([element(faces=faces)], textures)
        self.assertEqual(len(r["parts"]), 3)
        self.assertEqual(len(r["faces"]), 3)
        self.assertEqual(sum(p["force_translucent"] for p in r["parts"]), 1)
        self.assertEqual({p["sprite"] for p in r["parts"]}, {"demo:one", "demo:two"})
        self.assertTrue(all(not p["render_controller_and_texture_binding_complete"] for p in r["parts"]))
        self.assertEqual(geo.audit_model(r)["faces_checked"], 3)

    def test_shade_false_is_separate_binding_intent_not_discarded(self):
        r = convert([element(), element(shade=False)])
        self.assertEqual({p["shade"] for p in r["parts"]}, {True, False})
        self.assertEqual(len(r["parts"]), 2)

    def test_degenerate_side_slots_are_not_resurrected(self):
        r = convert([element(**{"to": [16, 16, 0], "faces": {
            "north": {"texture": "#a", "uv": [0, 0, 16, 16]},
            "south": {"texture": "#a", "uv": [0, 0, 16, 16]},
            "east": {"texture": "#missing", "uv": [0, 0, 0, 0]}}})])
        self.assertEqual(len(r["faces"]), 2)
        self.assertEqual(len(r["java_degenerate_face_declarations"]), 1)
        self.assertEqual(r["java_degenerate_face_declarations"][0]["source_face"]["texture"], "#missing")
        with self.assertRaisesRegex(ValueError, "material slot"):
            convert([element(faces={"north": {"texture": "#missing", "uv": [0, 0, 16, 16]}})])

    def test_empty_and_generated_models_not_called_converted(self):
        empty = convert([])
        self.assertIsNone(empty["bedrock_document"])
        self.assertEqual(empty["status"], "PENDING_EMPTY_OR_SPECIAL_BASE_CONTEXT_REVIEW")
        resolver = geo.bake.GeometryResolver({"assets/demo/models/gen.json": geo.encode({"parent": "minecraft:builtin/generated", "textures": {"layer0": "demo:icon"}})}, {})
        gen = geo.convert_model("demo:gen", resolver)
        self.assertIsNone(gen["bedrock_document"])
        self.assertEqual(gen["status"], "PENDING_GENERATED_LAYER_EXTRUSION_AND_GUI_ADAPTER")
        self.assertEqual(gen["texture_slots"]["layer0"], "demo:icon")

    def test_inherited_elements_settings_and_texture_overrides(self):
        assets = {"assets/demo/models/base.json": geo.encode({"elements": [element()], "textures": {"a": "demo:base"}, "display": {"gui": {"scale": [2, 2, 2]}}}),
                  "assets/demo/models/child.json": geo.encode({"parent": "demo:base", "textures": {"a": "demo:child"}, "display": {"ground": {"scale": [0.5, 0.5, 0.5]}}})}
        original = deepcopy(assets)
        r = geo.convert_model("demo:child", geo.bake.GeometryResolver(assets, {}))
        self.assertEqual(r["parts"][0]["sprite"], "demo:child")
        self.assertEqual(r["source_geometry_owner"], "assets/demo/models/base.json")
        self.assertEqual(set(r["effective_settings"]["display"]), {"gui", "ground"})
        self.assertEqual(assets, original)

    def test_unknown_fields_and_invalid_numeric_data_fail_closed(self):
        with self.assertRaises(ValueError): convert([element(bogus=True)])
        with self.assertRaises(ValueError): convert([element()], loader="mystery")
        for value in (float("nan"), float("inf"), True, "0"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                convert([element(**{"from": [value, 0, 0]})])
        with self.assertRaises(ValueError): geo.face_uv("north", [0, 0, 16, 16], 45)

    def test_conservative_bounds_enclose_rotating_corners(self):
        c = geo.cube_transform(element(rotation={"axis": "z", "angle": 45, "origin": [32, 5, -7]}))
        bounds = geo.bounds_for([c]); center = bounds["visible_bounds_offset"]
        radius = max(math.dist(corner, c["pivot"]) for corner in geo.itertools.product(*[(a, a+b) for a,b in zip(c["origin"],c["size"])]))
        for axis in range(3):
            half = (bounds["visible_bounds_height"] if axis == 1 else bounds["visible_bounds_width"]) / 2
            for v in (c["pivot"][axis] - radius, c["pivot"][axis] + radius):
                self.assertLessEqual(abs(v/16-center[axis]), half)

    def test_auditor_rejects_numeric_shape_uv_rotation_tint_and_basis_tamper(self):
        original = convert([element(faces={"north": {"texture": "#a", "uv": [1, 2, 13, 14], "rotation": 90, "tintindex": 0}})])
        for change in ("origin", "uv", "rotation", "tint", "basis", "nan", "modifier", "extra_face", "sprite", "translucent", "shade"):
            r = deepcopy(original); g = r["bedrock_document"]["minecraft:geometry"][0]; c = g["bones"][0]["cubes"][0]
            if change == "origin": c["origin"][0] += 1
            elif change == "uv": c["uv"]["north"]["uv_size"][0] += 1
            elif change == "rotation": c["uv"]["north"]["uv_rotation"] = 0
            elif change == "tint": r["parts"][0]["tintindex"] = -1
            elif change == "basis": g["description"]["texture_height"] = 32
            elif change == "nan": c["origin"][0] = float("nan")
            elif change == "modifier": c["inflate"] = 2
            elif change == "extra_face": c["uv"]["south"] = deepcopy(c["uv"]["north"])
            elif change == "sprite": r["parts"][0]["sprite"] = "demo:wrong"
            elif change == "translucent": r["parts"][0]["force_translucent"] = True
            elif change == "shade": r["parts"][0]["shade"] = False
            with self.subTest(change=change), self.assertRaises(ValueError): geo.audit_model(r)

    def test_geometry_ids_include_full_model_path_not_just_basename(self):
        assets = {f"assets/{ns}/models/{path}/same.json": geo.encode({"textures": {"a": "demo:art"}, "elements": [element()]}) for ns,path in (("a","one"),("a","two"),("b","one"))}
        resolver=geo.bake.GeometryResolver(assets,{})
        ids=[geo.convert_model(f"{ns}:{path}/same",resolver)["parts"][0]["geometry"] for ns,path in (("a","one"),("a","two"),("b","one"))]
        self.assertEqual(len(set(ids)),3)


class GeometrySafetyTests(unittest.TestCase):
    def test_archive_or_mcpack_output_forbidden(self):
        for name in ("full.mcpack", "partial.zip", "out.json", "file.gz"):
            with self.subTest(name=name), self.assertRaises(ValueError): geo.paths_for(name)

    def test_existing_bundle_sidecar_or_symlink_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)/"geometry.json.gz"; side=geo.paths_for(out)["report"]
            side.write_bytes(b"owner data")
            with self.assertRaisesRegex(ValueError,"exists"): geo.build_stage(out)
            self.assertEqual(side.read_bytes(),b"owner data")
            side.unlink(); out.symlink_to(Path(temp)/"absent")
            with self.assertRaisesRegex(ValueError,"exists"): geo.build_stage(out)

    def test_wrong_source_refused_before_output(self):
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)/"wrong.zip"; source.write_bytes(b"not TEST5")
            output=Path(temp)/"stage.json.gz"
            with self.assertRaisesRegex(ValueError,"exact TEST5"): geo.build_stage(output,source)
            self.assertFalse(output.exists())

    def test_stage_exit_two_is_not_full_conversion_success(self):
        r={"result":geo.STAGE,"summary":{},"release_gate":{"full_conversion_complete":False}}
        with patch.object(geo,"build_stage",return_value=r),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(geo.main(["--output","x.json.gz"]),2)
        with patch.object(geo,"build_stage",side_effect=ValueError("bad")),contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(geo.main(["--output","x.json.gz"]),1)


class ActualGeometryStageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix="bedrock-geometry-tests-");cls.folder=Path(cls.temp.name)
        cls.input=cls.folder/"TEST5.zip";cls.output=cls.folder/"offline"/"geometry.json.gz";cls.explicit=cls.folder/"explicit"/"geometry.json.gz"
        real_build=geo.armor.build_pack
        def capture_source(output,version,source=None):
            result=real_build(output,version,source);shutil.copyfile(output,cls.input);return result
        with patch.object(socket,"socket",side_effect=AssertionError("Network in offline geometry build")),patch.object(geo.armor,"build_pack",side_effect=capture_source):
            cls.report=geo.build_stage(cls.output)
            cls.second=geo.build_stage(cls.explicit,cls.input)
        cls.bundle=geo.load(gzip.decompress(cls.output.read_bytes()));cls.models={m["model"]:m for m in cls.bundle["models"]}
        cls.assets=read_pack(cls.input)

    @classmethod
    def tearDownClass(cls): cls.temp.cleanup()

    def test_offline_source_reconstruction_and_explicit_input_are_identical(self):
        self.assertEqual(geo.sha_file(self.input)["sha256"],target.read_profile()["source"]["sha256"])
        self.assertEqual(self.output.read_bytes(),self.explicit.read_bytes())
        self.assertEqual(self.report,self.second)
        self.assertEqual(geo.digest(self.output.read_bytes()),self.report["internal_bundle"]["sha256"])
        self.assertEqual(geo.paths_for(self.output)["index"].read_bytes(),geo.paths_for(self.explicit)["index"].read_bytes())

    def test_compact_index_matches_real_geometry_not_claimed_item_registration(self):
        raw=geo.paths_for(self.output)["index"].read_bytes()
        self.assertEqual(geo.digest(raw),self.report["model_index"]["sha256"])
        index=geo.load(gzip.decompress(raw))
        self.assertEqual(len(index["models"]),2174)
        self.assertFalse(index["release_gate"]["geyser_mapping_created"])
        for row in index["models"]:
            model=self.models[row["model"]]
            expected=geo.digest(geo.encode(model["bedrock_document"])) if model["bedrock_document"] else None
            self.assertEqual(row["native_geometry_document_sha256"],expected)
            self.assertEqual(row["visible_faces"],len(model["faces"]))

    def test_all_reached_models_are_converted_or_explicitly_pending(self):
        s=self.report["summary"]
        self.assertEqual(s["reached_pack_models"],2174)
        self.assertEqual(s["converted_authored_geometry_models"],2118)
        self.assertEqual(s["material_geometry_parts"],2832)
        self.assertEqual(s["model_conversion_failures"],0)
        self.assertEqual(len(self.report["pending_models"]),56)
        self.assertEqual(sum(s["model_statuses"].values()),2174)
        self.assertEqual(s["item_graphs"],30)
        self.assertEqual(s["cmd_ranges"],2316)

    def test_visible_faces_uv_rotations_tints_and_degenerate_declarations(self):
        s=self.report["summary"]
        self.assertEqual(s["visible_source_faces_converted_and_roundtrip_checked"],66682)
        self.assertEqual(s["nonzero_uv_rotations_converted"],18420)
        self.assertEqual(s["tinted_faces_preserved_in_binding_plan"],18814)
        self.assertEqual(s["source_degenerate_face_declarations_not_rendered_by_java"],13190)
        self.assertEqual(s["maximum_cpu_roundtrip_error"],0.0)
        for m in self.models.values():
            if m["bedrock_document"] is not None:
                self.assertEqual(geo.audit_model(m),m["cpu_roundtrip"])

    def test_source_payload_hashes_geometry_and_png_bytes_not_changed(self):
        self.assertEqual({p:geo.digest(b) for p,b in self.assets.items()},self.bundle["source_payload_sha256"])
        self.assertEqual(len(self.bundle["source_payload_sha256"]),5678)
        self.assertEqual(sum(p.endswith('.png') for p in self.assets),2656)
        self.assertFalse(self.report["release_gate"]["source_images_resampled"])
        self.assertFalse(self.report["release_gate"]["source_files_modified"])

    def test_seven_restored_envy_portals_keep_all_42_visible_faces(self):
        portals=[self.models[f"minecraft:envy_evo_model/dimensional_portal_{i}"] for i in range(1,8)]
        self.assertEqual(sum(len(m["faces"]) for m in portals),42)
        self.assertEqual(sum(len(m["java_degenerate_face_declarations"]) for m in portals),84)
        self.assertTrue(all(m["status"]=="CONVERTED_AUTHORED_GEOMETRY_ONLY" for m in portals))

    def test_repaired_weapons_preserved_and_evo2_not_aliased(self):
        for name in ("doombringer_axe:doombringer_axe_model/doombringer_axe_ultimate","reaper:reaper_model/avarice_scythe_evo"):
            self.assertEqual(self.models[name]["status"],"CONVERTED_AUTHORED_GEOMETRY_ONLY")
        graph=geo.load(self.assets["assets/minecraft/items/diamond_hoe.json"])["model"]
        row=next(r for r in graph["entries"] if r["threshold"]==3)
        self.assertEqual(row["model"],{"type":"minecraft:model","model":"minecraft:item/diamond_hoe"})
        self.assertFalse(any('avarice_evo2' in name for name in self.models))

    def test_test2_material_flags_preserved_and_uv_risks_still_reported(self):
        names={name for name,m in self.models.items() if m.get("native_client_validation_flags",{}).get("uv_outside_source_sprite")}
        self.assertEqual(names,{"druid:druid_model/druid_staff","magiccosmetics:item/topeng/ajul","modelengine:fx_shadow_slash_3/body","modelengine:shark_muter_muter/head"})
        forced=sum(m["parts"][r["part_index"]]["force_translucent"] for m in self.models.values() if m["bedrock_document"] for r in m["faces"])
        self.assertEqual(forced,10)
        self.assertEqual(self.report["summary"]["models_with_signed_sizes_needing_native_test"],51)

    def test_no_runtime_pack_mapping_or_material_success_claim(self):
        gate=self.report["release_gate"]
        for field in ("full_conversion_complete","mcpack_created","geyser_mapping_created","bedrock_client_tested"):
            self.assertFalse(gate[field])
        self.assertFalse(list(self.folder.rglob('*.mcpack')))
        self.assertTrue(all(not p["render_controller_and_texture_binding_complete"] for m in self.models.values() for p in m["parts"]))
        self.assertEqual(self.report["target_compatibility"]["bedrock_version_explicitly_registered"],"26.66")

    def test_atomic_publication_failure_rolls_back_only_new_output(self):
        output=self.folder/"atomic"/"geometry.json.gz";real=geo.publish_new;calls=[]
        def fail_second(source,dest):
            calls.append(dest)
            if len(calls)==2:raise OSError("simulated publication failure")
            return real(source,dest)
        with patch.object(geo,"compile_stage",return_value=(deepcopy(self.report),{"test_only":True})), \
                patch.object(geo,"model_index",return_value={"test_only":True}), \
                patch.object(geo,"publish_new",side_effect=fail_second):
            with self.assertRaisesRegex(OSError,"simulated"):geo.build_stage(output,self.input)
        self.assertFalse(output.exists());self.assertFalse(geo.paths_for(output)["report"].exists())


if __name__ == "__main__":
    unittest.main()
