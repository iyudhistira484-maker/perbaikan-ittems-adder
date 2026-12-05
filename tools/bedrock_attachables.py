#!/usr/bin/env python3
"""Experimental material/display/attachable linker for the pinned TEST5 source.

Emits linked native geometry/controllers/animations/attachables ONLY for authored
contexts without unresolved dynamic tint, shade or geometry risks. It does not
replace pending models by white, fullbright or vanilla. All graph occurrences
remain in a coverage ledger. Source-local affine checks are NOT native camera,
slot anchoring, handedness, material/GPU or Geyser registration acceptance.
No .mcpack, live server changes, invented art or runtime success claims.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from functools import lru_cache
import gzip
import itertools
import math
from pathlib import Path
import sys
import tempfile
import zipfile

import bedrock_geometry as geo
import bedrock_textures as tx
from bedrock_target import digest, encode
from recover_client_1_21_11 import load, location, resource

STAGE = "EXPERIMENTAL_ATTACHABLE_LINK_STAGE_FULL_PORT_BLOCKED"
REFERENCES_SHA256 = "dc976af351c18d580db3575564b9c7ccf140b57e598d9d8d34d35e9593885286"
TEXTURE_INDEX = tx.target.ROOT / "reports/bedrock-texture-index.json.gz"
TEXTURE_INDEX_SHA256 = "886f35897de715f0aa7326d66126aa94e64d14f5cbc7cf3e2842962301c08112"
CONTEXTS = ("thirdperson_righthand", "thirdperson_lefthand", "firstperson_righthand", "firstperson_lefthand",
            "head", "gui", "ground", "fixed", "on_shelf")
SLOT_CONDITIONS = {
    "firstperson_righthand": "context.item_slot == 'main_hand' && context.is_first_person",
    "firstperson_lefthand": "context.item_slot == 'off_hand' && context.is_first_person",
    "thirdperson_righthand": "context.item_slot == 'main_hand' && !context.is_first_person",
    "thirdperson_lefthand": "context.item_slot == 'off_hand' && !context.is_first_person",
    "head": "context.item_slot == 'head' && !context.is_first_person",
}
RENDER_SLOTS = "context.item_slot == 'main_hand' || context.item_slot == 'off_hand' || (context.item_slot == 'head' && !context.is_first_person)"
# Java's ITEM pipeline uses cutout even for alpha-opaque source faces. Do not
# switch those faces to an opaque entity pipeline or duplicate identical draws.
BASE_MATERIALS = {"cutout": "entity_alphatest", "translucent": "entity_alphablend"}
GLINT_MATERIALS = {"cutout": "entity_alphatest_glint", "translucent": "ia_port_blend_glint"}
GLINT_TEXTURE = "textures/misc/enchanted_item_glint"
MATERIAL_DOCUMENT = {"materials": {"version": "1.0.0", "ia_port_blend_glint:entity_alphablend": {"+defines": ["GLINT"]}}}


def references(directory=tx.target.PROFILE):
    body = (Path(directory) / "binding-references.json").read_bytes()
    if digest(body) != REFERENCES_SHA256:
        raise ValueError("Binding reference identity changed")
    manifest = load(body)
    runtime = geo.java.load_reference()["runtime"]
    _, bake = geo.bake.load_bake_reference()
    for row in manifest["files"]:
        reuse = row.get("existing_body_reused")
        if reuse:
            b = (bake if "bake-sources" in reuse else runtime)[row["path"]]
            if digest(b) != row["sha256"] or len(b) != row["bytes"] or geo.java.git_blob(b) != row["git_blob"]:
                raise ValueError("Reused Java reference differs")
    return manifest


def texture_index(path=TEXTURE_INDEX):
    raw = Path(path).read_bytes()
    if digest(raw) != TEXTURE_INDEX_SHA256:
        raise ValueError("Texture/frame index identity changed")
    index = load(gzip.decompress(raw))
    if (index["result"] != tx.STAGE or index["source"] != tx.target.read_profile()["source"]
            or index["texture_reference_sha256"] != tx.REFERENCES_SHA256
            or index["geometry_index_sha256"] != tx.GEOMETRY_INDEX_SHA256):
        raise ValueError("Texture/frame provenance differs")
    return index


def graph_leaves(node, pointer="/model", depth=0):
    if depth > 64 or not isinstance(node, dict):
        raise ValueError("Invalid/deep item graph")
    kind = location(node["type"])
    if kind in {"minecraft:model", "minecraft:special"}:
        yield pointer, node
    elif kind == "minecraft:condition":
        for key in ("on_true", "on_false"):
            yield from graph_leaves(node[key], pointer + "/" + key, depth + 1)
    elif kind in {"minecraft:range_dispatch", "minecraft:select"}:
        key = "entries" if kind == "minecraft:range_dispatch" else "cases"
        if not isinstance(node[key], list):
            raise ValueError("Invalid graph branch list")
        for i, entry in enumerate(node[key]):
            yield from graph_leaves(entry["model"], f"{pointer}/{key}/{i}/model", depth + 1)
        if "fallback" in node:
            yield from graph_leaves(node["fallback"], pointer + "/fallback", depth + 1)
    else:
        raise ValueError("Unreviewed graph node: " + kind)


def source_contexts(assets):
    groups, special = {}, []
    for path, body in sorted(assets.items()):
        if not geo.common.ITEM_PATH.fullmatch(path):
            continue
        for pointer, node in graph_leaves(load(body)["model"]):
            occurrence = {"graph": path, "pointer": pointer, "node_sha256": digest(encode(node))}
            if location(node["type"]) == "minecraft:special":
                special.append({**occurrence, "base": location(node["base"]), "status": "PENDING_SPECIAL_RENDERER"})
                continue
            if set(node) - {"type", "model", "tints"}:
                raise ValueError("Unreviewed item model transformation/field")
            tints = node.get("tints", [])
            if not isinstance(tints, list):
                raise ValueError("tints must be a list")
            signature = {"model": location(node["model"]), "tints": deepcopy(tints)}
            name = digest(encode(signature))[:32]
            if name in groups and groups[name]["signature"] != signature:
                raise ValueError("Context identifier collision")
            group = groups.setdefault(name, {"id": name, "signature": signature, "occurrences": []})
            group["occurrences"].append(occurrence)
    return [groups[k] for k in sorted(groups)], special


def tint_plan(index, providers):
    if type(index) is not int or index < -1 or not isinstance(providers, list):
        raise ValueError("Invalid tint index/providers")
    if index < 0 or index >= len(providers):
        return {"resolved": True, "source": "untinted_or_unprovided_layer", "argb": -1,
                "rgba": [1.0, 1.0, 1.0, 1.0], "provider": None}
    provider = providers[index]
    if not isinstance(provider, dict):
        raise ValueError("Invalid tint provider")
    kind = location(provider["type"])
    if kind not in {"minecraft:dye", "minecraft:potion"} or set(provider) - {"type", "default"}:
        raise ValueError("Unreviewed tint provider; no white fallback")
    default = provider.get("default", -13083194 if kind == "minecraft:potion" else None)
    if type(default) is not int or not -(2**31) <= default < 2**32:
        raise ValueError("Expected a source ARGB tint default")
    return {"resolved": False, "source": kind, "provider": deepcopy(provider), "default_argb": default,
            "runtime_component": "minecraft:dyed_color" if kind == "minecraft:dye" else "minecraft:potion_contents",
            "default_rgb": [(default >> shift) & 255 for shift in (16, 8, 0)],
            "reason": "PENDING_RUNTIME_DYE" if kind == "minecraft:dye" else "PENDING_RUNTIME_POTION",
            "default_not_substituted_for_runtime_color": True}


def resolve_display(model, documents):
    """Per-model left fallback BEFORE parent lookup, as ResolvedModel does.

    The old geometry ledger kept raw inherited settings for future integration;
    it is deliberately not used as a parsed ItemTransforms object here.
    """
    chain, seen, current = [], set(), location(model)
    while current != "minecraft:builtin/generated":
        if current in seen or len(seen) >= 64:
            raise ValueError("Cyclic/deep display inheritance")
        seen.add(current)
        path = resource(current, "models", ".json")
        doc = documents[path]
        display = doc.get("display", {})
        if not isinstance(display, dict) or set(display) - set(CONTEXTS):
            raise ValueError("Unreviewed display context")
        chain.append((current, display))
        if not doc.get("parent"):
            break
        current = location(doc["parent"])
    result = {}
    for context in CONTEXTS:
        chosen, owner, key = {}, None, None
        for parent, display in chain:
            found = context if context in display else context.replace("lefthand", "righthand")
            if found in display:
                chosen, owner, key = display[found], parent, found
                break
        if not isinstance(chosen, dict) or set(chosen) - {"rotation", "translation", "scale"}:
            raise ValueError("Unreviewed display transform fields")
        rot = geo.numeric_vector(chosen.get("rotation", [0, 0, 0]), 3)
        raw_t = geo.numeric_vector(chosen.get("translation", [0, 0, 0]), 3)
        raw_s = geo.numeric_vector(chosen.get("scale", [1, 1, 1]), 3)
        translation = [geo.java.f32(max(-5, min(5, geo.java.f32(t * 0.0625)))) * 16 for t in raw_t]
        scale = [max(-4, min(4, s)) for s in raw_s]
        if context.endswith("lefthand"):
            rot[1], rot[2], translation[0] = -rot[1], -rot[2], -translation[0]
        result[context] = {"owner": owner, "source_context": key, "rotation": rot, "translation_pixels": translation,
                           "scale": scale, "source_translation_clamped": raw_t != [max(-80, min(80, n)) for n in raw_t],
                           "source_scale_clamped": raw_s != scale, "left_hand_fix": context.endswith("lefthand")}
    return result


def pose_bones(transform):
    x, y, z = transform["rotation"]
    tx_, ty, tz = transform["translation_pixels"]
    return {"ia_display": {"position": [-tx_, ty, tz]}, "ia_rx": {"rotation": [-x, 0, 0]},
            "ia_ry": {"rotation": [0, -y, 0]}, "ia_rz": {"rotation": [0, 0, z]},
            "ia_scale": {"scale": list(transform["scale"])}, "ia_center": {"position": [0, -8, 0]}}


def rotate(point, axis, angle):
    p = list(point); a, b = ((1, 2), (2, 0), (0, 1))[axis]
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    p[a], p[b] = point[a] * c - point[b] * s, point[a] * s + point[b] * c
    return p


def source_pose_point(point, transform):
    p = [(v - 8) * s for v, s in zip(point, transform["scale"])]
    for axis in (2, 1, 0): p = rotate(p, axis, transform["rotation"][axis])
    p = [v + t for v, t in zip(p, transform["translation_pixels"])]
    return [-p[0], p[1], p[2]]


def native_pose_point(point, bones):
    """Convention-only CPU evaluator; NOT Bedrock's bone/animation engine."""
    p = [(v + c) * s for v, c, s in zip(point, bones["ia_center"]["position"], bones["ia_scale"]["scale"])]
    for name, axis, sign in (("ia_rz", 2, -1), ("ia_ry", 1, 1), ("ia_rx", 0, -1)):
        p = rotate(p, axis, bones[name]["rotation"][axis] * sign)
    return [v + t for v, t in zip(p, bones["ia_display"]["position"])]


