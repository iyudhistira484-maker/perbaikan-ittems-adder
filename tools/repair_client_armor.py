#!/usr/bin/env python3
"""Client-only worn-armor bridge for WEAPONFIX 1.21.11 / TEST4 26.3.

Four available STATIC armor sets use their existing legacy dye selectors and
complete original atlas. Version-specific entity shaders retain target vanilla
logic outside tagged armor carriers. Exact vanilla leather base/overlay pixels
are copied into those carriers without resampling, preserving normal leather.

Inventory is audited, not fabricated: eight Null/Darkness icons are healthy;
eight Dracula/Starlight icon PNGs are absent and stay explicit vanilla fallbacks.
No original model, PNG, CMD graph, animation, server config or item data edits.
"""
from __future__ import annotations

import argparse
import base64
from copy import copy, deepcopy
import gzip
import io
import math
from pathlib import Path
import sys
import tempfile
import zipfile

from PIL import Image
import restore_axe_hoe_models as weapon
import client_pack_26_3 as port
from audit_client_1_21_11 import read_pack
from fix_atlas_ownership_1_21_11 import payload_digest, verify_pngs
from hotfix_client_shaders import MAX_ZIP, publish_new, sha_file
from recover_client_1_21_11 import encode, load

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "profiles/client-armor-repair"
REVIEW_SHA256 = "db51db3f7cd4d7c686b6019427c0b8db6f2e8f3c5ed56328428b0f76b8a12d8b"
VERSIONS = ("1.21.11", "26.3")
NAMESPACE = "ia_armor_repair"
HELPER = f"assets/{NAMESPACE}/shaders/include/armor_bridge.glsl"
EQUIPMENT = "assets/minecraft/equipment/leather.json"
CORE = "assets/minecraft/shaders/core/"
LAYERS = ("humanoid", "humanoid_leggings")
LABELS = {
    "1.21.11": "ItemsAdder | ARMOR FIX | Java 1.21.11\nFour worn armor sets; weapon/Envy/world fixes retained. Missing icons remain.",
    "26.3": "ItemsAdder | CLIENT TEST 5 - ARMOR FIX | Java 26.3\nFour worn armor sets; weapon/Envy/bake fixes retained. Missing icons remain.",
}
LIMITS = [
    "This is a client-only compatibility bridge for minecraft:leather equipment, with the four original RGB dye selectors. Worn-item CMD is not available to the shader. An ordinary leather item dyed to one of those exact four colors also selects that set, as in the legacy color scheme.",
    "Four main worn armor sets (Null, Darkness, Dracula, Starlight) are routed. Eight available Null/Darkness inventory icons remain unchanged. Eight absent Dracula/Starlight icon PNGs remain explicit vanilla fallbacks; no new icons or borrowed artwork are claimed.",
    "All original PNGs/models/UVs/CMD graphs/animation metadata/sound/particle/font/legacy shader bytes are retained. Four new carrier PNGs copy complete existing atlas and target vanilla pixels at integer offsets, without resampling. The bridge changes sampling, not model geometry or original image pixels.",
    "Every reviewed armor tile has one frame and no vanilla-shader emissive flag. Unknown/multi-frame layouts are refused, not silently frozen. Existing OptiFine/emissive sidecars remain intact, but their mod-dependent effects and the legacy emote shader are not ported by this repair.",
    "Ordinary leather keeps its separate dyed base and undyed overlay passes. Horse armor and 26.3 baby equipment layers remain target vanilla. Custom set-specific glowing/outline cutouts are not recoverable from the outline color stream; the baseline vanilla leather alpha masks are preserved there instead of sampling an entire carrier as one skin.",
    "The target entity code keeps lightmap, per-face lighting, fog, trim and 26.3 glint/OIT logic. Source review, GLSL compilation and CPU pixel-routing checks are not Minecraft/GPU acceptance. Shader mods, actual equipped item components, glowing outlines and skill/cosmetic rendering still need an owner client test.",
    "Previous axe/hoe, Envy, world/atlas and TEST2 bake fixes are retained. Missing Avarice Evolution 2 stays hoe per owner choice; 152 historical fallback ranges remain. TEST2's out-of-sprite UV/sorting risks remain.",
    "No server/plugin/hosting/panel/world/inventory edits, installation, iazip or restart. Automation remains disabled. This pack does not change an item's equippable asset_id or dye component.",
]


