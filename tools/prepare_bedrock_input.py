#!/usr/bin/env python3
"""Prepare a Java resource-pack ZIP as a non-destructive Java2Bedrock input copy.

This does not run a Java-to-Bedrock converter and cannot validate Minecraft client
rendering. It normalizes ItemsAdder texture-hint objects, overlays only referenced
missing vanilla models from the pinned 26.3 asset checkout, materializes vanilla
paletted item-trim sprites for static converters, and drops only #missing faces
that have zero geometric or UV area. The original ZIP is never modified.
"""
from __future__ import annotations

import argparse
from collections import deque
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PINNED_VANILLA_COMMIT = "9a31d1a78a0902c8013c2048004b85c7bfe6b4cd"
MAX_SOURCE_BYTES = 64 * 1024 * 1024
MAX_ENTRIES = 20_000
MAX_UNPACKED_BYTES = 256 * 1024 * 1024
MAX_ENTRY_BYTES = 64 * 1024 * 1024
BUILTIN_MODELS = {"builtin/generated", "builtin/entity", "minecraft:builtin/generated", "minecraft:builtin/entity"}
FACE_AXIS_AREA = {
    "north": (0, 1), "south": (0, 1),
    "east": (1, 2), "west": (1, 2),
    "up": (0, 2), "down": (0, 2),
}


