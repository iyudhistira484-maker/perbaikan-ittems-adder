#!/usr/bin/env python3
"""Java-26.3 generated item layer extrusion; helpers for the equipment stage.

No guessed vanilla PNG, span-merging, bitmap flattening of authored 3D models,
extra artwork, resource-pack installation or native rendering assertion. Source
26.3 emits one side quad per pixel transition, not the older merged-span mesh.
"""
from __future__ import annotations

from copy import deepcopy
import itertools
import math

import bedrock_attachables as link
from bedrock_target import digest, encode
from recover_client_1_21_11 import location, resource

tx, geo = link.tx, link.geo
F32 = geo.java.f32
MAX_SIDE_FACES = 262144
DYEABLE_ATTACHABLE_FORMAT = "1.21.30"
# Selector bits for the source FaceInfo vertex convention. This is a factual
# vertex layout, not a copied generator implementation.
CORNERS = {
    "down": ((0, 0, 1), (0, 0, 0), (1, 0, 0), (1, 0, 1)),
    "up": ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)),
    "north": ((1, 1, 0), (1, 0, 0), (0, 0, 0), (0, 1, 0)),
    "south": ((0, 1, 1), (0, 0, 1), (1, 0, 1), (1, 1, 1)),
    "west": ((0, 1, 0), (0, 0, 0), (0, 0, 1), (0, 1, 1)),
    "east": ((1, 1, 1), (1, 0, 1), (1, 0, 0), (1, 1, 0)),
}
NORMALS = {"east": (1, 0, 0), "west": (-1, 0, 0), "up": (0, 1, 0),
           "down": (0, -1, 0), "south": (0, 0, 1), "north": (0, 0, -1)}
EDGES = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}


def vertices(start, end, side):
    return [tuple((end if high else start)[i] for i, high in enumerate(bits)) for bits in CORNERS[side]]


