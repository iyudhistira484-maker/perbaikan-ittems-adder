#!/usr/bin/env python3
"""
Naikkan resolusi glyph Bedrock agar setara Java.

MASALAH
-------
Di Java, satu glyph boleh selebar 176px (lebar GUI) dan setinggi 133px.
Di Bedrock, SATU glyph hanya mendapat SATU sel pada halaman 16x16. Jadi
sel harus sekurang-kurangnya sebesar glyph tertinggi di halaman itu.

Pack sebelumnya memakai cell=32 untuk semua halaman, sehingga:

    panel 176x133  ->  dirender 32x32 px   (turun 4x lebarnya, 4x tingginya)

Itulah "burik" yang terlihat. Panel menu, ikon crou, dan badge rank semuanya
ikut mengecil.

YANG DILAKUKAN SKRIP INI
------------------------
Halaman tidak lagi dipaksa seragam. Tiap halaman mendapat cell sendiri,
sebesar glyph tertinggi di halaman itu (minimal 32, maksimal 256):

    halaman F4 (ada NPC skin 256px)  -> cell 256  -> sheet 4096x4096
    halaman F8 (panel 116px)         -> cell 128  -> sheet 2048x2048
    halaman E3 (ikon kecil 16px)     -> cell 32   -> sheet 512x512

Ukuran glyph tetap mengikuti `height`/`ascent` dari default.json, jadi
proporsi di layar TIDAK berubah -- hanya ketajamannya yang naik.

JANGAN DIPAKAI -- TERBUKTI MEMBUAT LEBIH BURUK
----------------------------------------------
Skrip ini mencoba menaikkan resolusi dengan memperbesar sel. Hasil di klien
(2026-12-12): MALAH MAKIN BURIK.

Sebabnya: hampir semua glyph sumber adalah pixel art berukuran kecil,

    emoji     16x16 px   -> dirender 16 px di r2  = 1:1, TAJAM
                         -> skrip ini 32 px       = upscale 2x, BUBUR
    prefix     7x7  px
    ikon gui   ~16x16 px

Resize LANCZOS merusak pixel art. Blok yang seharusnya tegas jadi tepi kabur.
Yang benar untuk pixel art adalah NEAREST, dan yang lebih benar lagi:
JANGAN diperbesar sama sekali.

Skrip build_bedrock_glyph_pack.py (cell=32) sudah 1:1 untuk mayoritas glyph.
Panel besar memang turun jadi ~32px, tapi itu batas Bedrock: satu glyph =
satu sel. Menukar seluruh emoji/ikon jadi bubur demi sedikit ketajaman panel
adalah kerugian besar.

Kalau dijalankan, skrip ini sekarang MENOLAK kecuali --force diberikan.

Pakai:
    python3 tools/build_bedrock_glyphs_hires.py \
        --pack deliverables/bedrock-full/PremiumSetup-Bedrock-GUI.mcpack \
        --java "google_drive/PremiumSetupTexturepack-1.21.4+ (1).zip" \
        -o /tmp/gui_r3.mcpack
"""
from __future__ import annotations

import argparse
import io
import json
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

from PIL import Image

BASE_EM = 16
MIN_CELL = 32
MAX_CELL = 256
# Halaman berisi ikon kecil (emoji 16px, prefix 7px, ikon gui) tidak butuh sel
# besar untuk ukuran, TAPI kalau klien menskalakan glyph 2x/3x (auto UI scale),
# sel 32px ikut pecah. 64px memberi ruang tajam tanpa biaya berarti.
MIN_UPSCALE = 64


# --------------------------------------------------------------------------
# baca font Java
# --------------------------------------------------------------------------
def load_java_font(java_zip: Path):
    z = zipfile.ZipFile(java_zip)
    data = json.loads(z.read("assets/minecraft/font/default.json"))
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
        png = f"assets/{ns}/textures/{rel}"
        try:
            sheet = Image.open(io.BytesIO(z.read(png))).convert("RGBA")
        except KeyError:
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

        sw, sh = sheet.size
        cell_w, cell_h = sw / cols, sh / max(1, len(rows))

        for r, row in enumerate(rows):
            for c, ch in enumerate(row):
                if len(ch) != 1:
                    continue
                cp = ord(ch)
                if not (0xE000 <= cp <= 0xF8FF):     # hanya PUA yang bisa dipetakan
                    continue
                box = (round(c * cell_w), round(r * cell_h),
                       round((c + 1) * cell_w), round((r + 1) * cell_h))
                sub = sheet.crop(box)
                if sub.getbbox() is None:
                    continue
                glyphs.append(dict(cp=cp, img=sub, height=height_attr,
                                   ascent=ascent, src=f"{ns}:{rel}"))
    return glyphs


def em_metrics(g):
    """Tinggi & lebar glyph dalam satuan em (1 em = 16px baris Java)."""
    sw, sh = g["img"].size
    h_em = g["height"] / BASE_EM
    if h_em <= 0:
        return None
    w_em = h_em * (sw / sh) if sh else h_em
    if w_em > 1.0:                     # dipersempit agar muat 1 sel
        h_em *= 1.0 / w_em
        w_em = 1.0
    return w_em, h_em


