#!/usr/bin/env python3
"""Compile/link actual armor-pack shaders for pinned target pipeline variants.

Uses an explicitly supplied glslang executable. Resolves Minecraft includes
locally from the verified reference bundle and the pack. No downloads, server
calls, OpenGL context or GPU execution. Also compiles target vanilla controls,
checks active uniform interfaces, and compares preprocessed non-armor branches.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import repair_client_armor as armor
from audit_client_1_21_11 import read_pack
from recover_client_1_21_11 import encode

PIPELINES = "net/minecraft/client/renderer/RenderPipelines.java"
BUILDER = re.compile(r"RenderPipeline\.builder\(([^)]*)\)")
ASSIGNMENT = re.compile(r"\b([A-Z][A-Z0-9_]+)\s*=\s*(.+);\s*$")
INCLUDE = re.compile(r"^\s*#(?:moj_import|include)\s+<([a-z0-9_./:-]+)>\s*$", re.M)
CONSTANTS = {"LevelRenderer.OIT_COEFFICIENT_COUNT": "8", "LevelRenderer.OIT_TRANSMITTANCE_TARGET_COUNT": "2"}


def combine(*records):
    out = {"defines": {}, "vertex": None, "fragment": None}
    for rec in records:
        out["defines"].update(rec["defines"])
        for key in ("vertex", "fragment"):
            if rec.get(key):
                out[key] = rec[key]
    return out


def operations(text, snippets):
    out = combine()
    for name in re.findall(r"\.withSnippet\(([A-Z][A-Z0-9_]*)\)", text):
        out = combine(out, snippets[name])
    for key, value in re.findall(r'\.withShaderDefine\("([A-Z0-9_]+)"(?:,\s*([^)]*))?\)', text):
        value = CONSTANTS.get(value.strip(), value.strip())
        if value.endswith(("f", "F")):
            value = value[:-1]
        if value and not re.fullmatch(r"[0-9.]+", value):
            raise ValueError("Unreviewed shader define expression: " + value)
        out["defines"][key] = value or "1"
    for stage in ("Vertex", "Fragment"):
        found = re.findall(r'\.with' + stage + r'Shader\("([^"]+)"\)', text)
        if found:
            if len(found) != 1:
                raise ValueError("Ambiguous shader stage selection")
            out[stage.lower()] = found[0]
    return out


def pipeline_variants(ref, version):
    """Resolve builder/snippet inheritance in the pinned Java source bodies."""
    snippets, rows = {}, []
    if version == "26.3":
        level = ref["net/minecraft/client/renderer/LevelRenderer.java"].decode()
        if "OIT_COEFFICIENT_COUNT = Math.powExact((int)2, (int)3)" not in level:
            raise ValueError("Unreviewed OIT coefficient configuration")
        oit = ref["net/minecraft/client/renderer/oit/OitPipelineSet.java"].decode()
        for phase in ("DEPTH_BOUNDS", "TRANSMITTANCE", "ACCUMULATE"):
            if "RenderPipeline.builder(this.baseSnippet, RenderPipelines.OIT_" + phase + "_SNIPPET)" not in oit:
                raise ValueError("Unreviewed OIT pipeline inheritance")
    for line in ref[PIPELINES].decode().splitlines():
        match = ASSIGNMENT.search(line)
        if not match:
            continue
        name, expression = match.groups()
        builder = BUILDER.search(expression)
        if not builder:
            continue
        args = builder.group(1)
        names = [] if args.startswith("new RenderPipeline.Snippet") else [s.strip() for s in args.split(",") if s.strip()]
        inherited = combine(*(snippets[n] for n in names))
        if "OitPipelineSet.builder(" in expression:
            chunks = re.split(r"\.with(DepthBounds|Transmittance|Accumulate)Modifier\(", expression)
            base = combine(inherited, operations(chunks[0], snippets))
            if (base["vertex"], base["fragment"]) != ("core/entity", "core/entity"):
                continue
            modifiers = {chunks[i]: chunks[i + 1] for i in range(1, len(chunks), 2)}
            for phase, title in [("DEPTH_BOUNDS", "DepthBounds"), ("TRANSMITTANCE", "Transmittance"), ("ACCUMULATE", "Accumulate")]:
                row = combine(base, snippets["OIT_" + phase + "_SNIPPET"], operations(modifiers.get(title, ""), snippets))
                row["pipeline"] = name + "/" + phase
                rows.append(row)
        else:
            rec = combine(inherited, operations(expression, snippets))
            if ".buildSnippet()" in expression:
                snippets[name] = rec
            elif (rec["vertex"], rec["fragment"]) in (("core/entity", "core/entity"), ("core/rendertype_outline", "core/rendertype_outline")):
                rec["pipeline"] = name
                rows.append(rec)
    if not rows or not any(r["pipeline"] == "ARMOR_CUTOUT_NO_CULL" for r in rows):
        raise ValueError("Target armor pipeline not resolved")
    if version == "26.3" and not any(r["pipeline"] == "ARMOR_CUTOUT_NO_CULL_GLINT" for r in rows):
        raise ValueError("Target enchanted armor pipeline not resolved")
    # Exercise both depth-coordinate conventions present in the target shader
    # source. These are compile variants, not claims of testing GPU backends.
    if version == "26.3":
        for row in list(rows):
            other = deepcopy(row)
            other["defines"]["RENDERPEARL_DEPTH_IS_ZERO_TO_ONE"] = "1"
            other["pipeline"] += "/ZERO_TO_ONE_DEPTH"
            rows.append(other)
    return rows


def expand_includes(body, resources, seen=()):
    if len(seen) > 40:
        raise ValueError("Include recursion too deep")
    def replace(match):
        identifier = match.group(1)
        namespace, relative = identifier.split(":", 1) if ":" in identifier else ("minecraft", identifier)
        if ".." in relative.split("/") or relative.startswith("/"):
            raise ValueError("Unsafe shader include path")
        path = f"assets/{namespace}/shaders/include/{relative}"
        if path in seen:
            raise ValueError("Shader include cycle: " + path)
        if path not in resources:
            raise ValueError("Missing shader include: " + path)
        included = resources[path].decode()
        # 1.21.11's Mojang imports carry their own #version directives. The
        # game consolidates those into the root version; do not feed duplicate
        # #version lines to glslang. This pinned bundle uses only GLSL 330.
        versions = re.findall(r"^\s*#version\s+([^\n]+)", included, re.M)
        if any(v.strip() != "330" for v in versions):
            raise ValueError("Unreviewed imported GLSL version")
        included = re.sub(r"^\s*#version\s+330\s*\n", "\n", included, flags=re.M)
        return expand_includes(included, resources, seen + (path,))
    expanded = INCLUDE.sub(replace, body)
    if re.search(r"^\s*#(?:include|moj_import)\b", expanded, re.M):
        raise ValueError("Unresolved/unreviewed shader include directive")
    return expanded


def shader_source(body, resources, defines):
    text = expand_includes(body.decode(), resources)
    if text.count("#version 330") != 1 or not text.startswith("#version 330\n"):
        raise ValueError("Expected the target GLSL 330 shader header")
    injected = "".join(f"#define {key} {value}\n" for key, value in sorted(defines.items()))
    return text.replace("#version 330\n", "#version 330\n" + injected, 1)


def bridge_enabled(defines):
    return ({"PER_FACE_LIGHTING", "NO_OVERLAY", "ALPHA_CUTOUT"} <= set(defines)
            and not set(defines) & {"EMISSIVE", "OIT", "APPLY_TEXTURE_MATRIX", "DISSOLVE", "NO_CARDINAL_LIGHTING"})


def reflection_interface(output):
    out, current = {}, None
    for line in output.splitlines():
        if line.endswith(" reflection:"):
            current = line[:-1]
            out[current] = []
        elif current and line.strip() and ": " in line:
            out[current].append(line.split(": ", 1)[0])
    return {k: sorted(out.get(k, [])) for k in ("Uniform reflection", "Uniform block reflection")}


def tokens(preprocessed):
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", preprocessed, flags=re.S)
    text = re.sub(r"^\s*#line[^\n]*", "", text, flags=re.M)
    return re.findall(r"[A-Za-z_][A-Za-z_0-9]*|(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?|[^\s]", text)


def run(executable, args):
    result = subprocess.run([str(executable), *map(str, args)], capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise ValueError("GLSL compile/preprocess/link failed:\n" + result.stdout + result.stderr)
    return result.stdout + result.stderr


def compile_pack(assets, version, executable):
    review = armor.load_review()
    ref = armor.load_reference(version, review)
    expected = armor.shader_additions(version, ref, review)
    if any(assets.get(p) != b for p, b in expected.items()):
        raise ValueError("Compile the exact reviewed shaders from the actual pack")
    variants = pipeline_variants(ref, version)
    resources = {**ref, **assets}
    version_string = run(executable, ["--version"])
    rows, cache = [], {}
    with tempfile.TemporaryDirectory(prefix="armor-glsl-") as directory:
        directory = Path(directory)
        for variant in variants:
            key = (variant["vertex"], variant["fragment"], tuple(sorted(variant["defines"].items())))
            if key in cache:
                rows.append({"pipeline": variant["pipeline"], "same_shader_variant_as": cache[key]["pipeline"], "passed": True})
                continue
            compiled, inputs, source_hashes = {}, {}, {}
            for kind, effective in (("vanilla", ref), ("patched", resources)):
                inputs[kind], source_hashes[kind] = [], {}
                for stage, extension, suffix in (("vertex", "vsh", "vert"), ("fragment", "fsh", "frag")):
                    path = "assets/minecraft/shaders/" + variant[stage] + "." + extension
                    source = shader_source(effective[path], effective, variant["defines"])
                    out = directory / f"{kind}.{suffix}"
                    out.write_text(source)
                    inputs[kind].append(out)
                    source_hashes[kind][stage] = armor.port.digest(source.encode())
                compiled[kind] = run(executable, ["-l", "-q", *inputs[kind]])
            baseline_interface = reflection_interface(compiled["vanilla"])
            patched_interface = reflection_interface(compiled["patched"])
            if baseline_interface != patched_interface:
                raise ValueError("New/unbound uniform interface for " + variant["pipeline"])
            unchanged = variant["vertex"] == "core/entity" and not bridge_enabled(variant["defines"])
            if unchanged:
                for old, new in zip(inputs["vanilla"], inputs["patched"]):
                    if tokens(run(executable, ["-E", old])) != tokens(run(executable, ["-E", new])):
                        raise ValueError("Non-armor preprocessed shader changed: " + variant["pipeline"])
            row = {"pipeline": variant["pipeline"], "defines": variant["defines"], "passed": True,
                   "vanilla_control_compiles": True, "patched_pair_compiles_and_links": True,
                   "uniform_interface_identical": True, "uniform_interface": patched_interface,
                   "non_armor_preprocessed_tokens_identical": True if unchanged else None,
                   "expanded_source_sha256": source_hashes}
            cache[key] = row
            rows.append(row)
    return {"result": "GLSL_COMPILE_AND_LINK_PASS_NOT_GPU_EXECUTION", "target_client": version,
            "compiler_version": version_string.strip(), "compiler_executable_sha256": armor.sha_file(executable)["sha256"],
            "shader_resources_sha256": {p: armor.port.digest(b) for p, b in expected.items()},
            "target_pipeline_configurations": len(rows), "unique_define_and_shader_pairs": len(cache),
            "compiled_linked_pairs_including_vanilla_controls": len(cache) * 2,
            "non_armor_token_identical_pairs": sum(r.get("non_armor_preprocessed_tokens_identical") is True for r in rows),
            "rows": rows, "minecraft_executed": False, "gpu_executed": False,
            "limits": "Pinned source-driven pipeline variants, include expansion and Khronos glslang compilation/linking. Not the Minecraft preprocessor/driver, pipeline binding or GPU rendering; OpenGL/Vulkan runtime acceptance not established."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    parser.add_argument("--version", choices=armor.VERSIONS, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.report.exists() or args.report.is_symlink():
            raise ValueError("Compiler receipt output already exists")
        result = compile_pack(read_pack(args.pack), args.version, args.compiler.resolve())
        result["pack"] = {"filename": args.pack.name, **armor.sha_file(args.pack)}
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("xb") as stream:
            stream.write(encode(result))
        print(encode({k: v for k, v in result.items() if k not in ("rows", "shader_resources_sha256")}).decode(), end="")
        return 0
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(f"Armor shader verification failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
