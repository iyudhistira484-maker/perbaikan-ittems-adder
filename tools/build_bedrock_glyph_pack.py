#!/usr/bin/env python3
"""
Bangun resource pack Bedrock berisi glyph PUA dari pack Java (font/default.json).

Mekanisme Bedrock yang dipakai (dikonfirmasi di wiki.bedrock.dev/text/custom-emojis):
  - Bedrock membaca halaman glyph `font/glyph_XX.png` (16x16 sel, 256 karakter per
    halaman). Karakter U+XX00..U+XXFF dilayani oleh halaman XX.
  - Halaman E0 dan E1 dipakai vanilla (tombol kontrol, Minecoin, Agent) -> TIDAK
    ditimpa secara default.
  - Halaman E2..E6, F2, F4..F8 kosong di vanilla -> aman dipakai.

Bedrock TIDAK memakai `font/default8.json`; cukup PNG halamannya.

Tiap glyph Java dipetakan ulang ke sel Bedrock dengan mempertahankan ukuran
visual relatif terhadap tinggi baris 16px:
    tinggi_em = attributes.height / 16
    lebar_em  = tinggi_em * (png_w / png_h)
Glyph yang lebar_em > 1 dipersempit proporsional agar muat dalam satu sel
dilaporkan sebagai `shrunk`.

Pakai:
    python3 build_bedrock_glyph_pack.py <pack.zip|folder> -o out/Font.mcpack
"""
import argparse
import io
import json
import math
import shutil
import tempfile
import uuid
import zipfile
from collections import defaultdict
from pathlib import Path

from PIL import Image

# Halaman yang dipakai vanilla. E0 = emoji kontrol, E1 = ikon misc/Minecoin/Agent.
VANILLA_PAGES = {0xE0, 0xE1}

BASE_EM = 16          # tinggi baris Java dalam px
DEFAULT_CELL = 32     # resolusi sel Bedrock (32 -> sheet 512x512)


def find_pack_root(base: Path) -> Path:
    if (base / "assets").is_dir():
        return base
    for cand in base.rglob("assets"):
        if cand.is_dir() and (cand.parent / "pack.mcmeta").is_file():
            return cand.parent
    for cand in base.rglob("assets"):
        if cand.is_dir():
            return cand.parent
    raise SystemExit("ERROR: tidak menemukan folder 'assets/' di dalam pack")


def load_font(root: Path):
    """Kumpulkan glyph PUA dari semua provider bitmap di font/default.json."""
    font_json = root / "assets" / "minecraft" / "font" / "default.json"
    if not font_json.is_file():
        raise SystemExit(f"ERROR: tidak ada {font_json}")
    data = json.loads(font_json.read_text(encoding="utf-8"))

    glyphs = []
    for prov in data.get("providers", []):
        if prov.get("type") != "bitmap":
            continue
        f = prov.get("file")
        if not f:
            continue
        ns, _, rel = f.partition(":")
        if not rel:
            ns, rel = "minecraft", f
        png_path = root / "assets" / ns / "textures" / rel
        if not png_path.is_file():
            continue
        rows = prov.get("chars") or []
        if not rows:
            continue
        cols = max(len(r) for r in rows)
        height_attr = prov.get("height")
        ascent = prov.get("ascent")
        if height_attr is None:
            height_attr = 8
        if ascent is None:
            ascent = height_attr

        with Image.open(png_path) as im:
            sheet = im.convert("RGBA")
        sw, sh = sheet.size
        cell_w = sw / cols
        cell_h = sh / max(1, len(rows))

        for r, row in enumerate(rows):
            for c, ch in enumerate(row):
                if len(ch) != 1:
                    continue
                cp = ord(ch)
                if not (0xE000 <= cp <= 0xF8FF):
                    continue  # hanya Private Use Area
                box = (round(c * cell_w), round(r * cell_h),
                       round((c + 1) * cell_w), round((r + 1) * cell_h))
                sub = sheet.crop(box)
                if sub.getbbox() is None:
                    continue  # sel kosong
                glyphs.append(dict(
                    cp=cp, img=sub, height=height_attr, ascent=ascent,
                    src=f"{ns}:{rel}", box=box,
                ))
    return glyphs


