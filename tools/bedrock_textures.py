#!/usr/bin/env python3
"""Lossless PNG, Java-26.3 frame schedule and native texture-controller stage.

This is NOT an installable pack. It supplies actual PNGs/render-controller JSON
and description fragments for the pinned authored geometry, while explicitly
requiring material/tint, attachable, display, item/state and clock integration.
No native Bedrock renderer, shader or Molang VM is executed here. The Java GPU
interpolation is modeled at mip zero only; GPU rounding/mip/sampling and global
animation phase remain release gates. Never rename this internal tar to .mcpack.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from functools import lru_cache
import gzip
import io
from pathlib import Path, PurePosixPath
import sys
import tarfile
import tempfile
import zipfile

from PIL import Image
from audit_client_1_21_11 import read_pack
import bedrock_geometry as geo
import bedrock_target as target
from bedrock_target import digest, encode
from hotfix_client_shaders import MAX_ENTRIES, MAX_UNPACKED, MAX_ZIP, publish_new, sha_file
from recover_client_1_21_11 import load, location, resource

STAGE = "NATIVE_TEXTURE_FRAME_BINDINGS_ONLY_FULL_PORT_BLOCKED"
REFERENCES_SHA256 = "812d71f738ccfa4e3f10bd6789313fbe839cc7b1061f8e774bb32f6b7f7ff480"
GEOMETRY_INDEX = target.ROOT / "reports/bedrock-geometry-model-index.json.gz"
GEOMETRY_INDEX_SHA256 = "7c1e8ccbc89e723f4d11a563eb265fb05ffea9ba24cd9dfd17af26286237221c"
MAX_PIXELS = 32 * 1024 * 1024
MAX_TICKS = 65536
MAX_FRAMES = 65536
MAX_DERIVED_PIXELS = 128 * 1024 * 1024
F32 = geo.java.f32


def references(directory=target.PROFILE):
    raw = (Path(directory) / "texture-references.json").read_bytes()
    if digest(raw) != REFERENCES_SHA256:
        raise ValueError("Texture reference identity changed; explicit review required")
    manifest = load(raw)
    _, bodies = geo.bake.load_bake_reference()
    for row in manifest["files"]:
        if "body_reused_from" in row:
            body = bodies[row["path"]]
            if (digest(body) != row["sha256"] or len(body) != row["bytes"]
                    or geo.java.git_blob(body) != row["git_blob"]):
                raise ValueError("Existing Java animation reference differs")
    return manifest


def geometry_index(path=GEOMETRY_INDEX):
    raw = Path(path).read_bytes()
    if digest(raw) != GEOMETRY_INDEX_SHA256:
        raise ValueError("Authored geometry index identity changed")
    result = load(gzip.decompress(raw))
    if (result["result"] != geo.STAGE or result["source"] != target.read_profile()["source"]
            or result["conversion_failures"] or result["release_gate"]["full_conversion_complete"]):
        raise ValueError("Unexpected source/geometry index state")
    return result


def positive(value, name):
    if type(value) is not int or not 0 < value <= 2147483647:
        raise ValueError(name + " must be a positive Java integer")
    return value


def animation_plan(width, height, metadata):
    """Independent schedule parser, including absent vs explicitly empty frames.

    Invalid input is refused rather than adopting Java's warn/drop behavior.
    With <=1 valid declared entries Java disables AnimatedTexture and samples
    the image origin, NOT necessarily the one index named by that list.
    """
    positive(width, "image width"); positive(height, "image height")
    if width * height > MAX_PIXELS:
        raise ValueError("Texture pixel budget exceeded")
    if not isinstance(metadata, dict) or set(metadata) - {"animation", "texture"}:
        raise ValueError("Unsupported PNG metadata section")
    sampler = metadata.get("texture", {})
    if not isinstance(sampler, dict) or set(sampler) - {"blur", "clamp"}:
        raise ValueError("Unreviewed texture sampling/mipmap metadata")
    if any(type(v) is not bool for v in sampler.values()):
        raise ValueError("Texture sampler flags must be boolean")
    present = "animation" in metadata
    animation = metadata.get("animation", {})
    if not isinstance(animation, dict) or set(animation) - {"width", "height", "frametime", "frames", "interpolate"}:
        raise ValueError("Unsupported animation fields")
    if type(animation.get("interpolate", False)) is not bool:
        raise ValueError("interpolate must be boolean")
    if present:
        fw = positive(animation.get("width", width if "height" in animation else min(width, height)), "frame width")
        fh = positive(animation.get("height", height if "width" in animation else min(width, height)), "frame height")
    else:
        fw, fh = width, height
    if width % fw or height % fh:
        raise ValueError("Image dimensions must be exact multiples of frame dimensions")
    count = width // fw * (height // fh)
    if count > MAX_FRAMES:
        raise ValueError("Animation frame budget exceeded")
    duration = positive(animation.get("frametime", 1), "frametime")
    frames = animation.get("frames", list(range(count)))
    if not isinstance(frames, list) or len(frames) > MAX_FRAMES:
        raise ValueError("frames must be a bounded list")
    schedule = []
    for frame in frames:
        if isinstance(frame, dict):
            if "index" not in frame or set(frame) - {"index", "time"}:
                raise ValueError("Unsupported animation frame fields")
            index, time = frame["index"], frame.get("time", duration)
        else:
            index, time = frame, duration
        if type(index) is not int or not 0 <= index < count:
            raise ValueError("Animation frame index out of bounds")
        schedule.append({"index": index, "time": positive(time, "frame time")})
    total = sum(f["time"] for f in schedule)
    if total > MAX_TICKS:
        raise ValueError("Animation tick budget exceeded; do not truncate or freeze it")
    enabled = present and len(schedule) > 1
    return {"has_animation_metadata": present, "frame_size": [fw, fh], "grid": [width // fw, height // fh],
            "frame_slots": count, "declared_schedule": schedule if present else [],
            "frames_list_explicit": "frames" in animation,
            "interpolate": animation.get("interpolate", False), "animation_enabled": enabled,
            "declared_cycle_ticks": total if present else 0, "playback_cycle_ticks": total if enabled else 1,
            "static_origin_frame_when_disabled": 0, "sampler_metadata": deepcopy(sampler),
            "unused_frame_indices": sorted(set(range(count)) - {r["index"] for r in schedule}) if enabled else list(range(1, count))}


def progress_millis(subframe, duration):
    positive(duration, "duration")
    if type(subframe) is not int or not 0 <= subframe < duration:
        raise ValueError("Interpolation subframe out of range")
    # SpriteContents rounds both arithmetic operations to float32, then casts
    # to int. animate_sprite.vsh reconstructs the weight by dividing by 1000.
    return int(F32(F32(F32(subframe) / F32(duration)) * F32(1000)))


@lru_cache(maxsize=32)
def mix_lut(progress):
    """CPU RGBA8_UNORM mip-zero model, not a promise of GPU-identical rounding.

    Work in linear UNORM values (no invented sRGB/gamma correction), including
    alpha. A 64 KiB LUT amortizes float32 arithmetic over large source frames.
    """
    if type(progress) is not int or not 0 <= progress < 1000:
        raise ValueError("Quantized interpolation weight out of range")
    weight = F32(F32(progress) / F32(1000))
    inverse = F32(1.0 - weight)
    values = [F32(i / 255.0) for i in range(256)]
    left = [F32(n * inverse) for n in values]
    right = [F32(n * weight) for n in values]
    return bytes(max(0, min(255, round(F32(F32(a + b) * F32(255))))) for a in left for b in right)


def interpolate_rgba(current, following, progress):
    if len(current) != len(following) or len(current) % 4:
        raise ValueError("Expected equal-sized RGBA byte frames")
    table = mix_lut(progress)
    return bytes(table[(a << 8) | b] for a, b in zip(current, following))


def alpha_class(image):
    histogram = image.getchannel("A").histogram()
    if histogram[0] == image.width * image.height:
        return "fully_transparent_original"
    if histogram[255] == image.width * image.height:
        return "opaque"
    return "fractional_alpha" if any(histogram[1:255]) else "binary_alpha"


def rgba_image(body):
    with Image.open(io.BytesIO(body)) as probe:
        if probe.format != "PNG" or getattr(probe, "n_frames", 1) != 1:
            raise ValueError("Expected an ordinary PNG, not APNG or another codec")
        if probe.width * probe.height > MAX_PIXELS:
            raise ValueError("Texture pixel budget exceeded")
        # Pillow's RGB/RGBA view exposes high bytes for a 16-bit truecolor
        # source. This view is diagnostic only: preserve the original file and
        # prohibit deriving 8-bit frames from it in convert_texture. In contrast,
        # Pillow's 16-bit grayscale -> RGBA conversion clips; reject that path.
        if (len(body) < 26 or body[24] not in (1, 2, 4, 8, 16)
                or (body[24] == 16 and body[25] not in (2, 6))):
            raise ValueError("High-bit-depth grayscale PNG decoding needs an explicit adapter")
        probe.verify()
    with Image.open(io.BytesIO(body)) as image:
        return image.convert("RGBA")


def texture_stem(artifact_path):
    if not artifact_path.startswith("resource_pack/textures/") or not artifact_path.endswith(".png"):
        raise ValueError("Expected a native texture artifact path")
    return artifact_path[len("resource_pack/"):-4]


class Artifacts:
    """Bounded scratch writer. Hashes are rechecked before archiving; no extracts."""
    def __init__(self, directory):
        self.directory = Path(directory)
        self.files = {}
        self.total = 0

    def write(self, name, body):
        path = PurePosixPath(name)
        if (not isinstance(body, bytes) or path.is_absolute() or str(path) != name
                or any(p in {"", ".", ".."} for p in name.split("/")) or "\\" in name):
            raise ValueError("Invalid artifact path/body")
        if name in self.files or len(self.files) >= MAX_ENTRIES or self.total + len(body) > MAX_UNPACKED:
            raise ValueError("Duplicate artifact or output budget exceeded")
        output = self.directory / name
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("xb") as stream:
            stream.write(body)
        self.files[name] = {"bytes": len(body), "sha256": digest(body)}
        self.total += len(body)
        return self.files[name]

    def read(self, name):
        expected = self.files[name]
        body = (self.directory / name).read_bytes()
        if len(body) != expected["bytes"] or digest(body) != expected["sha256"]:
            raise ValueError("Staged artifact hash differs: " + name)
        return body

    def png(self, name, image):
        output = io.BytesIO()
        image.save(output, format="PNG", compress_level=9)
        body = output.getvalue()
        decoded = rgba_image(body)
        if decoded.size != image.size or decoded.tobytes() != image.tobytes():
            raise ValueError("Derived PNG changed decoded source pixels")
        self.write(name, body)
        return {"path": name, "size": list(image.size), "png_sha256": digest(body),
                "rgba_sha256": digest(decoded.tobytes()), "alpha_class": alpha_class(decoded)}


def convert_texture(path, assets, artifacts):
    body = assets[path]
    image = rgba_image(body)
    meta_path = path + ".mcmeta"
    metadata = load(assets[meta_path]) if meta_path in assets else {}
    plan = animation_plan(image.width, image.height, metadata)
    if body[24] == 16 and plan["has_animation_metadata"]:
        raise ValueError("High-bit-depth animation needs a lossless frame adapter; no 8-bit derivation")
    name = digest(path.encode())[:32]
    original = f"resource_pack/textures/ia_port/source/{name}.png"
    artifacts.write(original, body)
    meta_output = f"source_metadata/{name}.png.mcmeta" if meta_path in assets else None
    if meta_output:
        artifacts.write(meta_output, assets[meta_path])
    rgba = image.tobytes()
    result = {"source_path": path, "source_sha256": digest(body), "source_bytes": len(body),
              "original_copy": original, "source_rgba_sha256": digest(rgba), "source_size": list(image.size),
              "source_png_bit_depth": body[24], "source_png_color_type": body[25], "decoded_rgba_view_bit_depth": 8,
              "high_bit_depth_original_preserved_native_sampling_unverified": body[24] == 16,
              "source_alpha_class": alpha_class(image), "source_metadata_path": meta_path if meta_output else None,
              "source_metadata_sha256": digest(assets[meta_path]) if meta_output else None,
              "metadata_copy": meta_output, "id": name, "plan": plan, "authored_frames": [],
              "intermediate_frames": [], "tick_frame_keys": [], "texture_aliases": {}}
    fw, fh = plan["frame_size"]
    frame_bytes = []
    for index in range(plan["frame_slots"]):
        x, y = index % plan["grid"][0] * fw, index // plan["grid"][0] * fh
        rectangle = [x, y, x + fw, y + fh]
        frame = image.crop(rectangle)
        frame_bytes.append(frame.tobytes())
        key = f"f_{index:05d}"
        # Keep the original compressed bytes when a single frame is the whole
        # source; cropped animation frames are lossless RGBA, never resized.
        if frame.size == image.size:
            entry = {"path": original, "size": list(image.size), "png_sha256": digest(body),
                     "rgba_sha256": digest(rgba), "alpha_class": result["source_alpha_class"]}
        else:
            entry = artifacts.png(f"resource_pack/textures/ia_port/frames/{name}/{key}.png", frame)
        result["authored_frames"].append({**entry, "index": index, "key": key, "source_rectangle": rectangle})
        result["texture_aliases"][f"ia_port_t_{name}_{key}"] = texture_stem(entry["path"])
    if not plan["animation_enabled"]:
        result["tick_frame_keys"] = ["f_00000"]
        return result
    schedule = plan["declared_schedule"]
    blends, derived_pixels = {}, 0
    for i, entry in enumerate(schedule):
        current, following = entry["index"], schedule[(i + 1) % len(schedule)]["index"]
        for tick in range(entry["time"]):
            progress = progress_millis(tick, entry["time"]) if plan["interpolate"] else 0
            key = f"f_{current:05d}"
            if progress and following != current:
                key = f"m_{current:05d}_{following:05d}_{progress:03d}"
                if key not in blends:
                    derived_pixels += fw * fh
                    if derived_pixels > MAX_DERIVED_PIXELS:
                        raise ValueError("Intermediate-frame pixel budget exceeded; no truncation allowed")
                    pixels = interpolate_rgba(frame_bytes[current], frame_bytes[following], progress)
                    frame = Image.frombytes("RGBA", (fw, fh), pixels)
                    blend = artifacts.png(f"resource_pack/textures/ia_port/frames/{name}/{key}.png", frame)
                    blends[key] = {**blend, "key": key, "from_index": current, "to_index": following,
                                   "progress_millis": progress, "method": "java26_float32_unorm_rgba_mip0_cpu_model"}
                    result["texture_aliases"][f"ia_port_t_{name}_{key}"] = texture_stem(blend["path"])
            result["tick_frame_keys"].append(key)
    result["intermediate_frames"] = [blends[k] for k in sorted(blends)]
    if len(result["tick_frame_keys"]) != plan["playback_cycle_ticks"]:
        raise ValueError("Animation cycle was truncated")
    return result


def resolve_sprites(assets, index, reference):
    _, registries = geo.java.atlas_sets(assets, reference)
    sprites = {}
    for model in index["models"]:
        source = resource(model["model"], "models", ".json")
        if source not in assets or digest(assets[source]) != model["source_model_sha256"]:
            raise ValueError("Source model does not match the authored geometry stage")
        for part in model["material_parts"]:
            sprite = location(part["sprite"])
            owner = geo.java.model_atlas(sprite, registries)
            dependencies = registries[owner].get(sprite) if owner else None
            if not dependencies or len(dependencies) != 1:
                raise ValueError("Unregistered, missingno or synthesized/palette sprite: " + sprite)
            dependency = next(iter(dependencies))
            if dependency not in assets or not dependency.endswith(".png"):
                raise ValueError("Sprite needs an unimplemented vanilla/other dependency: " + sprite)
            binding = {"atlas": owner, "source_png": dependency}
            if sprite in sprites and sprites[sprite] != binding:
                raise ValueError("Ambiguous sprite ownership")
            sprites[sprite] = binding
    return dict(sorted(sprites.items()))


def clock_scripts(record):
    cycle = record["plan"]["playback_cycle_ticks"]
    variable = "variable.ia_port_phase_" + record["id"]
    return {"initialize": variable + " = 0.0;",
            "pre_animation": f"{variable} = math.mod({variable} + math.max(0.0, query.delta_time) * 20.0, {cycle}.0);",
            "index": f"math.floor({variable})"}


def model_binding(model, sprites, textures):
    """Generate native controller documents, not pretend attachables/materials.

    Fragment geometry/texture aliases are complete. Material aliases intentionally
    remain EXTERNAL requirements until render-context/tint integration exists.
    Multiple parts sharing a PNG advance one clock, not one clock per part.
    """
    name = digest(model["model"].encode())[:32]
    fragment = {"geometry": {}, "textures": {}, "render_controllers": []}
    controllers, materials, clocks, part_bindings = {}, {}, {}, []
    for i, part in enumerate(model["material_parts"]):
        record = textures[sprites[part["sprite"]]["source_png"]]
        alias = f"ia_port_g_{name}_{i}"
        material = f"ia_port_m_{name}_{i}"
        controller = f"controller.render.ia_port_{name}_{i}"
        fragment["geometry"][alias] = part["geometry"]
        for key, path in record["texture_aliases"].items():
            if key in fragment["textures"] and fragment["textures"][key] != path:
                raise ValueError("Texture alias collision")
            fragment["textures"][key] = path
        sequence = [f"texture.ia_port_t_{record['id']}_{key}" for key in record["tick_frame_keys"]]
        body = {"geometry": "geometry." + alias, "materials": [{"*": "material." + material}]}
        if record["plan"]["animation_enabled"]:
            clock = clock_scripts(record)
            clocks[record["id"]] = clock
            array = f"array.ia_port_t_{record['id']}"
            body["arrays"] = {"textures": {array: sequence}}
            body["textures"] = [array + "[" + clock["index"] + "]"]
        else:
            body["textures"] = sequence
        controllers[controller] = body
        fragment["render_controllers"].append(controller)
        materials[material] = {"sprite": part["sprite"], "tintindex": part["tintindex"],
                               "force_translucent": part["force_translucent"], "shade": part["shade"],
                               "source_sheet_alpha_class": record["source_alpha_class"],
                               "frame_alpha_classes": sorted({f["alpha_class"] for f in record["authored_frames"] + record["intermediate_frames"]}),
                               "native_material_selected": False, "tint_provider_bound": False,
                               "requires_render_context_lighting_blend_and_tint_adapter": True}
        part_bindings.append({"geometry": part["geometry"], "sprite": part["sprite"], "source_png": record["source_path"],
                              "controller": controller, "external_material_alias": material,
                              "cycle_ticks": record["plan"]["playback_cycle_ticks"]})
    if clocks:
        fragment["scripts"] = {key: [clocks[k][key] for k in sorted(clocks)] for key in ("initialize", "pre_animation")}
    return {"model": model["model"], "description_fragment": fragment, "external_material_requirements": materials,
            "part_bindings": part_bindings, "native_geometry_document_sha256": model["native_geometry_document_sha256"],
            "native_client_validation_flags": deepcopy(model["native_client_validation_flags"]),
            "clock_global_phase_and_pause_parity_verified": False, "attachable_or_entity_emitted": False,
            "complete_render_binding": False,
            "controller_document": {"format_version": "1.10", "render_controllers": controllers}}


def audit_binding(binding, model, sprites, textures, artifacts):
    expected = model_binding(model, sprites, textures)
    if binding != expected:
        raise ValueError("Controller, schedule, geometry alias or material intent changed")
    fragment = binding["description_fragment"]
    for stem in fragment["textures"].values():
        path = "resource_pack/" + stem + ".png"
        if path not in artifacts.files:
            raise ValueError("Unresolved target PNG: " + path)
    for part in binding["part_bindings"]:
        record = textures[part["source_png"]]
        for frame in record["authored_frames"] + record["intermediate_frames"]:
            if frame["size"] != record["plan"]["frame_size"]:
                raise ValueError("Frame dimensions differ from original logical sprite")
    return {"parts_checked": len(binding["part_bindings"]), "texture_aliases_checked": len(fragment["textures"]),
            "external_material_aliases_still_required": len(binding["external_material_requirements"]),
            "native_renderer_or_molang_vm_executed": False}


def compile_stage(assets, artifacts, index=None, reference=None):
    references()
    compatibility = target.verify_target()
    index = geometry_index() if index is None else index
    reference = reference or geo.java.load_reference()
    sprites = resolve_sprites(assets, index, reference)
    before = {p: digest(b) for p, b in sorted(assets.items())}
    textures = {}
    for path in sorted(p for p in assets if p.endswith(".png")):
        textures[path] = convert_texture(path, assets, artifacts)
    unbound_metadata = []
    for path in sorted(p for p in assets if p.endswith(".png.mcmeta") and p[:-7] not in textures):
        metadata = load(assets[path])
        if not isinstance(metadata, dict) or "animation" in metadata:
            raise ValueError("Animation metadata without a source PNG needs frame-size review")
        # The exact source contains one stale glint sampler override with no
        # matching PNG (not even in the pinned vanilla index). Preserve and
        # disclose it; do not invent a PNG or attach it to a guessed glint path.
        animation_plan(1, 1, metadata)
        output = f"source_metadata/unbound_{digest(path.encode())[:32]}.png.mcmeta"
        artifacts.write(output, assets[path])
        unbound_metadata.append({"source_path": path, "source_sha256": digest(assets[path]),
                                 "copy": output, "metadata": metadata,
                                 "png_in_vanilla_reference_index": path[:-7] in reference["index"]["files"],
                                 "status": "UNBOUND_SOURCE_METADATA_NO_PACK_PNG_OR_TARGET_ADAPTER"})
    if len({r["id"] for r in textures.values()}) != len(textures):
        raise ValueError("Source texture identifier collision")
    models, ids = [], set()
    for model in index["models"]:
        if not model["material_parts"]:
            continue
        binding = model_binding(model, sprites, textures)
        audit = audit_binding(binding, model, sprites, textures, artifacts)
        names = set(binding["controller_document"]["render_controllers"])
        if ids & names:
            raise ValueError("Render-controller identifier collision")
        ids.update(names)
        name = digest(model["model"].encode())[:32]
        controller_path = f"resource_pack/render_controllers/ia_port/{name}.render_controllers.json"
        fragment_path = f"binding_fragments/{name}.json"
        controller = binding.pop("controller_document")
        controller_file = artifacts.write(controller_path, encode(controller))
        fragment_file = artifacts.write(fragment_path, encode(binding))
        models.append({"model": model["model"], "native_geometry_document_sha256": model["native_geometry_document_sha256"],
                       "controller_path": controller_path, "controller_sha256": controller_file["sha256"],
                       "fragment_path": fragment_path, "fragment_sha256": fragment_file["sha256"], "audit": audit,
                       "parts": binding["part_bindings"], "validation_flags": binding["native_client_validation_flags"]})
    animated = [r for r in textures.values() if r["plan"]["has_animation_metadata"]]
    active = [r for r in animated if r["plan"]["animation_enabled"]]
    used_paths = {r["source_png"] for r in sprites.values()}
    summary = {"source_payloads": len(assets), "original_pngs_copied_byte_identically": len(textures),
               "original_png_bytes": sum(r["source_bytes"] for r in textures.values()),
               "original_png_pixels": sum(r["source_size"][0] * r["source_size"][1] for r in textures.values()),
               "original_16bit_pngs_preserved_without_reencoding": sum(r["source_png_bit_depth"] == 16 for r in textures.values()),
               "original_fully_transparent_pngs_preserved": sum(r["source_alpha_class"] == "fully_transparent_original" for r in textures.values()),
               "png_metadata_files_preserved": sum(r["metadata_copy"] is not None for r in textures.values()) + len(unbound_metadata),
               "unbound_source_png_metadata_files": len(unbound_metadata),
               "animation_metadata_sections": len(animated), "effective_animated_textures": len(active),
               "disabled_single_or_empty_schedule_textures": len(animated) - len(active),
               "interpolate_true_metadata_sections": sum(r["plan"]["interpolate"] for r in animated),
               "authored_animation_frame_slots_preserved": sum(r["plan"]["frame_slots"] for r in animated),
               "declared_animation_schedule_entries": sum(len(r["plan"]["declared_schedule"]) for r in animated),
               "declared_animation_ticks": sum(r["plan"]["declared_cycle_ticks"] for r in animated),
               "active_animation_ticks_checked": sum(len(r["tick_frame_keys"]) for r in active),
               "intermediate_rgba_frames_generated": sum(len(r["intermediate_frames"]) for r in animated),
               "interpolated_textures_with_duration_one_no_extra_blends": sum(r["plan"]["interpolate"] and not r["intermediate_frames"] for r in active),
               "authored_geometry_sprites_resolved": len(sprites), "distinct_pngs_bound_to_geometry": len(used_paths),
               "geometry_bound_animated_pngs": sum(textures[p]["plan"]["animation_enabled"] for p in used_paths),
               "geometry_bound_interpolated_pngs": sum(textures[p]["plan"]["interpolate"] for p in used_paths),
               "authored_models_with_controller_fragments": len(models), "native_render_controllers": len(ids),
               "texture_aliases_checked": sum(m["audit"]["texture_aliases_checked"] for m in models),
               "external_material_aliases_not_yet_integrated": sum(m["audit"]["external_material_aliases_still_required"] for m in models),
               "unresolved_geometry_sprite_pngs": 0, "source_resizing_or_repainting": 0}
    gate = {"full_conversion_complete": False, "mcpack_created": False, "geyser_mapping_created": False,
            "bedrock_client_tested": False, "molang_vm_executed": False, "global_animation_phase_parity_verified": False,
            "gpu_mip_sampling_and_rounding_parity_verified": False, "complete_material_tint_or_attachable_binding": False,
            "source_images_resampled": False, "source_files_modified": False,
            "remaining": ["native materials, per-context tints, lighting/blending, mip and sampling parity",
                          "attachable/entity integration and resource-global animation phase/pause semantics",
                          "generated items, GUI, display/equipment and empty/special contexts",
                          "all Geyser CMD/state/fallback registrations", "fonts/UI, sound and plugin skill integration",
                          "native Bedrock/Geyser import, content-log, visual and performance acceptance"]}
    if before != {p: digest(b) for p, b in sorted(assets.items())}:
        raise ValueError("Source payload changed during texture stage")
    ledger = {"schema": 1, "result": STAGE, "source": target.read_profile()["source"], "summary": summary,
              "release_gate": gate, "geometry_index_sha256": GEOMETRY_INDEX_SHA256,
              "texture_reference_sha256": REFERENCES_SHA256, "source_payload_sha256": before,
              "textures": list(textures.values()), "sprites": sprites, "models": models, "unbound_source_metadata": unbound_metadata,
              "pending_geometry_models": [{"model": m["model"], "status": m["status"]} for m in index["models"] if not m["material_parts"]]}
    artifacts.write("INTERNAL-STAGE-NOT-A-PACK.txt", (
        "Internal texture/frame/controller stage. NOT an installable resource pack.\n"
        "No manifest, attachables, material/tint adapter or Geyser registrations.\n"
        "Molang clock, GPU/mips and all native render contexts still require integration/testing.\n"
        "Byte-identical source PNG copies do not port fonts, OptiFine, armor or UI behavior.\n"
        "Never rename this archive to .mcpack or deploy it as a full conversion.\n").encode())
    ledger["artifacts_excluding_this_ledger"] = deepcopy(artifacts.files)
    artifacts.write("stage.json", encode(ledger))
    report = {"schema": 1, "result": STAGE, "source": ledger["source"], "target_compatibility": compatibility,
              "geometry_index_sha256": GEOMETRY_INDEX_SHA256, "texture_reference_sha256": REFERENCES_SHA256,
              "summary": summary, "release_gate": gate, "unbound_source_metadata": unbound_metadata,
              "artifact_files": len(artifacts.files), "artifact_uncompressed_bytes": artifacts.total,
              "limits": ["The generated render-controller JSON and texture/geometry aliases are real, but no attachable/entity invokes them yet and all material aliases are explicitly external requirements.",
                         "All source PNGs and metadata are retained; only the 1405 authored-geometry sprite bindings are covered. Copied fonts/armor/OptiFine/art outside that set are not counted as working systems.",
                         "Static 16-bit PNGs are copied byte-for-byte; their RGBA hashes describe an 8-bit diagnostic view only. No 16-bit source is reencoded. High-bit-depth animation derivation is refused; native HUD sampling remains untested.",
                         "Animation sequences preserve all authored slots and declared ticks. Java disables animation for zero/one schedule entries; those use the source origin.",
                         "Java 26.3 GPU interpolation mixes RGBA with a float32-quantized weight, including alpha. CPU mip-zero derivatives are not hardware or Java-mipmap equality proof.",
                         "Per-cycle delta_time clocks avoid unbounded accumulators and double advancement within a model, but are not Java's shared resource clock. Phase, pause, spawn and multi-instance behavior remain unverified.",
                         "Generated/special models, tints, all render contexts, Geyser item states, font/UI/audio/skills and native testing still block a full pack."]}
    return report, ledger


def compact_index(ledger):
    return {k: deepcopy(ledger[k]) for k in ("schema", "result", "source", "summary", "release_gate", "geometry_index_sha256",
                                             "texture_reference_sha256", "textures", "sprites", "models", "pending_geometry_models", "unbound_source_metadata")}


def paths_for(output):
    output = Path(output)
    if not output.name.endswith(".texture-stage.tar.gz"):
        raise ValueError("Internal output must end .texture-stage.tar.gz, never .mcpack/.zip")
    base = output.name[:-7]
    return {"archive": output, "report": output.with_name(base + ".report.json"),
            "index": output.with_name(base + ".index.json.gz")}


def pack_artifacts(artifacts, output):
    # Fixed names/order/permissions/mtime and empty gzip filename make explicit
    # input and offline reconstruction byte-identical. Never extract tar input.
    with Path(output).open("xb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w|", format=tarfile.USTAR_FORMAT) as archive:
            for name in sorted(artifacts.files):
                body = artifacts.read(name)
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = len(body), 0o644, 0
                archive.addfile(info, io.BytesIO(body))
    if Path(output).stat().st_size > MAX_ZIP:
        raise ValueError("Stage archive exceeded bounded output limit")


def build_stage(output, source=None):
    paths = paths_for(output)
    if any(p.exists() or p.is_symlink() for p in paths.values()):
        raise ValueError("Output/sidecar already exists; refusing overwrite")
    profile = target.read_profile()
    original = Path(source) if source is not None else geo.java.INPUT
    if not original.is_file() or original.is_symlink() or original.stat().st_size > MAX_ZIP:
        raise ValueError("Expected a bounded regular source")
    identity = sha_file(original)
    if identity["sha256"] != (profile["source"]["sha256"] if source is not None else geo.java.INPUT_SHA256):
        raise ValueError("Only exact TEST5 or offline reconstruction from retained v2 is accepted")
    # Fail early on altered reference/index even before reconstructing a pack.
    references(); geometry_index()
    paths["archive"].parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".bedrock-textures-", dir=paths["archive"].parent) as temp:
        temp = Path(temp)
        input_path = original
        if source is None:
            input_path = temp / "source" / profile["source"]["filename"]
            geo.armor.build_pack(input_path, "26.3")
        if sha_file(input_path)["sha256"] != profile["source"]["sha256"] or input_path.stat().st_size != profile["source"]["bytes"]:
            raise ValueError("Reconstructed TEST5 identity differs")
        artifacts = Artifacts(temp / "artifacts")
        report, ledger = compile_stage(read_pack(input_path), artifacts)
        if sha_file(original) != identity or sha_file(input_path)["sha256"] != profile["source"]["sha256"]:
            raise ValueError("Source changed during texture stage")
        staged = {key: temp / path.name for key, path in paths.items()}
        pack_artifacts(artifacts, staged["archive"])
        packed_index = gzip.compress(encode(compact_index(ledger)), mtime=0)
        staged["index"].write_bytes(packed_index)
        report["internal_archive"] = {"file": paths["archive"].name, "bytes": staged["archive"].stat().st_size,
                                     "sha256": sha_file(staged["archive"])["sha256"],
                                     "kind": "internal_texture_frame_stage_not_a_resource_pack", "reproducible_scratch_not_vendored": True}
        report["texture_index"] = {"file": paths["index"].name, "bytes": len(packed_index), "sha256": digest(packed_index)}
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
        return 2  # This completed stage still blocks release of a full pack.
    except (OSError, ValueError, TypeError, KeyError, IndexError, OverflowError, RecursionError, zipfile.BadZipFile) as exc:
        print(f"Bedrock texture stage refused/incomplete: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