def build_page(glyphs, cell: int):
    size = cell * 16
    page = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    for g in glyphs:
        m = em_metrics(g)
        if not m:
            continue
        w_em, h_em = m
        idx = g["cp"] & 0xFF
        sx, sy = (idx & 0x0F) * cell, (idx >> 4) * cell

        tw = max(1, min(cell, round(w_em * cell)))
        th = max(1, min(cell, round(h_em * cell)))

        scaled = g["img"].resize((tw, th), Image.LANCZOS)

        descent = max(0, g["height"] - g["ascent"])
        bottom = round(descent / BASE_EM * cell)
        y = sy + cell - bottom - th
        x = sx + max(0, (cell - tw) // 2) if tw < cell else sx
        page.alpha_composite(scaled, (x, max(sy, y)))
    return page


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pack", required=True, help="mcpack lama (r2)")
    ap.add_argument("--java", required=True, help="zip pack Java sumber glyph")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--max-cell", type=int, default=MAX_CELL,
                    help=f"batas atas cell (default {MAX_CELL})")
    ap.add_argument("--force", action="store_true",
                    help="tetap jalankan walau sudah diketahui merusak pixel art")
    args = ap.parse_args(argv)

    if not args.force:
        raise SystemExit(
            "DITOLAK: skrip ini terbukti membuat pack LEBIH BURIK.\n"
            "Hampir semua glyph sumber adalah pixel art 16x16 yang di r2 sudah\n"
            "1:1 (tajam). Memperbesar sel membuatnya di-upscale -> bubur.\n"
            "\n"
            "Gunakan tools/build_bedrock_glyph_pack.py (cell=32) seperti semula.\n"
            "Pakai --force hanya kalau benar-benar tahu risikonya."
        )

    pack_path = Path(args.pack)
    java_path = Path(args.java)
    if not pack_path.is_file():
        raise SystemExit(f"ERROR: tidak ada {pack_path}")
    if not java_path.is_file():
        raise SystemExit(f"ERROR: tidak ada {java_path}")

    glyphs = load_java_font(java_path)
    if not glyphs:
        raise SystemExit("ERROR: tidak ada glyph PUA terbaca dari pack Java")

    per_page = defaultdict(list)
    for g in glyphs:
        per_page[g["cp"] >> 8].append(g)

    src = zipfile.ZipFile(pack_path)
    names = src.namelist()

    # ---- tentukan cell per halaman ----
    cells = {}
    for pg, items in per_page.items():
        tallest = 0
        for g in items:
            if g["height"] > tallest:
                tallest = g["height"]
        cell = max(MIN_UPSCALE, min(args.max_cell, tallest))
        # bulatkan ke pangkat dua supaya sheet rapi
        p = MIN_CELL
        while p < cell:
            p *= 2
        cells[pg] = min(p, args.max_cell)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    replaced = 0
    report = {}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zo:
        for name in names:
            data = src.read(name)
            if name.startswith("font/glyph_") and name.endswith(".png"):
                pg_hex = name[len("font/glyph_"):-len(".png")]
                try:
                    pg = int(pg_hex, 16)
                except ValueError:
                    zo.writestr(name, data)
                    continue
                if pg not in per_page:
                    zo.writestr(name, data)
                    continue
                cell = cells[pg]
                page = build_page(per_page[pg], cell)
                buf = io.BytesIO()
                page.save(buf, format="PNG", optimize=True)
                blob = buf.getvalue()
                zo.writestr(name, blob)
                replaced += 1
                report[f"U+{pg:02X}xx"] = dict(
                    glyph=len(per_page[pg]), cell=cell,
                    sheet=[page.width, page.height], bytes=len(blob))
            else:
                zo.writestr(name, data)

    # ---- validasi ----
    problems = []
    with zipfile.ZipFile(out) as zv:
        nv = set(zv.namelist())
        stats = src.infolist()
        if len(nv) != len(stats):
            problems.append(f"jumlah file berubah: {len(stats)} -> {len(nv)}")
        if len([x for x in nv if len(x) >= 80]):
            problems.append("ada path >= 80 karakter")
        for must in ("ui/chest_screen.json", "manifest.json",
                     "textures/item_texture.json"):
            if must not in nv:
                problems.append(f"{must} hilang")
        bad = []
        for name in nv:
            if name.startswith("font/glyph_") and name.endswith(".png"):
                im = Image.open(io.BytesIO(zv.read(name)))
                if im.width != im.height or im.width % 16:
                    bad.append(f"{name}: {im.width}x{im.height}")
                if im.width > 4096:
                    bad.append(f"{name}: {im.width}px (maks 4096 di banyak perangkat)")
        if bad:
            problems.extend(bad)

    total_font = sum(i.file_size for i in zipfile.ZipFile(out).infolist()
                     if i.filename.startswith("font/"))
    print(f"pack        : {out}  ({out.stat().st_size:,} byte)")
    print(f"halaman     : {replaced} di-render ulang")
    print(f"total font  : {total_font:,} byte")
    print()
    print(f"{'halaman':10} {'glyph':>6} {'cell':>5} {'sheet':>12} {'byte':>10}")
    for k, v in sorted(report.items()):
        print(f"{k:10} {v['glyph']:>6} {v['cell']:>5} "
              f"{v['sheet'][0]:>5}x{v['sheet'][1]:<6} {v['bytes']:>10,}")

    if problems:
        print()
        for p in problems:
            print("VALIDASI GAGAL:", p)
        return 1
    print("\nSEMUA VALIDASI LULUS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
