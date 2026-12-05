#!/usr/bin/env python3
"""Build an offline, standalone Java 26.3 CLIENT TEST pack from working v2.

Not the older SERVER-FILES migration. No ItemsAdder JAR, generated.zip, panel,
server upgrade, network, or credentials are needed to build/test this artifact.
Keep every original PNG, model, animation, sound, font and legacy shader byte.
Port only reviewed vanilla atlas paths and special-renderer item transforms.

Historical TEST1 builder/auditor: the owner's later 26.3 log exposed material
transparency-bounds failures this atlas/quad audit does NOT catch. Use
client_bake_fix_26_3.py for the layered audit and TEST2 repair; TEST1 remains
reconstructible for regression/rollback, not a runtime-accepted release.
The six legacy armor/emote shader files are retained, NOT silently renamed
onto the broader modern entity pipeline; those effects remain unported.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import copy, deepcopy
import gzip
import hashlib
import io
import math
from pathlib import Path
import re
import struct
import sys
import tempfile
import zipfile

import audit_atlas_ownership_1_21_11 as common
from audit_client_1_21_11 import read_pack
from audit_pack_performance_1_21_11 import graph_nodes
from fix_atlas_ownership_1_21_11 import payload_digest, verify_pngs
from fix_world_blocks_1_21_11 import BLOCKS, all_states, state_models
from hotfix_client_shaders import MAX_ZIP, publish_new, sha_file
from optimize_atlases_1_21_11 import block_roots, load_reference as load_old_reference
from recover_client_1_21_11 import encode, load, location, resource

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "profiles/client-26.3/reference"
INDEX = ROOT / "profiles/java-26.3/reference/vanilla-file-index.json"
INPUT = ROOT / "deliverables/ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip"
INPUT_SHA256 = "bfc13e1843f22e7f48fcdfdc6c021307d806043b3e6fdbfc46781094892951fe"
ASSET_COMMIT = "79962f2b091fb6213b425b277a8725d737f3def8"
RUNTIME_COMMIT = "74720c2890f22942b72d7d84958eff1b3f72b95b"
SUMMARY_COMMIT = "d96c75fec200c4580dd75e033a76341521165461"
OLD_ASSET_COMMIT = "c5b876288e0df01b5cd5798434b066ab97eff88c"
FORMAT = [97, 1]
MAX_REFERENCE_BYTES = 24 * 1024 * 1024
FOLDERS = {"atlases", "blockstates", "items", "models", "particles", "equipment", "font"}
KNOWN_ATLASES = {"banner_patterns", "blocks", "celestials", "chests", "decorated_pot", "gui", "items",
                 "map_decorations", "paintings", "particles", "shield_patterns", "shulker_boxes"}
BLOCK_ATLAS = "assets/minecraft/atlases/blocks.json"
SPECIAL_ITEMS = {f"assets/minecraft/items/{name}.json" for name in ("player_head", "skeleton_skull", "shield")}
ALLOWED_CHANGES = {"pack.mcmeta", BLOCK_ATLAS} | SPECIAL_ITEMS
LABEL = ("ItemsAdder | CLIENT TEST 1 | Java 26.3\n"
         "From working OPTIMIZED v2. Artwork preserved; local testing required.")
LEGACY_SHADER_FILES = {f"assets/minecraft/shaders/core/{name}.{ext}"
                       for name in ("rendertype_armor_cutout_no_cull", "rendertype_entity_translucent")
                       for ext in ("vsh", "fsh", "json")}
# These bases supply display/particle properties to the SAME player_head special
# renderer. Target SpecialModelWrapper/PlayerHeadSpecialRenderer show geometry
# comes from the renderer, not the base JSON. It needs the new basis transform
# for these 14 bases as well; regular 3D model leaves must NOT be transformed.
PLAYER_HEAD_BASES = {"minecraft:item/template_skull"} | {
    "minecraft:custom/entities/player/" + name for name in
    ("head", "right_arm", "left_arm", "torso", "right_leg", "left_leg", "slim_right", "slim_left")
} | {"_iainternal:entity/player/" + name for name in
     ("phead_0", "parm_left_3", "pbody_2", "pleg_left_1", "pleg_right_5", "parm_right_4")}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def load_bundle(directory, record, expected_name):
    if record["path"] != expected_name:
        raise ValueError("Unexpected reference bundle path")
    data = (directory / expected_name).read_bytes()
    if len(data) > MAX_REFERENCE_BYTES or len(data) != record["bytes"] or digest(data) != record["sha256"]:
        raise ValueError("Reference gzip identity mismatch")
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as reader:
        raw = reader.read(MAX_REFERENCE_BYTES + 1)
    if (len(raw) > MAX_REFERENCE_BYTES or len(raw) != record["uncompressed_bytes"]
            or digest(raw) != record["uncompressed_sha256"]):
        raise ValueError("Reference body identity mismatch")
    doc = load(raw)
    bodies = {}
    for path, entry in doc["files"].items():
        data = entry["text"].encode("utf-8")
        if git_blob(data) != entry["git_blob"] or digest(data) != entry["sha256"]:
            raise ValueError(f"Reference member identity mismatch: {path}")
        bodies[path] = data
    return doc, bodies


def load_reference(directory=REFERENCE):
    directory = Path(directory)
    manifest = load((directory / "sources.json").read_bytes())
    if (manifest.get("version") != "26.3" or manifest.get("resource_format") != FORMAT
            or manifest.get("asset_commit") != ASSET_COMMIT or manifest.get("runtime_commit") != RUNTIME_COMMIT
            or manifest.get("summary_commit") != SUMMARY_COMMIT
            or manifest.get("upstream_tree_truncated") is not False
            or manifest.get("asset_file_index_sha256") != digest(INDEX.read_bytes())):
        raise ValueError("Wrong or incomplete pinned 26.3 references")
    index = load(INDEX.read_bytes())
    if index.get("tree_sha") != ASSET_COMMIT or index.get("truncated") is not False:
        raise ValueError("Wrong target asset index")
    doc, vanilla = load_bundle(directory, manifest["bundle"], "vanilla-consumers.json.gz")
    # Reuse only target-verified byte-identical bodies already stored with v2.
    # This keeps the workspace below its artifact budget without dropping any
    # 26.3 consumer. Changed/new JSONs are present in the target delta itself.
    reuse = doc.get("reuse_1_21_11_paths")
    reuse_record = manifest["reuse_from_client_1_21_11"]
    if (not isinstance(reuse, list) or any(not isinstance(p, str) for p in reuse)
            or reuse != sorted(set(reuse)) or set(reuse) & set(vanilla)
            or len(reuse) != reuse_record["paths"]):
        raise ValueError("Invalid reused reference inventory")
    _, old_bodies, old_manifest = load_old_reference()
    if (old_manifest["asset_commit"] != OLD_ASSET_COMMIT
            or old_manifest["bundle"]["sha256"] != reuse_record["bundle_sha256"]
            or set(reuse) - set(old_bodies)):
        raise ValueError("Reused reference does not match the pinned old bundle")
    identities = {p: git_blob(old_bodies[p]) for p in reuse}
    if digest(encode(identities)) != reuse_record["target_git_blob_map_sha256"]:
        raise ValueError("Reused bodies differ from target-verified Git identities")
    vanilla.update({p: old_bodies[p] for p in reuse})
    expected = {p for p in index["files"] if p.startswith("assets/minecraft/")
                and p.split("/")[2] in FOLDERS and p.endswith(".json")}
    if doc.get("version") != "26.3" or doc.get("asset_commit") != ASSET_COMMIT or set(vanilla) != expected:
        raise ValueError("Incomplete target vanilla consumer coverage")
    if dict(Counter(p.split("/")[2] for p in vanilla)) != manifest["folders"]:
        raise ValueError("Reference folder counts differ")
    for body in vanilla.values():
        load(body)
    runtime_doc, runtime = load_bundle(directory, manifest["runtime_bundle"], "runtime-sources.json.gz")
    if (runtime_doc.get("commit") != RUNTIME_COMMIT or runtime_doc.get("version") != "26.3"
            or runtime_doc.get("repository") != "0khs/minecraft_source_26.3"):
        raise ValueError("Wrong pinned source mirror")
    transition_body = (directory / "atlas-transitions.json").read_bytes()
    props_body = (directory / "block-properties.json").read_bytes()
    if (digest(transition_body) != manifest["atlas_transitions_sha256"]
            or digest(props_body) != manifest["block_properties_sha256"]):
        raise ValueError("Transition/property identity mismatch")
    transitions = load(transition_body)
    if (transitions["old_asset_commit"] != OLD_ASSET_COMMIT
            or transitions["target_asset_commit"] != ASSET_COMMIT):
        raise ValueError("Wrong atlas transition version")
    properties = load(props_body)
    if properties["summary_commit"] != SUMMARY_COMMIT or set(properties["blocks"]) != set(BLOCKS):
        raise ValueError("Wrong block property domains")
    version_bytes = (directory / "version.json").read_bytes()
    version = load(version_bytes)
    if (git_blob(version_bytes) != manifest["version_git_blob"] or version["id"] != "26.3"
            or [version["resource_pack_version"], version["resource_pack_version_minor"]] != FORMAT):
        raise ValueError("Wrong resource format reference")
    compatibility = {}
    for name, entry in transitions["compatibility_files"].items():
        if not re.fullmatch(r"assets/minecraft/textures/entity/rabbit/[a-z_]+\.png", name):
            raise ValueError("Unreviewed compatibility file path")
        body = (directory / "legacy-compat" / name).read_bytes()
        if git_blob(body) != entry["git_blob"] or digest(body) != entry["sha256"] or len(body) != entry["bytes"]:
            raise ValueError("Legacy vanilla PNG identity mismatch")
        compatibility[name] = body
    return {"index": index, "vanilla": vanilla, "manifest": manifest, "runtime": runtime,
            "transitions": transitions, "compatibility": compatibility,
            "properties": {k: v[0] for k, v in properties["blocks"].items()}}


def atlas_registry(documents, files):
    """26.3: palette IDs resolve in textures/palettes, not the 1.21.11 path."""
    sprites = {}
    for document in documents:
        if not isinstance(document, dict) or set(document) != {"sources"} or not isinstance(document["sources"], list):
            raise ValueError("Unsupported atlas document")
        for source in document["sources"]:
            kind = source["type"].removeprefix("minecraft:")
            if kind == "single":
                if set(source) - {"type", "resource", "sprite"}:
                    raise ValueError("Unsupported single source fields")
                physical = location(source["resource"])
                sprites[location(source.get("sprite", physical))] = [resource(physical, "textures", ".png")]
            elif kind == "directory":
                if set(source) != {"type", "source", "prefix"}:
                    raise ValueError("Unsupported directory source fields")
                directory, prefix = source["source"], source["prefix"]
                location("minecraft:" + directory)
                for path in sorted(files):
                    match = re.fullmatch(r"assets/([^/]+)/textures/" + re.escape(directory) + r"/(.+)\.png", path)
                    if match:
                        sprites[location(match[1] + ":" + prefix + match[2])] = [path]
            elif kind == "paletted_permutations":
                if set(source) - {"type", "textures", "palette_key", "permutations", "separator"}:
                    raise ValueError("Unsupported palette source fields")
                for texture in source["textures"]:
                    ns, path = location(texture).split(":", 1)
                    for suffix, palette in source["permutations"].items():
                        sprite = location(f"{ns}:{path}{source.get('separator', '_')}{suffix}")
                        sprites[sprite] = [resource(texture, "textures", ".png"),
                                           resource(source["palette_key"], "textures/palettes", ".png"),
                                           resource(palette, "textures/palettes", ".png")]
            else:
                raise ValueError(f"Atlas source needs explicit target support: {kind}")
    return sprites


def atlas_sets(assets, ref):
    vanilla = ref["vanilla"]
    files = set(ref["index"]["files"]) | set(assets)
    paths = {p for p in vanilla if common.ATLAS_PATH.fullmatch(p)}
    if {Path(p).stem for p in paths} != KNOWN_ATLASES:
        raise ValueError("Need all 12 target atlas definitions")
    if {p for p in assets if common.ATLAS_PATH.fullmatch(p)} - paths:
        raise ValueError("Unknown pack atlas; target owners cannot be certified")
    defaults, effective = {}, {}
    for path in sorted(paths):
        base = load(vanilla[path])
        defaults[Path(path).stem] = atlas_registry([base], files)
        effective[Path(path).stem] = atlas_registry([base] + ([load(assets[path])] if path in assets else []), files)
    return defaults, effective


class QuadResolver(common.QuadResolver):
    """Reuse only source-confirmed geometry/alias semantics, not old atlas rules.

    26.3 Material.CODEC also permits {sprite, force_translucent}. The flag does
    not change sprite ownership. Flatten it in this audit-only copy, never in
    the delivered assets; rendering/translucency is not simulated here.
    """
    def __init__(self, assets, vanilla):
        super().__init__(assets, vanilla)
        self.full_material_slots = 0
        for path, doc in self.documents.items():
            textures = doc.get("textures", {})
            if not isinstance(textures, dict):
                raise ValueError(f"Malformed textures: {path}")
            for slot, material in list(textures.items()):
                if isinstance(material, dict):
                    if (set(material) - {"sprite", "force_translucent"}
                            or not isinstance(material.get("sprite"), str)
                            or type(material.get("force_translucent", False)) is not bool):
                        raise ValueError(f"Unsupported 26.3 material: {path}#{slot}")
                    location(material["sprite"])
                    textures[slot] = material["sprite"]
                    self.full_material_slots += 1

    def resolve(self, ref, trail=()):
        if location(ref) == "minecraft:builtin/entity":
            raise ValueError("Obsolete builtin/entity parent needs target conversion")
        return super().resolve(ref, trail)


def model_atlas(sprite, registries):
    # MaterialBaker.get special-cases explicit missingno BEFORE item-first lookup.
    # In 1.21.11 explicit missingno selected items; reusing that rule is incorrect.
    if sprite == common.MISSINGNO:
        return "blocks"
    if sprite in registries["items"]:
        return "items"
    if sprite in registries["blocks"]:
        return "blocks"
    return None


def model_row(root, usage, registries):
    bindings = [{"sprite": s, "atlas": model_atlas(s, registries)} for s in usage["sprites"]]
    missing = [b["sprite"] for b in bindings if b["atlas"] is None]
    atlases = {b["atlas"] for b in bindings if b["atlas"] is not None}
    if missing or usage["unresolved_face_slots"]:
        atlases.add("blocks")
    return {"model": root, "quad_atlases": sorted(atlases), "quad_sprite_bindings": bindings,
            "missing_quad_sprites": missing, "unresolved_face_slots": usage["unresolved_face_slots"]}


def f32(number):
    if type(number) not in (int, float) or not math.isfinite(number):
        raise ValueError("Threshold must be finite")
    result = struct.unpack("<f", struct.pack("<f", number))[0]
    if not math.isfinite(result):
        raise ValueError("Float32 overflow")
    return result


def graph_check(assets):
    graphs = {}
    for path, body in sorted(assets.items()):
        if not common.ITEM_PATH.fullmatch(path):
            continue
        doc = load(body)
        nodes = list(graph_nodes(doc["model"]))
        for node in nodes:
            kind = node["type"].removeprefix("minecraft:")
            if "transformation" in node:
                transform = node["transformation"]
                if not isinstance(transform, dict) or set(transform) != {"left_rotation", "right_rotation", "scale", "translation"}:
                    raise ValueError("Unreviewed item transformation")
                for key, length in (("left_rotation", 4), ("right_rotation", 4), ("scale", 3), ("translation", 3)):
                    values = transform[key]
                    if not isinstance(values, list) or len(values) != length:
                        raise ValueError("Invalid item transform vector")
                    for value in values:
                        f32(value)
            if kind == "range_dispatch":
                bounds = [f32(e["threshold"]) for e in node["entries"]]
                if bounds != sorted(set(bounds)):
                    raise ValueError("CMD/range thresholds must be unique sorted float32 values")
                if "scale" in node:
                    f32(node["scale"])
            if node.get("property", "").removeprefix("minecraft:") == "custom_model_data":
                if type(node.get("index", 0)) is not int or node.get("index", 0) < 0:
                    raise ValueError("Invalid custom model data index")
        graph = doc["model"]
        graphs[path] = {"nodes": len(nodes), "cmd_thresholds": [e["threshold"] for e in graph.get("entries", [])]
                       if graph.get("property") == "minecraft:custom_model_data" else []}
    return graphs


def world_state_audit(assets, ref, resolver, registries):
    expected = {f"assets/minecraft/blockstates/{b}.json" for b in BLOCKS}
    actual = {p for p in assets if re.fullmatch(r"assets/[^/]+/blockstates/.+\.json", p)}
    if actual != expected:
        raise ValueError("Unexpected pack-overridden blockstate families")
    rows = []
    for block in BLOCKS:
        path = f"assets/minecraft/blockstates/{block}.json"
        domains = ref["properties"][block]
        states = all_states(domains)
        doc = load(assets[path])
        failures = []
        for state in states:
            roots, ambiguous = state_models(doc, state, domains)
            invalid = not roots or ambiguous
            for root in roots:
                row = model_row(root, resolver.usage(root), registries)
                invalid |= bool(row["missing_quad_sprites"] or row["unresolved_face_slots"] or set(row["quad_atlases"]) - {"blocks"})
            if invalid:
                failures.append(state)
        rows.append({"block": block, "state_count": len(states), "failed_state_count": len(failures),
                     "failure_examples": failures[:8]})
    return {"target_summary_commit": SUMMARY_COMMIT, "block_families": len(rows),
            "state_count": sum(r["state_count"] for r in rows),
            "failed_state_count": sum(r["failed_state_count"] for r in rows), "blocks": rows}


def shader_inventory(assets, ref):
    paths = {p for p in assets if "/shaders/" in p}
    if paths != LEGACY_SHADER_FILES:
        raise ValueError("Unreviewed shader inventory; do not assume broad entity-pipeline compatibility")
    target_files = set(ref["index"]["files"])
    source = ref["runtime"]["net/minecraft/client/renderer/RenderPipelines.java"].decode()
    bindings = set(re.findall(r'with(?:Vertex|Fragment)Shader\("([^"]+)"\)', source))
    referenced = [p for p in sorted(paths) if p in target_files or "core/" + Path(p).stem in bindings]
    if referenced:
        raise ValueError("A legacy shader is target-bound and needs a real port: " + ", ".join(referenced))
    return {"retained_legacy_paths": sorted(paths), "target_bound_pack_core_overrides": referenced,
            "legacy_program_jsons_retained": 2, "custom_armor_emote_shader_port_complete": False,
            "shader_compilation_tested": False,
            "notice": "All six source files are byte-preserved. They are not bound by the pinned vanilla 26.3 pipelines; custom legacy armor/emote shader effects are NOT certified or restored. No blind rename to core/entity, no new effect disabling, no GPU test."}


def audit_assets(assets, *, reference=None, check_metadata=True):
    ref = reference or load_reference()
    if check_metadata:
        meta = load(assets["pack.mcmeta"])
        p = meta["pack"]
        bounds = (p.get("min_format"), p.get("max_format"))
        if (p.get("pack_format") != 97 or type(p.get("pack_format")) is not int
                or any(not isinstance(b, list) or b != FORMAT or any(type(v) is not int for v in b) for b in bounds)
                or "supported_formats" in p or meta.get("filter") or meta.get("overlays")):
            raise ValueError("Expected root-only resource format 97.1, not a metadata-only multi-version claim")
    vanilla = ref["vanilla"]
    _, registries = atlas_sets(assets, ref)
    owners = common.sprite_owners(registries)
    collisions = [{"sprite": s, "atlases": sorted(a)} for s, a in sorted(owners.items()) if len(a) > 1]
    files = set(ref["index"]["files"]) | set(assets)
    missing_sources = [{"atlas": a, "sprite": s, "dependency": p}
                       for a, reg in sorted(registries.items()) for s, deps in sorted(reg.items()) for p in deps if p not in files]
    block_models, block_paths = block_roots(assets, vanilla)
    regular, special, special_types, item_paths = common.item_roots(assets, vanilla)
    resolver = QuadResolver(assets, vanilla)
    rejected, mixed, bad_faces, particles = [], [], [], []
    roots = block_models | set(regular) | set(special)
    for root in sorted(roots):
        usage = resolver.usage(root)
        row = model_row(root, usage, registries)
        if root in block_models and set(row["quad_atlases"]) - {"blocks"}:
            rejected.append(row)
        if root in regular and len(row["quad_atlases"]) > 1:
            mixed.append(row)
        if root in block_models or root in regular:
            if row["missing_quad_sprites"] or row["unresolved_face_slots"]:
                bad_faces.append(row)
        particle = usage["particle"]
        if particle is None:
            particles.append({"model": root, "code": "missing_particle_slot"})
        elif model_atlas(particle, registries) is None:
            particles.append({"model": root, "code": "missing_particle_sprite", "sprite": particle})
    graphs = graph_check(assets)
    # Also visit/validate all effective vanilla item branches, not only 30 overrides.
    graph_check({**vanilla, **assets})
    world = world_state_audit(assets, ref, resolver, registries)
    shaders = shader_inventory(assets, ref)
    fail = bool(collisions or missing_sources or rejected or mixed or bad_faces or world["failed_state_count"])
    return {
        "result": "FAIL" if fail else "STATIC_CLIENT_TEST_CANDIDATE_PASS_WITH_LIMITATIONS",
        "target_client": "26.3", "resource_format": FORMAT,
        "reference_asset_commit": ASSET_COMMIT, "runtime_source_commit": RUNTIME_COMMIT,
        "reference_bundle_sha256": ref["manifest"]["bundle"]["sha256"],
        "summary": {"known_atlases": len(registries), "global_sprite_ids": len(owners),
                    "cross_atlas_colliding_sprite_ids": len(collisions), "missing_atlas_sources": len(missing_sources),
                    "effective_blockstate_definitions": len(block_paths), "block_model_roots": len(block_models),
                    "effective_item_definitions": len(item_paths), "regular_item_model_roots": len(regular),
                    "special_base_roots": len(special), "unique_model_roots_examined": len(roots),
                    "model_bodies_resolved": len(resolver.cache), "full_material_object_slots_parsed": resolver.full_material_slots,
                    "pack_item_definitions": len(graphs), "pack_cmd_ranges": sum(len(r["cmd_thresholds"]) for r in graphs.values()),
                    "rejected_block_model_roots": len(rejected), "mixed_atlas_item_model_roots": len(mixed),
                    "roots_with_missing_quad_dependencies": len(bad_faces),
                    "retained_particle_slot_or_sprite_warnings": len(particles)},
        "atlas_sprite_counts": {a: len(r) for a, r in sorted(registries.items())},
        "collisions": collisions, "missing_atlas_sources": missing_sources,
        "rejected_block_models": rejected, "mixed_atlas_item_models": mixed, "missing_quad_dependencies": bad_faces,
        "particle_warnings": particles, "special_renderer_node_types": special_types,
        "world_states": world, "shaders": shaders,
        "rules": {"sprite_lookup": "explicit missingno -> blocks; otherwise items first then blocks",
                  "block_quads": "blocks only", "item_quads": "one atlas per regular leaf; not per composite",
                  "palette_files": "textures/palettes/<id>.png",
                  "full_materials": "sprite + force_translucent accepted; flag does not affect atlas choice"},
        "minecraft_client_tested": False, "gpu_rendering_tested": False, "plugin_runtime_tested": False,
        "full_component_runtime_acceptance": False,
        "limits": ["Static file/graph checks against pinned extracted assets and third-party decompiled sources, not Mojang runtime execution.",
                   "Legacy armor/emote shader effects are unported/unbound on vanilla 26.3. Preserving files is not proof these effects work.",
                   "Missing particle slots, absent custom artwork/vanilla fallbacks and sound warnings from v2 are not claimed repaired.",
                   "Special renderer internals, actual animation playback, textures on GPU, skills and delivery need a client test.",
                   "The client keeps the v2 CMD scheme; it is not the matching generated pack for the separate named-item SERVER-FILES bundle."]}


def port_special_renderers(body, item, vanilla):
    """Attach target transforms ONLY to vanilla-renderer leaves, not custom meshes.

    Includes the reviewed custom display bases of minecraft:player_head: they
    still use that renderer's head geometry, not a regular cuboid item model.
    Shield's new transform is at its vanilla condition root. Apply it once to
    each shield special leaf, because the v2 graph interleaves custom 3D shields
    and vanilla fallback/reset branches. Wrapping the whole CMD graph would flip
    custom geometry as well and is intentionally forbidden.
    """
    doc = load(body)
    target = load(vanilla[f"assets/minecraft/items/{item}.json"])["model"]
    transform = target["transformation"]
    changed = 0
    for node in graph_nodes(doc["model"]):
        if node["type"] != "minecraft:special":
            continue
        if item == "shield":
            expected_model = {"type": "minecraft:shield"}
            expected_bases = {"minecraft:item/shield", "minecraft:item/shield_blocking"}
        else:
            expected_model = target["model"]
            expected_bases = PLAYER_HEAD_BASES if item == "player_head" else {target["base"]}
        if node.get("model") != expected_model or node.get("base") not in expected_bases:
            raise ValueError("Unreviewed custom special renderer; not safe to apply a vanilla transform")
        if set(node) != {"type", "base", "model"}:
            raise ValueError("Special node has an existing/unreviewed transform")
        node["transformation"] = deepcopy(transform)
        changed += 1
    if not changed:
        raise ValueError("No reviewed special renderer leaves found")
    return encode(doc), changed


def plan_port(assets, *, reference=None):
    ref = reference or load_reference()
    meta = load(assets["pack.mcmeta"])
    if (meta["pack"].get("min_format") != [75, 0] or meta["pack"].get("max_format") != [75, 0]
            or meta["pack"].get("pack_format") != 75 or meta.get("overlays") or meta.get("filter")):
        raise ValueError("Expected the root-only working 1.21.11 v2")
    rows = ref["transitions"]["transitions"]
    transitions = {r["sprite"]: r for r in rows}
    if len(transitions) != len(rows) or len(rows) != 80:
        raise ValueError("Unexpected transition coverage")
    result = dict(assets)
    atlas = load(assets[BLOCK_ATLAS])
    seen = set()
    for source in atlas["sources"]:
        if source.get("type") != "minecraft:single" or set(source) != {"type", "resource", "sprite"}:
            raise ValueError("Expected reviewed explicit v2 block sources")
        row = transitions.get(source["sprite"])
        if row is None:
            continue
        if source["sprite"] in seen or resource(source["resource"], "textures", ".png") != row["from_path"]:
            raise ValueError("Transition source differs from the reviewed vanilla binding")
        seen.add(source["sprite"])
        if row["mode"] == "identical_vanilla_png_relocation":
            if row["old_git_blob"] != row["target_git_blob"] or row["to_path"] not in ref["index"]["files"]:
                raise ValueError("Relocation is not byte-proven")
            match = re.fullmatch(r"assets/([^/]+)/textures/(.+)\.png", row["to_path"])
            if not match:
                raise ValueError("Invalid relocation target")
            source["resource"] = location(match[1] + ":" + match[2])
        elif row["mode"] == "retain_old_vanilla_png_at_legacy_path":
            body = ref["compatibility"].get(row["to_path"])
            if body is None or git_blob(body) != row["old_git_blob"] or digest(body) != row["compat_sha256"]:
                raise ValueError("Legacy compatibility image differs")
        else:
            raise ValueError("Unknown transition mode")
    if seen != set(transitions):
        raise ValueError("Some reviewed sprites were lost or changed")
    result[BLOCK_ATLAS] = encode(atlas)
    for path, body in ref["compatibility"].items():
        if path in result:
            raise ValueError("Compatibility copy would overwrite existing artwork")
        result[path] = body
    renderer_changes = {}
    for path in sorted(SPECIAL_ITEMS):
        result[path], count = port_special_renderers(assets[path], Path(path).stem, ref["vanilla"])
        renderer_changes[path] = count
    meta["pack"].update(pack_format=97, min_format=FORMAT, max_format=FORMAT, description=LABEL)
    meta["pack"].pop("supported_formats", None)
    result["pack.mcmeta"] = encode(meta)
    modified = sorted(p for p in assets if result[p] != assets[p])
    added = sorted(set(result) - set(assets))
    if (set(modified) != ALLOWED_CHANGES or set(added) != set(ref["compatibility"])
            or set(assets) - set(result) or payload_digest(assets, ALLOWED_CHANGES) != payload_digest(
                {p: result[p] for p in assets}, ALLOWED_CHANGES)):
        raise ValueError("Unexpected change to source artwork/geometry/animations")
    before_graphs, after_graphs = graph_check(assets), graph_check(result)
    if before_graphs != after_graphs:
        raise ValueError("CMD thresholds or graph topology changed")
    after = audit_assets(result, reference=ref)
    if after["result"] == "FAIL":
        raise ValueError("Target atlas/model/world audit did not pass")
    counts = {"png_files": sum(p.endswith(".png") for p in assets),
              "model_json_files": sum(bool(common.MODEL_PATH.fullmatch(p)) for p in assets),
              "png_metadata_files": sum(p.endswith(".png.mcmeta") for p in assets),
              "animation_metadata_files": sum(p.endswith(".png.mcmeta") and "animation" in load(b) for p, b in assets.items()),
              "ogg_files": sum(p.endswith(".ogg") for p in assets),
              "font_json_files": sum(bool(re.fullmatch(r"assets/[^/]+/font/.+\.json", p)) for p in assets),
              "blockstate_json_files": sum("/blockstates/" in p and p.endswith(".json") for p in assets),
              "legacy_shader_files": len(LEGACY_SHADER_FILES)}
    report = {"operation": "standalone_client_port_from_working_v2", "status": "LOCAL_TEST_CANDIDATE_NOT_RUNTIME_CERTIFIED",
              "target_client": "26.3", "resource_format": FORMAT, "source_archive_sha256_required": INPUT_SHA256,
              "metadata_only_conversion": False, "server_generated_zip_required_to_build": False,
              "modified_entries": modified, "added_entries": added, "removed_entries": [],
              "unchanged_original_entry_payloads": len(assets) - len(modified),
              "unchanged_original_component_counts": counts,
              "unchanged_original_payload_manifest_sha256": payload_digest(assets, ALLOWED_CHANGES),
              "original_pngs_models_animation_metadata_fonts_sounds_and_shaders_byte_preserved": True,
              "custom_mesh_geometry_uv_resolution_frames_or_timings_changed": False,
              "original_cmd_ids_thresholds_and_graph_topology_preserved": True,
              "vanilla_atlas_sprite_ids_removed_or_renamed": False,
              "identical_vanilla_png_relocations": sum(r["mode"] == "identical_vanilla_png_relocation" for r in rows),
              "unchanged_legacy_vanilla_pngs_added": len(added),
              "vanilla_special_renderer_transforms_added": renderer_changes,
              "custom_regular_item_nodes_transformed": False,
              "atlas_transitions_manifest_sha256": ref["manifest"]["atlas_transitions_sha256"],
              "target_audit_summary": after["summary"], "target_world_states": after["world_states"],
              "shaders": after["shaders"], "minecraft_client_tested": False, "gpu_rendering_tested": False,
              "full_component_runtime_acceptance": False, "server_modified": False, "hosting_updated": False,
              "world_files_modified": False, "panel_access_performed": False, "limits": after["limits"]}
    return result, report, after


def output_paths(output):
    output = Path(output)
    return {"zip": output, **{k: output.with_name(output.name + s) for k, s in (
        ("receipt", ".report.json"), ("audit", ".audit.json.gz"), ("sha1", ".sha1"), ("sha256", ".sha256"))}}


def build_pack(source, output):
    source, output = Path(source), Path(output)
    paths = output_paths(output)
    if not source.is_file() or source.is_symlink() or source.stat().st_size > MAX_ZIP or output.suffix.lower() != ".zip":
        raise ValueError("Expected bounded regular v2 ZIP and a new .zip destination")
    if any(p.resolve() == source.resolve() or p.exists() or p.is_symlink() for p in paths.values()):
        raise ValueError("Input/output must differ; existing files and sidecars are never overwritten")
    initial = sha_file(source)
    if initial["sha256"] != INPUT_SHA256:
        raise ValueError("Only the exact reviewed working v2 is accepted; source/generated/server ZIPs need a different migration")
    assets = read_pack(source)
    planned, report, audit = plan_port(assets)
    report["image_integrity"] = verify_pngs(planned)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".client26-3-", dir=output.parent) as tmp:
        staged = {k: Path(tmp) / p.name for k, p in paths.items()}
        with zipfile.ZipFile(source) as reader, zipfile.ZipFile(staged["zip"], "w") as writer:
            writer.comment = reader.comment
            for entry in reader.infolist():
                writer.writestr(copy(entry), b"" if entry.is_dir() else planned[entry.filename],
                                compress_type=entry.compress_type, compresslevel=9)
            for name in report["added_entries"]:
                entry = zipfile.ZipInfo(name, date_time=(2026, 12, 3, 0, 0, 0))
                entry.compress_type = zipfile.ZIP_DEFLATED
                entry.external_attr = 0o100644 << 16
                writer.writestr(entry, planned[name], compresslevel=9)
        if staged["zip"].stat().st_size > MAX_ZIP or read_pack(staged["zip"]) != planned:
            raise ValueError("Written pack failed CRC/payload validation")
        if sha_file(source) != initial:
            raise ValueError("Input changed while building")
        report["input"] = {"filename": source.name, "bytes": source.stat().st_size, **initial}
        report["output"] = {"filename": output.name, "bytes": staged["zip"].stat().st_size, **sha_file(staged["zip"])}
        report["input_bytes_unchanged"] = True
        report["crc_and_all_member_payloads_verified"] = True
        staged["receipt"].write_bytes(encode(report))
        staged["audit"].write_bytes(gzip.compress(encode(audit), mtime=0))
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
    build = sub.add_parser("build", help="Build a NEW client ZIP from working 1.21.11 v2, offline")
    build.add_argument("--input", type=Path, default=INPUT)
    build.add_argument("--output", type=Path, required=True)
    audit = sub.add_parser("audit", help="Audit an actual 26.3 client ZIP, not a server-source ZIP")
    audit.add_argument("pack", type=Path)
    audit.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            result = build_pack(args.input, args.output)
            print(encode({"output": result["output"], "summary": result["target_audit_summary"],
                          "minecraft_client_tested": False, "full_component_runtime_acceptance": False}).decode(), end="")
        else:
            result = audit_assets(read_pack(args.pack))
            if args.report:
                with args.report.open("xb") as stream:
                    stream.write(encode(result))
            print(encode({"result": result["result"], "summary": result["summary"],
                          "minecraft_client_tested": False, "full_component_runtime_acceptance": False}).decode(), end="")
            return 1 if result["result"] == "FAIL" else 0
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError, OverflowError, zipfile.BadZipFile) as exc:
        print(f"26.3 client port refused/incomplete: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
