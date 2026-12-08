from __future__ import annotations

import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

from PIL import Image
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import audit_bedrock_rank_fonts as auditor  # noqa: E402


def _png_bytes(image: Image.Image) -> bytes:
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def _write_archive(path: Path, members: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, body in members.items():
            archive.writestr(name, body)


def _write_java_font_json(path: Path, *, wrong_height: bool = False) -> Path:
    providers = [
        {"type": "bitmap", "file": "cipi_ranks:font/exact.png", "ascent": 1,
         "height": 2, "chars": ["\uE700"]},
        {"type": "bitmap", "file": "cipi_ranks:font/mismatch.png", "ascent": 1,
         "height": 3 if wrong_height else 2, "chars": ["\uE715"]},
    ]
    path.write_text(json.dumps({"providers": providers}), encoding="utf-8")
    return path


def _make_deployment_bundle(itemsadder: Path, bedrock: Path, output: Path) -> Path:
    with zipfile.ZipFile(itemsadder) as source, zipfile.ZipFile(
            output, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for info in source.infolist():
            if not info.is_dir():
                bundle.writestr("ItemsAdder/" + info.filename, source.read(info))
        bundle.writestr("Geyser-Spigot/packs/ranks.mcpack", bedrock.read_bytes())
    return output


def _make_inputs(folder: Path, *, duplicate_symbol: bool = False,
                 leave_second_cell_empty: bool = False) -> tuple[Path, Path]:
    # U+E700 source has transparent margins and is exactly represented in cell
    # zero after trimming those margins and a nearest-neighbour downscale.
    exact_source = Image.new("RGBA", (6, 6), (0, 0, 0, 0))
    for y in range(1, 5):
        for x in range(1, 5):
            exact_source.putpixel((x, y), (x * 30, y * 40, x + y, 255))
    exact_bbox = exact_source.getchannel("A").getbbox()
    exact_glyph = exact_source.crop(exact_bbox).resize((2, 2), Image.Resampling.NEAREST)

    # The E715 atlas cell is deliberately different from its green source image.
    mismatch_source = Image.new("RGBA", (4, 4), (0, 255, 0, 255))
    mismatch_glyph = Image.new("RGBA", (2, 2), (255, 0, 0, 255))

    atlas = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    atlas.paste(exact_glyph, (2, 3))
    # E715 has low byte 0x15: row 1, column 5 in the 16-by-16 atlas.
    if not leave_second_cell_empty:
        atlas.paste(mismatch_glyph, (5 * 16 + 2, 1 * 16 + 3))
    # One occupied Bedrock glyph not configured by the ItemsAdder source.
    atlas.putpixel((6 * 16 + 4, 1 * 16 + 4), (90, 120, 240, 255))

    symbols = ["\uE700", "\uE715"]
    if duplicate_symbol:
        symbols[1] = symbols[0]
    config = {
        "info": {"namespace": "cipi_ranks"},
        "font_images": {
            "rank_exact": {"path": "font/exact.png", "symbol": symbols[0],
                           "scale_ratio": 2, "y_position": 1},
            "rank_mismatch": {"path": "font/mismatch.png", "symbol": symbols[1],
                              "scale_ratio": 2, "y_position": 1},
        },
    }
    itemsadder_path = folder / "itemsadder.zip"
    bedrock_path = folder / "ranks.mcpack"
    _write_archive(itemsadder_path, {
        "contents/cipi_ranks/configs/ranks.yml": yaml.safe_dump(config, allow_unicode=True).encode(),
        "contents/cipi_ranks/resourcepack/assets/cipi_ranks/textures/font/exact.png": _png_bytes(exact_source),
        "contents/cipi_ranks/resourcepack/assets/cipi_ranks/textures/font/mismatch.png": _png_bytes(mismatch_source),
    })
    manifest = {
        "format_version": 2,
        "header": {
            "name": "Synthetic rank test",
            "uuid": "7c190000-0000-4000-8000-c1915af00001",
            "version": [1, 0, 0],
            "min_engine_version": [1, 20, 0],
        },
        "modules": [{
            "type": "resources",
            "uuid": "7c190000-0000-4000-8000-c1915af00002",
            "version": [1, 0, 0],
        }],
    }
    _write_archive(bedrock_path, {
        "manifest.json": json.dumps(manifest).encode(),
        "font/glyph_E7.png": _png_bytes(atlas),
    })
    return itemsadder_path, bedrock_path


class BedrockRankFontAuditTests(unittest.TestCase):
    def test_maps_private_use_codepoints_and_reports_pixel_mismatch_without_opening_gates(self):
        with tempfile.TemporaryDirectory() as temp:
            itemsadder, bedrock = _make_inputs(Path(temp))
            report = auditor.audit_archives(
                itemsadder, bedrock, "contents/cipi_ranks/configs/ranks.yml")

        self.assertEqual(report["result"], "STATIC_FONT_CELLS_AND_SCALE_MATCH_WITH_RESAMPLING_VARIATION")
        self.assertEqual(report["mapping"]["summary"], {
            "configured_glyphs": 2,
            "unique_codepoints": 2,
            "configured_atlas_cells_nonempty": 2,
            "exact_pixel_matches": 1,
            "pixel_mismatches_or_empty_sources": 1,
            "missing_atlas_cells": 0,
            "scale_dimensions_within_1px": 2,
            "unmapped_occupied_atlas_cells": 1,
            "java_bitmap_provider_matches": None,
        })
        rows = {row["name"]: row for row in report["mapping"]["glyphs"]}
        self.assertEqual(rows["rank_exact"]["codepoint"], "U+E700")
        self.assertEqual(rows["rank_exact"]["match_status"], "EXACT_AFTER_ALPHA_TRIM_RESIZE")
        self.assertEqual(rows["rank_mismatch"]["codepoint"], "U+E715")
        self.assertEqual(rows["rank_mismatch"]["atlas_cell_rect_px"], [80, 16, 96, 32])
        self.assertEqual(rows["rank_mismatch"]["match_status"], "PIXELS_DIFFER")
        self.assertEqual(report["mapping"]["unmapped_occupied_glyphs"][0]["codepoint"], "U+E716")
        self.assertTrue(report["release_gate"]["mapping_cells_present"])
        self.assertFalse(report["release_gate"]["pixel_parity_complete"])
        self.assertFalse(report["release_gate"]["bedrock_client_import_tested"])
        self.assertFalse(report["release_gate"]["full_conversion_complete"])

    def test_prefixed_deployment_bundle_and_java_provider_mapping(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            itemsadder, bedrock = _make_inputs(folder)
            bundle = _make_deployment_bundle(itemsadder, bedrock, folder / "deployment.zip")
            java_font = _write_java_font_json(folder / "default.json")
            report = auditor.audit_archives(
                bundle, bedrock,
                "ItemsAdder/contents/cipi_ranks/configs/ranks.yml",
                bedrock_source_member="Geyser-Spigot/packs/ranks.mcpack",
                java_font_json=java_font,
                java_font_origin="CipiSMP-Vanilla-Server-Pack/Java-pack/assets/minecraft/font/default.json",
            )

        self.assertEqual(report["result"], "STATIC_FONT_CELLS_AND_SCALE_MATCH_WITH_RESAMPLING_VARIATION")
        self.assertTrue(report["java_font_mapping"]["complete"])
        self.assertEqual(report["java_font_mapping"]["exact_provider_matches"], 2)
        self.assertTrue(report["release_gate"]["java_font_mapping_complete"])
        self.assertTrue(report["release_gate"]["scale_dimensions_match_within_1px"])
        self.assertEqual(
            report["inputs"]["bedrock_pack"]["embedded_in"]["member"],
            "Geyser-Spigot/packs/ranks.mcpack")

    def test_java_font_metric_mismatch_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            itemsadder, bedrock = _make_inputs(folder)
            java_font = _write_java_font_json(folder / "default.json", wrong_height=True)
            report = auditor.audit_archives(
                itemsadder, bedrock, "contents/cipi_ranks/configs/ranks.yml",
                java_font_json=java_font)

        self.assertEqual(report["result"], "STATIC_JAVA_BITMAP_MAPPING_INCOMPLETE")
        self.assertFalse(report["java_font_mapping"]["complete"])
        rows = {row["name"]: row for row in report["java_font_mapping"]["glyphs"]}
        self.assertEqual(rows["rank_mismatch"]["match_status"], "JAVA_BITMAP_HEIGHT_MISMATCH")

    def test_missing_atlas_cell_is_reported_as_mapping_gap(self):
        with tempfile.TemporaryDirectory() as temp:
            itemsadder, bedrock = _make_inputs(Path(temp), leave_second_cell_empty=True)
            report = auditor.audit_archives(
                itemsadder, bedrock, "contents/cipi_ranks/configs/ranks.yml")

        self.assertEqual(report["result"], "STATIC_FONT_MAPPING_HAS_MISSING_ATLAS_CELLS")
        self.assertFalse(report["release_gate"]["mapping_cells_present"])
        self.assertEqual(report["mapping"]["summary"]["missing_atlas_cells"], 1)

    def test_duplicate_itemsadder_codepoint_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            itemsadder, bedrock = _make_inputs(Path(temp), duplicate_symbol=True)
            with self.assertRaisesRegex(ValueError, "duplicates U\\+E700"):
                auditor.audit_archives(itemsadder, bedrock, "contents/cipi_ranks/configs/ranks.yml")

    def test_noncanonical_zip_member_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            itemsadder, bedrock = _make_inputs(Path(temp))
            with zipfile.ZipFile(itemsadder, "a") as archive:
                archive.writestr("../outside.png", b"not an image")
            with self.assertRaisesRegex(ValueError, "Unsafe or non-canonical"):
                auditor.audit_archives(itemsadder, bedrock, "contents/cipi_ranks/configs/ranks.yml")

    def test_atlas_without_alpha_is_rejected(self):
        opaque = Image.new("RGB", (256, 256), (0, 0, 0))
        with self.assertRaisesRegex(ValueError, "transparent empty cells"):
            auditor._open_png(_png_bytes(opaque), "opaque atlas", require_alpha=True)

    def test_duplicate_yaml_mapping_keys_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate key 'symbol'"):
            auditor._load_yaml(b"font_images:\n  rank:\n    symbol: a\n    symbol: b\n", "fixture.yml")


if __name__ == "__main__":
    unittest.main()