def load_review(path=None):
    raw = Path(path or PROFILE / "review.json").read_bytes()
    if port.digest(raw) != REVIEW_SHA256:
        raise ValueError("Armor evidence identity changed")
    result = load(raw)
    if result["owner_decision"]["selected_option_id"] != "both":
        raise ValueError("Unexpected armor scope decision")
    return result


def load_reference(version, review=None):
    if version not in VERSIONS:
        raise ValueError("Supported versions are 1.21.11 and 26.3")
    review = review or load_review()
    manifest_raw = (PROFILE / "references.json").read_bytes()
    packed = (PROFILE / "references.json.gz").read_bytes()
    if (port.digest(manifest_raw) != review["reference_manifest_sha256"]
            or port.digest(packed) != review["reference_bundle_sha256"]):
        raise ValueError("Armor reference bundle/provenance identity changed")
    manifest = load(manifest_raw)
    records = load(gzip.decompress(packed))["versions"][version]
    identities = {p: r for group in manifest["versions"][version].values() for p, r in group["files"].items()}
    if set(records) != set(identities):
        raise ValueError("Armor reference inventory differs")
    result = {}
    for path, record in records.items():
        if record["encoding"] not in ("base64", "utf8"):
            raise ValueError("Unknown reference encoding")
        body = base64.b64decode(record["body"], validate=True) if record["encoding"] == "base64" else record["body"].encode()
        ident = identities[path]
        if len(body) != ident["bytes"] or port.digest(body) != ident["sha256"] or port.git_blob(body) != ident["git_blob"]:
            raise ValueError("Pinned reference body identity differs: " + path)
        result[path] = body
    return result


