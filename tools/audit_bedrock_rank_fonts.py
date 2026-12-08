#!/usr/bin/env python3
"""Audit ItemsAdder custom-font mappings against Bedrock glyph atlas pages.

This checks archive structure, private-use codepoint-to-cell mapping, non-empty
atlas glyphs, and exact pixel matches after either transparent-border trimming or
whole-canvas resize. It does not run Minecraft or establish client rendering.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
from collections import defaultdict
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import uuid
import zipfile

from PIL import Image
import yaml

ROOT = Path(__file__).resolve().parents[1]
MAX_ARCHIVE_MEMBERS = 30_000
MAX_ARCHIVE_BYTES = 512 * 1024 * 1024
MAX_CONFIG_BYTES = 4 * 1024 * 1024
MAX_MANIFEST_BYTES = 1024 * 1024
MAX_IMAGE_BYTES = 32 * 1024 * 1024
MAX_IMAGE_PIXELS = 64 * 1024 * 1024
FONT_PAGE_RE = re.compile(r"^font/glyph_([0-9a-fA-F]{2})\.png$")
NAMESPACE_RE = re.compile(r"^[a-z0-9_.-]+$")
RESIZE_FILTERS = {
    "NEAREST": Image.Resampling.NEAREST,
    "BOX": Image.Resampling.BOX,
    "BILINEAR": Image.Resampling.BILINEAR,
    "BICUBIC": Image.Resampling.BICUBIC,
    "LANCZOS": Image.Resampling.LANCZOS,
}


class UniqueKeyLoader(yaml.SafeLoader):
    """Safe YAML loader that refuses silently-overwritten duplicate keys."""


def _construct_unique_mapping(loader, node, deep=False):
    loader.flatten_mapping(node)
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in result
        except TypeError as error:
            raise ValueError("YAML mapping contains an unhashable key") from error
        if duplicate:
            raise ValueError(f"YAML mapping contains duplicate key {key!r}")
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_unique_mapping
)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_member_path(raw_name: str, *, is_dir: bool = False) -> str:
    name = raw_name[:-1] if is_dir and raw_name.endswith("/") else raw_name
    path = PurePosixPath(name)
    if (not name or "\\" in name or path.is_absolute() or path.as_posix() != name
            or any(part in {"", ".", ".."} for part in name.split("/"))):
        raise ValueError(f"Unsafe or non-canonical ZIP member path: {raw_name!r}")
    return name


def _index_archive(archive: zipfile.ZipFile, label: str) -> dict[str, zipfile.ZipInfo]:
    infos = archive.infolist()
    if len(infos) > MAX_ARCHIVE_MEMBERS:
        raise ValueError(f"{label} archive exceeds the bounded member count")
    indexed: dict[str, zipfile.ZipInfo] = {}
    casefolded: dict[str, str] = {}
    uncompressed_bytes = 0
    for info in infos:
        name = _safe_member_path(info.filename, is_dir=info.is_dir())
        folded = name.casefold()
        if name in indexed or folded in casefolded:
            raise ValueError(f"{label} archive has duplicate or case-colliding member {name!r}")
        casefolded[folded] = name
        mode = (info.external_attr >> 16) & 0xFFFF
        file_type = stat.S_IFMT(mode)
        if file_type not in {0, stat.S_IFREG, stat.S_IFDIR}:
            raise ValueError(f"{label} archive contains a link or special file: {name!r}")
        if info.flag_bits & 0x1:
            raise ValueError(f"{label} archive contains an encrypted member: {name!r}")
        if info.is_dir():
            continue
        if info.file_size < 0:
            raise ValueError(f"{label} archive has an invalid member size: {name!r}")
        uncompressed_bytes += info.file_size
        if uncompressed_bytes > MAX_ARCHIVE_BYTES:
            raise ValueError(f"{label} archive exceeds the bounded uncompressed size")
        indexed[name] = info
    return indexed


def _read_member(archive: zipfile.ZipFile, indexed: dict[str, zipfile.ZipInfo],
                 name: str, limit: int, label: str) -> bytes:
    info = indexed.get(name)
    if info is None:
        raise ValueError(f"{label} archive is missing {name!r}")
    if info.file_size > limit:
        raise ValueError(f"{label} member {name!r} exceeds its size limit")
    with archive.open(info, "r") as source:
        body = source.read(limit + 1)
    if len(body) != info.file_size or len(body) > limit:
        raise ValueError(f"{label} member {name!r} did not decode to its declared bounded size")
    return body


def _load_yaml(body: bytes, member: str) -> dict:
    try:
        value = yaml.load(body.decode("utf-8-sig"), Loader=UniqueKeyLoader)
    except (UnicodeDecodeError, yaml.YAMLError, ValueError) as error:
        raise ValueError(f"Cannot parse ItemsAdder YAML {member!r}: {error}") from error
    if not isinstance(value, dict):
        raise ValueError(f"ItemsAdder YAML {member!r} must contain a mapping")
    return value


def _safe_relative_texture_path(value, where: str) -> str:
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError(f"{where}: expected a canonical relative texture path")
    path = PurePosixPath(value)
    if (path.is_absolute() or path.as_posix() != value
            or any(part in {"", ".", ".."} for part in value.split("/"))
            or not value.lower().endswith(".png")):
        raise ValueError(f"{where}: expected a safe relative PNG path")
    return value


def _open_png(body: bytes, where: str, *, require_alpha: bool = False) -> Image.Image:
    try:
        with Image.open(io.BytesIO(body)) as image:
            if image.format != "PNG" or getattr(image, "n_frames", 1) != 1:
                raise ValueError(f"{where}: expected a single-frame PNG")
            if require_alpha and "A" not in image.getbands() and "transparency" not in image.info:
                raise ValueError(f"{where}: glyph atlas must carry transparent empty cells")
            width, height = image.size
            if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
                raise ValueError(f"{where}: image dimensions exceed the bounded pixel size")
            image.load()
            return image.convert("RGBA")
    except (OSError, Image.DecompressionBombError) as error:
        raise ValueError(f"{where}: cannot decode PNG: {error}") from error


def _manifest_summary(archive: zipfile.ZipFile,
                      indexed: dict[str, zipfile.ZipInfo]) -> dict:
    raw = _read_member(archive, indexed, "manifest.json", MAX_MANIFEST_BYTES, "Bedrock")
    try:
        manifest = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"Bedrock manifest.json is not valid UTF-8 JSON: {error}") from error
    if not isinstance(manifest, dict) or type(manifest.get("format_version")) is not int:
        raise ValueError("Bedrock manifest.json must be an object with an integer format_version")
    header = manifest.get("header")
    modules = manifest.get("modules")
    if not isinstance(header, dict) or not isinstance(modules, list):
        raise ValueError("Bedrock manifest is missing header or modules")
    if manifest["format_version"] != 2:
        raise ValueError("Only Bedrock resource-pack manifest format_version 2 is audited")

    def _uuid(value, where):
        if not isinstance(value, str):
            raise ValueError(f"{where} must be a UUID string")
        try:
            return str(uuid.UUID(value))
        except ValueError as error:
            raise ValueError(f"{where} must be a UUID string") from error

    header_uuid = _uuid(header.get("uuid"), "Bedrock manifest header.uuid")
    header_version = _version(header.get("version"), "Bedrock manifest header.version")
    minimum_engine = _version(header.get("min_engine_version"),
                              "Bedrock manifest header.min_engine_version")
    resource_modules = []
    module_uuids = []
    for index, module in enumerate(modules):
        if not isinstance(module, dict):
            raise ValueError(f"Bedrock manifest modules[{index}] must be an object")
        module_type = module.get("type")
        module_uuid = _uuid(module.get("uuid"), f"Bedrock manifest modules[{index}].uuid")
        _version(module.get("version"), f"Bedrock manifest modules[{index}].version")
        module_uuids.append(module_uuid)
        if module_type == "resources":
            resource_modules.append(module_uuid)
    if not resource_modules:
        raise ValueError("Bedrock manifest does not declare a resources module")
    all_uuids = [header_uuid, *module_uuids]
    if len(set(all_uuids)) != len(all_uuids):
        raise ValueError("Bedrock manifest reuses a header or module UUID")
    name = header.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Bedrock manifest header.name must be a non-empty string")
    return {
        "name": name,
        "format_version": manifest["format_version"],
        "header_uuid": header_uuid,
        "header_version": header_version,
        "min_engine_version": minimum_engine,
        "resource_module_count": len(resource_modules),
    }


def _version(value, where: str) -> list[int]:
    if (not isinstance(value, list) or len(value) != 3
            or any(type(part) is not int or part < 0 for part in value)):
        raise ValueError(f"{where} must be three non-negative integers")
    return list(value)


def _page_images(archive: zipfile.ZipFile,
                 indexed: dict[str, zipfile.ZipInfo]) -> tuple[dict[int, tuple[str, Image.Image, str]], list[dict]]:
    page_members: dict[int, tuple[str, Image.Image, str]] = {}
    summaries = []
    for name in sorted(indexed):
        match = FONT_PAGE_RE.fullmatch(name)
        if not match:
            continue
        page = int(match.group(1), 16)
        if page in page_members:
            raise ValueError(f"Bedrock pack has duplicate glyph page 0x{page:02X}")
        body = _read_member(archive, indexed, name, MAX_IMAGE_BYTES, "Bedrock")
        image = _open_png(body, f"Bedrock atlas {name}", require_alpha=True)
        width, height = image.size
        if width % 16 or height % 16 or width // 16 != height // 16:
            raise ValueError(f"Bedrock atlas {name!r} must be a square 16-by-16 glyph grid")
        page_members[page] = (name, image, hashlib.sha256(body).hexdigest())
        occupied = 0
        for cell_index in range(256):
            x, y = (cell_index % 16) * (width // 16), (cell_index // 16) * (height // 16)
            cell = image.crop((x, y, x + width // 16, y + height // 16))
            occupied += cell.getchannel("A").getbbox() is not None
        summaries.append({
            "page": f"0x{page:02X}",
            "member": name,
            "sha256": hashlib.sha256(body).hexdigest(),
            "size_px": [width, height],
            "cell_size_px": [width // 16, height // 16],
            "occupied_cells": occupied,
        })
    if not page_members:
        raise ValueError("Bedrock pack contains no font/glyph_XX.png atlas page")
    return page_members, summaries


def _exact_resize_filters(source: Image.Image, target: Image.Image) -> list[str]:
    return [
        name for name, resample in RESIZE_FILTERS.items()
        if source.resize(target.size, resample=resample).tobytes() == target.tobytes()
    ]


def _cell_record(codepoint: int, page_image: Image.Image,
                 cell_size: int) -> tuple[Image.Image | None, list[int], list[int]]:
    low = codepoint & 0xFF
    column, row = low & 0x0F, (low >> 4) & 0x0F
    x, y = column * cell_size, row * cell_size
    cell = page_image.crop((x, y, x + cell_size, y + cell_size))
    bbox = cell.getchannel("A").getbbox()
    if bbox is None:
        return None, [x, y, x + cell_size, y + cell_size], []
    target = cell.crop(bbox)
    return target, [x, y, x + cell_size, y + cell_size], list(bbox)


def _scaled_dimensions(entry: dict, source: Image.Image, source_bbox,
                       target: Image.Image | None) -> dict:
    ratio = entry.get("scale_ratio")
    if (isinstance(ratio, bool) or not isinstance(ratio, (int, float))
            or not math.isfinite(float(ratio)) or ratio <= 0 or source.height <= 0
            or source_bbox is None):
        return {
            "scale_ratio": ratio if isinstance(ratio, (int, float)) else None,
            "expected_canvas_size_px": None,
            "expected_visible_size_px": None,
            "actual_atlas_glyph_size_px": list(target.size) if target is not None else None,
            "delta_px": None,
            "within_1px": None,
        }
    scale = float(ratio) / source.height
    expected_canvas = [round(source.width * scale), round(source.height * scale)]
    expected_visible = [
        round((source_bbox[2] - source_bbox[0]) * scale),
        round((source_bbox[3] - source_bbox[1]) * scale),
    ]
    actual = list(target.size) if target is not None else None
    delta = [actual[0] - expected_visible[0], actual[1] - expected_visible[1]] \
        if actual is not None else None
    return {
        "scale_ratio": ratio,
        "expected_canvas_size_px": expected_canvas,
        "expected_visible_size_px": expected_visible,
        "actual_atlas_glyph_size_px": actual,
        "delta_px": delta,
        "within_1px": all(abs(value) <= 1 for value in delta) if delta is not None else None,
    }


def _audit_java_font_json(body: bytes, member: str, namespace: str,
                          font_images: dict) -> dict:
    try:
        document = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"Java font JSON {member!r} is invalid: {error}") from error
    providers = document.get("providers") if isinstance(document, dict) else None
    if not isinstance(providers, list):
        raise ValueError(f"Java font JSON {member!r} must have a providers array")

    by_codepoint: dict[int, list[dict]] = defaultdict(list)
    all_private_use: set[int] = set()
    for index, provider in enumerate(providers):
        if not isinstance(provider, dict) or provider.get("type") != "bitmap":
            continue
        chars = provider.get("chars")
        if not isinstance(chars, list) or any(not isinstance(row, str) for row in chars):
            raise ValueError(f"Java bitmap provider {index} must contain a string chars array")
        for row in chars:
            for symbol in row:
                codepoint = ord(symbol)
                if 0xE000 <= codepoint <= 0xF8FF:
                    all_private_use.add(codepoint)
                    by_codepoint[codepoint].append({
                        "provider_index": index,
                        "file": provider.get("file"),
                        "height": provider.get("height"),
                        "ascent": provider.get("ascent"),
                    })

    audited_glyphs = []
    exact_matches = 0
    for name, entry in font_images.items():
        symbol = entry["symbol"]
        codepoint = ord(symbol)
        source_path = _safe_relative_texture_path(entry.get("path"), f"font_images.{name}.path")
        expected_file = f"{namespace}:{source_path}"
        candidates = by_codepoint.get(codepoint, [])
        if not candidates:
            status = "MISSING_JAVA_BITMAP_PROVIDER"
            actual = None
        elif len(candidates) != 1:
            status = "DUPLICATE_JAVA_BITMAP_PROVIDERS"
            actual = candidates
        else:
            actual = candidates[0]
            if actual.get("file") != expected_file:
                status = "JAVA_BITMAP_FILE_MISMATCH"
            elif ("scale_ratio" in entry and actual.get("height") != entry.get("scale_ratio")):
                status = "JAVA_BITMAP_HEIGHT_MISMATCH"
            elif ("y_position" in entry and actual.get("ascent") != entry.get("y_position")):
                status = "JAVA_BITMAP_ASCENT_MISMATCH"
            else:
                status = "JAVA_BITMAP_PROVIDER_MATCH"
                exact_matches += 1
        audited_glyphs.append({
            "name": name,
            "codepoint": f"U+{codepoint:04X}",
            "expected_file": expected_file,
            "expected_height": entry.get("scale_ratio"),
            "expected_ascent": entry.get("y_position"),
            "match_status": status,
            "providers": actual if isinstance(actual, list) else ([actual] if actual else []),
        })

    configured_codepoints = {ord(entry["symbol"]) for entry in font_images.values()}
    return {
        "member": member,
        "sha256": hashlib.sha256(body).hexdigest(),
        "configured_glyphs": len(audited_glyphs),
        "exact_provider_matches": exact_matches,
        "unmapped_private_use_codepoints": [
            f"U+{codepoint:04X}" for codepoint in sorted(all_private_use - configured_codepoints)
        ],
        "complete": exact_matches == len(audited_glyphs),
        "glyphs": audited_glyphs,
    }


def audit_archives(itemsadder_pack: Path, bedrock_pack: Path,
                   config_member: str, *, bedrock_source_member: str | None = None,
                   java_font_json: Path | None = None,
                   java_font_origin: str | None = None) -> dict:
    """Return bounded static mapping/pixel audit for ItemsAdder, Java, and Bedrock fonts."""
    itemsadder_pack = Path(itemsadder_pack)
    bedrock_pack = Path(bedrock_pack)
    config_member = _safe_member_path(config_member)
    if bedrock_source_member is not None:
        bedrock_source_member = _safe_member_path(bedrock_source_member)
    if (itemsadder_pack.stat().st_size > MAX_ARCHIVE_BYTES
            or bedrock_pack.stat().st_size > MAX_ARCHIVE_BYTES):
        raise ValueError("Input archive exceeds the bounded compressed size")
    java_font_json_body = None
    if java_font_json is not None:
        java_font_json = Path(java_font_json)
        if java_font_json.stat().st_size > MAX_CONFIG_BYTES:
            raise ValueError("Java font JSON exceeds the bounded size")
        java_font_json_body = java_font_json.read_bytes()

    with zipfile.ZipFile(itemsadder_pack, "r") as items_archive, \
            zipfile.ZipFile(bedrock_pack, "r") as bedrock_archive:
        items_index = _index_archive(items_archive, "ItemsAdder/deployment")
        bedrock_index = _index_archive(bedrock_archive, "Bedrock")
        bedrock_source = None
        if bedrock_source_member is not None:
            embedded_pack = _read_member(items_archive, items_index, bedrock_source_member,
                                         MAX_ARCHIVE_BYTES, "ItemsAdder/deployment")
            if embedded_pack != bedrock_pack.read_bytes():
                raise ValueError("Separate Bedrock pack is not byte-identical to the named bundle member")
            bedrock_source = {
                "container_file": itemsadder_pack.name,
                "container_sha256": _sha256_file(itemsadder_pack),
                "member": bedrock_source_member,
            }
        config_body = _read_member(items_archive, items_index, config_member,
                                   MAX_CONFIG_BYTES, "ItemsAdder")
        config = _load_yaml(config_body, config_member)
        info = config.get("info")
        namespace = info.get("namespace") if isinstance(info, dict) else None
        if not isinstance(namespace, str) or not NAMESPACE_RE.fullmatch(namespace):
            raise ValueError("ItemsAdder info.namespace must be a lowercase resource namespace")
        font_images = config.get("font_images")
        if not isinstance(font_images, dict) or not font_images:
            raise ValueError("ItemsAdder config must define a non-empty font_images mapping")

        config_path = PurePosixPath(config_member)
        if (len(config_path.parts) < 4 or config_path.parts[-2] != "configs"
                or config_path.parts[-4] != "contents"):
            raise ValueError("ItemsAdder config must be under [prefix/]contents/<pack>/configs/")
        content_root = PurePosixPath(*config_path.parts[:-2])
        page_images, page_summaries = _page_images(bedrock_archive, bedrock_index)

        glyphs = []
        seen_codepoints: set[int] = set()
        occupied_cells: dict[int, dict] = {}
        for page, (member, image, _digest) in page_images.items():
            width, height = image.size
            cell_size = width // 16
            for cell_index in range(256):
                cp = (page << 8) | cell_index
                target, cell_rect, atlas_bbox = _cell_record(cp, image, cell_size)
                if target is not None:
                    occupied_cells[cp] = {
                        "cell_rect_px": cell_rect,
                        "alpha_bbox_in_cell_px": atlas_bbox,
                    }

        for key, entry in font_images.items():
            where = f"font_images.{key}"
            if not isinstance(key, str) or not key or not isinstance(entry, dict):
                raise ValueError(f"{where}: expected a named mapping")
            symbol = entry.get("symbol")
            if not isinstance(symbol, str) or len(symbol) != 1:
                raise ValueError(f"{where}.symbol must contain exactly one Unicode codepoint")
            codepoint = ord(symbol)
            if not 0xE000 <= codepoint <= 0xF8FF:
                raise ValueError(f"{where}.symbol must be in the BMP private-use area for glyph atlases")
            if codepoint in seen_codepoints:
                raise ValueError(f"{where}.symbol duplicates U+{codepoint:04X}")
            seen_codepoints.add(codepoint)
            texture_path = _safe_relative_texture_path(entry.get("path"), f"{where}.path")
            texture_member = str(content_root / "resourcepack" / "assets" / namespace
                                  / "textures" / PurePosixPath(texture_path))
            if texture_member not in items_index:
                raise ValueError(f"{where}: missing source PNG {texture_member!r}")
            if codepoint >> 8 not in page_images:
                target = None
                page_name = f"font/glyph_{codepoint >> 8:02X}.png"
                cell_rect, atlas_bbox = [], []
            else:
                page_name, page_image, _page_hash = page_images[codepoint >> 8]
                atlas_width, _atlas_height = page_image.size
                target, cell_rect, atlas_bbox = _cell_record(
                    codepoint, page_image, atlas_width // 16)

            source_body = _read_member(items_archive, items_index, texture_member,
                                       MAX_IMAGE_BYTES, "ItemsAdder")
            source = _open_png(source_body, f"ItemsAdder source {texture_member}")
            source_bbox = source.getchannel("A").getbbox()
            scaled_dimensions = _scaled_dimensions(entry, source, source_bbox, target)
            if source_bbox is None:
                source_alpha_bbox = None
                alpha_trim_filters = []
                canvas_filters = []
            else:
                source_alpha_bbox = list(source_bbox)
                trimmed = source.crop(source_bbox)
                alpha_trim_filters = _exact_resize_filters(trimmed, target) if target else []
                canvas_filters = _exact_resize_filters(source, target) if target else []

            if target is None:
                match_status = "MISSING_ATLAS_GLYPH"
                match_filters: list[str] = []
            elif source_bbox is None:
                match_status = "EMPTY_SOURCE_IMAGE"
                match_filters = []
            elif alpha_trim_filters:
                match_status = "EXACT_AFTER_ALPHA_TRIM_RESIZE"
                match_filters = alpha_trim_filters
            elif canvas_filters:
                match_status = "EXACT_AFTER_CANVAS_RESIZE"
                match_filters = canvas_filters
            else:
                match_status = "PIXELS_DIFFER"
                match_filters = []

            glyphs.append({
                "name": key,
                "codepoint": f"U+{codepoint:04X}",
                "source_member": texture_member,
                "source_sha256": hashlib.sha256(source_body).hexdigest(),
                "source_size_px": list(source.size),
                "source_alpha_bbox_px": source_alpha_bbox,
                "atlas_member": page_name,
                "atlas_cell_rect_px": cell_rect,
                "atlas_alpha_bbox_in_cell_px": atlas_bbox,
                "atlas_glyph_size_px": list(target.size) if target is not None else None,
                "scaled_dimensions": scaled_dimensions,
                "match_status": match_status,
                "matching_resamplers": match_filters,
            })

        configured = set(seen_codepoints)
        unmapped_occupied = [
            {"codepoint": f"U+{codepoint:04X}", **cell}
            for codepoint, cell in sorted(occupied_cells.items())
            if codepoint not in configured
        ]
        exact_count = sum(row["match_status"].startswith("EXACT_") for row in glyphs)
        missing_count = sum(row["match_status"] == "MISSING_ATLAS_GLYPH" for row in glyphs)
        mismatch_count = len(glyphs) - exact_count - missing_count
        mapping_complete = missing_count == 0
        pixel_parity_complete = exact_count == len(glyphs)
        scale_dimensions_match_count = sum(
            row["scaled_dimensions"]["within_1px"] is True for row in glyphs
        )
        java_mapping = (_audit_java_font_json(
            java_font_json_body, java_font_json.name, namespace, font_images)
            if java_font_json_body is not None else None)
        manifest = _manifest_summary(bedrock_archive, bedrock_index)

    summary = {
        "configured_glyphs": len(glyphs),
        "unique_codepoints": len(seen_codepoints),
        "configured_atlas_cells_nonempty": len(glyphs) - missing_count,
        "exact_pixel_matches": exact_count,
        "pixel_mismatches_or_empty_sources": mismatch_count,
        "missing_atlas_cells": missing_count,
        "scale_dimensions_within_1px": scale_dimensions_match_count,
        "unmapped_occupied_atlas_cells": len(unmapped_occupied),
        "java_bitmap_provider_matches": (java_mapping["exact_provider_matches"]
                                          if java_mapping is not None else None),
    }
    if java_mapping is not None and not java_mapping["complete"]:
        result = "STATIC_JAVA_BITMAP_MAPPING_INCOMPLETE"
    elif not mapping_complete:
        result = "STATIC_FONT_MAPPING_HAS_MISSING_ATLAS_CELLS"
    elif pixel_parity_complete:
        result = "STATIC_GLYPH_PIXEL_MATCH_COMPLETE"
    elif scale_dimensions_match_count == len(glyphs):
        result = "STATIC_FONT_CELLS_AND_SCALE_MATCH_WITH_RESAMPLING_VARIATION"
    else:
        result = "STATIC_FONT_MAPPING_VALID_WITH_PIXEL_MISMATCHES"
    report = {
        "schema": 1,
        "result": result,
        "scope": "ItemsAdder custom font image to Bedrock glyph atlas audit only",
        "inputs": {
            "itemsadder_pack": {
                "file": itemsadder_pack.name,
                "bytes": itemsadder_pack.stat().st_size,
                "sha256": _sha256_file(itemsadder_pack),
                "config_member": config_member,
            },
            "bedrock_pack": {
                "file": bedrock_pack.name,
                "bytes": bedrock_pack.stat().st_size,
                "sha256": _sha256_file(bedrock_pack),
                "manifest": manifest,
            },
        },
        "mapping": {
            "namespace": namespace,
            "private_use_range": ["U+E000", "U+F8FF"],
            "configured_codepoints_unique": len(seen_codepoints) == len(glyphs),
            "glyph_pages": page_summaries,
            "summary": summary,
            "unmapped_occupied_glyphs": unmapped_occupied,
            "glyphs": glyphs,
        },
        "release_gate": {
            "mapping_cells_present": mapping_complete,
            "pixel_parity_complete": pixel_parity_complete,
            "bedrock_client_import_tested": False,
            "bedrock_visual_acceptance": False,
            "merged_into_test5_candidate": False,
            "full_conversion_complete": False,
        },
        "limitations": [
            "Pixel matching compares source artwork to the non-transparent atlas-cell crop after standard resize; non-identical resampling is not automatically an artwork mismatch.",
            "Scale dimensions and Java bitmap metadata are static consistency checks; they do not validate font advance, baseline, layout, or in-game scaling.",
            "No Bedrock client import, Java/ItemsAdder runtime, Geyser runtime, or visual acceptance was performed.",
            "This separate rank-font input does not close actor, equipment, context-adapter, or full-conversion gates for the TEST5 pack.",
        ],
    }
    if bedrock_source is not None:
        report["inputs"]["bedrock_pack"]["embedded_in"] = bedrock_source
    if java_font_json_body is not None:
        report["inputs"]["java_font_json"] = {
            "file": java_font_json.name,
            "bytes": len(java_font_json_body),
            "sha256": hashlib.sha256(java_font_json_body).hexdigest(),
            "origin": java_font_origin,
        }
        report["java_font_mapping"] = java_mapping
        report["release_gate"]["java_font_mapping_complete"] = java_mapping["complete"]
    report["release_gate"]["scale_dimensions_match_within_1px"] = (
        scale_dimensions_match_count == len(glyphs))
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--itemsadder-pack", required=True, type=Path,
                        help="ItemsAdder ZIP containing the font_images configuration and textures")
    parser.add_argument("--config-member", required=True,
                        help="Config path inside the ZIP ([prefix/]contents/<pack>/configs/*.yml)")
    parser.add_argument("--bedrock-pack", required=True, type=Path,
                        help="Bedrock .mcpack containing manifest.json and font/glyph_XX.png")
    parser.add_argument("--bedrock-source-member",
                        help="Optional member path proving the .mcpack is embedded in the ItemsAdder/deployment ZIP")
    parser.add_argument("--java-font-json", type=Path,
                        help="Optional extracted Java default.json to validate bitmap provider mapping/metrics")
    parser.add_argument("--java-font-origin",
                        help="Optional provenance note for the Java font JSON")
    parser.add_argument("--report", type=Path,
                        help="Optional JSON report output path")
    args = parser.parse_args(argv)
    report = audit_archives(
        args.itemsadder_pack, args.bedrock_pack, args.config_member,
        bedrock_source_member=args.bedrock_source_member,
        java_font_json=args.java_font_json,
        java_font_origin=args.java_font_origin,
    )
    rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered, encoding="utf-8")
    sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