def audit_pose(transform, bones):
    if bones != pose_bones(transform):
        raise ValueError("Display animation differs from source transform")
    error = 0
    for p in itertools.product((-16, 0, 8, 16, 32), repeat=3):
        native = native_pose_point([8 - p[0], p[1], p[2] - 8], bones)
        expected = source_pose_point(p, transform)
        error = max(error, max(abs(a - b) for a, b in zip(native, expected)))
    if error > 1e-6:
        raise ValueError("Local display transform convention mismatch")
    return error


class AlphaSampler:
    def __init__(self, assets, textures, sprites):
        self.assets, self.textures, self.sprites = assets, textures, sprites
        self.cache = {}
        self.sheet = lru_cache(maxsize=8)(self._sheet)

    def _sheet(self, path):
        return tx.rgba_image(self.assets[path]).getchannel("A")

    @staticmethod
    def classify(alpha):
        h = alpha.histogram()
        return "translucent" if any(h[1:255]) else "cutout" if h[0] else "opaque"

    def face(self, part, uv):
        path = self.sprites[part["sprite"]]["source_png"]
        key = (path, tuple(uv), part["force_translucent"])
        if key in self.cache: return self.cache[key]
        row = self.textures[path]; plan = row["plan"]
        rect = geo.bake.pixel_rectangle(uv, plan["frame_size"])
        if part["force_translucent"]:
            alpha, route = "translucent", "force_translucent_short_circuit"
        elif row["source_alpha_class"] == "opaque":
            alpha, route = "opaque", "opaque_image_short_circuit"
        elif sorted((uv[0], uv[2])) == [0, 16] and sorted((uv[1], uv[3])) == [0, 16]:
            alpha = "translucent" if row["source_alpha_class"] == "fractional_alpha" else "cutout"
            route = "full_sprite_short_circuit"
        else:
            sheet = self.sheet(path); fw, fh = plan["frame_size"]
            indices = sorted({r["index"] for r in plan["declared_schedule"]}) if plan["animation_enabled"] else [0]
            kinds = set()
            for index in indices:
                ox, oy = index % plan["grid"][0] * fw, index // plan["grid"][0] * fh
                box = [rect[0] + ox, rect[1] + oy, rect[2] + ox, rect[3] + oy]
                if box[0] < 0 or box[1] < 0 or box[2] > sheet.width or box[3] > sheet.height:
                    raise ValueError("Source alpha scan out of image bounds; never pad/clamp")
                kinds.add(self.classify(sheet.crop(box)))
            alpha = "translucent" if "translucent" in kinds else "cutout" if "cutout" in kinds else "opaque"
            route = "native_image_region_scan"
        result = {"alpha_class": alpha, "route": route, "pixel_rectangle": rect}
        self.cache[key] = result
        return result


