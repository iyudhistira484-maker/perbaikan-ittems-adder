#!/usr/bin/env python3
"""First native Bedrock geometry stage for the exact TEST5 source.

Converts reachable authored cuboids to format-1.21.0 geometry documents. This
is an INTERNAL geometry bundle, not a usable resource pack. It has no attachable,
controller, textures, inventory renderer or Geyser registration. Generated item
layers and empty/special bases remain explicit pending work, never fake meshes.

Faces are split by sprite/tint/material/shading so a later render controller
cannot accidentally bind a multi-texture model to just its first PNG. Source
UV rotations, signed sizes, pivots and material intent survive a CPU round-trip
check. That check is not a native Bedrock/GPU test. No .mcpack is emitted.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import gzip
import itertools
import math
from pathlib import Path
import sys
import tempfile
import zipfile

import audit_atlas_ownership_1_21_11 as common
from audit_client_1_21_11 import read_pack
from audit_pack_performance_1_21_11 import graph_nodes
import bedrock_target as target
from bedrock_target import digest, encode
import client_bake_fix_26_3 as bake
import client_pack_26_3 as java
from hotfix_client_shaders import MAX_ZIP, publish_new, sha_file
import repair_client_armor as armor
from recover_client_1_21_11 import load, location, resource

FORMAT = "1.21.0"
STAGE = "NATIVE_GEOMETRY_STAGE_ONLY_FULL_PORT_BLOCKED"
AXES = {"x": 0, "y": 1, "z": 2}
MODEL_FIELDS = {"parent", "elements", "textures", "display", "gui_light", "ambientocclusion",
                "credit", "texture_size", "__comment", "format_version", "groups", "overrides"}
ELEMENT_FIELDS = {"from", "to", "rotation", "faces", "name", "color", "shade", "__comment"}
FACE_FIELDS = {"uv", "texture", "rotation", "cullface", "tintindex"}


def numeric_vector(value, size):
    if not isinstance(value, list) or len(value) != size:
        raise ValueError("Expected a numeric vector of length " + str(size))
    if any(type(n) not in (int, float) or not math.isfinite(n) for n in value):
        raise ValueError("Vectors must contain finite numbers, not booleans")
    return [java.f32(n) for n in value]


def rotation_values(element):
    rotation = element.get("rotation")
    if not rotation:
        return [0.0, 0.0, 0.0], [8.0, 8.0, 8.0]
    if not isinstance(rotation, dict):
        raise ValueError("Rotation must be an object")
    if type(rotation.get("rescale", False)) is not bool:
        raise ValueError("rescale must be boolean")
    if rotation.get("rescale", False):
        raise ValueError("Rescaled rotation needs its own geometry adapter; not approximated")
    pivot = numeric_vector(rotation["origin"], 3)
    if "axis" in rotation:
        if set(rotation) - {"axis", "angle", "origin", "rescale"} or rotation["axis"] not in AXES:
            raise ValueError("Unsupported axis-angle rotation")
        angles = [0.0, 0.0, 0.0]
        angles[AXES[rotation["axis"]]] = numeric_vector([rotation["angle"]], 1)[0]
    else:
        if set(rotation) - {"x", "y", "z", "origin", "rescale"}:
            raise ValueError("Unknown XYZ rotation fields")
        angles = numeric_vector([rotation.get(axis, 0) for axis in AXES], 3)
        # The source's one XYZ case has only Z=-90. Multi-axis Euler ordering
        # has not been proven against Java's bake path; fail rather than guess.
        if sum(n != 0 for n in angles) > 1:
            raise ValueError("Multi-axis Euler rotation needs a verified rotation-order adapter")
    return angles, pivot


def cube_transform(element):
    """Model coordinates: x_b=8-x_j, y_b=y_j, z_b=z_j-8.

    X/Y rotation signs follow the Bedrock model-coordinate convention; Z keeps
    its sign. Signed sizes are retained, not abs/clamped or silently reflected.
    A later native-client test must cover the source's reversed-axis cuboids.
    """
    start, end = numeric_vector(element["from"], 3), numeric_vector(element["to"], 3)
    angles, pivot = rotation_values(element)
    return {"origin": [8.0 - end[0], start[1], start[2] - 8.0],
            "size": [b - a for a, b in zip(start, end)],
            "pivot": [8.0 - pivot[0], pivot[1], pivot[2] - 8.0],
            "rotation": [-angles[0], -angles[1], angles[2]]}


def face_uv(direction, uv, rotation=0):
    if direction not in common.AXES or type(rotation) is not int or rotation not in {0, 90, 180, 270}:
        raise ValueError("Unsupported face direction/UV rotation")
    u0, v0, u1, v1 = numeric_vector(uv, 4)
    if direction in {"up", "down"}:
        origin, size = [u1, v1], [u0 - u1, v0 - v1]
    else:
        origin, size = [u0, v0], [u1 - u0, v1 - v0]
    return {"uv": origin, "uv_size": size, "uv_rotation": rotation}


def decode_cube(cube):
    """Audit-only inverse convention, not a Bedrock renderer."""
    x, y, z = cube["origin"]
    sx, sy, sz = cube["size"]
    px, py, pz = cube["pivot"]
    rx, ry, rz = cube["rotation"]
    return {"from": [8.0 - x - sx, y, z + 8.0],
            "to": [8.0 - x, y + sy, z + 8.0 + sz],
            "pivot": [8.0 - px, py, pz + 8.0], "rotation": [-rx, -ry, rz]}


def decode_face(direction, value):
    u, v = value["uv"]
    du, dv = value["uv_size"]
    rectangle = [u + du, v + dv, u, v] if direction in {"up", "down"} else [u, v, u + du, v + dv]
    return rectangle, value["uv_rotation"]


def assert_vector_same(left, right):
    if len(left) != len(right):
        raise ValueError("Round-trip vector length differs")
    if any(type(n) not in (int, float) or not math.isfinite(n) for n in list(left) + list(right)):
        raise ValueError("Nonfinite/nonnumeric round-trip value")
    error = max((abs(a - b) for a, b in zip(left, right)), default=0)
    if error > 1e-6:
        raise ValueError(f"Geometry/UV round-trip error: {error}")
    return error


def bounds_for(cubes):
    """Conservative pivot spheres enclose every rotated corner without guessing
    the native Euler order. Bounds are in blocks, model coordinates in sixteenths.
    They prevent obviously too-small hardcoded bounds, not measured GPU culling.
    """
    lower, upper = [math.inf] * 3, [-math.inf] * 3
    for cube in cubes:
        origin, size, pivot = cube["origin"], cube["size"], cube["pivot"]
        corners = list(itertools.product(*[(o, o + s) for o, s in zip(origin, size)]))
        if any(cube["rotation"]):
            radius = max(math.dist(corner, pivot) for corner in corners)
            low, high = [p - radius for p in pivot], [p + radius for p in pivot]
        else:
            low, high = [min(c[i] for c in corners) for i in range(3)], [max(c[i] for c in corners) for i in range(3)]
        lower = [min(a, b) for a, b in zip(lower, low)]
        upper = [max(a, b) for a, b in zip(upper, high)]
    if not cubes:
        raise ValueError("No cubes for geometry bounds")
    return {"visible_bounds_width": max(upper[0] - lower[0], upper[2] - lower[2]) / 16.0 + 0.25,
            "visible_bounds_height": (upper[1] - lower[1]) / 16.0 + 0.25,
            "visible_bounds_offset": [(a + b) / 32.0 for a, b in zip(lower, upper)]}


def group_key(material, face, element):
    tint = face.get("tintindex", -1)
    if type(tint) is not int or tint < -1 or type(element.get("shade", True)) is not bool:
        raise ValueError("Invalid tint/shade data")
    return (material["sprite"], tint, material["force_translucent"], element.get("shade", True))


def effective_settings(root, documents, trail=()):
    if root in trail or len(trail) > 64:
        raise ValueError("Cyclic/deep settings inheritance")
    if root == "minecraft:builtin/generated":
        return {"display": {}, "gui_light": "front", "ambientocclusion": True}
    document = documents[resource(root, "models", ".json")]
    if set(document) - MODEL_FIELDS:
        raise ValueError("Unknown model loader/fields")
    result = effective_settings(location(document["parent"]), documents, trail + (root,)) if document.get("parent") else {"display": {}, "gui_light": "side", "ambientocclusion": True}
    result = deepcopy(result)
    result["display"].update(deepcopy(document.get("display", {})))
    for field in ("gui_light", "ambientocclusion"):
        if field in document:
            result[field] = deepcopy(document[field])
    return result


def convert_model(root, resolver):
    root = location(root)
    geometry = resolver.resolve(root)
    settings = effective_settings(root, resolver.documents)
    base = {"model": root, "source_geometry_owner": geometry.owner, "effective_settings": settings,
            "generated_layer_item": geometry.generated, "not_a_complete_item_conversion": True}
    if geometry.generated:
        return {**base, "status": "PENDING_GENERATED_LAYER_EXTRUSION_AND_GUI_ADAPTER",
                "texture_slots": deepcopy(geometry.textures), "bedrock_document": None, "parts": [], "faces": []}
    groups, witnesses, degenerate = {}, [], []
    for index, element in enumerate(geometry.elements):
        if set(element) - ELEMENT_FIELDS:
            raise ValueError("Unknown element fields")
        cube = cube_transform(element)
        visible = dict(bake.visible_faces(element))
        for direction, face in element["faces"].items():
            if set(face) - FACE_FIELDS:
                raise ValueError("Unknown face fields")
            if "cullface" in face and face["cullface"] not in common.AXES:
                raise ValueError("Unknown cullface direction")
            if direction not in visible:
                # Java's pinned bake path discards these zero-area side faces.
                # Keep the original declaration in the ledger; don't resolve a
                # missing texture on a face Java does not render (portal repair).
                degenerate.append({"element": index, "direction": direction, "source_face": deepcopy(face),
                                   "reason": "Not emitted by Java visible_faces for this zero-size axis"})
                continue
            material = bake.material_slot(face["texture"], geometry.textures)
            key = group_key(material, face, element)
            uv = bake.face_uv(element, direction, face)
            target_uv = face_uv(direction, uv, face.get("rotation", 0))
            group = groups.setdefault(key, {})
            output_cube = group.setdefault(index, {**deepcopy(cube), "uv": {}})
            output_cube["uv"][direction] = target_uv
            witnesses.append({"element": index, "direction": direction, "group": list(key),
                              "source_material": deepcopy(material), "source_shade": element.get("shade", True),
                              "source_uv": uv, "source_face": deepcopy(face), "bedrock_uv": target_uv,
                              "source_from": numeric_vector(element["from"], 3), "source_to": numeric_vector(element["to"], 3),
                              "source_rotation": rotation_values(element)[0], "source_pivot": rotation_values(element)[1]})
    if not witnesses:
        return {**base, "status": "PENDING_EMPTY_OR_SPECIAL_BASE_CONTEXT_REVIEW", "bedrock_document": None,
                "parts": [], "faces": [], "java_degenerate_face_declarations": degenerate}
    geometries, parts, cube_by_witness = [], [], {}
    name = digest(root.encode())[:32]
    for group_index, key in enumerate(sorted(groups)):
        indices = sorted(groups[key])
        cubes = [groups[key][i] for i in indices]
        identifier = f"geometry.ia_port_{name}_{group_index}"
        for cube_index, index in enumerate(indices):
            cube_by_witness[(key, index)] = (len(geometries), cube_index)
        geometries.append({"description": {"identifier": identifier, "texture_width": 16, "texture_height": 16,
                                            **bounds_for(cubes)},
                           "bones": [{"name": "root", "pivot": [0, 8, 0], "cubes": cubes}]})
        parts.append({"geometry": identifier, "sprite": key[0], "tintindex": key[1],
                      "force_translucent": key[2], "shade": key[3], "source_element_indices": indices,
                      "render_controller_and_texture_binding_complete": False})
    for row in witnesses:
        part, cube_index = cube_by_witness[(tuple(row.pop("group")), row["element"])]
        row.update(part_index=part, cube_index=cube_index)
    result = {**base, "status": "CONVERTED_AUTHORED_GEOMETRY_ONLY", "parts": parts, "faces": witnesses,
              "bedrock_document": {"format_version": FORMAT, "minecraft:geometry": geometries},
              "java_degenerate_face_declarations": degenerate,
              "native_client_validation_flags": {
                  "signed_cube_sizes": any(any(n < 0 for n in c["size"]) for g in geometries for c in g["bones"][0]["cubes"]),
                  "uv_outside_source_sprite": any(any(n < 0 or n > 16 for n in row["source_uv"]) for row in witnesses),
                  "multi_texture_or_material": len(parts) > 1,
                  "shader_tints_or_materials_not_yet_implemented": True}}
    result["cpu_roundtrip"] = audit_model(result)
    return result


def audit_model(result):
    document = result["bedrock_document"]
    if document["format_version"] != FORMAT or len(document["minecraft:geometry"]) != len(result["parts"]):
        raise ValueError("Geometry format/part count differs")
    for geometry in document["minecraft:geometry"]:
        desc = geometry["description"]
        bones = geometry["bones"]
        if (desc["texture_width"] != 16 or desc["texture_height"] != 16 or len(bones) != 1
                or set(bones[0]) != {"name", "pivot", "cubes"} or bones[0]["name"] != "root"
                or bones[0]["pivot"] != [0, 8, 0]):
            raise ValueError("Unexpected geometry texture basis/bone transform")
        for cube in bones[0]["cubes"]:
            if set(cube) != {"origin", "size", "pivot", "rotation", "uv"}:
                raise ValueError("Unexpected cube geometry modifiers")
            for value in cube["uv"].values():
                if set(value) != {"uv", "uv_size", "uv_rotation"}:
                    raise ValueError("Unexpected UV modifiers")
    seen, error = set(), 0.0
    for row in result["faces"]:
        gi, ci, direction = row["part_index"], row["cube_index"], row["direction"]
        key = (gi, ci, direction)
        if key in seen:
            raise ValueError("Duplicate face witness")
        seen.add(key)
        geometry = document["minecraft:geometry"][gi]
        if geometry["description"]["identifier"] != result["parts"][gi]["geometry"]:
            raise ValueError("Geometry identifier does not match binding plan")
        cube = geometry["bones"][0]["cubes"][ci]
        decoded = decode_cube(cube)
        for name, expected in (("from", row["source_from"]), ("to", row["source_to"]), ("rotation", row["source_rotation"]), ("pivot", row["source_pivot"])):
            error = max(error, assert_vector_same(decoded[name], expected))
        uv, rotation = decode_face(direction, cube["uv"][direction])
        error = max(error, assert_vector_same(uv, row["source_uv"]))
        if rotation != row["source_face"].get("rotation", 0):
            raise ValueError("UV rotation differs")
        if cube["uv"][direction] != row["bedrock_uv"]:
            raise ValueError("UV witness differs")
        part = result["parts"][gi]
        if part["tintindex"] != row["source_face"].get("tintindex", -1):
            raise ValueError("Tint binding lost")
        if (part["sprite"] != row["source_material"]["sprite"]
                or part["force_translucent"] != row["source_material"]["force_translucent"]
                or part["shade"] != row["source_shade"]):
            raise ValueError("Sprite/material/shading binding plan differs from source")
    actual = {(gi, ci, face) for gi, geo in enumerate(document["minecraft:geometry"])
              for ci, cube in enumerate(geo["bones"][0]["cubes"]) for face in cube["uv"]}
    if seen != actual:
        raise ValueError("Extra or missing target faces")
    return {"faces_checked": len(seen), "maximum_numeric_roundtrip_error": error,
            "native_bedrock_renderer_executed": False, "texture_binding_or_gpu_uv_sampling_verified": False}


def source_roots(assets, resolver):
    roots, graph_paths, graph_counts = set(), [], Counter()
    for path, body in sorted(assets.items()):
        if not common.ITEM_PATH.fullmatch(path):
            continue
        graph_paths.append(path)
        doc = load(body)["model"]
        if location(doc["type"]) == "minecraft:range_dispatch" and location(doc["property"]) == "minecraft:custom_model_data":
            graph_counts["cmd_ranges"] += len(doc["entries"])
        for node in graph_nodes(doc):
            kind = location(node["type"])
            graph_counts[kind] += 1
            if kind == "minecraft:model":
                roots.add(location(node["model"]))
            elif kind == "minecraft:special":
                roots.add(location(node["base"]))
    reached = set()
    def visit(ref, trail=()):
        if ref in trail or len(trail) > 64:
            raise ValueError("Cyclic/deep source roots")
        if ref == "minecraft:builtin/generated" or ref in reached:
            return
        reached.add(ref)
        path = resource(ref, "models", ".json")
        if path not in resolver.documents:
            raise ValueError("Unresolved active source model: " + path)
        if resolver.documents[path].get("parent"):
            visit(location(resolver.documents[path]["parent"]), trail + (ref,))
    for root in sorted(roots):
        visit(root)
    return {"pack_models": sorted(r for r in reached if resource(r, "models", ".json") in assets),
            "vanilla_reference_models": sorted(r for r in reached if resource(r, "models", ".json") not in assets),
            "graph_paths": graph_paths, "graph_counts": dict(sorted(graph_counts.items()))}


def compile_stage(assets, reference=None):
    profile = target.read_profile()
    compatibility = target.verify_target()
    reference = reference or java.load_reference()
    resolver = bake.GeometryResolver(assets, reference["vanilla"])
    roots = source_roots(assets, resolver)
    source_hashes = {p: digest(b) for p, b in sorted(assets.items())}
    models, failures = [], []
    for root in roots["pack_models"]:
        try:
            result = convert_model(root, resolver)
            result["source_model_sha256"] = source_hashes[resource(root, "models", ".json")]
            models.append(result)
        except (ValueError, KeyError, TypeError) as exc:
            failures.append({"model": root, "reason": str(exc), "target_output_emitted": False})
    completed = [m for m in models if m["bedrock_document"] is not None]
    identifiers = [part["geometry"] for model in completed for part in model["parts"]]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("Geometry identifier collision")
    if source_hashes != {p: digest(b) for p, b in sorted(assets.items())}:
        raise ValueError("Source bytes changed during conversion")
    statuses = Counter(m["status"] for m in models)
    summary = {"source_payloads": len(assets), "item_graphs": len(roots["graph_paths"]),
               "cmd_ranges": roots["graph_counts"]["cmd_ranges"], "reached_pack_models": len(roots["pack_models"]),
               "converted_authored_geometry_models": len(completed), "material_geometry_parts": len(identifiers),
               "visible_source_faces_converted_and_roundtrip_checked": sum(m["cpu_roundtrip"]["faces_checked"] for m in completed),
               "source_degenerate_face_declarations_not_rendered_by_java": sum(len(m.get("java_degenerate_face_declarations", [])) for m in models),
               "nonzero_uv_rotations_converted": sum(r["source_face"].get("rotation", 0) != 0 for m in completed for r in m["faces"]),
               "tinted_faces_preserved_in_binding_plan": sum(r["source_face"].get("tintindex", -1) >= 0 for m in completed for r in m["faces"]),
               "models_with_signed_sizes_needing_native_test": sum(m["native_client_validation_flags"]["signed_cube_sizes"] for m in completed),
               "models_with_outside_sprite_uv_needing_review": sum(m["native_client_validation_flags"]["uv_outside_source_sprite"] for m in completed),
               "model_statuses": dict(sorted(statuses.items())), "model_conversion_failures": len(failures),
               "maximum_cpu_roundtrip_error": max((m["cpu_roundtrip"]["maximum_numeric_roundtrip_error"] for m in completed), default=0)}
    gate = {"full_conversion_complete": False, "mcpack_created": False, "geyser_mapping_created": False,
            "bedrock_client_tested": False, "source_images_resampled": False, "source_files_modified": False,
            "remaining": ["generated-layer item extrusion and GUI icons", "empty/special renderer contexts and vanilla reference models",
                          "texture/frame/interpolation bindings and native render controllers", "display transforms, attachables, equipment and tint/material rendering",
                          "all CMD/state/fallback Geyser registrations", "font/UI, sound and plugin effect integration", "native Bedrock/Geyser validation"]}
    report = {"schema": 1, "result": STAGE, "source": profile["source"], "target_compatibility": compatibility,
              "summary": summary, "release_gate": gate, "conversion_failures": failures,
              "pending_models": [{"model": m["model"], "status": m["status"]} for m in models if m["bedrock_document"] is None],
              "limits": ["This is actual authored-cuboid conversion code, but ONLY a geometry stage. No pack or working item mapping is claimed.",
                         "The CPU inverse-convention audit checks numeric UV/shape preservation, not Bedrock schema loading, pixel sampling, shading, animation, tint or runtime rendering.",
                         "Material splitting does not itself implement a material, texture or render controller. All parts must be bound before an item can be released.",
                         "Source reversed-axis sizes and out-of-sprite UVs are retained explicitly, not clamped, flattened, hidden or certified in a native client.",
                         "Unreached and generated assets are not deleted, replaced with vanilla, or counted as converted. The original Java pack remains unchanged."]}
    bundle = {"schema": 1, "result": STAGE, "source": profile["source"], "summary": summary, "release_gate": gate,
              "source_roots": roots, "models": models, "conversion_failures": failures,
              "source_payload_sha256": source_hashes}
    return report, bundle


def model_index(bundle):
    """Compact durable evidence; the larger geometry bundle is reproducible scratch."""
    return {"schema": 1, "result": STAGE, "source": bundle["source"], "summary": bundle["summary"],
            "release_gate": bundle["release_gate"], "conversion_failures": bundle["conversion_failures"],
            "models": [{"model": m["model"], "status": m["status"],
                        "source_model_sha256": m["source_model_sha256"],
                        "native_geometry_document_sha256": digest(encode(m["bedrock_document"])) if m["bedrock_document"] else None,
                        "material_parts": m["parts"], "visible_faces": len(m["faces"]),
                        "degenerate_source_face_declarations": len(m.get("java_degenerate_face_declarations", [])),
                        "native_client_validation_flags": m.get("native_client_validation_flags", {}),
                        "effective_settings_sha256": digest(encode(m["effective_settings"]))} for m in bundle["models"]]}


def paths_for(output):
    output = Path(output)
    if not output.name.endswith(".json.gz"):
        raise ValueError("Internal geometry output must be .json.gz, never .mcpack/.zip")
    return {"bundle": output, "report": output.with_name(output.name[:-8] + ".report.json"),
            "index": output.with_name(output.name[:-8] + ".model-index.json.gz")}


def build_stage(output, source=None):
    profile = target.read_profile()
    paths = paths_for(output)
    if any(p.exists() or p.is_symlink() for p in paths.values()):
        raise ValueError("Output/sidecar already exists; refusing overwrite")
    original = Path(source) if source is not None else java.INPUT
    if not original.is_file() or original.is_symlink() or original.stat().st_size > MAX_ZIP:
        raise ValueError("Expected a bounded regular source")
    identity = sha_file(original)
    if identity["sha256"] != (profile["source"]["sha256"] if source is not None else java.INPUT_SHA256):
        raise ValueError("Only exact TEST5 or offline reconstruction from retained v2 is accepted")
    paths["bundle"].parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".bedrock-geometry-", dir=paths["bundle"].parent) as temp:
        temp = Path(temp)
        input_path = original
        if source is None:
            input_path = temp / "source" / profile["source"]["filename"]
            armor.build_pack(input_path, "26.3")
        if sha_file(input_path)["sha256"] != profile["source"]["sha256"] or input_path.stat().st_size != profile["source"]["bytes"]:
            raise ValueError("Reconstructed TEST5 identity differs")
        report, bundle = compile_stage(read_pack(input_path))
        if sha_file(original) != identity or sha_file(input_path)["sha256"] != profile["source"]["sha256"]:
            raise ValueError("Source changed during geometry stage")
        packed = gzip.compress(encode(bundle), mtime=0)
        index = gzip.compress(encode(model_index(bundle)), mtime=0)
        report["internal_bundle"] = {"file": paths["bundle"].name, "bytes": len(packed), "sha256": digest(packed),
                                     "kind": "internal_geometry_stage_not_a_resource_pack", "reproducible_scratch_not_vendored": True}
        report["model_index"] = {"file": paths["index"].name, "bytes": len(index), "sha256": digest(index)}
        staged = {key: temp / path.name for key, path in paths.items()}
        staged["bundle"].write_bytes(packed)
        staged["index"].write_bytes(index)
        staged["report"].write_bytes(encode(report))
        published = []
        try:
            for key, path in paths.items():
                publish_new(staged[key], path)
                published.append(path)
        except BaseException:
            for path in published:
                path.unlink(missing_ok=True)
            raise
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = build_stage(args.output, args.input)
        print(encode({k: report[k] for k in ("result", "summary", "release_gate")}).decode(), end="")
        return 2  # Stage completed; full port is still explicitly blocked.
    except (OSError, ValueError, TypeError, KeyError, IndexError, OverflowError, RecursionError, zipfile.BadZipFile) as exc:
        print(f"Bedrock geometry stage refused/incomplete: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
