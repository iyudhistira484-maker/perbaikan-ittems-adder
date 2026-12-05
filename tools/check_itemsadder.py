#!/usr/bin/env python3
"""Static checks for this ItemsAdder source tree and its actual /iazip output.

These checks do NOT run Minecraft, compile GPU shaders, or prove that a client
accepted a pack. Missing artwork is reported separately from malformed inputs.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import struct
import sys
import urllib.error
import urllib.request
import zipfile

import yaml
from PIL import Image

TARGET_FORMAT = 15  # Minecraft Java 1.20 and 1.20.1 (not the data-pack format).
MAX_DOWNLOAD = 250 * 1024 * 1024
MAX_UNPACKED = 1024 * 1024 * 1024
MAX_ENTRY = 128 * 1024 * 1024
RESOURCE_PATH = re.compile(r"[a-z0-9_./-]+\Z")
NAMESPACE = re.compile(r"[a-z0-9_.-]+\Z")
GAME_EXTENSIONS = {".json", ".png", ".mcmeta", ".ogg", ".fsh", ".vsh", ".glsl", ".properties", ".ttf"}
ARMOR_MATERIALS = {
    "head": "LEATHER_HELMET", "chest": "LEATHER_CHESTPLATE",
    "legs": "LEATHER_LEGGINGS", "feet": "LEATHER_BOOTS",
}


class UniqueKeyLoader(yaml.SafeLoader):
    """Reject silently overwritten YAML keys (safe_load normally accepts them)."""


def unique_mapping(loader, node, deep=False):
    loader.flatten_mapping(node)
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in result:
            raise ValueError(f"duplicate YAML key {key!r} at line {key_node.start_mark.line + 1}")
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueKeyLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)


def load_yaml(text):
    return yaml.load(text, Loader=UniqueKeyLoader)


def unique_json(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def load_json(data):
    def reject_constant(value):
        raise ValueError(f"non-finite JSON number: {value}")
    return json.loads(data, object_pairs_hook=unique_json, parse_constant=reject_constant)


def resource_location(value, default_namespace="minecraft"):
    if not isinstance(value, str):
        raise ValueError(f"resource location must be a string: {value!r}")
    namespace, path = value.split(":", 1) if ":" in value else (default_namespace, value)
    if not NAMESPACE.fullmatch(namespace) or not RESOURCE_PATH.fullmatch(path):
        raise ValueError(f"invalid resource location {namespace}:{path}")
    if any(part in ("", ".", "..") for part in path.split("/")):
        raise ValueError(f"invalid resource path {path!r}")
    return namespace, path


def resource_file(value, kind, suffix, default_namespace="minecraft"):
    ns, path = resource_location(value, default_namespace)
    return f"assets/{ns}/{kind}/{path.removesuffix(suffix)}{suffix}"


def material_for(item):
    resource = item.get("resource") or {}
    if resource.get("material"):
        return resource["material"]
    # ItemsAdder legitimately infers the material for custom armor from its slot.
    armor = (item.get("specific_properties") or {}).get("armor") or {}
    return ARMOR_MATERIALS.get(armor.get("slot"))


class Report:
    def __init__(self, target, mode, minecraft_version="1.20.1"):
        self.target = str(target)
        self.mode = mode
        self.minecraft_version = minecraft_version
        self.errors = []
        self.warnings = []
        self.stats = {}

    def error(self, code, path, message):
        self.errors.append({"code": code, "path": str(path), "message": str(message)})

    def warn(self, code, path, message):
        self.warnings.append({"code": code, "path": str(path), "message": str(message)})

    def as_dict(self):
        return {
            "target": self.target, "mode": self.mode,
            "minecraft_target": f"Java {self.minecraft_version}", "static_checks_passed": not self.errors,
            "minecraft_client_tested": False,
            "notice": "Static checks only. A real client download and resource reload are still required.",
            "stats": self.stats, "errors": self.errors, "warnings": self.warnings,
        }


def check_metadata(data, path, report):
    if report.minecraft_version == "26.3":
        from modern_pack import check_modern_metadata
        check_modern_metadata(data, path, report)
        return
    try:
        document = load_json(data)
        pack = document["pack"]
        if type(pack.get("pack_format")) is not int or pack["pack_format"] != TARGET_FORMAT:
            report.error("pack_format", path, f"Expected resource-pack format {TARGET_FORMAT} for Java 1.20.1; got {pack.get('pack_format')!r}")
        if not isinstance(pack.get("description"), (str, dict, list)):
            report.error("pack_description", path, "Missing/invalid pack description")
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        report.error("pack_metadata", path, exc)


def animation_size(width, height, metadata):
    if not isinstance(metadata, dict):
        raise ValueError("texture metadata must be an object")
    animation = metadata.get("animation")
    if animation is None:
        return width, height
    if not isinstance(animation, dict):
        raise ValueError("animation must be an object")
    # Minecraft 1.20.1 AnimationMetadataSection frame-size rules.
    frame_w = animation.get("width", width if "height" in animation else min(width, height))
    frame_h = animation.get("height", height if "width" in animation else min(width, height))
    if any(type(n) is not int or n <= 0 for n in (frame_w, frame_h)):
        raise ValueError("animation frame width/height must be positive integers")
    if width % frame_w or height % frame_h:
        raise ValueError(f"image {width}x{height} is not a multiple of frames {frame_w}x{frame_h}")
    frametime = animation.get("frametime", 1)
    if type(frametime) is not int or frametime <= 0:
        raise ValueError("frametime must be a positive integer")
    count = (width // frame_w) * (height // frame_h)
    frames = animation.get("frames", [])
    if not isinstance(frames, list):
        raise ValueError("animation.frames must be a list")
    for frame in frames:
        index = frame.get("index") if isinstance(frame, dict) else frame
        time = frame.get("time", frametime) if isinstance(frame, dict) else frametime
        if type(index) is not int or not 0 <= index < count:
            raise ValueError(f"animation frame index {index!r} is outside 0..{count - 1}")
        if type(time) is not int or time <= 0:
            raise ValueError("animation frame time must be a positive integer")
    return frame_w, frame_h


def inspect_assets(assets, report):
    """assets maps ZIP paths to bytes; inspect references, JSON and image data."""
    parsed = {}
    json_count = png_count = frame_pixels = 0
    for name, data in sorted(assets.items()):
        if name.startswith("assets/") and PurePosixPath(name).suffix in GAME_EXTENSIONS:
            try:
                parts = name.split("/")
                resource_location(f"{parts[1]}:{'/'.join(parts[2:])}")
            except (ValueError, IndexError) as exc:
                report.error("invalid_asset_path", name, exc)
        if name.endswith((".json", ".mcmeta")):
            try:
                parsed[name] = load_json(data)
                json_count += 1
            except (ValueError, UnicodeError) as exc:
                report.error("invalid_json", name, exc)

    for name, data in sorted(assets.items()):
        if not name.endswith(".png"):
            continue
        try:
            with Image.open(io.BytesIO(data)) as image:
                if image.format != "PNG":
                    raise ValueError(".png file does not contain PNG data")
                width, height = image.size
                image.verify()
            # verify() checks chunks/CRC, while load() also exercises PNG decoding.
            with Image.open(io.BytesIO(data)) as image:
                image.load()
            frame_w, frame_h = animation_size(width, height, parsed.get(name + ".mcmeta", {}))
            if "/textures/" in name:
                frame_pixels += frame_w * frame_h
            png_count += 1
        except (ValueError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
            report.error("invalid_texture", name, exc)

    missing = set()
    for name, document in sorted(parsed.items()):
        if not isinstance(document, dict):
            report.error("json_object", name, "Expected a JSON object")
            continue
        if "/models/" not in name or not name.endswith(".json"):
            continue
        refs = [("models", ".json", document.get("parent"))]
        textures = document.get("textures", {})
        if not isinstance(textures, dict):
            report.error("model_textures", name, "textures must be an object")
            textures = {}
        refs += [("textures", ".png", value) for value in textures.values()]
        overrides = document.get("overrides", [])
        if not isinstance(overrides, list):
            report.error("model_overrides", name, "overrides must be a list")
            overrides = []
        refs += [("models", ".json", override.get("model")) for override in overrides if isinstance(override, dict)]
        for kind, suffix, ref in refs:
            if ref is None or isinstance(ref, str) and ref.startswith("#"):
                continue
            try:
                ns, location = resource_location(ref)
                dest = resource_file(ref, kind, suffix)
            except ValueError as exc:
                report.error("invalid_model_reference", name, exc)
                continue
            if dest in assets:
                continue
            # Do not require a full copy of vanilla assets. This is a heuristic,
            # not proof that arbitrary minecraft:item/... resources exist.
            if ns == "minecraft" and location.startswith(("builtin/", "item/", "block/", "entity/")):
                continue
            if (name, dest) not in missing:
                report.warn("missing_model_dependency", name, dest)
                missing.add((name, dest))

    report.stats.update({"json_files_checked": json_count, "png_files_checked": png_count,
                         "texture_frame_pixels_upper_bound": frame_pixels})
    if frame_pixels > 8192 * 8192:
        report.warn("atlas_memory", "assets", "Sum of texture frame pixels exceeds an 8192x8192 atlas. Not all textures necessarily enter the blocks atlas; check client StitcherException/GPU limits. ZIP compression does not reduce GPU memory.")
    shader_names = [name for name in assets if "/shaders/core/" in name]
    if shader_names:
        report.warn("shader_runtime_test", "assets", f"{len(shader_names)} custom core shader files found; compilation still needs the actual Minecraft client/GPU.")


def source_assets(root, report):
    assets = {}
    origins = {}
    contents = root / "contents"
    if not contents.is_dir():
        report.error("missing_contents", contents, "Not an ItemsAdder data directory")
        return assets
    for content in sorted(contents.iterdir()):
        if not content.is_dir():
            continue
        bases = []
        standard = content / "resourcepack"
        if standard.is_dir():
            bases.append((standard, "pack"))
        for old in ("resourcepacks", "resource_pack"):
            base = content / old
            if base.is_dir():
                report.warn("legacy_layout", base.relative_to(root), "Not the standard resourcepack/ layout; confirm whether this is included by your ItemsAdder version.")
                bases.append((base, "pack"))
        if (content / "assets").is_dir():
            report.warn("legacy_layout", (content / "assets").relative_to(root), "Raw assets outside resourcepack/; not assumed to be loaded by /iazip. Kept unchanged to avoid activating conflicting packs.")
            bases.append((content / "assets", "assets"))
        for kind in ("textures", "models", "sounds", "font"):
            if (content / kind).is_dir():
                bases.append((content / kind, kind))
        for base, layout in bases:
            for file in sorted(base.rglob("*")):
                if not file.is_file() or file.suffix not in GAME_EXTENSIONS:
                    continue
                rel = file.relative_to(base).as_posix()
                if layout == "pack":
                    name = rel if rel.startswith("assets/") or rel in ("pack.mcmeta", "pack.png") else "assets/" + rel
                elif layout == "assets":
                    name = "assets/" + rel
                else:
                    name = f"assets/{content.name}/{layout}/{rel}"
                data = file.read_bytes()
                if name in assets and assets[name] != data:
                    report.warn("asset_merge_conflict", file.relative_to(root), f"Also supplied by {origins[name]}; inspect the final /iazip result (no arbitrary winner is claimed).")
                    continue
                assets[name] = data
                origins[name] = str(file.relative_to(root))
    return assets


def check_source(root):
    root = Path(root)
    report = Report(root, "source")
    config_file = root / "config.yml"
    try:
        config = load_yaml(config_file.read_text(encoding="utf-8"))
        resource_pack = config["resource-pack"]
        protection = resource_pack["zip"]["protect-file-from-unzip"]
        if protection.get("protection_1") or protection.get("protection_2"):
            report.error("zip_protection", config_file, "Disable both protection flags while diagnosing client loading")
        hosting = resource_pack["hosting"]
        enabled = [name for name, section in hosting.items() if isinstance(section, dict) and section.get("enabled")]
        if len(enabled) != 1:
            report.error("hosting_selection", config_file, f"Expected exactly one enabled hosting method, got {enabled}")
        elif enabled == ["external-host"]:
            url = hosting["external-host"].get("url", "")
            if not url.startswith(("https://", "http://")):
                report.error("hosting_url", config_file, "External host needs an HTTP(S) URL")
            report.warn("external_host_not_verified", config_file, "Changing source files does not update the hosted ZIP. Build /iazip, upload the new generated.zip, then verify the URL against that file.")
    except (OSError, ValueError, yaml.YAMLError, KeyError, TypeError) as exc:
        report.error("invalid_config", config_file, exc)
    assets = source_assets(root, report)
    metadata = "pack.mcmeta"
    if metadata not in assets:
        report.error("missing_pack_metadata", root, "No source pack.mcmeta found")
    else:
        check_metadata(assets[metadata], metadata, report)

    items = {}
    ids = defaultdict(list)
    float_ids = defaultdict(set)
    for file in sorted((root / "contents").rglob("*.yml")):
        relative = file.relative_to(root)
        try:
            document = load_yaml(file.read_text(encoding="utf-8")) or {}
            if not isinstance(document, dict):
                raise ValueError("Expected a YAML mapping")
            entries = document.get("items", {})
            if not isinstance(entries, dict):
                raise ValueError("items must be a mapping")
            if not entries:
                continue
            namespace = (document.get("info") or {}).get("namespace")
            if not isinstance(namespace, str) or not NAMESPACE.fullmatch(namespace):
                raise ValueError(f"Invalid namespace {namespace!r}")
            for key, item in entries.items():
                name = f"{namespace}:{key}"
                resource_location(name)
                if not isinstance(item, dict):
                    raise ValueError(f"{name}: item must be a mapping")
                if name in items:
                    report.error("duplicate_item", relative, f"{name} already defined by {items[name]}")
                items[name] = str(relative)
                resource = item.get("resource") or {}
                if not isinstance(resource, dict):
                    raise ValueError(f"{name}: resource must be a mapping")
                material = material_for(item)
                if not isinstance(material, str) or not re.fullmatch("[A-Z][A-Z0-9_]*", material):
                    report.error("missing_material", relative, f"{name}: resource.material missing/invalid (and no armor slot to infer it)")
                model_id = resource.get("model_id")
                if model_id is not None:
                    if type(model_id) is not int or not 0 < model_id <= 2147483647:
                        report.error("invalid_model_id", relative, f"{name}: model_id must be a positive signed 32-bit integer")
                    else:
                        ids[(material, model_id)].append(name)
                        rounded = struct.unpack("f", struct.pack("f", model_id))[0]
                        float_ids[(material, rounded)].add(model_id)
                model = resource.get("model_path")
                if model:
                    try:
                        dest = resource_file(model, "models", ".json", namespace)
                        if dest not in assets:
                            report.warn("missing_item_model", relative, f"{name} -> {dest}. Original artwork/model absent; not silently replaced with a dummy.")
                    except ValueError as exc:
                        report.error("invalid_item_model", relative, f"{name}: {exc}")
                if resource.get("generate"):
                    textures = resource.get("textures", [])
                    if isinstance(textures, dict):
                        textures = list(textures.values())
                    if not isinstance(textures, list):
                        report.error("invalid_item_textures", relative, f"{name}: textures must be a list or mapping")
                        continue
                    for texture in textures:
                        try:
                            dest = resource_file(texture, "textures", ".png", namespace)
                            if dest not in assets:
                                report.warn("missing_item_texture", relative, f"{name} -> {dest}")
                        except ValueError as exc:
                            report.error("invalid_item_texture", relative, f"{name}: {exc}")
        except (OSError, ValueError, yaml.YAMLError, TypeError, AttributeError) as exc:
            report.error("invalid_content_config", relative, exc)
    for (material, model_id), owners in sorted(ids.items(), key=lambda pair: str(pair[0])):
        if len(owners) > 1:
            report.error("model_id_collision", "contents", f"{material}/{model_id}: {', '.join(owners)}")
    for (material, rounded), originals in float_ids.items():
        if len(originals) > 1:
            report.error("model_id_float_collision", "contents", f"{material}: {sorted(originals)} all round to {rounded} in Minecraft predicates")
    report.stats.update({"unique_items": len(items), "explicit_material_id_pairs": len(ids), "asset_paths_in_inventory": len(assets)})
    inspect_assets(assets, report)
    return report


def check_zip(path, minecraft_version="1.20.1"):
    path = Path(path)
    report = Report(path, "generated_zip", minecraft_version)
    try:
        size = path.stat().st_size
        report.stats["zip_bytes"] = size
        if size > MAX_DOWNLOAD:
            report.error("pack_too_large", path, "Pack exceeds the 250 MiB download limit targeted here")
            return report
        report.stats["sha1"] = hashlib.sha1(path.read_bytes()).hexdigest()
        report.stats["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            names = [entry.filename for entry in infos]
            if len(names) != len(set(names)):
                report.error("duplicate_zip_entries", path, "Multiple ZIP entries with the same name")
            if "pack.mcmeta" not in names:
                report.error("zip_root", path, "pack.mcmeta must be at ZIP root, not inside ItemsAdder/ or resourcepack/. Use /iazip output, not the server-files bundle.")
            if not any(name.startswith("assets/") and not name.endswith("/") for name in names):
                report.error("zip_assets", path, "Missing root assets/ directory")
            if len(infos) > 20000 or sum(entry.file_size for entry in infos) > MAX_UNPACKED:
                report.error("zip_expansion_limit", path, "Too many entries or >1 GiB unpacked; inspect manually")
                return report
            assets = {}
            for entry in infos:
                name = entry.filename
                parts = name.rstrip("/").split("/")
                if name.startswith("/") or "\\" in name or any(part in ("", ".", "..") for part in parts):
                    report.error("unsafe_zip_path", name, "Unsafe/non-portable ZIP path")
                    continue
                if entry.flag_bits & 1:
                    report.error("encrypted_zip", name, "Minecraft needs an unencrypted pack")
                    continue
                if entry.file_size > MAX_ENTRY:
                    report.error("large_zip_entry", name, "Single entry exceeds 128 MiB safety limit")
                    continue
                if entry.is_dir():
                    continue
                # Read every entry so ZIP CRC/header failures are detected as well.
                data = archive.read(entry)
                if name == "pack.mcmeta" or name.startswith("assets/") or minecraft_version == "26.3" and "/assets/" in name:
                    assets[name] = data
            if "pack.mcmeta" in assets:
                check_metadata(assets["pack.mcmeta"], "pack.mcmeta", report)
            report.stats["zip_entries_checked"] = len(infos)
            if minecraft_version == "26.3":
                from modern_pack import effective_assets, inspect_modern_assets
                assets = effective_assets(assets, report)
            inspect_assets(assets, report)
            if minecraft_version == "26.3":
                inspect_modern_assets(assets, report)
    except (OSError, ValueError, zipfile.BadZipFile, NotImplementedError, RuntimeError) as exc:
        report.error("invalid_zip", path, exc)
    return report


def download_pack(url, destination, minecraft_version="1.20.1"):
    """Fetch the actual GET response (not just HEAD/content-type), with a limit."""
    if not url.startswith(("https://", "http://")):
        raise ValueError("Pack URL must use http:// or https://")
    destination = Path(destination)
    if destination.exists():
        raise ValueError(f"Refusing to overwrite {destination}; choose a new --download path")
    destination.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": f"Minecraft Java/{minecraft_version} pack-check"})
    created = False
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            size_header = response.headers.get("Content-Length")
            if size_header and int(size_header) > MAX_DOWNLOAD:
                raise ValueError("Hosted file exceeds the download limit")
            with destination.open("xb") as output:
                created = True
                received = 0
                while chunk := response.read(1024 * 1024):
                    received += len(chunk)
                    if received > MAX_DOWNLOAD:
                        raise ValueError("Hosted response exceeds the download limit")
                    output.write(chunk)
    except Exception:
        # Only remove a partial file actually created by this operation.
        if created:
            destination.unlink(missing_ok=True)
        raise
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    source = commands.add_parser("source", help="Audit source configs/assets; not a client load test")
    source.add_argument("path", nargs="?", default="ItemsAdder")
    zipped = commands.add_parser("zip", help="Audit the actual generated.zip from /iazip")
    zipped.add_argument("path")
    hosted = commands.add_parser("url", help="Download and audit the hosted pack; optionally compare to local /iazip output")
    hosted.add_argument("url")
    hosted.add_argument("--download", required=True, help="New filename for the response (never overwritten)")
    hosted.add_argument("--expected", help="Local generated.zip; require the hosted bytes to match it")
    for command in (source, zipped, hosted):
        command.add_argument("--report", type=Path, help="Write complete JSON report")
        command.add_argument("--minecraft", choices=("1.20.1", "26.3"), default="1.20.1", help="Target client version; defaults to the original 1.20.1 profile")
    args = parser.parse_args(argv)
    if args.command == "source":
        if args.minecraft == "26.3":
            from modern_pack import check_modern_source
            report = check_modern_source(args.path)
        else:
            report = check_source(args.path)
    elif args.command == "zip":
        report = check_zip(args.path, args.minecraft)
    else:
        try:
            path = download_pack(args.url, args.download, args.minecraft)
            report = check_zip(path, args.minecraft)
            report.mode = "hosted_zip"
            if args.expected:
                expected_hash = hashlib.sha1(Path(args.expected).read_bytes()).hexdigest()
                report.stats["expected_sha1"] = expected_hash
                if report.stats.get("sha1") != expected_hash:
                    report.error("hosted_pack_mismatch", args.download, "Hosted bytes differ from local /iazip output; re-upload/update the link")
        except (OSError, ValueError, urllib.error.URLError) as exc:
            report = Report(args.download, "hosted_zip", args.minecraft)
            report.error("download_failed", args.download, exc)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report.as_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(report.errors)} errors, {len(report.warnings)} warnings; Minecraft client NOT tested.")
    for error in report.errors[:20]:
        print(f"ERROR [{error['code']}] {error['path']}: {error['message']}")
    counts = defaultdict(int)
    for warning in report.warnings:
        counts[warning["code"]] += 1
    for code, count in sorted(counts.items()):
        print(f"WARNING [{code}]: {count}")
    if args.report:
        print(f"Full report: {args.report}")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
