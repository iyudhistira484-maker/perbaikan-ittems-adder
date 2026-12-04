#!/usr/bin/env python3
"""Audit 1.21.11 atlas ownership and per-model quad atlas compatibility.

Unlike the historical per-atlas existence checks, normal model texture slots use
ITEMS FIRST, then BLOCKS. Block quads must use blocks; each regular item model
leaf must use one atlas. Particle icons are separate from those quad rules.
All 15 pinned vanilla atlas definitions, all effective blockstates and all item
branches are examined. No Minecraft/GPU, shader or special renderer is executed.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
import re
import sys
import zipfile

from audit_client_1_21_11 import atlas_registry, read_pack
from audit_pack_performance_1_21_11 import graph_nodes
from hotfix_client_shaders import sha_file
from optimize_atlases_1_21_11 import block_roots, load_reference
from recover_client_1_21_11 import encode, load, location, resource

ATLAS_PATH = re.compile(r"assets/[^/]+/atlases/.+\.json\Z")
MODEL_PATH = re.compile(r"assets/[^/]+/models/.+\.json\Z")
ITEM_PATH = re.compile(r"assets/[^/]+/items/.+\.json\Z")
MODEL_KEYS = {"parent", "textures", "elements", "ambientocclusion", "display", "gui_light",
              "groups", "texture_size", "credit", "name", "format_version", "__comment", "overrides"}
KNOWN_ATLASES = {"armor_trims", "banner_patterns", "beds", "blocks", "celestials", "chests",
                 "decorated_pot", "gui", "items", "map_decorations", "paintings", "particles",
                 "shield_patterns", "shulker_boxes", "signs"}
AXES = {"west": 0, "east": 0, "down": 1, "up": 1, "north": 2, "south": 2}
MISSINGNO = "minecraft:missingno"


def atlas_sets(assets, index, vanilla):
    """Vanilla source rules apply to pack files too (e.g. textures/item/empty)."""
    files = set(index["files"]) | set(assets)
    paths = {p for p in vanilla if ATLAS_PATH.fullmatch(p)}
    if {Path(p).stem for p in paths} != KNOWN_ATLASES:
        raise ValueError("Need all 15 pinned vanilla atlases")
    if {p for p in assets if ATLAS_PATH.fullmatch(p)} - paths:
        raise ValueError("Unknown atlas definition; cannot determine all owners")
    defaults, effective = {}, {}
    for path in sorted(paths):
        name = Path(path).stem
        base = load(vanilla[path])
        defaults[name] = atlas_registry([base], files)
        documents = [base] + ([load(assets[path])] if path in assets else [])
        effective[name] = atlas_registry(documents, files)
    return defaults, effective


def sprite_owners(registries):
    owners = defaultdict(dict)
    for atlas, registry in sorted(registries.items()):
        for sprite, dependencies in sorted(registry.items()):
            owners[sprite][atlas] = dependencies
    return dict(owners)


def model_atlas(sprite, registries):
    # Each stitched atlas also contains the runtime-generated missingno sprite.
    # An explicit missingno slot uses item-first lookup. A MISSING slot/source,
    # in contrast, falls back to blockMissing in ModelManager (see model_row).
    if sprite == MISSINGNO or sprite in registries["items"]:
        return "items"
    if sprite in registries["blocks"]:
        return "blocks"
    return None


@dataclass
class Resolved:
    textures: dict
    elements: list
    generated: bool = False


def resolve_slot(reference, textures):
    """Faces name a slot, with or without '#'; literals live in texture maps."""
    if not isinstance(reference, str) or not reference:
        raise ValueError("Texture slot reference must be a nonempty string")
    value = reference if reference.startswith("#") else "#" + reference
    seen = set()
    while value.startswith("#"):
        slot = value[1:]
        if not slot or slot in seen or slot not in textures:
            return None
        seen.add(slot)
        value = textures[slot]
        if not isinstance(value, str) or not value:
            raise ValueError("Texture bindings must be nonempty strings")
    return location(value)


class QuadResolver:
    """Resolve inheritance/slots for atlas checking, not a complete model codec."""
    def __init__(self, assets, vanilla):
        self.documents = {p: load(b) for p, b in {**vanilla, **assets}.items() if MODEL_PATH.fullmatch(p)}
        self.cache = {}

    def resolve(self, ref, trail=()):
        ref = location(ref)
        if ref in trail or len(trail) > 64:
            raise ValueError("Cyclic/deep model parent chain")
        if ref in self.cache:
            return self.cache[ref]
        if ref == "minecraft:builtin/generated":
            return Resolved({"particle": "#layer0"}, [], True)
        if ref == "minecraft:builtin/entity":
            # Legacy special bases supply transforms/particle only; their dynamic
            # renderer is outside this quad audit, not inferred from an empty mesh.
            return Resolved({}, [])
        path = resource(ref, "models", ".json")
        if path not in self.documents:
            raise ValueError(f"Missing model body in atlas audit: {path}")
        doc = self.documents[path]
        if not isinstance(doc, dict) or set(doc) - MODEL_KEYS:
            raise ValueError(f"Unsupported model fields/loader: {path}")
        parent = self.resolve(doc["parent"], trail + (ref,)) if doc.get("parent") else Resolved({}, [])
        textures = doc.get("textures", {})
        if not isinstance(textures, dict) or any(not isinstance(k, str) or not isinstance(v, str) or not v
                                                 for k, v in textures.items()):
            raise ValueError("Unsupported texture map")
        for value in textures.values():
            if not value.startswith("#"):
                location(value)
        # Explicit elements: [] replaces inherited/generated geometry. The old
        # truthiness-based audit did not model this distinction.
        elements = doc["elements"] if "elements" in doc else parent.elements
        if not isinstance(elements, list):
            raise ValueError("Model elements must be an array")
        result = Resolved({**parent.textures, **textures}, elements,
                          parent.generated and "elements" not in doc)
        self.cache[ref] = result
        return result

    def usage(self, ref):
        model = self.resolve(ref)
        sprites, unresolved = set(), set()
        if model.generated:
            # ItemModelGenerator stops at the first missing layer, not just any
            # layer declaration. Particle is inherited as #layer0 by the builtin.
            for layer in range(5):
                sprite = resolve_slot(f"layer{layer}", model.textures)
                if sprite is None:
                    break
                sprites.add(sprite)
        else:
            for element in model.elements:
                if not isinstance(element, dict):
                    raise ValueError("Model element must be an object")
                start, end = element["from"], element["to"]
                if (not isinstance(start, list) or not isinstance(end, list) or len(start) != 3 or len(end) != 3
                        or any(type(v) not in (int, float) for v in start + end)):
                    raise ValueError("Model element coordinates must be three numbers")
                allowed = set(AXES)
                for axis in range(3):
                    if start[axis] == end[axis]:
                        allowed &= {face for face, normal in AXES.items() if normal == axis}
                faces = element.get("faces", {})
                if not isinstance(faces, dict) or set(faces) - set(AXES):
                    raise ValueError("Unknown model face direction")
                for direction, face in faces.items():
                    if direction not in allowed:
                        continue  # SimpleUnbakedGeometry drops degenerate side faces.
                    if not isinstance(face, dict):
                        raise ValueError("Model face must be an object")
                    sprite = resolve_slot(face["texture"], model.textures)
                    if sprite is None:
                        unresolved.add(face["texture"])
                    else:
                        sprites.add(sprite)
        return {"sprites": sorted(sprites), "unresolved_face_slots": sorted(unresolved),
                "particle": resolve_slot("particle", model.textures)}


def item_roots(assets, vanilla):
    documents = {p: b for p, b in {**vanilla, **assets}.items() if ITEM_PATH.fullmatch(p)}
    regular, special, kinds = defaultdict(set), defaultdict(set), Counter()
    for path, body in sorted(documents.items()):
        for node in graph_nodes(load(body)["model"]):
            kind = node["type"].removeprefix("minecraft:")
            if kind == "model":
                regular[location(node["model"])].add(path)
            elif kind == "special":
                special[location(node["base"])].add(path)
                kinds[location(node["model"]["type"])] += 1
    # A composite's leaves may use different atlases. Only a SINGLE baked leaf
    # must be homogeneous; combining the whole item graph would be a false error.
    return dict(regular), dict(special), dict(sorted(kinds.items())), sorted(documents)


def model_row(root, usage, registries):
    bindings = [{"sprite": s, "atlas": model_atlas(s, registries)} for s in usage["sprites"]]
    missing = [b["sprite"] for b in bindings if b["atlas"] is None]
    atlases = {b["atlas"] for b in bindings if b["atlas"] is not None}
    if missing or usage["unresolved_face_slots"]:
        atlases.add("blocks")  # Runtime blockMissing, not a successful resolution.
    return {"model": root, "quad_atlases": sorted(atlases), "quad_sprite_bindings": bindings,
            "missing_quad_sprites": missing, "unresolved_face_slots": usage["unresolved_face_slots"]}


def audit_assets(assets, *, reference=None):
    index, vanilla, manifest = reference or load_reference()
    metadata = load(assets["pack.mcmeta"])
    if (metadata["pack"].get("pack_format") != 75 or metadata["pack"].get("min_format") != [75, 0]
            or metadata["pack"].get("max_format") != [75, 0] or metadata.get("overlays") or metadata.get("filter")):
        raise ValueError("Expected root-only format 75.0; overlays/filters require a separate audit")
    defaults, registries = atlas_sets(assets, index, vanilla)
    owners = sprite_owners(registries)
    collisions = [{"sprite": s, "atlases": sorted(o), "dependencies": o} for s, o in sorted(owners.items()) if len(o) > 1]
    available = set(index["files"]) | set(assets)
    missing_sources = [{"atlas": a, "sprite": s, "dependency": p}
                       for a, reg in sorted(registries.items()) for s, deps in sorted(reg.items()) for p in deps
                       if p not in available]
    block_models, block_paths = block_roots(assets, vanilla)
    regular, special, special_types, item_paths = item_roots(assets, vanilla)
    resolver = QuadResolver(assets, vanilla)
    rejected, mixed, bad_faces, particle_warnings = [], [], [], []
    roots = block_models | set(regular) | set(special)
    particle_atlases = Counter()
    for root in sorted(roots):
        usage = resolver.usage(root)
        row = model_row(root, usage, registries)
        if root in block_models and set(row["quad_atlases"]) - {"blocks"}:
            rejected.append(row)
        if root in regular and len(row["quad_atlases"]) > 1:
            mixed.append({**row, "item_definitions": sorted(regular[root])})
        if root in block_models or root in regular:
            if row["missing_quad_sprites"] or row["unresolved_face_slots"]:
                bad_faces.append(row)
        particle = usage["particle"]
        if particle is None:
            particle_warnings.append({"model": root, "code": "missing_particle_slot"})
        elif model_atlas(particle, registries) is None:
            particle_warnings.append({"model": root, "code": "missing_particle_sprite", "sprite": particle})
        else:
            particle_atlases[model_atlas(particle, registries)] += 1
    cmd_paths = [p for p in assets if ITEM_PATH.fullmatch(p)]
    cmd_ranges = 0
    for p in cmd_paths:
        node = load(assets[p])["model"]
        if node.get("type") == "minecraft:range_dispatch" and node.get("property") == "minecraft:custom_model_data":
            cmd_ranges += len(node["entries"])
    violations = bool(collisions or missing_sources or rejected or mixed or bad_faces)
    return {
        "result": "FAIL" if violations else "STATIC_ATLAS_OWNERSHIP_PASS_WITH_RETAINED_WARNINGS",
        "target_client": "1.21.11", "resource_format": [75, 0],
        "reference_asset_commit": manifest["asset_commit"], "reference_bundle_sha256": manifest["bundle"]["sha256"],
        "rules": {"normal_model_lookup": "items first, then blocks; no fallback to other atlases",
                  "block_quads": "blocks only", "regular_item_leaf_quads": "one atlas per leaf, not per composite graph",
                  "particle_icons": "separate slot; blocks and items both supported, not part of quad homogeneity",
                  "special_bases": "parent/particle lookup only; dynamic special renderer geometry not simulated"},
        "summary": {"known_atlases": len(registries), "global_sprite_ids": len(owners),
                    "cross_atlas_colliding_sprite_ids": len(collisions), "missing_atlas_sources": len(missing_sources),
                    "effective_blockstate_definitions": len(block_paths), "block_model_roots": len(block_models),
                    "effective_item_definitions": len(item_paths), "regular_item_model_roots": len(regular),
                    "special_base_roots": len(special), "unique_model_roots_examined": len(roots),
                    "model_bodies_resolved": len(resolver.cache),
                    "pack_item_definitions": len(cmd_paths), "pack_cmd_ranges": cmd_ranges,
                    "rejected_block_model_roots": len(rejected), "mixed_atlas_item_model_roots": len(mixed),
                    "item_definitions_with_mixed_atlas_leaves": len({p for row in mixed for p in row["item_definitions"]}),
                    "roots_with_missing_quad_dependencies": len(bad_faces),
                    "retained_particle_slot_or_sprite_warnings": len(particle_warnings),
                    "resolved_particle_icons_by_atlas": dict(sorted(particle_atlases.items()))},
        "atlas_sprite_counts": {name: len(reg) for name, reg in sorted(registries.items())},
        "collisions": collisions, "missing_atlas_sources": missing_sources,
        "rejected_block_models": rejected, "mixed_atlas_item_models": mixed, "missing_quad_dependencies": bad_faces,
        "particle_warnings": particle_warnings, "special_renderer_node_types": special_types,
        "minecraft_client_tested": False, "gpu_rendering_tested": False,
        "limits": ["Source-driven static simulation, not actual model baking/GPU execution or a complete Minecraft codec.",
                   "Includes every weighted block application and regular item branch from the pinned vanilla + pack stack only.",
                   "Missing particle slots remain explicit; no arbitrary first-texture substitutions and no effect/frame deletion.",
                   "Unreached legacy model inventory, sound playback, shaders, fonts, skins and special renderer internals are outside this atlas-specific check.",
                   "Zero atlas violations does not certify every component or eliminate the need for a fresh client log."]}


def audit_pack(path):
    path = Path(path)
    initial = sha_file(path)
    report = audit_assets(read_pack(path))
    if sha_file(path) != initial:
        raise ValueError("Pack changed during audit")
    report["input"] = {"path": str(path), "bytes": path.stat().st_size, **initial}
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.output.resolve() == args.pack.resolve() or args.output.exists() or args.output.is_symlink():
            raise ValueError("Use a new report path; never overwrite input or existing files")
        report = audit_pack(args.pack)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("xb") as file:
            file.write(encode(report))
    except (ValueError, OSError, KeyError, TypeError, AttributeError, RecursionError, zipfile.BadZipFile) as exc:
        print(f"Atlas audit incomplete: {exc}", file=sys.stderr)
        return 2
    print(encode({"result": report["result"], "summary": report["summary"]}).decode(), end="")
    return 1 if report["result"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