def render_page(glyphs, cell: int):
    """Susun glyph ke satu halaman 16x16 sel ukuran cell*16."""
    size = cell * 16
    page = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    placed, shrunk = [], []
    for g in glyphs:
        idx = g["cp"] & 0xFF
        sx, sy = (idx & 0x0F) * cell, (idx >> 4) * cell

        src = g["img"]
        sw, sh = src.size
        h_em = g["height"] / BASE_EM
        w_em = h_em * (sw / sh) if sh else h_em
        if w_em > 1.0:
            shrunk.append(dict(cp=f"U+{g['cp']:04X}", src=g["src"],
                               lebar_em=round(w_em, 2),
                               catatan="dipersempit agar muat 1 sel"))
            h_em *= 1.0 / w_em
            w_em = 1.0

        target_h = max(1, round(h_em * cell))
        target_w = max(1, round(w_em * cell))
        target_w = min(target_w, cell)
        target_h = min(target_h, cell)

        scaled = src.resize((target_w, target_h), Image.LANCZOS)

        descent = max(0, g["height"] - g["ascent"])
        bottom_margin = round(descent / BASE_EM * cell)
        y = sy + cell - bottom_margin - target_h
        x = sx + max(0, (cell - target_w) // 2) if target_w < cell else sx
        page.alpha_composite(scaled, (x, max(sy, y)))

        placed.append(dict(cp=f"U+{g['cp']:04X}", src=g["src"],
                           sel=(x, max(sy, y)), piksel=[target_w, target_h]))
    return page, placed, shrunk


def build(src: Path, out: Path, cell: int, include_e1: bool, name: str):
    tmp = Path(tempfile.mkdtemp(prefix="glyph_"))
    try:
        work = tmp / "pack"
        if src.is_dir():
            shutil.copytree(src, work)
        else:
            work.mkdir(parents=True)
            with zipfile.ZipFile(src) as z:
                for m in z.namelist():
                    target = (work / m).resolve()
                    if not str(target).startswith(str(work.resolve())):
                        raise SystemExit("ERROR: path tidak aman di dalam zip")
                z.extractall(work)

        root = find_pack_root(work)
        glyphs = load_font(root)

        by_page = defaultdict(list)
        skipped = []
        for g in glyphs:
            pg = g["cp"] >> 8
            if pg in VANILLA_PAGES and not (pg == 0xE1 and include_e1):
                skipped.append(dict(cp=f"U+{g['cp']:04X}", src=g["src"],
                                    alasan="halaman dipakai vanilla"))
                continue
            by_page[pg].append(g)

        outdir = tmp / "out"
        (outdir / "font").mkdir(parents=True)
        report_pages, report_shrunk = {}, []
        total = 0
        for pg in sorted(by_page):
            page, placed, shrunk = render_page(by_page[pg], cell)
            fname = f"glyph_{pg:02X}.png"
            page.save(outdir / "font" / fname, optimize=True)
            report_pages[f"U+{pg:02X}00-U+{pg:02X}FF"] = dict(
                file=f"font/{fname}", glyph=len(placed),
                resolusi=[page.width, page.height],
                bytes=(outdir / "font" / fname).stat().st_size)
            report_shrunk.extend(shrunk)
            total += len(placed)

        icon = root / "pack.png"
        if icon.is_file():
            shutil.copyfile(icon, outdir / "pack_icon.png")

        manifest = {
            "format_version": 2,
            "header": {
                "name": name,
                "description": "Glyph PUA dari pack Java, dipetakan ke halaman Bedrock",
                "uuid": str(uuid.uuid4()),
                "version": [1, 0, 0],
                "min_engine_version": [1, 26, 70],
            },
            "modules": [{
                "type": "resources",
                "uuid": str(uuid.uuid4()),
                "version": [1, 0, 0],
            }],
        }
        (outdir / "manifest.json").write_text(
            json.dumps(manifest, indent=2), encoding="utf-8")

        if out.suffix.lower() != ".mcpack":
            out = out.with_suffix(".mcpack")
        out.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(outdir.rglob("*")):
                if f.is_file():
                    z.write(f, f.relative_to(outdir))

        return dict(
            output=str(out), size_kb=round(out.stat().st_size / 1024, 1),
            glyph_dipetakan=total, halaman=report_pages,
            dipersempit=report_shrunk, dilewati=skipped,
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("-o", "--output", default="Glyphs.mcpack")
    ap.add_argument("-n", "--name", default="PremiumSetup Font")
    ap.add_argument("--cell", type=int, default=DEFAULT_CELL,
                    help="resolusi sel (16/32/64); sheet = cell*16")
    ap.add_argument("--include-e1", action="store_true",
                    help="timpa halaman E1 (menghapus ikon vanilla Minecoin/Agent)")
    a = ap.parse_args()
    if a.cell not in (16, 32, 64, 128):
        raise SystemExit("ERROR: --cell harus 16, 32, 64, atau 128")
    rep = build(Path(a.input), Path(a.output), a.cell, a.include_e1, a.name)
    print(json.dumps(rep, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