def split_materials(model, sampler):
    """Refine prior sprite/tint parts by SOURCE per-face alpha classification."""
    groups = {}
    for face in model["faces"]:
        pi, ci, side = face["part_index"], face["cube_index"], face["direction"]
        part = model["parts"][pi]
        alpha = sampler.face(part, face["source_uv"])
        render_class = "translucent" if alpha["alpha_class"] == "translucent" else "cutout"
        group = groups.setdefault((pi, render_class), {"cubes": {}, "faces": []})
        original = model["bedrock_document"]["minecraft:geometry"][pi]["bones"][0]["cubes"][ci]
        cube = group["cubes"].setdefault(ci, {**deepcopy(original), "uv": {}})
        cube["uv"][side] = deepcopy(original["uv"][side])
        group["faces"].append({"source_part": pi, "source_cube": ci, "direction": side, "alpha_scan": alpha})
    refined = []
    for (pi, render_class), group in sorted(groups.items()):
        indices = sorted(group["cubes"])
        refined.append({"source_part": pi, "render_class": render_class, "material_intent": deepcopy(model["parts"][pi]),
                        "source_cube_indices": indices, "cubes": [group["cubes"][i] for i in indices], "faces": group["faces"]})
    audit_split(model, refined)
    return refined


def audit_split(model, refined):
    seen = set()
    for part in refined:
        pi = part["source_part"]
        if part["material_intent"] != model["parts"][pi] or len(part["source_cube_indices"]) != len(part["cubes"]):
            raise ValueError("Source material/cube correspondence lost")
        emitted = set()
        for ci, cube in zip(part["source_cube_indices"], part["cubes"]):
            original = model["bedrock_document"]["minecraft:geometry"][pi]["bones"][0]["cubes"][ci]
            if {k: v for k, v in cube.items() if k != "uv"} != {k: v for k, v in original.items() if k != "uv"}:
                raise ValueError("Authored cube shape changed during material split")
            for side, uv in cube["uv"].items():
                key = (pi, ci, side)
                if key in seen or uv != original["uv"].get(side):
                    raise ValueError("Duplicate/changed source face")
                seen.add(key); emitted.add(key)
        witnesses = {(r["source_part"], r["source_cube"], r["direction"]) for r in part["faces"]}
        if emitted != witnesses or len(witnesses) != len(part["faces"]) or any(
                ("translucent" if r["alpha_scan"]["alpha_class"] == "translucent" else "cutout") != part["render_class"] for r in part["faces"]):
            raise ValueError("Material alpha witness differs from emitted faces")
    expected = {(r["part_index"], r["cube_index"], r["direction"]) for r in model["faces"]}
    if seen != expected:
        raise ValueError("Missing or extra face after material split")
    return len(seen)