def uv_vertices(uv, rotation=0):
    corners = [(uv[0], uv[1]), (uv[0], uv[3]), (uv[2], uv[3]), (uv[2], uv[1])]
    return [corners[(i + rotation // 90) % 4] for i in range(4)]


def normalize_quad(start, end, nominal, uv):
    """Re-express a generated source quad with nonnegative cube extents.

    Generated LEFT/RIGHT uses reversed source Y, hence a flipped final normal.
    Preserve each position-to-UV association and final winding, not abs(size).
    This normalization is deliberately NOT applied to arbitrary authored meshes.
    """
    points = vertices(start, end, nominal)
    a = [points[1][i] - points[0][i] for i in range(3)]
    b = [points[2][i] - points[0][i] for i in range(3)]
    cross = [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
    if sum(v != 0 for v in cross) != 1:
        raise ValueError("Generated quad must be nondegenerate and axis aligned")
    normal = tuple(0 if v == 0 else 1 if v > 0 else -1 for v in cross)
    side = next(k for k, v in NORMALS.items() if v == normal)
    low, high = [min(p[i] for p in points) for i in range(3)], [max(p[i] for p in points) for i in range(3)]
    by_position = dict(zip(points, uv_vertices(uv)))
    desired = [by_position[p] for p in vertices(low, high, side)]
    u = sorted({p[0] for p in desired}); v = sorted({p[1] for p in desired})
    if len(u) != 2 or len(v) != 2:
        raise ValueError("Generated source UV has no area")
    for rotation, flip_u, flip_v in itertools.product((0, 90, 180, 270), (False, True), (False, True)):
        U, V = u[::-1] if flip_u else u, v[::-1] if flip_v else v
        rectangle = [U[0], V[0], U[1], V[1]]
        if uv_vertices(rectangle, rotation) == desired:
            return {"from": low, "to": high, "side": side, "uv": rectangle, "rotation": rotation,
                    "source_from": start, "source_to": end, "source_nominal_side": nominal,
                    "source_uv": uv, "source_vertices": [list(p) for p in points],
                    "source_vertex_uv": [list(p) for p in uv_vertices(uv)], "final_normal": list(normal)}
    raise ValueError("No exact position/UV-preserving generated quad representation")


def audit_quad(row):
    original = dict(zip(map(tuple, row["source_vertices"]), map(tuple, row["source_vertex_uv"])))
    current = dict(zip(vertices(row["from"], row["to"], row["side"]), uv_vertices(row["uv"], row["rotation"])))
    if current != original or any(b < a for a, b in zip(row["from"], row["to"])):
        raise ValueError("Generated normalization changed a position or UV")
    points = vertices(row["from"], row["to"], row["side"])
    a = [points[1][i]-points[0][i] for i in range(3)]
    b = [points[2][i]-points[0][i] for i in range(3)]
    n = [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
    if [0 if x == 0 else 1 if x > 0 else -1 for x in n] != row["final_normal"]:
        raise ValueError("Generated winding changed")
    return True


def source_edges(png, plan):
    sheet = tx.rgba_image(png).getchannel("A")
    fw, fh = plan["frame_size"]
    if sheet.width != fw * plan["grid"][0] or sheet.height != fh * plan["grid"][1]:
        raise ValueError("Generated frame grid differs from PNG")
    schedule = sorted({r["index"] for r in plan["declared_schedule"]}) if plan["animation_enabled"] else [0]
    edges = set()
    for index in schedule:
        ox, oy = index % plan["grid"][0] * fw, index // plan["grid"][0] * fh
        pixels = sheet.crop((ox, oy, ox + fw, oy + fh)).load()
        for y in range(fh):
            for x in range(fw):
                if pixels[x, y] == 0:
                    continue
                for direction, (dx, dy) in EDGES.items():
                    nx, ny = x + dx, y + dy
                    if nx < 0 or ny < 0 or nx >= fw or ny >= fh or pixels[nx, ny] == 0:
                        edges.add((direction, x, y))
                        if len(edges) > MAX_SIDE_FACES:
                            raise ValueError("Generated side-face budget exceeded; never simplify")
    return sorted(edges)


def side_quad(edge, size):
    direction, x, y = edge
    fw, fh = size
    sx, sy = F32(16 / F32(fw)), F32(16 / F32(fh))
    # Java evaluates each intermediate in float32, including the int-to-float
    # pixel coordinate conversion and the 0.1 texel inset.
    x, y = F32(x), F32(y)
    u0, u1 = F32(x + F32(.1)), F32(F32(x + 1) - F32(.1))
    v0, v1 = F32(y + F32(.1)), F32(F32(y + 1) - F32(.1))
    if direction in {"left", "right"}: v0, v1 = v1, v0
    x0 = F32(x * sx); x1 = F32(F32(x + 1) * sx)
    y0 = F32(16 - F32(y * sy)); y1 = F32(16 - F32(F32(y + 1) * sy))
    if direction == "up":
        start, end, nominal = [x0, y0, 7.5], [x1, y0, 8.5], "up"
    elif direction == "down":
        start, end, nominal = [x0, y1, 7.5], [x1, y1, 8.5], "down"
    elif direction == "left":
        start, end, nominal = [x0, y0, 7.5], [x0, y1, 8.5], "east"
    elif direction == "right":
        start, end, nominal = [x1, y0, 7.5], [x1, y1, 8.5], "west"
    else:
        raise ValueError("Unreviewed generated edge direction")
    uv = [F32(u0 * sx), F32(v0 * sy), F32(u1 * sx), F32(v1 * sy)]
    return normalize_quad(start, end, nominal, uv)


def resolve_layers(root, resolver, registries, assets, textures):
    inherited = resolver.resolve(root)
    if not inherited.generated:
        raise ValueError("Generated adapter must not flatten an authored model")
    layers, pending = [], []
    for i in range(5):
        slot = f"layer{i}"
        if slot not in inherited.textures:
            break  # Java stops at the first absent layer, it does not skip gaps.
        material = geo.bake.material_slot(slot, inherited.textures)
        atlas = geo.java.model_atlas(material["sprite"], registries)
        deps = registries[atlas].get(material["sprite"]) if atlas else None
        if not deps or len(deps) != 1:
            raise ValueError("Missing/ambiguous generated sprite registration")
        path = next(iter(deps))
        row = {"index": i, "slot": slot, "sprite": material["sprite"], "atlas": atlas,
               "source_png": path, "source_force_translucent": material["force_translucent"]}
        if path not in assets:
            if not material["sprite"].startswith("minecraft:"):
                raise ValueError("Custom generated artwork missing; no vanilla substitute")
            pending.append(path)
        elif path not in textures:
            raise ValueError("Generated source PNG not covered by lossless texture stage")
        layers.append(row)
    if not layers:
        raise ValueError("No generated layer0; no invented bitmap")
    return layers, pending


def convert_generated(root, layers, assets, textures):
    elements, witnesses, layer_evidence, slots = [], [], [], {}
    for layer in layers:
        i, path, slot = layer["index"], layer["source_png"], layer["slot"]
        record = textures[path]
        if record['source_png_bit_depth'] > 8:
            raise ValueError('Generated extrusion from 16-bit alpha needs a lossless decoder')
        slots[slot] = layer["sprite"]
        # All generated faces in one layer share whole-sprite material info.
        # Unlike authored FaceBakery material computation, generated layer keys
        # do not apply force_translucent or reclassify individual UV rectangles.
        alpha = record["source_alpha_class"]
        render_class = "translucent" if alpha == "fractional_alpha" else "cutout"
        edges = source_edges(assets[path], record["plan"])
        quads = [normalize_quad([0, 0, 7.5], [16, 16, 8.5], side, uv) for side, uv in
                 (("south", [0, 0, 16, 16]), ("north", [16, 0, 0, 16]))]
        quads.extend(side_quad(e, record["plan"]["frame_size"]) for e in edges)
        for n, quad in enumerate(quads):
            audit_quad(quad)
            face = {"texture": "#" + slot, "uv": quad["uv"], "rotation": quad["rotation"], "tintindex": i}
            elements.append({"from": quad["from"], "to": quad["to"], "faces": {quad["side"]: face}})
            witnesses.append({"element": len(elements) - 1, "layer": i, "kind": "surface" if n < 2 else "edge",
                              "edge": None if n < 2 else list(edges[n - 2]), **quad})
        layer_evidence.append({**layer, "front_back_faces": 2, "side_faces": len(edges), "render_class": render_class,
                               "source_sheet_alpha_class": alpha, "entire_sheet_zero_alpha": alpha == "fully_transparent_original",
                               "frame_size": record["plan"]["frame_size"], "unique_frame_indices": sorted({r['index'] for r in record['plan']['declared_schedule']}) if record['plan']['animation_enabled'] else [0],
                               "source_png_sha256": record["source_sha256"], "force_translucent_ignored_like_java_generator": True})
    synthetic = {"textures": slots, "elements": elements, "gui_light": "front"}
    resolver = geo.bake.GeometryResolver({resource(root, "models", ".json"): encode(synthetic)}, {})
    model = geo.convert_model(root, resolver)
    if len(model["faces"]) != len(witnesses) or model['native_client_validation_flags']['signed_cube_sizes']:
        raise ValueError("Generated mesh lost faces or retained reversed sizes")
    refined = []
    for pi, part in enumerate(model["parts"]):
        layer = next(r for r in layer_evidence if r['index'] == part['tintindex'])
        cubes = deepcopy(model['bedrock_document']['minecraft:geometry'][pi]['bones'][0]['cubes'])
        faces = [{"source_part": pi, "source_cube": f['cube_index'], "direction": f['direction'],
                  "alpha_scan": {"alpha_class": 'translucent' if layer['render_class']=='translucent' else 'cutout',
                                 "route": "generated_whole_sprite_material", "pixel_rectangle": [0,0,*layer['frame_size']]}}
                 for f in model['faces'] if f['part_index'] == pi]
        refined.append({"source_part": pi, "render_class": layer['render_class'], "material_intent": deepcopy(part),
                        "source_cube_indices": list(range(len(cubes))), "cubes": cubes, "faces": faces})
    link.audit_split(model, refined)
    return {"model": root, "layers": layer_evidence, "quads": witnesses, "geometry": model, "refined": refined,
            "native_client_tested": False, "side_face_count": sum(r['side_faces'] for r in layer_evidence)}


def make_candidate(context, converted, display, textures, sprites, armor_icon=False):
    plans, emission, disabled = [], deepcopy(converted['refined']), []
    for pi, part in enumerate(emission):
        tint = link.tint_plan(part['material_intent']['tintindex'], context['signature']['tints'])
        layer = next(r for r in converted['layers'] if r['index'] == part['material_intent']['tintindex'])
        if layer['entire_sheet_zero_alpha']:
            # The original geometry/PNG/intent remains in the conversion ledger.
            # Disable this draw rather than pretending a live tint is white.
            part['material_intent']['tintindex'] = -1
            disabled.append(pi)
            plans.append({'source_tint':tint,'visible_tint_resolved':True,'draw_disabled':'source_whole_sheet_alpha_zero'})
        elif not tint['resolved']:
            raise ValueError('Visible generated layer needs a runtime tint adapter')
        else:
            plans.append({'source_tint':tint,'visible_tint_resolved':True,'draw_disabled':None})
    docs = link.candidate_documents(context, emission, display, textures, sprites)
    desc = docs['attachable']['minecraft:attachable']['description']
    if armor_icon:
        docs['attachable']['format_version'] = DYEABLE_ATTACHABLE_FORMAT
        desc['item'] = {desc['identifier']: "context.item_slot == 'main_hand' || context.item_slot == 'off_hand'"}
    for pi in disabled:
        cid = f"controller.render.ia_link_{context['id']}_{pi}"
        desc['render_controllers'][pi] = {cid: '0.0'}
    return docs, plans


def direct_icon(converted, display, tints, textures):
    """Only original, static single-visible-layer GUI with identity display.

    No cropped worn sheet, render screenshot, composited multi-layer fallback,
    first-frame animation freeze or generated art is permitted here.
    """
    transform = display['gui']
    if transform['rotation'] != [0,0,0] or transform['translation_pixels'] != [0,0,0] or transform['scale'] != [1,1,1]:
        raise ValueError('Generated GUI transform needs a native icon renderer')
    visible = [r for r in converted['layers'] if not r['entire_sheet_zero_alpha']]
    if len(visible) != 1:
        raise ValueError('Generated GUI needs a multi-layer/empty icon adapter')
    layer = visible[0]; record = textures[layer['source_png']]
    if not link.tint_plan(layer['index'], tints)['resolved']:
        raise ValueError('Generated GUI needs live tint routing')
    if record['plan']['has_animation_metadata']:
        raise ValueError('Generated animated GUI cannot be frozen to frame zero')
    w,h = record['source_size']
    if w != h:
        raise ValueError('Generated GUI aspect ratio needs a reviewed icon adapter')
    return {'source_png':layer['source_png'],'source_png_sha256':record['source_sha256'],
            'texture':record['original_copy'].removeprefix('resource_pack/').removesuffix('.png'),
            'original_size':[w,h], 'bitmap_unchanged':True, 'visible_layer':layer['index']}