class PreparationError(RuntimeError):
    pass


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def json_bytes(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def parse_resource_location(value: str, default_namespace="minecraft") -> tuple[str, str]:
    if not isinstance(value, str) or not value or value.count(":") > 1:
        raise ValueError(f"Invalid resource location: {value!r}")
    if ":" in value:
        namespace, resource = value.split(":", 1)
    else:
        namespace, resource = default_namespace, value
    if (not namespace or not resource or resource.startswith("/") or ".." in PurePosixPath(resource).parts
            or "\\" in resource or " " in resource):
        raise ValueError(f"Unsafe resource location: {value!r}")
    return namespace, resource


def asset_root(vanilla_repo: Path) -> Path:
    candidate = vanilla_repo / "assets"
    if not candidate.is_dir():
        raise PreparationError(f"Vanilla checkout has no assets directory: {candidate}")
    try:
        commit = subprocess.run(
            ["git", "-C", str(vanilla_repo), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True, timeout=15,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        raise PreparationError(f"Cannot verify vanilla Git checkout {vanilla_repo}: {exc}") from exc
    if commit != PINNED_VANILLA_COMMIT:
        raise PreparationError(
            f"Vanilla assets must be pinned to {PINNED_VANILLA_COMMIT}; found {commit or 'unknown'}"
        )
    return candidate


def safe_extract_pack(source_zip: Path, destination: Path) -> dict:
    if source_zip.stat().st_size > MAX_SOURCE_BYTES:
        raise PreparationError(f"Source ZIP exceeds {MAX_SOURCE_BYTES} bytes")
    destination.mkdir(parents=True, exist_ok=False)
    try:
        with zipfile.ZipFile(source_zip) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_ENTRIES:
                raise PreparationError(f"Source ZIP has too many entries: {len(entries)}")
            if len({entry.filename for entry in entries}) != len(entries):
                raise PreparationError("Source ZIP contains duplicate member paths")
            total_size = 0
            for entry in entries:
                name = entry.filename
                if "\\" in name:
                    raise PreparationError(f"Backslash in ZIP path: {name!r}")
                rel = PurePosixPath(name)
                mode = entry.external_attr >> 16
                if rel.is_absolute() or not rel.parts or any(part in ("", ".", "..") for part in rel.parts):
                    raise PreparationError(f"Unsafe ZIP path: {name!r}")
                if stat.S_ISLNK(mode):
                    raise PreparationError(f"Symlink in source ZIP: {name!r}")
                if entry.file_size > MAX_ENTRY_BYTES:
                    raise PreparationError(f"ZIP member is too large: {name!r}")
                total_size += entry.file_size
                if total_size > MAX_UNPACKED_BYTES:
                    raise PreparationError("Source ZIP exceeds the unpacked-size limit")
                target = destination.joinpath(*rel.parts)
                if entry.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry) as src, target.open("xb") as dst:
                    shutil.copyfileobj(src, dst)
            if archive.testzip() is not None:
                raise PreparationError("Source ZIP failed CRC validation")
            if not (destination / "assets").is_dir():
                raise PreparationError("Expected assets/ at the ZIP root")
            if not (destination / "pack.mcmeta").is_file():
                raise PreparationError("Expected pack.mcmeta at the ZIP root")
            json.loads((destination / "pack.mcmeta").read_text(encoding="utf-8"))
        return {"entries": len(entries), "unpacked_bytes": total_size}
    except Exception:
        shutil.rmtree(destination, ignore_errors=True)
        raise


def model_json_paths(pack_root: Path):
    assets = pack_root / "assets"
    if not assets.exists():
        return
    for path in sorted(assets.rglob("*.json")):
        parts = path.relative_to(pack_root).parts
        if len(parts) >= 4 and parts[0] == "assets" and parts[2] == "models":
            yield path


def normalize_texture_hint_objects(pack_root: Path) -> list[dict]:
    changes = []
    for path in model_json_paths(pack_root):
        document = json.loads(path.read_text(encoding="utf-8"))
        textures = document.get("textures")
        if not isinstance(textures, dict):
            continue
        changed = False
        for key, value in list(textures.items()):
            if not isinstance(value, dict) or "sprite" not in value:
                continue
            unknown = set(value) - {"sprite", "force_translucent"}
            if unknown:
                raise PreparationError(f"Unsupported texture hint keys in {path}#{key}: {sorted(unknown)}")
            sprite = value["sprite"]
            force_translucent = value.get("force_translucent", False)
            if not isinstance(sprite, str) or not isinstance(force_translucent, bool):
                raise PreparationError(f"Malformed texture hint object in {path}#{key}")
            parts = path.relative_to(pack_root).parts
            model_id = f"{parts[1]}:{Path(*parts[3:]).with_suffix('').as_posix()}"
            textures[key] = sprite
            changes.append({
                "model": model_id,
                "model_file": path.relative_to(pack_root).as_posix(),
                "texture_key": key,
                "sprite": sprite,
                "force_translucent": force_translucent,
            })
            changed = True
        if changed:
            path.write_bytes(json_bytes(document))
    return changes


def model_ref_strings(node, parent_key=None):
    if isinstance(node, dict):
        for key, value in node.items():
            if key in {"model", "parent"} and isinstance(value, str):
                yield value
            else:
                yield from model_ref_strings(value, key)
    elif isinstance(node, list):
        for value in node:
            yield from model_ref_strings(value, parent_key)


def overlay_referenced_vanilla_models(pack_root: Path, vanilla_assets: Path) -> list[str]:
    queue = deque()
    for path in model_json_paths(pack_root):
        queue.append(path)
    item_root = pack_root / "assets/minecraft/items"
    if item_root.is_dir():
        queue.extend(sorted(item_root.rglob("*.json")))

    visited_docs = set()
    copied = []
    while queue:
        source = queue.popleft()
        if source in visited_docs or not source.is_file():
            continue
        visited_docs.add(source)
        try:
            document = json.loads(source.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise PreparationError(f"Invalid JSON while resolving models: {source}: {exc}") from exc
        for ref in model_ref_strings(document):
            if ref in BUILTIN_MODELS:
                continue
            try:
                namespace, model_path = parse_resource_location(ref)
            except ValueError:
                continue
            if namespace != "minecraft":
                continue
            vanilla_relative = Path("minecraft/models") / Path(*PurePosixPath(model_path).parts)
            vanilla_relative = vanilla_relative.with_suffix(".json")
            pack_relative = Path("assets") / vanilla_relative
            target = pack_root / pack_relative
            vanilla = vanilla_assets / vanilla_relative
            if target.is_file() or not vanilla.is_file():
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(vanilla, target)
            copied.append(pack_relative.as_posix())
            queue.append(target)
    return sorted(set(copied))


def _load_image(path: Path) -> Image.Image:
    try:
        with Image.open(path) as image:
            image.load()
            return image.convert("RGBA")
    except (OSError, Image.DecompressionBombError) as exc:
        raise PreparationError(f"Cannot decode palette texture {path}: {exc}") from exc


def paletted_permutation(mask: Image.Image, palette_key: Image.Image, palette: Image.Image) -> Image.Image:
    mask = mask.convert("RGBA")
    palette_key = palette_key.convert("RGBA")
    palette = palette.convert("RGBA")
    if palette_key.size != palette.size:
        raise PreparationError(f"Palette key and permutation have different sizes: {palette_key.size} vs {palette.size}")
    replacement = {}
    for key_pixel, palette_pixel in zip(palette_key.get_flattened_data(), palette.get_flattened_data()):
        key_rgb, output_rgb = key_pixel[:3], palette_pixel[:3]
        previous = replacement.setdefault(key_rgb, output_rgb)
        if previous != output_rgb:
            raise PreparationError(f"Palette key contains duplicate colors with different outputs: {key_rgb}")
    output = []
    unknown = set()
    for red, green, blue, alpha in mask.get_flattened_data():
        rgb = (red, green, blue)
        mapped = replacement.get(rgb)
        if mapped is None:
            unknown.add(rgb)
            output.append((red, green, blue, alpha))
        else:
            output.append((*mapped, alpha))
    result = Image.new("RGBA", mask.size)
    result.putdata(output)
    # Unknown RGB values are allowed by Minecraft's replacement model and remain unchanged.
    return result


def materialize_vanilla_paletted_sprites(pack_root: Path, vanilla_assets: Path) -> list[dict]:
    atlas_path = vanilla_assets / "minecraft/atlases/items.json"
    if not atlas_path.is_file():
        raise PreparationError(f"Missing vanilla item atlas definition: {atlas_path}")
    atlas = json.loads(atlas_path.read_text(encoding="utf-8"))
    created = []
    for source in atlas.get("sources", []):
        if str(source.get("type", "")).removeprefix("minecraft:") != "paletted_permutations":
            continue
        palette_key_id = source.get("palette_key")
        if not isinstance(palette_key_id, str):
            raise PreparationError("Paletted item atlas source has no palette_key")
        palette_ns, palette_name = parse_resource_location(palette_key_id)
        palette_key_path = vanilla_assets / palette_ns / "textures/palettes" / f"{palette_name}.png"
        if not palette_key_path.is_file():
            raise PreparationError(f"Missing vanilla palette key: {palette_key_path}")
        palette_key = _load_image(palette_key_path)
        separator = source.get("separator", "_")
        if not isinstance(separator, str):
            raise PreparationError("Palette source separator must be a string")
        permutations = source.get("permutations")
        textures = source.get("textures")
        if not isinstance(permutations, dict) or not isinstance(textures, list):
            raise PreparationError("Malformed paletted item atlas source")
        for base_texture_id in textures:
            base_ns, base_name = parse_resource_location(base_texture_id)
            mask_path = vanilla_assets / base_ns / "textures" / f"{base_name}.png"
            if not mask_path.is_file():
                raise PreparationError(f"Missing vanilla trim mask: {mask_path}")
            mask = _load_image(mask_path)
            for suffix, palette_id in permutations.items():
                palette_ns, palette_name = parse_resource_location(palette_id)
                palette_path = vanilla_assets / palette_ns / "textures/palettes" / f"{palette_name}.png"
                if not palette_path.is_file():
                    raise PreparationError(f"Missing vanilla trim palette: {palette_path}")
                generated_id = f"{base_texture_id}{separator}{suffix}"
                output_ns, output_name = parse_resource_location(generated_id)
                output_rel = Path("assets") / output_ns / "textures" / f"{output_name}.png"
                output_path = pack_root / output_rel
                if output_path.exists():
                    continue
                output_path.parent.mkdir(parents=True, exist_ok=True)
                result = paletted_permutation(mask, palette_key, _load_image(palette_path))
                result.save(output_path, format="PNG", optimize=True)
                created.append({
                    "texture": generated_id,
                    "path": output_rel.as_posix(),
                    "sha256": hashlib.sha256(output_path.read_bytes()).hexdigest(),
                    "size": list(result.size),
                })
    return created


def _resolved_missing_texture(face_value, textures) -> bool:
    value = face_value
    seen = set()
    while isinstance(value, str) and value.startswith("#"):
        slot = value[1:]
        if slot == "missing":
            return True
        if slot in seen or slot not in textures:
            return False
        seen.add(slot)
        value = textures[slot]
    return value == "missing"


def _face_area(element: dict, face_name: str) -> float | None:
    if face_name not in FACE_AXIS_AREA:
        return None
    try:
        start = [float(value) for value in element["from"]]
        end = [float(value) for value in element["to"]]
    except (KeyError, TypeError, ValueError):
        return None
    if len(start) != 3 or len(end) != 3:
        return None
    sizes = [abs(end[index] - start[index]) for index in range(3)]
    first, second = FACE_AXIS_AREA[face_name]
    return sizes[first] * sizes[second]


def _uv_area(face: dict) -> float | None:
    uv = face.get("uv")
    if not isinstance(uv, list) or len(uv) != 4:
        return None
    try:
        values = [float(value) for value in uv]
    except (TypeError, ValueError):
        return None
    return abs(values[2] - values[0]) * abs(values[3] - values[1])


def remove_degenerate_missing_faces(pack_root: Path) -> dict:
    removed = []
    unresolved_visible = []
    for path in model_json_paths(pack_root):
        document = json.loads(path.read_text(encoding="utf-8"))
        elements = document.get("elements")
        if not isinstance(elements, list):
            continue
        textures = document.get("textures", {})
        if not isinstance(textures, dict):
            textures = {}
        kept_elements = []
        model_removed = 0
        for index, element in enumerate(elements):
            if not isinstance(element, dict) or not isinstance(element.get("faces"), dict):
                kept_elements.append(element)
                continue
            faces = element["faces"]
            had_faces = bool(faces)
            for face_name, face in list(faces.items()):
                if not isinstance(face, dict) or not _resolved_missing_texture(face.get("texture"), textures):
                    continue
                geometry_area = _face_area(element, face_name)
                uv_area = _uv_area(face)
                if ((geometry_area is not None and geometry_area <= 1e-9)
                        or (uv_area is not None and uv_area <= 1e-9)):
                    del faces[face_name]
                    model_removed += 1
                    removed.append({
                        "model": path.relative_to(pack_root).as_posix(),
                        "element": index,
                        "face": face_name,
                        "geometry_area": geometry_area,
                        "uv_area": uv_area,
                    })
                else:
                    unresolved_visible.append({
                        "model": path.relative_to(pack_root).as_posix(),
                        "element": index,
                        "face": face_name,
                        "geometry_area": geometry_area,
                        "uv_area": uv_area,
                    })
            if had_faces and not faces:
                # An element made only of the just-removed zero-area faces cannot render.
                continue
            kept_elements.append(element)
        if model_removed:
            document["elements"] = kept_elements
            path.write_bytes(json_bytes(document))
    return {
        "removed_count": len(removed),
        "removed_faces": removed,
        "remaining_non_degenerate_missing_faces": unresolved_visible,
    }


def validate_prepared_assets(pack_root: Path) -> dict:
    json_count = 0
    png_count = 0
    for path in sorted(pack_root.rglob("*.json")):
        json.loads(path.read_text(encoding="utf-8"))
        json_count += 1
    for path in sorted((pack_root / "assets").rglob("*.png")):
        try:
            with Image.open(path) as image:
                image.verify()
            png_count += 1
        except (OSError, Image.DecompressionBombError) as exc:
            raise PreparationError(f"Invalid PNG {path.relative_to(pack_root)}: {exc}") from exc
    return {"valid_json_files": json_count, "valid_png_files": png_count}


def prepare(source_zip: Path, output_dir: Path, vanilla_repo: Path) -> dict:
    source_zip = source_zip.resolve()
    output_dir = output_dir.resolve()
    vanilla_repo = vanilla_repo.resolve()
    vanilla_assets = asset_root(vanilla_repo)
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    report_path = output_dir.parent / f"{output_dir.name}.prepare-report.json"
    temp_report = output_dir.parent / f".{output_dir.name}.prepare-report.tmp"
    if output_dir.exists() or report_path.exists() or temp_report.exists():
        raise PreparationError(f"Output or report already exists; refusing to overwrite: {output_dir}")
    temp_dir = Path(tempfile.mkdtemp(prefix=f".{output_dir.name}.", dir=output_dir.parent))
    # safe_extract_pack expects an absent target directory.
    temp_dir.rmdir()
    output_published = False
    try:
        extraction = safe_extract_pack(source_zip, temp_dir)
        texture_hints = normalize_texture_hint_objects(temp_dir)
        vanilla_models = overlay_referenced_vanilla_models(temp_dir, vanilla_assets)
        generated_sprites = materialize_vanilla_paletted_sprites(temp_dir, vanilla_assets)
        face_cleanup = remove_degenerate_missing_faces(temp_dir)
        validation = validate_prepared_assets(temp_dir)
        report = {
            "input_zip": str(source_zip),
            "input_sha256": sha256(source_zip),
            "input_bytes": source_zip.stat().st_size,
            "vanilla_assets_repository": "InventivetalentDev/minecraft-assets",
            "vanilla_assets_commit": PINNED_VANILLA_COMMIT,
            "extraction": extraction,
            "normalized_texture_hint_objects": len(texture_hints),
            "force_translucent_hints": [hint for hint in texture_hints if hint["force_translucent"]],
            "missing_vanilla_models_overlaid": vanilla_models,
            "materialized_paletted_sprites": generated_sprites,
            "degenerate_missing_face_cleanup": face_cleanup,
            "validation": validation,
            "runtime_tested": False,
            "converter_run": False,
            "warning": "This is a Java-side input preparation stage, not a Bedrock pack or client validation.",
        }
        temp_report.write_bytes(json_bytes(report))
        temp_dir.replace(output_dir)
        output_published = True
        temp_report.replace(report_path)
        return report
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        temp_report.unlink(missing_ok=True)
        if output_published:
            shutil.rmtree(output_dir, ignore_errors=True)
        raise


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_zip", type=Path, help="Original Java resource-pack ZIP; it is read-only")
    parser.add_argument("output_dir", type=Path, help="New prepared directory; it must not already exist")
    parser.add_argument("--vanilla-repo", type=Path, required=True,
                        help=f"Git checkout of InventivetalentDev/minecraft-assets at {PINNED_VANILLA_COMMIT}")
    args = parser.parse_args(argv)
    try:
        report = prepare(args.source_zip, args.output_dir, args.vanilla_repo)
    except (PreparationError, OSError, ValueError, json.JSONDecodeError, zipfile.BadZipFile) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({
        "prepared_directory": str(args.output_dir.resolve()),
        "report": str(args.output_dir.resolve().parent / f"{args.output_dir.name}.prepare-report.json"),
        "input_sha256": report["input_sha256"],
        "overlaid_vanilla_models": len(report["missing_vanilla_models_overlaid"]),
        "generated_trim_sprites": len(report["materialized_paletted_sprites"]),
        "removed_degenerate_missing_faces": report["degenerate_missing_face_cleanup"]["removed_count"],
        "remaining_non_degenerate_missing_faces": len(report["degenerate_missing_face_cleanup"]["remaining_non_degenerate_missing_faces"]),
        **report["validation"],
        "converter_run": False,
        "runtime_tested": False,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