def posed_bounds(cubes, display):
    bounds = geo.bounds_for(cubes)
    center = [v * 16 for v in bounds["visible_bounds_offset"]]
    radius = [bounds["visible_bounds_width"] * 8, bounds["visible_bounds_height"] * 8, bounds["visible_bounds_width"] * 8]
    corners = itertools.product(*[(c - r, c + r) for c, r in zip(center, radius)])
    points = [native_pose_point(p, pose_bones(display[c])) for p in corners for c in SLOT_CONDITIONS]
    low = [min(p[i] for p in points) for i in range(3)]; high = [max(p[i] for p in points) for i in range(3)]
    return {"visible_bounds_width": max(high[0] - low[0], high[2] - low[2]) / 16 + 0.25,
            "visible_bounds_height": (high[1] - low[1]) / 16 + 0.25,
            "visible_bounds_offset": [(a + b) / 32 for a, b in zip(low, high)]}


def wrapped_bones(cubes):
    names = ["ia_anchor", "ia_display", "ia_rx", "ia_ry", "ia_rz", "ia_scale", "ia_center", "root"]
    bones = []
    for i, name in enumerate(names):
        bone = {"name": name, "pivot": [0, 8, 0] if name == "root" else [0, 0, 0]}
        if i: bone["parent"] = names[i - 1]
        else: bone["binding"] = "query.item_slot_to_bone_name(context.item_slot)"
        if name == "root": bone["cubes"] = deepcopy(cubes)
        bones.append(bone)
    return bones