def once(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Target vanilla shader anchor is not unique")
    return text.replace(before, after, 1)


def shader_edits(version):
    """Explicit reversible edits to pinned target vanilla, never legacy renames."""
    if version not in VERSIONS:
        raise ValueError("Unsupported shader version")
    directive = "#moj_import" if version == "1.21.11" else "#include"
    locations = "#define IA_ARMOR_EXPLICIT_LOCATIONS\n" if version == "26.3" else ""
    def include(stage):
        return f"#define IA_ARMOR_{stage}\n{locations}{directive} <{NAMESPACE}:armor_bridge.glsl>\n\nvoid main() {{"
    vertex = [
        ("void main() {", include("VERTEX")),
        ("    vec2 light = minecraft_compute_light(Light0_Direction, Light1_Direction, Normal);",
         "    vec2 light = minecraft_compute_light(Light0_Direction, Light1_Direction, Normal);\n#ifdef IA_ARMOR_BRIDGE\n    iaArmorVertex(Color, light);\n#endif"),
    ]
    fragment = [
        ("void main() {", include("FRAGMENT")),
        ("    vec4 color = texture(Sampler0, texCoord0);",
         "#ifdef IA_ARMOR_BRIDGE\n    bool iaUndyed;\n    vec4 color = iaArmorSample(texCoord0, iaUndyed);\n#else\n    vec4 color = texture(Sampler0, texCoord0);\n#endif"),
    ]
    if version == "1.21.11":
        old = "    color *= (gl_FrontFacing ? vertexPerFaceColorFront : vertexPerFaceColorBack) * ColorModulator;"
        new = "#ifdef IA_ARMOR_BRIDGE\n    color *= iaArmorVertexColor(gl_FrontFacing ? vertexPerFaceColorFront : vertexPerFaceColorBack, iaUndyed) * ColorModulator;\n#else\n" + old + "\n#endif"
    else:
        old = "    vec4 faceVertexColor = gl_FrontFacing ? vertexPerFaceColorFront : vertexPerFaceColorBack;"
        new = old + "\n#ifdef IA_ARMOR_BRIDGE\n    faceVertexColor = iaArmorVertexColor(faceVertexColor, iaUndyed);\n#endif"
    fragment.append((old, new))
    outline = [("void main() {", include("OUTLINE")),
               ("    vec4 color = texture(Sampler0, texCoord0);", "    vec4 color = iaArmorOutlineSample(texCoord0);")]
    return {CORE + "entity.vsh": vertex, CORE + "entity.fsh": fragment, CORE + "rendertype_outline.fsh": outline}


def shader_additions(version, ref, review):
    helper = (PROFILE / "shaders/armor_bridge.glsl").read_bytes()
    if port.digest(helper) != review["helper_shader_sha256"]:
        raise ValueError("Reviewed armor bridge shader changed")
    result = {HELPER: helper}
    for path, edits in shader_edits(version).items():
        text = ref[path].decode()
        for before, after in edits:
            text = once(text, before, after)
        result[path] = text.encode()
        # Independently reverse each insertion/replacement. All target vanilla
        # code, including glint/trim/fog/OIT branches, must survive unchanged.
        for before, after in reversed(edits):
            text = once(text, after, before)
        if text.encode() != ref[path]:
            raise ValueError("Vanilla shader preservation proof failed")
    return result


def rgba(body):
    with Image.open(io.BytesIO(body)) as image:
        if image.format != "PNG":
            raise ValueError("Expected a PNG")
        image.load()
        return image.convert("RGBA")


def png(image):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", compress_level=9)
    return buffer.getvalue()


def carrier_path(layer, overlay=False):
    return f"assets/{NAMESPACE}/textures/entity/equipment/{layer}/legacy{'_overlay' if overlay else ''}.png"


def verify_original_evidence(assets, review):
    for layer, record in enumerate(review["original_atlases"], 1):
        if port.digest(assets[record["path"]]) != record["sha256"]:
            raise ValueError("Legacy armor atlas changed")
        atlas = rgba(assets[record["path"]])
        if list(atlas.size) != record["size"] or atlas.getpixel((0, 1)) != (255, 255, 255, 255):
            raise ValueError("Unknown legacy armor atlas layout")
        for row in review["sets"]:
            x = row["tile"] * 128
            if (atlas.getpixel((x, 0)) != tuple(row["rgb"] + [255])
                    or atlas.getpixel((x + 1, 0)) != tuple(row["legacy_animation_control_rgba"])
                    or atlas.getpixel((x + 2, 0)) != tuple(row["legacy_property_control_rgba"])
                    or row["frame_count"] != 1 or row["use_color"] is not False):
                raise ValueError("Unknown/animated/emissive armor metadata needs separate review")
            source = row["layers"][layer - 1]
            if port.digest(assets[source["source_path"]]) != source["source_sha256"]:
                raise ValueError("Independent original armor layer witness changed")
            # Verification ONLY: the existing legacy generator already doubled
            # Null's 64x32 layer. Never resample an image when making carriers.
            original = rgba(assets[source["source_path"]]).resize((128, 64), Image.Resampling.NEAREST)
            actual = atlas.crop((x, 0, x + 128, 64))
            differences = set()
            for y in range(64):
                for px in range(128):
                    if actual.getpixel((px, y)) != original.getpixel((px, y)):
                        differences.add((px, y))
            if differences != {(0, 0), (1, 0), (2, 0)}:
                raise ValueError("Atlas artwork differs beyond the original three control pixels")
    inventory_audit(assets, review)


def inventory_audit(assets, review):
    rows = []
    for row in review["icons"]:
        for path, key in [(row["item_definition"], "item_definition_sha256"), (row["model_path"], "model_sha256")]:
            if port.digest(assets[path]) != row[key]:
                raise ValueError("Armor icon graph/model changed")
        root = load(assets[row["item_definition"]])["model"]
        index = row["entry_index"]
        if (root["entries"][index] != {"threshold": row["cmd"], "model": row["actual_leaf"]}
                or root["entries"][index + 1]["threshold"] != row["next_threshold_exclusive"]):
            raise ValueError("Armor icon mapping changed")
        texture = row["texture_path"]
        if (texture in assets) != row["available"]:
            raise ValueError("Unreviewed icon artwork addition/removal")
        if row["available"]:
            if port.digest(assets[texture]) != row["texture_sha256"] or row["actual_leaf"].get("model") != row["model"]:
                raise ValueError("Healthy original icon lost")
            model = load(assets[row["model_path"]])
            if model["textures"]["layer0"] != "item/empty" or rgba(assets["assets/minecraft/textures/item/empty.png"]).getchannel("A").getextrema() != (0, 0):
                raise ValueError("Unexpected icon dye layer")
        elif row["actual_leaf"] != root["fallback"]:
            raise ValueError("Missing icon is not explicit vanilla fallback")
        rows.append({"material": row["material"], "cmd": row["cmd"], "model": row["model"],
                     "original_icon_available_and_selected": row["available"],
                     "missing_original_icon_stays_vanilla": not row["available"], "texture_path": texture})
    return {"available_original_icons_retained": sum(r["available"] for r in review["icons"]),
            "absent_icon_fallbacks_retained": sum(not r["available"] for r in review["icons"]),
            "restored_icon_fallbacks": 0, "rows": rows}


def additions(assets, version, ref, review):
    result = shader_additions(version, ref, review)
    equipment = load(ref[EQUIPMENT])
    for layer, original in zip(LAYERS, review["original_atlases"]):
        old = equipment["layers"][layer]
        if (len(old) != 2 or old[0] != {"dyeable": {"color_when_undyed": -6265536}, "texture": "minecraft:leather"}
                or old[1] != {"texture": "minecraft:leather_overlay"}):
            raise ValueError("Unexpected target leather equipment semantics")
        equipment["layers"][layer] = [
            {"texture": f"{NAMESPACE}:legacy", "dyeable": deepcopy(old[0]["dyeable"])},
            {"texture": f"{NAMESPACE}:legacy_overlay", "dyeable": deepcopy(old[0]["dyeable"])},
        ]
        atlas = rgba(assets[original["path"]])
        base = rgba(ref[f"assets/minecraft/textures/entity/equipment/{layer}/leather.png"])
        overlay = rgba(ref[f"assets/minecraft/textures/entity/equipment/{layer}/leather_overlay.png"])
        if atlas.size != (768, 64) or base.size != (64, 32) or overlay.size != (64, 32):
            raise ValueError("Unreviewed armor texture dimensions")
        main = Image.new("RGBA", (832, 64), (0, 0, 0, 0))
        main.paste(atlas, (0, 0))
        main.paste(base, (768, 0))
        cover = Image.new("RGBA", (65, 32), (0, 0, 0, 0))
        cover.paste(overlay, (0, 0))
        for image, tagkey in ((main, "primary_markers"), (cover, "overlay_markers")):
            for x, y, *color in review["routing"][tagkey]:
                image.putpixel((x, y), tuple(color))
        result[carrier_path(layer)] = png(main)
        result[carrier_path(layer, True)] = png(cover)
    result[EQUIPMENT] = encode(equipment)
    return result


def is_tagged(image, kind):
    if kind == "primary":
        return (image.size == (832, 64) and image.getpixel((768, 32)) == (73, 65, 67, 255)
                and image.getpixel((769, 32)) == (1, 1, 0, 255) and image.getpixel((0, 1)) == (255, 255, 255, 255))
    if kind == "overlay":
        return (image.size == (65, 32) and image.getpixel((64, 0)) == (73, 65, 67, 255)
                and image.getpixel((64, 1)) == (1, 2, 0, 255))
    raise ValueError("Unknown carrier kind")


def route_pixel(image, dye, uv, *, outline=False):
    """Source-driven nearest-sampling CPU oracle, NOT execution of GLSL/GPU."""
    tile = {(8, 8, 12): 2, (83, 36, 36): 3, (78, 25, 70): 4, (148, 0, 123): 5}.get(tuple(dye), 0)
    size, offset, undyed = image.size, (0, 0), False
    if is_tagged(image, "primary"):
        if tile and not outline:
            size, offset, undyed = (128, 64), (128 * tile, 0), True
        else:
            size, offset = (64, 32), (768, 0)
    elif is_tagged(image, "overlay"):
        if tile and not outline:
            return None, True
        size, undyed = (64, 32), True
    point = tuple(offset[i] + min(size[i] - 1, max(0, math.floor(uv[i] * size[i]))) for i in (0, 1))
    return image.getpixel(point), undyed


def pixel_audit(assets, ref, review):
    copied = custom = vanilla = outlines = 0
    for layer, original in zip(LAYERS, review["original_atlases"]):
        main, cover = rgba(assets[carrier_path(layer)]), rgba(assets[carrier_path(layer, True)])
        atlas = rgba(assets[original["path"]])
        base = rgba(ref[f"assets/minecraft/textures/entity/equipment/{layer}/leather.png"])
        overlay = rgba(ref[f"assets/minecraft/textures/entity/equipment/{layer}/leather_overlay.png"])
        if (not is_tagged(main, "primary") or not is_tagged(cover, "overlay")
                or main.crop((0, 0, 768, 64)).tobytes() != atlas.tobytes()
                or main.crop((768, 0, 832, 32)).tobytes() != base.tobytes()
                or cover.crop((0, 0, 64, 32)).tobytes() != overlay.tobytes()):
            raise ValueError("Carrier lost original pixels or target vanilla leather")
        copied += 768 * 64 + 2 * 64 * 32
        for row in review["sets"]:
            for y in range(64):
                for x in range(128):
                    uv = ((x + 0.5) / 128, (y + 0.5) / 64)
                    pixel, undyed = route_pixel(main, row["rgb"], uv)
                    if pixel != atlas.getpixel((row["tile"] * 128 + x, y)) or not undyed:
                        raise ValueError("Custom armor routing mismatch")
                    custom += 1
            if route_pixel(cover, row["rgb"], (0.5, 0.5))[0] is not None:
                raise ValueError("Vanilla overlay leaks onto custom armor")
        for y in range(32):
            for x in range(64):
                uv = ((x + 0.5) / 64, (y + 0.5) / 32)
                if route_pixel(main, (160, 101, 64), uv) != (base.getpixel((x, y)), False):
                    raise ValueError("Default leather base changed")
                if route_pixel(cover, (0, 255, 0), uv) != (overlay.getpixel((x, y)), True):
                    raise ValueError("Ordinary dyed leather overlay changed")
                vanilla += 2
                if (route_pixel(main, (148, 0, 123), uv, outline=True)[0] != base.getpixel((x, y))
                        or route_pixel(cover, (148, 0, 123), uv, outline=True)[0] != overlay.getpixel((x, y))):
                    raise ValueError("Baseline leather outline alpha changed")
                outlines += 2
    return {"method": "Complete decoded-pixel comparisons and source-driven CPU nearest-sampling oracle; not shader execution.",
            "copied_original_pixels_compared": copied, "custom_set_pixels_routed": custom,
            "vanilla_leather_pixels_routed": vanilla, "baseline_outline_pixels_routed": outlines,
            "original_images_resampled_to_make_carriers": False, "all_complete_original_atlases_preserved": True}


def check_baseline_payloads(assets, version, review, added):
    base = {p: b for p, b in assets.items() if p not in added}
    if (len(base) != review["inputs"][version]["files"]
            or payload_digest(base, {"pack.mcmeta"}) != review["inputs"][version]["original_payloads_except_pack_label_sha256"]):
        raise ValueError("Original pack payload changed outside the label")


def audit_assets(assets, version, *, review=None, reference=None):
    review = review or load_review()
    ref = reference or load_reference(version, review)
    expected = additions(assets, version, ref, review)
    actual = set(assets) & set(expected)
    if actual and (actual != set(expected) or any(assets[p] != b for p, b in expected.items())):
        raise ValueError("Partial or altered armor bridge resources")
    check_baseline_payloads(assets, version, review, expected)
    verify_original_evidence(assets, review)
    active = actual == set(expected)
    # Historical auditors intentionally refuse arbitrary new shaders. Keep
    # their code/guards intact: audit ALL models/atlases/bake with ONLY the four
    # separately hash-verified new shader files projected out. Carrier textures
    # and equipment remain in this audit. This is not a shader validation bypass:
    # shader_additions() proves the exact reviewed patch; GLSL compilation is a
    # separate tool/receipt. The historical shader/limit fields describe that
    # projection, not the armor patch or full-component runtime acceptance.
    projected = {p: b for p, b in assets.items() if p not in expected or "/shaders/" not in p}
    retained = weapon.audit_assets(projected, version)
    inventory = inventory_audit(assets, review)
    passed = active and retained["result"] != "FAIL"
    return {"result": "STATIC_WORN_ARMOR_BRIDGE_WITH_MISSING_ICONS_RUNTIME_PENDING" if passed else "FAIL",
            "target_client": version, "summary": {"worn_sets_routed": 4 if active else 0,
                "equipped_slots_covered": 16 if active else 0,
                "original_inventory_icons_retained": inventory["available_original_icons_retained"],
                "missing_icon_fallbacks_retained": inventory["absent_icon_fallbacks_retained"], "restored_inventory_icons": 0},
            "inventory": inventory, "pixel_validation": pixel_audit(assets, ref, review) if active else None,
            "shader_validation": {"target_vanilla_patch_and_helper_identities_verified": active,
                "new_paths": sorted(p for p in expected if "/shaders/" in p),
                "legacy_shader_bytes_preserved_but_not_renamed": True,
                "new_sampler_or_uniform_block_bindings": False,
                "glsl_compilation_performed_by_this_auditor": False,
                "separate_compiler_tool": "tools/verify_armor_shaders.py"},
            "retained_model_audit_from_shader_excluded_projection": retained,
            "projection_notice": "Only the four exact verified new shader files are excluded from the unchanged historical model/atlas/world/bake auditors. All textures/equipment/models remain. Historical shader and armor-limit fields apply to the projection, not this bridge. Actual new shaders must also pass the separate compiler verification.",
            "minecraft_client_tested": False, "gpu_execution_tested": False, "full_component_runtime_acceptance": False,
            "limits": LIMITS}


def verify_preservation(before, after, version, ref, review):
    expected = additions(before, version, ref, review)
    if set(before) & set(expected) or set(after) != set(before) | set(expected):
        raise ValueError("Unreviewed resource addition/removal or existing bridge input")
    if any(after[p] != b for p, b in expected.items()):
        raise ValueError("Armor addition differs from reviewed construction")
    if {p for p in before if before[p] != after[p]} != {"pack.mcmeta"}:
        raise ValueError("Original artwork/graph/geometry/animation/shader was modified")
    metadata = load(after["pack.mcmeta"])
    if metadata["pack"]["description"] != LABELS[version]:
        raise ValueError("Wrong armor pack label")
    metadata["pack"]["description"] = load(before["pack.mcmeta"])["pack"]["description"]
    if metadata != load(before["pack.mcmeta"]):
        raise ValueError("Metadata changed beyond description")
    check_baseline_payloads(after, version, review, expected)
    return sorted(expected)


def plan_fix(assets, version):
    review = load_review()
    ref = load_reference(version, review)
    verify_original_evidence(assets, review)
    expected = additions(assets, version, ref, review)
    if set(assets) & set(expected):
        raise ValueError("Existing armor resources: refusing a double/unreviewed patch")
    check_baseline_payloads(assets, version, review, expected)
    before = audit_assets(assets, version, review=review, reference=ref)
    if before["retained_model_audit_from_shader_excluded_projection"]["result"] == "FAIL":
        raise ValueError("Baseline failed retained weapon/Envy/world/bake validation")
    result = {**assets, **expected}
    meta = load(assets["pack.mcmeta"])
    meta["pack"]["description"] = LABELS[version]
    result["pack.mcmeta"] = encode(meta)
    added = verify_preservation(assets, result, version, ref, review)
    after = audit_assets(result, version, review=review, reference=ref)
    if after["result"] == "FAIL":
        raise ValueError("Armor bridge audit failed")
    report = {"operation": "client_only_four_static_worn_armor_sets_and_available_icon_audit",
              "target_client": version, "status": after["result"], "review_sha256": REVIEW_SHA256,
              "owner_scope": review["owner_decision"], "modified_entries": ["pack.mcmeta"], "added_entries": added,
              "removed_entries": [], "unchanged_original_payloads": len(assets) - 1,
              "all_original_payloads_except_label_sha256": payload_digest(assets, {"pack.mcmeta"}),
              "added_resource_identities": {p: {"bytes": len(result[p]), "sha256": port.digest(result[p])} for p in added},
              "unchanged_components": {"original_pngs": sum(p.endswith(".png") for p in assets),
                 "models": sum("/models/" in p and p.endswith(".json") for p in assets),
                 "png_metadata": sum(p.endswith(".png.mcmeta") for p in assets),
                 "animation_metadata": sum(p.endswith(".png.mcmeta") and "animation" in load(b) for p, b in assets.items()),
                 "item_definitions": sum("/items/" in p and p.endswith(".json") for p in assets),
                 "legacy_shader_files": sum("/shaders/" in p for p in assets), "ogg_files": sum(p.endswith(".ogg") for p in assets)},
              "before": before["summary"], "after": after["summary"], "pixel_validation": after["pixel_validation"],
              "all_original_geometry_uvs_png_alpha_animation_frame_timing_bytes_preserved": True,
              "all_item_graphs_cmd_thresholds_and_controls_preserved": True,
              "weapon_envy_atlas_world_test2_fixes_preserved": True, "missing_icon_fallbacks_restored": 0,
              "historical_fallback_ranges_remaining": 152, "new_sampler_or_uniform_bindings": False,
              "shader_compilation_performed_during_build": False, "minecraft_gpu_execution": False,
              "server_modified": False, "automation_enabled": False, "limits": LIMITS}
    return result, report, {"before": before, "after": after}


output_paths = weapon.output_paths


def build_pack(output, version, source=None):
    review = load_review()
    if version not in VERSIONS:
        raise ValueError("Supported versions are 1.21.11 and 26.3")
    identity = review["inputs"][version]
    output = Path(output)
    paths = output_paths(output)
    if output.suffix.lower() != ".zip" or any(p.exists() or p.is_symlink() for p in paths.values()):
        raise ValueError("Expected a fresh .zip and absent sidecars; never overwrite")
    original = Path(source) if source is not None else port.INPUT
    if (not original.is_file() or original.is_symlink() or original.stat().st_size > MAX_ZIP
            or any(p.resolve() == original.resolve() for p in paths.values())):
        raise ValueError("Expected a bounded regular input distinct from output")
    initial = sha_file(original)
    if initial["sha256"] != (identity["sha256"] if source is not None else port.INPUT_SHA256):
        raise ValueError("Only exact WEAPONFIX/TEST4 or offline reconstruction from retained v2 is supported")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".armor-repair-", dir=output.parent) as directory:
        directory = Path(directory)
        rebuilt = source is None
        source = directory / "baseline" / identity["filename"] if rebuilt else original
        if rebuilt:
            weapon.build_pack(source, version)
        if sha_file(source)["sha256"] != identity["sha256"]:
            raise ValueError("Rebuilt armor input differs from immutable release")
        assets = read_pack(source)
        planned, report, audits = plan_fix(assets, version)
        report["image_integrity"] = verify_pngs(planned)
        staged = {k: directory / p.name for k, p in paths.items()}
        with zipfile.ZipFile(source) as reader, zipfile.ZipFile(staged["zip"], "w") as writer:
            writer.comment = reader.comment
            for entry in reader.infolist():
                writer.writestr(copy(entry), b"" if entry.is_dir() else planned[entry.filename],
                                compress_type=entry.compress_type, compresslevel=9)
            for name in report["added_entries"]:
                entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                writer.writestr(entry, planned[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        if staged["zip"].stat().st_size > MAX_ZIP or read_pack(staged["zip"]) != planned:
            raise ValueError("Written armor ZIP failed CRC/payload verification")
        if sha_file(original) != initial or sha_file(source)["sha256"] != identity["sha256"]:
            raise ValueError("Input changed while building")
        report["input"] = {"filename": identity["filename"], "bytes": source.stat().st_size, **sha_file(source)}
        report["offline_baseline_reconstruction_used"] = rebuilt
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
    build = sub.add_parser("build", help="Build a complete client replacement; no --input rebuilds offline from v2")
    build.add_argument("--version", choices=VERSIONS, required=True)
    build.add_argument("--input", type=Path)
    build.add_argument("--output", type=Path, required=True)
    audit = sub.add_parser("audit", help="Check actual armor resources and all retained model/atlas/world/bake fixes")
    audit.add_argument("pack", type=Path)
    audit.add_argument("--version", choices=VERSIONS, required=True)
    audit.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            result = build_pack(args.output, args.version, args.input)
            print(encode({k: result[k] for k in ("output", "before", "after")}).decode(), end="")
        else:
            result = audit_assets(read_pack(args.pack), args.version)
            if args.report:
                with args.report.open("xb") as stream:
                    stream.write(encode(result))
            print(encode({k: result[k] for k in ("result", "summary")}).decode(), end="")
            return 1 if result["result"] == "FAIL" else 0
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, RecursionError, OverflowError, zipfile.BadZipFile) as exc:
        print(f"Armor repair refused/incomplete: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
