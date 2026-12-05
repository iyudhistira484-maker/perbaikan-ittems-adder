#!/usr/bin/env python3
"""26.3 TEST2: repair the owner-observed item bake failures, not artwork.

Audit the FaceBakery -> SpriteContents -> NativeImage bounds path omitted by
TEST1's atlas/quad-dependency checks. Preserve every PNG, numeric UV, element,
frame, animation, CMD graph and shader. Only the ten proven failing faces in
three reviewed models get a dedicated force_translucent material alias.

This is a material-classification workaround, NOT UV clamping: original UVs
outside the sprite remain a visual sampling risk. No renderer/GPU is executed.
Build offline from exact TEST1, or reconstruct TEST1 from the retained v2.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from copy import copy
from dataclasses import dataclass
import gzip
import io
import math
from pathlib import Path
import sys
import tempfile
import zipfile

from PIL import Image
import audit_atlas_ownership_1_21_11 as common
import client_pack_26_3 as port
from audit_client_1_21_11 import read_pack
from fix_atlas_ownership_1_21_11 import payload_digest, verify_pngs
from hotfix_client_shaders import MAX_ZIP, publish_new, sha_file
from optimize_atlases_1_21_11 import block_roots
from recover_client_1_21_11 import encode, load, location, resource

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = port.REFERENCE
FIXTURE = ROOT / "tests/fixtures/client-bake-runtime-26.3.json"
INPUT_NAME = "ItemsAdder-CLIENT-TEST1-26.3.zip"
INPUT_SHA256 = "4c1851d5d273f65b16698e2cc0b7a2c6195c5faca7e521472af49044bf18dc70"
LABEL = ("ItemsAdder | CLIENT TEST 2 | Java 26.3\n"
         "Targeted model bake fix. Original artwork/UVs retained; test visuals.")
ALIAS = "ia26_3_bake_translucent_0"
REVIEWED = {
    "druid:druid_model/druid_staff": {
        "sha256": "0acf6e8af9c2b7e0ebf7dc606966093a8bb47d9749d2f15617d9ffb2168be0e0",
        "faces": {(i, side) for i in (21, 22, 23, 24) for side in ("east", "west")},
        "sprite": "druid:druid_texture/blood_0"},
    "modelengine:fx_shadow_slash_3/body": {
        "sha256": "8796532b75253d539b81ec57008af9e1012033b77adcef634af62368533cdf72",
        "faces": {(0, "down")}, "sprite": "modelengine:entity/shadow_slash3"},
    "modelengine:shark_muter_muter/head": {
        "sha256": "0448b2ebb39060205bc5d4888717484919b8ce065705d69986da456daa66b3fb",
        "faces": {(0, "south")}, "sprite": "modelengine:entity/shark_muter_muter"},
}
LIMITS = [
    "Static bounds/control-flow reproduction from pinned third-party source and owner log, not Minecraft/GPU execution.",
    "The ten repaired faces use a translucent material. PNG alpha, UVs and geometry are unchanged, but GPU sorting/blending and original outside-sprite edge sampling require a client test.",
    "Out-of-range UVs are explicitly retained, including twenty faces on an opaque cosmetics texture that do not trigger this exception. No clamping, padding or guessed artwork.",
    "Legacy armor/emote shader port, missing particle slots, missing sounds, old fallback artwork and unused-frame warnings remain unresolved and are not hidden.",
    "No plugin, panel, server, hosting or world change; no FPS/loading or full-component acceptance claim.",
]


def load_bake_reference(directory=REFERENCE):
    directory = Path(directory)
    manifest = load((directory / "bake-rules.json").read_bytes())
    if (manifest["version"] != "26.3" or manifest["runtime_commit"] != port.RUNTIME_COMMIT
            or manifest["log_fixture"] != "tests/fixtures/client-bake-runtime-26.3.json"
            or port.digest(FIXTURE.read_bytes()) != manifest["log_fixture_sha256"]):
        raise ValueError("Wrong bake reference/owner fixture identity")
    document, bodies = port.load_bundle(directory, manifest["bundle"], "bake-sources.json.gz")
    if (document["repository"] != "0khs/minecraft_source_26.3" or document["commit"] != port.RUNTIME_COMMIT
            or document["version"] != "26.3"
            or {p: port.git_blob(b) for p, b in bodies.items()} != manifest["source_files"]
            or len(bodies) != 8):
        raise ValueError("Incomplete/wrong pinned bake source bundle")
    original = load((directory / "sources.json").read_bytes())
    if original["runtime_bundle"]["sha256"] != manifest["reuse_runtime_bundle_sha256"]:
        raise ValueError("Wrong existing material/geometry reference")
    return manifest, bodies


def vector(values, size):
    if not isinstance(values, list) or len(values) != size:
        raise ValueError("Invalid numeric vector")
    return [port.f32(x) for x in values]


def face_uv(element, direction, face):
    """Explicit or FaceBakery.defaultFaceUV; rounding matches Java float32."""
    if "uv" in face:
        return vector(face["uv"], 4)
    x, y, z = vector(element["from"], 3)
    X, Y, Z = vector(element["to"], 3)
    inv = lambda n: port.f32(16.0 - n)
    return {"down": [x, inv(Z), X, inv(z)], "up": [x, z, X, Z],
            "north": [inv(X), inv(Y), inv(x), inv(y)], "south": [x, inv(Y), X, inv(y)],
            "west": [z, inv(Y), Z, inv(y)], "east": [inv(Z), inv(Y), inv(z), inv(y)]}[direction]


def visible_faces(element):
    start, end = vector(element["from"], 3), vector(element["to"], 3)
    allowed = set(common.AXES)
    for axis in range(3):
        if start[axis] == end[axis]:
            allowed &= {d for d, a in common.AXES.items() if a == axis}
    faces = element["faces"]
    if not isinstance(faces, dict) or set(faces) - set(common.AXES):
        raise ValueError("Unsupported face directions")
    return [(d, f) for d, f in faces.items() if d in allowed]


def material_slot(slot, textures):
    """Resolve aliases after inheritance, retaining the force_translucent flag."""
    if not isinstance(slot, str) or not slot:
        raise ValueError("Invalid material slot")
    value, seen = "#" + slot.removeprefix("#"), set()
    while isinstance(value, str) and value.startswith("#"):
        key = value[1:]
        if not key or key in seen or key not in textures:
            raise ValueError("Missing/cyclic material slot")
        seen.add(key)
        value = textures[key]
    if isinstance(value, str):
        return {"sprite": location(value), "force_translucent": False}
    if (not isinstance(value, dict) or set(value) - {"sprite", "force_translucent"}
            or type(value.get("force_translucent", False)) is not bool):
        raise ValueError("Unsupported material")
    return {"sprite": location(value["sprite"]), "force_translucent": value.get("force_translucent", False)}


@dataclass
class Geometry:
    textures: dict
    elements: list
    owner: str | None
    generated: bool = False


class GeometryResolver:
    def __init__(self, assets, vanilla):
        self.documents = {p: load(b) for p, b in {**vanilla, **assets}.items() if common.MODEL_PATH.fullmatch(p)}
        self.cache = {}

    def resolve(self, root, trail=()):
        root = location(root)
        if root in trail or len(trail) > 64:
            raise ValueError("Cyclic/deep model inheritance")
        if root in self.cache:
            return self.cache[root]
        if root == "minecraft:builtin/generated":
            return Geometry({"particle": "#layer0"}, [], None, True)
        path = resource(root, "models", ".json")
        if path not in self.documents:
            raise ValueError("Missing geometry body: " + path)
        doc = self.documents[path]
        parent = self.resolve(doc["parent"], trail + (root,)) if doc.get("parent") else Geometry({}, [], None)
        has_elements = "elements" in doc
        result = Geometry({**parent.textures, **doc.get("textures", {})},
                          doc["elements"] if has_elements else parent.elements,
                          path if has_elements else parent.owner,
                          parent.generated and not has_elements)
        self.cache[root] = result
        return result


def positive_int(value):
    if type(value) is not int or value <= 0:
        raise ValueError("Expected a positive integer")
    return value


def sprite_info(png, metadata=None):
    """Read RGBA alpha like NativeImage.read; reproduce valid animation layouts.

    Invalid animation metadata fails closed rather than guessing which frames
    Minecraft discarded. A <=1-entry animation has no AnimatedTexture and the
    transparency path uses the original-image origin, as in the pinned source.
    """
    with Image.open(io.BytesIO(png)) as image:
        if image.format != "PNG":
            raise ValueError("Expected actual PNG sprite bytes")
        image.load()
        w, h = image.size
        low, high = image.convert("RGBA").getchannel("A").getextrema()
    fw, fh, frames = w, h, [0]
    animation = metadata.get("animation") if metadata is not None else None
    if animation is not None:
        if not isinstance(animation, dict):
            raise ValueError("Invalid animation section")
        fw = positive_int(animation.get("width", w if "height" in animation else min(w, h)))
        fh = positive_int(animation.get("height", h if "width" in animation else min(w, h)))
        if w % fw or h % fh:
            raise ValueError("Image is not a multiple of animation frame size")
        default_time = positive_int(animation.get("frametime", 1))
        if type(animation.get("interpolate", False)) is not bool:
            raise ValueError("Invalid animation interpolation flag")
        total = (w // fw) * (h // fh)
        specified = animation.get("frames", list(range(total)))
        if not isinstance(specified, list):
            raise ValueError("Invalid frame list")
        decoded = []
        for entry in specified:
            if isinstance(entry, dict):
                if set(entry) - {"index", "time"}:
                    raise ValueError("Unreviewed frame fields")
                index = entry["index"]
                positive_int(entry.get("time", default_time))
            else:
                index = entry
            if type(index) is not int or not 0 <= index < total:
                raise ValueError("Invalid animation frame index")
            decoded.append(index)
        frames = list(dict.fromkeys(decoded)) if len(decoded) > 1 else [0]
    return {"image_size": [w, h], "frame_size": [fw, fh], "unique_frames": frames,
            "opaque": low == 255, "alpha_extrema": [low, high]}


def pixel_rectangle(uv, frame_size):
    u0, v0, u1, v1 = vector(uv, 4)
    fw, fh = frame_size
    normalized = [port.f32(min(u0, u1) / 16), port.f32(min(v0, v1) / 16),
                  port.f32(max(u0, u1) / 16), port.f32(max(v0, v1) / 16)]
    pixels = [port.f32(n * size) for n, size in zip(normalized, (fw, fh, fw, fh))]
    # Huge/saturated Java integer cases are outside this reviewed pack's scope.
    if any(abs(v) >= 2**31 - 1 for v in pixels):
        raise ValueError("UV pixel rectangle exceeds reviewed Java int range")
    return [math.floor(pixels[0]), math.floor(pixels[1]), math.ceil(pixels[2]), math.ceil(pixels[3])]


def transparency_bounds(uv, info, force_translucent=False):
    if type(force_translucent) is not bool:
        raise ValueError("Invalid force_translucent flag")
    uv = vector(uv, 4)
    rect = pixel_rectangle(uv, info["frame_size"])
    w, h = info["image_size"]
    fw, fh = info["frame_size"]
    outside = []
    for frame in info["unique_frames"]:
        x, y = frame % (w // fw) * fw, frame // (w // fw) * fh
        r = [rect[0] + x, rect[1] + y, rect[2] + x, rect[3] + y]
        row = {"frame": frame, "rectangle": r}
        if r[0] < 0 or r[1] < 0 or r[2] > w or r[3] > h:
            outside.append(row)
    if force_translucent:
        route = "force_translucent_short_circuit"
    elif info["opaque"]:
        route = "opaque_image_short_circuit"
    elif rect == [0, 0, fw, fh] and sorted((uv[0], uv[2])) == [0, 16] and sorted((uv[1], uv[3])) == [0, 16]:
        route = "full_sprite_short_circuit"
    else:
        route = "native_image_region_scan"
    return {"pixel_rectangle": rect, "potential_image_bounds_failures": outside,
            "region_scan_invoked": route == "native_image_region_scan", "route": route,
            "would_throw": route == "native_image_region_scan" and bool(outside)}


def audit_bake(assets, *, reference=None):
    ref = reference or port.load_reference()
    manifest, _ = load_bake_reference()
    _, registries = port.atlas_sets(assets, ref)
    blocks, _ = block_roots(assets, ref["vanilla"])
    regular, special, _, _ = common.item_roots(assets, ref["vanilla"])
    resolver = GeometryResolver(assets, ref["vanilla"])
    roots = blocks | set(regular)
    images, rows = {}, []
    face_count = 0
    generated = 0
    for root in sorted(roots):
        geometry = resolver.resolve(root)
        if geometry.generated:
            # ItemModelGenerator derives its UVs within the sprite. There are no
            # authored cuboid UVs here; it is not simulated as a native renderer.
            generated += 1
            continue
        for index, element in enumerate(geometry.elements):
            for direction, face in visible_faces(element):
                face_count += 1
                uv = face_uv(element, direction, face)
                if min(uv) >= 0 and max(uv) <= 16:
                    continue  # Legal frame UVs cannot cross the original image.
                material = material_slot(face["texture"], geometry.textures)
                sprite = material["sprite"]
                atlas = port.model_atlas(sprite, registries)
                dependencies = registries.get(atlas, {}).get(sprite)
                # Do not assume an external/vanilla PNG is opaque from its name.
                # All outside-UV sprites of this reviewed pack have local bytes.
                if not dependencies or len(dependencies) != 1 or dependencies[0] not in assets:
                    raise ValueError("Need physical PNG bytes for outside-UV material: " + sprite)
                physical = dependencies[0]
                if physical not in images:
                    metadata = load(assets.get(physical + ".mcmeta", b"{}"))
                    images[physical] = sprite_info(assets[physical], metadata)
                info = images[physical]
                check = transparency_bounds(uv, info, material["force_translucent"])
                rows.append({"model": root, "geometry_path": geometry.owner, "element": index,
                             "face": direction, "texture_slot": face["texture"], "uv": uv,
                             "explicit_uv": "uv" in face, "sprite": sprite, "physical_png": physical,
                             "atlas": atlas, "force_translucent": material["force_translucent"],
                             "item_definitions": sorted(regular.get(root, [])), "block_root": root in blocks,
                             **info, **check})
    failures = [r for r in rows if r["would_throw"]]
    failed_items = sorted({i for r in failures for i in r["item_definitions"]})
    return {"result": "FAIL" if failures else "STATIC_BAKE_GUARD_PASS_WITH_PRESERVED_UV_RISK",
            "target_client": "26.3", "runtime_commit": port.RUNTIME_COMMIT,
            "reference_bundle_sha256": manifest["bundle"]["sha256"],
            "summary": {"geometry_roots_examined": len(roots), "authored_rendered_faces_examined": face_count,
                        "generated_roots_without_authored_cuboid_uvs": generated,
                        "special_display_bases_not_geometry_baked": len(special),
                        "outside_uv_faces_retained": len(rows), "bake_failing_faces": len(failures),
                        "bake_failing_models": len({r["model"] for r in failures}),
                        "item_definitions_invalidated": len(failed_items),
                        "forced_translucent_outside_uv_faces": sum(r["force_translucent"] for r in rows),
                        "opaque_image_short_circuits": sum(r["route"] == "opaque_image_short_circuit" for r in rows)},
            "invalidated_item_definitions": failed_items, "failures": failures, "outside_uv_faces": rows,
            "minecraft_client_tested_after_fix": False, "full_component_runtime_acceptance": False,
            "limits": LIMITS}


def audit_assets(assets, *, reference=None):
    ref = reference or port.load_reference()
    atlas = port.audit_assets(assets, reference=ref)
    bake = audit_bake(assets, reference=ref)
    return {"result": "FAIL" if "FAIL" in (atlas["result"], bake["result"]) else "STATIC_MODEL_BAKE_FIX_CANDIDATE_WITH_LIMITATIONS",
            "atlas_and_world": atlas, "model_bake": bake,
            "minecraft_client_tested_after_fix": False, "full_component_runtime_acceptance": False}


def verify_preservation(before, after, changes):
    allowed = {"pack.mcmeta"} | {resource(m, "models", ".json") for m in REVIEWED}
    modified = {p for p in before if before[p] != after.get(p)}
    if set(before) != set(after) or modified != allowed:
        raise ValueError("Unexpected payload addition/removal/change")
    meta = load(after["pack.mcmeta"])
    if meta["pack"]["description"] != LABEL:
        raise ValueError("Wrong TEST2 label")
    meta["pack"]["description"] = load(before["pack.mcmeta"])["pack"]["description"]
    if meta != load(before["pack.mcmeta"]):
        raise ValueError("Metadata changed beyond label")
    for model, review in REVIEWED.items():
        path = resource(model, "models", ".json")
        old, restored = load(before[path]), load(after[path])
        expected_material = {"sprite": review["sprite"], "force_translucent": True}
        if restored["textures"].pop(ALIAS, None) != expected_material or ALIAS in old["textures"]:
            raise ValueError("Unexpected material alias")
        rows = [r for r in changes if r["model"] == model]
        if {(r["element"], r["face"]) for r in rows} != review["faces"] or len(rows) != len(review["faces"]):
            raise ValueError("Unexpected face change coverage")
        for row in rows:
            face = restored["elements"][row["element"]]["faces"][row["face"]]
            if face["texture"] != "#" + ALIAS or row["old_slot"] != "#0":
                raise ValueError("Unexpected face material mutation")
            face["texture"] = row["old_slot"]
        if restored != old:
            raise ValueError("Geometry, UV, original material, display or other model content changed")
    if payload_digest(before, allowed) != payload_digest(after, allowed):
        raise ValueError("Unreviewed original payload change")
    return sorted(modified)


def plan_fix(assets, *, reference=None):
    ref = reference or port.load_reference()
    before = audit_assets(assets, reference=ref)
    if before["atlas_and_world"]["result"] == "FAIL":
        raise ValueError("Input failed the existing atlas/world audit")
    failures = before["model_bake"]["failures"]
    grouped = defaultdict(list)
    for row in failures:
        grouped[row["model"]].append(row)
    if set(grouped) != set(REVIEWED):
        raise ValueError("Unreviewed or already-repaired model bake failures")
    result, changes = dict(assets), []
    for model, review in REVIEWED.items():
        path = resource(model, "models", ".json")
        doc = load(assets[path])
        rows = grouped[model]
        if (port.digest(assets[path]) != review["sha256"] or doc.get("parent")
                or ALIAS in doc["textures"] or len(rows) != len(review["faces"])
                or {(r["element"], r["face"]) for r in rows} != review["faces"]):
            raise ValueError("Reviewed model identity/faces changed")
        doc["textures"][ALIAS] = {"sprite": review["sprite"], "force_translucent": True}
        for row in rows:
            if (row["geometry_path"] != path or row["sprite"] != review["sprite"]
                    or row["texture_slot"] != "#0" or row["block_root"] or not row["explicit_uv"]):
                raise ValueError("Unreviewed inheritance/material/block consumer")
            face = doc["elements"][row["element"]]["faces"][row["face"]]
            changes.append({"model": model, "path": path, "element": row["element"], "face": row["face"],
                            "old_slot": face["texture"], "new_slot": "#" + ALIAS,
                            "sprite": review["sprite"], "pixel_rectangle_before": row["pixel_rectangle"],
                            "image_size": row["image_size"], "item_definitions": row["item_definitions"]})
            face["texture"] = "#" + ALIAS
        result[path] = encode(doc)
    meta = load(assets["pack.mcmeta"])
    meta["pack"]["description"] = LABEL
    result["pack.mcmeta"] = encode(meta)
    modified = verify_preservation(assets, result, changes)
    after = audit_assets(result, reference=ref)
    if after["result"] == "FAIL" or after["model_bake"]["summary"]["forced_translucent_outside_uv_faces"] != 10:
        raise ValueError("Repaired archive failed layered audit")
    if before["atlas_and_world"]["particle_warnings"] != after["atlas_and_world"]["particle_warnings"]:
        raise ValueError("Particle warnings were altered")
    counts = {"png_files": sum(p.endswith(".png") for p in assets),
              "animation_metadata_files": sum(p.endswith(".png.mcmeta") and "animation" in load(b) for p, b in assets.items()),
              "png_metadata_files": sum(p.endswith(".png.mcmeta") for p in assets),
              "ogg_files": sum(p.endswith(".ogg") for p in assets),
              "item_definition_files": sum(bool(common.ITEM_PATH.fullmatch(p)) for p in assets),
              "unchanged_model_json_files": sum(bool(common.MODEL_PATH.fullmatch(p)) and p not in modified for p in assets),
              "shader_files": sum("/shaders/" in p for p in assets)}
    report = {"operation": "targeted_26_3_translucency_bake_material_workaround", "status": "LOCAL_TEST2_CANDIDATE_RUNTIME_PENDING",
              "input_sha256_required": INPUT_SHA256, "resource_format": port.FORMAT,
              "modified_entries": modified, "added_entries": [], "removed_entries": [],
              "changes": changes, "new_material_aliases": 3, "reclassified_faces": len(changes),
              "unchanged_entry_payloads": len(assets) - len(modified), "unchanged_component_counts": counts,
              "unchanged_payload_manifest_sha256": payload_digest(assets, set(modified)),
              "numeric_uvs_geometry_original_texture_slots_frames_timings_and_graphs_preserved": True,
              "material_classification_changed": True, "outside_uv_sampling_risk_retained": True,
              "artwork_downscaled_cropped_padded_or_replaced": False,
              "new_vanilla_fallbacks": False, "before": before["model_bake"]["summary"], "after": after["model_bake"]["summary"],
              "layered_audit_result": after["result"], "minecraft_client_tested_after_fix": False,
              "full_component_runtime_acceptance": False, "custom_armor_emote_shader_port_complete": False,
              "server_modified": False, "hosting_updated": False, "panel_access_performed": False,
              "world_files_modified": False, "limits": LIMITS}
    return result, report, {"before": before, "after": after}


def output_paths(output):
    output = Path(output)
    return {"zip": output, **{k: output.with_name(output.name + s) for k, s in (
        ("receipt", ".report.json"), ("audit", ".audit.json.gz"), ("sha1", ".sha1"), ("sha256", ".sha256"))}}


def build_pack(output, source=None):
    output = Path(output)
    paths = output_paths(output)
    if output.suffix.lower() != ".zip":
        raise ValueError("Expected a .zip output")
    if any(p.exists() or p.is_symlink() for p in paths.values()):
        raise ValueError("Existing outputs/sidecars are never overwritten")
    original_input = Path(source) if source is not None else port.INPUT
    if (not original_input.is_file() or original_input.is_symlink() or original_input.stat().st_size > MAX_ZIP
            or any(p.resolve() == original_input.resolve() for p in paths.values())):
        raise ValueError("Expected a bounded regular input, distinct from output")
    initial = sha_file(original_input)
    if initial["sha256"] != (INPUT_SHA256 if source is not None else port.INPUT_SHA256):
        raise ValueError("Only exact TEST1 or offline reconstruction from exact v2 is supported")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".client26-3-bake-", dir=output.parent) as folder:
        folder = Path(folder)
        if source is None:
            source = folder / "reconstructed" / INPUT_NAME
            port.build_pack(original_input, source)
        source = Path(source)
        if sha_file(source)["sha256"] != INPUT_SHA256:
            raise ValueError("Offline reconstruction differs from TEST1")
        assets = read_pack(source)
        planned, report, audits = plan_fix(assets)
        report["image_integrity"] = verify_pngs(planned)
        staged = {k: folder / p.name for k, p in paths.items()}
        with zipfile.ZipFile(source) as reader, zipfile.ZipFile(staged["zip"], "w") as writer:
            writer.comment = reader.comment
            for entry in reader.infolist():
                writer.writestr(copy(entry), b"" if entry.is_dir() else planned[entry.filename],
                                compress_type=entry.compress_type, compresslevel=9)
        if staged["zip"].stat().st_size > MAX_ZIP or read_pack(staged["zip"]) != planned:
            raise ValueError("Written ZIP failed CRC/payload check")
        if sha_file(original_input) != initial or sha_file(source)["sha256"] != INPUT_SHA256:
            raise ValueError("Input changed while building")
        report["input"] = {"filename": INPUT_NAME, "bytes": source.stat().st_size, **sha_file(source)}
        report["offline_test1_reconstruction_used"] = original_input != source
        report["output"] = {"filename": output.name, "bytes": staged["zip"].stat().st_size, **sha_file(staged["zip"])}
        report["input_bytes_unchanged"] = True
        report["crc_and_all_member_payloads_verified"] = True
        staged["receipt"].write_bytes(encode(report))
        staged["audit"].write_bytes(gzip.compress(encode(audits), mtime=0))
        for kind in ("sha1", "sha256"):
            staged[kind].write_text(report["output"][kind] + "  " + output.name + "\n", encoding="utf-8")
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
    sub = parser.add_subparsers(dest="command", required=True)
    build = sub.add_parser("build", help="Build TEST2 offline; without --input reconstruct exact TEST1 from v2")
    build.add_argument("--input", type=Path)
    build.add_argument("--output", type=Path, required=True)
    audit = sub.add_parser("audit", help="Layered atlas/world AND transparency-bounds audit (TEST1 must fail)")
    audit.add_argument("pack", type=Path)
    audit.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            result = build_pack(args.output, args.input)
            print(encode({"output": result["output"], "before": result["before"], "after": result["after"],
                          "minecraft_client_tested_after_fix": False}).decode(), end="")
        else:
            result = audit_assets(read_pack(args.pack))
            if args.report:
                with args.report.open("xb") as stream:
                    stream.write(encode(result))
            print(encode({"result": result["result"], "model_bake": result["model_bake"]["summary"],
                          "minecraft_client_tested_after_fix": False}).decode(), end="")
            return 1 if result["result"] == "FAIL" else 0
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError, OverflowError, zipfile.BadZipFile) as exc:
        print(f"26.3 bake fix refused/incomplete: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