def candidate_documents(context, refined, display, textures, sprites):
    name = context["id"]; identifier = "ia_port:a_" + name
    description = {"identifier": identifier, "materials": {}, "textures": {"enchanted": GLINT_TEXTURE},
                   "geometry": {}, "animations": {}, "scripts": {"animate": []}, "render_controllers": []}
    controllers, geometries, animations, clocks = {}, [], {}, {}
    for i, part in enumerate(refined):
        intent = part["material_intent"]; record = textures[sprites[intent["sprite"]]["source_png"]]
        color = tint_plan(intent["tintindex"], context["signature"]["tints"])
        if not color["resolved"] or not intent["shade"]:
            raise ValueError("Cannot emit a candidate with unresolved tint/shade")
        alias = f"p_{i}"; gid = f"geometry.ia_link_{name}_{i}"
        description["materials"][alias] = BASE_MATERIALS[part["render_class"]]
        description["materials"][alias + "_enchanted"] = GLINT_MATERIALS[part["render_class"]]
        description["geometry"][alias] = gid
        description["textures"].update(record["texture_aliases"])
        cid = f"controller.render.ia_link_{name}_{i}"
        body = {"geometry": "geometry." + alias,
                "materials": [{"*": f"variable.is_enchanted ? material.{alias}_enchanted : material.{alias}"}],
                "color": dict(zip("rgba", color["rgba"]))}
        sequence = [f"texture.ia_port_t_{record['id']}_{key}" for key in record["tick_frame_keys"]]
        if record["plan"]["animation_enabled"]:
            clock = tx.clock_scripts(record); clocks[record["id"]] = clock
            array = "array.ia_port_t_" + record["id"]
            body["arrays"] = {"textures": {array: sequence}}
            body["textures"] = [array + "[" + clock["index"] + "]", "texture.enchanted"]
        else:
            body["textures"] = sequence + ["texture.enchanted"]
        controllers[cid] = body
        description["render_controllers"].append({cid: RENDER_SLOTS})
        geometries.append({"description": {"identifier": gid, "texture_width": 16, "texture_height": 16,
                                            **posed_bounds(part["cubes"], display)}, "bones": wrapped_bones(part["cubes"])})
    for context_name, condition in SLOT_CONDITIONS.items():
        key = "pose_" + context_name; aid = "animation.ia_link_" + name + "." + context_name
        description["animations"][key] = aid
        description["scripts"]["animate"].append({key: condition})
        animations[aid] = {"loop": True, "bones": pose_bones(display[context_name])}
    if clocks:
        description["scripts"].update({key: [clocks[k][key] for k in sorted(clocks)] for key in ("initialize", "pre_animation")})
    return {"attachable": {"format_version": "1.10.0", "minecraft:attachable": {"description": description}},
            "geometry": {"format_version": geo.FORMAT, "minecraft:geometry": geometries},
            "controllers": {"format_version": "1.10.0", "render_controllers": controllers},
            "animations": {"format_version": "1.8.0", "animations": animations}}


def audit_candidate(documents, context, refined, display, textures, sprites, artifacts):
    if documents != candidate_documents(context, refined, display, textures, sprites):
        raise ValueError("Native attachable, material, pose or controller link altered")
    desc = documents["attachable"]["minecraft:attachable"]["description"]
    for path in desc["textures"].values():
        if path != GLINT_TEXTURE and "resource_pack/" + path + ".png" not in artifacts.files:
            raise ValueError("Unresolved candidate PNG: " + path)
    native_materials = set(BASE_MATERIALS.values()) | set(GLINT_MATERIALS.values())
    if not set(desc["materials"].values()) <= native_materials:
        raise ValueError("Unresolved native material")
    errors = [audit_pose(display[c], documents["animations"]["animations"][desc["animations"]["pose_" + c]]["bones"]) for c in SLOT_CONDITIONS]
    return {"parts_linked": len(refined), "texture_aliases_checked": len(desc["textures"]),
            "display_contexts_checked": len(errors), "max_local_pose_convention_error": max(errors, default=0),
            "native_bedrock_or_molang_executed": False, "native_slot_alignment_verified": False}


def pending_reasons(model, context, display):
    reasons = set()
    for part in model["parts"]:
        tint = tint_plan(part["tintindex"], context["signature"]["tints"])
        if not tint["resolved"]: reasons.add(tint["reason"])
        if not part["shade"]: reasons.add("PENDING_SHADE_FALSE_LIGHTING")
    flags = model["native_client_validation_flags"]
    if flags["signed_cube_sizes"]: reasons.add("PENDING_SIGNED_CUBE_NATIVE_VALIDATION")
    if flags["uv_outside_source_sprite"]: reasons.add("PENDING_OUTSIDE_SPRITE_SAMPLING")
    if any(n < 0 for row in display.values() for n in row["scale"]): reasons.add("PENDING_NEGATIVE_DISPLAY_SCALE")
    return sorted(reasons)


def compile_stage(assets, artifacts):
    references(); tx.references(); tx.target.verify_target()
    index = texture_index(); reference = geo.java.load_reference()
    before = {p: digest(b) for p, b in sorted(assets.items())}
    _, bundle = geo.compile_stage(assets, reference)
    if digest(gzip.compress(encode(geo.model_index(bundle)), mtime=0)) != tx.GEOMETRY_INDEX_SHA256:
        raise ValueError("Rebuilt geometry no longer matches pinned geometry stage")
    models = {m["model"]: m for m in bundle["models"]}
    textures = {r["source_path"]: tx.convert_texture(r["source_path"], assets, artifacts) for r in index["textures"]}
    if list(textures.values()) != index["textures"]:
        raise ValueError("Rebuilt textures/frames differ from prior stage")
    for row in index["unbound_source_metadata"]:
        if digest(assets[row["source_path"]]) != row["source_sha256"]: raise ValueError("Unbound metadata changed")
        artifacts.write(row["copy"], assets[row["source_path"]])
    sampler = AlphaSampler(assets, textures, index["sprites"])
    resolved = geo.bake.GeometryResolver(assets, reference["vanilla"])
    contexts, special = source_contexts(assets)
    results, refined_cache = [], {}
    routes, classes, pending = Counter(), Counter(), Counter()
    total_faces = 0
    for context in contexts:
        root = context["signature"]["model"]; model = models.get(root)
        row = {**deepcopy(context), "native_identifier_candidate": "ia_port:a_" + context["id"],
               "geyser_registration_created": False, "native_client_tested": False, "item_conversion_complete": False}
        if model is None or model["bedrock_document"] is None:
            row.update(status="PENDING_NON_AUTHORED_CONTEXT", reasons=[model["status"] if model else "PENDING_VANILLA_REFERENCE_MODEL"], files={})
            results.append(row); pending.update(row["reasons"]); continue
        display = resolve_display(root, resolved.documents)
        if root not in refined_cache:
            refined_cache[root] = split_materials(model, sampler)
            for part in refined_cache[root]:
                total_faces += len(part["faces"])
                classes.update(f["alpha_scan"]["alpha_class"] for f in part["faces"])
                routes.update(f["alpha_scan"]["route"] for f in part["faces"])
        refined = refined_cache[root]
        reasons = pending_reasons(model, context, display)
        row.update(display=display, source_geometry_document_sha256=digest(encode(model["bedrock_document"])),
                   source_visible_faces=len(model["faces"]), source_parts=len(model["parts"]), refined_material_parts=len(refined),
                   part_tints=[tint_plan(p["tintindex"], context["signature"]["tints"]) for p in model["parts"]],
                   source_validation_flags=model["native_client_validation_flags"], reasons=reasons, files={})
        if reasons:
            row["status"] = "PENDING_CONTEXT_ADAPTER"; pending.update(reasons)
        else:
            docs = candidate_documents(context, refined, display, textures, index["sprites"])
            row["audit"] = audit_candidate(docs, context, refined, display, textures, index["sprites"], artifacts)
            row["status"] = "EXPERIMENTAL_LINKED_ATTACHABLE_NOT_REGISTERED"
            for key, path in {"attachable": f"resource_pack/attachables/ia_port/{context['id']}.json",
                              "geometry": f"resource_pack/models/entity/ia_port/{context['id']}.geo.json",
                              "controllers": f"resource_pack/render_controllers/ia_port/{context['id']}.json",
                              "animations": f"resource_pack/animations/ia_port/{context['id']}.animation.json"}.items():
                row["files"][key] = {"path": path, **artifacts.write(path, encode(docs[key]))}
        results.append(row)
    artifacts.write("resource_pack/materials/ia_port.material", encode(MATERIAL_DOCUMENT))
    emitted = [r for r in results if r["files"]]
    summary = {"source_payloads": len(assets), "graph_model_occurrences": sum(len(r["occurrences"]) for r in results),
               "graph_regular_model_contexts": len(results), "special_occurrences_explicitly_pending": len(special),
               "authored_models_material_classified": len(refined_cache), "source_faces_retained_after_material_split": total_faces,
               "source_geometry_parts": sum(len(models[k]["parts"]) for k in refined_cache),
               "refined_material_parts": sum(len(v) for v in refined_cache.values()),
               "face_alpha_classes": dict(sorted(classes.items())), "alpha_scan_routes": dict(sorted(routes.items())),
               "experimental_attachable_candidates": len(emitted), "native_linked_part_controllers": sum(r["audit"]["parts_linked"] for r in emitted),
               "native_pose_animations": len(emitted) * len(SLOT_CONDITIONS),
               "pending_regular_contexts": len(results) - len(emitted), "pending_reason_counts_overlapping": dict(sorted(pending.items())),
               "original_pngs_preserved_byte_identically": len(textures), "original_animation_frame_slots_preserved": index["summary"]["authored_animation_frame_slots_preserved"],
               "intermediate_rgba_frames_unchanged_from_texture_stage": index["summary"]["intermediate_rgba_frames_generated"],
               "source_display_translations_clamped_like_java": sum(p["source_translation_clamped"] for r in results for p in r.get("display", {}).values()),
               "source_display_scales_clamped_like_java": sum(p["source_scale_clamped"] for r in results for p in r.get("display", {}).values()),
               "max_cpu_local_display_convention_error": max((r["audit"]["max_local_pose_convention_error"] for r in emitted), default=0)}
    gate = {"full_conversion_complete": False, "mcpack_created": False, "geyser_mapping_created": False,
            "bedrock_client_tested": False, "material_gpu_parity_verified": False, "native_slot_pose_parity_verified": False,
            "runtime_dye_potion_bridge_implemented": False, "worn_armor_rig_adapter_implemented": False,
            "source_modified": False, "server_modified": False,
            "remaining": ["pending dynamic tints/shade/geometry contexts", "native material/lighting/culling/alpha cutoff/OIT/glint/mip parity",
                          "native actor slot/camera/handedness calibration; GUI/ground/fixed contexts", "generated/special models and worn armor rigs",
                          "all Geyser registrations, CMD/state/fallbacks and runtime item color routing", "resource-global animation phase and pause/reload semantics",
                          "font/UI, audio and plugin effects", "native client import/content-log, visual and performance acceptance"]}
    if before != {p: digest(b) for p, b in sorted(assets.items())}: raise ValueError("Source changed during linking")
    ledger = {"schema": 1, "result": STAGE, "source": tx.target.read_profile()["source"], "summary": summary, "release_gate": gate,
              "binding_reference_sha256": REFERENCES_SHA256, "geometry_index_sha256": tx.GEOMETRY_INDEX_SHA256,
              "texture_index_sha256": TEXTURE_INDEX_SHA256, "source_payload_sha256": before,
              "contexts": results, "special_occurrences": special,
              "material_face_partition": {k: [{"source_part": p["source_part"], "render_class": p["render_class"], "faces": p["faces"]} for p in v] for k, v in refined_cache.items()},
              "engine_texture_dependencies": [GLINT_TEXTURE], "engine_material_dependencies": sorted(set(BASE_MATERIALS.values()) | {"entity_alphatest_glint"})}
    artifacts.write("INTERNAL-ATTACHABLE-STAGE-NOT-A-PACK.txt", b"Experimental attachable linker stage, NOT a resource pack. No manifest or Geyser registrations.\nPending contexts are recorded, never replaced or partially emitted. Native slot poses, GPU materials, dynamic tints, armor and all other systems still require integration and client acceptance.\n")
    ledger["artifacts_excluding_this_ledger"] = deepcopy(artifacts.files)
    artifacts.write("stage.json", encode(ledger))
    report = {k: deepcopy(ledger[k]) for k in ("schema", "result", "source", "summary", "release_gate", "binding_reference_sha256", "geometry_index_sha256", "texture_index_sha256")}
    report.update(artifact_files=len(artifacts.files), artifact_uncompressed_bytes=artifacts.total,
                  limits=["Candidates contain actual native attachable/geometry/animation/controller/material links, not a full pack or item registration.",
                          "Dynamic dye/potion, shade=false, signed-size and outside-UV risks block whole affected contexts, rather than emitting a partial mesh or default-white/fullbright replacement.",
                          "Local pose checks assume the earlier geometry coordinate convention; native owner bone/camera offsets and main/off-hand versus physical handedness are not verified.",
                          "Source alpha is classified per face before native material selection; native alpha cutoff, OIT, lighting, mip, glint and custom material support still need testing.",
                          "GUI/ground/fixed transforms are preserved in the ledger but not treated as attachable slots. Worn armor is not a rigid head/hand attachment and remains a separate adapter."])
    return report, ledger


def compact_index(ledger):
    return {k: deepcopy(ledger[k]) for k in ("schema", "result", "source", "summary", "release_gate", "binding_reference_sha256",
                                             "geometry_index_sha256", "texture_index_sha256", "contexts", "special_occurrences",
                                             "engine_texture_dependencies", "engine_material_dependencies")}


def paths_for(output):
    output = Path(output)
    if not output.name.endswith(".attachable-stage.tar.gz"):
        raise ValueError("Internal output must end .attachable-stage.tar.gz, never .mcpack/.zip")
    base = output.name[:-7]
    return {"archive": output, "report": output.with_name(base + ".report.json"), "index": output.with_name(base + ".index.json.gz")}


def build_stage(output, source=None):
    paths = paths_for(output)
    if any(p.exists() or p.is_symlink() for p in paths.values()): raise ValueError("Output/sidecar exists; refusing overwrite")
    profile = tx.target.read_profile(); original = Path(source) if source is not None else geo.java.INPUT
    if not original.is_file() or original.is_symlink() or original.stat().st_size > tx.MAX_ZIP: raise ValueError("Expected bounded regular source")
    identity = tx.sha_file(original)
    if identity["sha256"] != (profile["source"]["sha256"] if source is not None else geo.java.INPUT_SHA256):
        raise ValueError("Only exact TEST5 or retained v2 offline reconstruction is accepted")
    references(); texture_index()
    paths["archive"].parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".bedrock-attachables-", dir=paths["archive"].parent) as temp:
        temp = Path(temp); input_path = original
        if source is None:
            input_path = temp / "source" / profile["source"]["filename"]
            geo.armor.build_pack(input_path, "26.3")
        if tx.sha_file(input_path)["sha256"] != profile["source"]["sha256"] or input_path.stat().st_size != profile["source"]["bytes"]:
            raise ValueError("Reconstructed TEST5 identity differs")
        artifacts = tx.Artifacts(temp / "artifacts")
        report, ledger = compile_stage(tx.read_pack(input_path), artifacts)
        if tx.sha_file(original) != identity or tx.sha_file(input_path)["sha256"] != profile["source"]["sha256"]:
            raise ValueError("Source changed during linking")
        staged = {key: temp / path.name for key, path in paths.items()}
        tx.pack_artifacts(artifacts, staged["archive"])
        raw = gzip.compress(encode(compact_index(ledger)), mtime=0); staged["index"].write_bytes(raw)
        report["internal_archive"] = {"file": paths["archive"].name, "bytes": staged["archive"].stat().st_size, "sha256": tx.sha_file(staged["archive"])["sha256"], "kind": "internal_attachable_stage_not_installable"}
        report["binding_index"] = {"file": paths["index"].name, "bytes": len(raw), "sha256": digest(raw)}
        staged["report"].write_bytes(encode(report))
        published = []
        try:
            for key, path in paths.items():
                tx.publish_new(staged[key], path); published.append(path)
        except BaseException:
            for path in published: path.unlink(missing_ok=True)
            raise
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument("--input", type=Path); parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = build_stage(args.output, args.input)
        print(encode({k: report[k] for k in ("result", "summary", "release_gate")}).decode(), end="")
        return 2
    except (OSError, ValueError, TypeError, KeyError, IndexError, OverflowError, RecursionError, zipfile.BadZipFile) as exc:
        print(f"Bedrock attachable stage refused/incomplete: {exc}", file=sys.stderr); return 1


if __name__ == "__main__":
    raise SystemExit(main())
