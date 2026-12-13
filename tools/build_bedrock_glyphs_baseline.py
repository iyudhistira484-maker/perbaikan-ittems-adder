#!/usr/bin/env python3
"""
Bangun ulang 12 halaman glyph Bedrock dengan posisi vertikal yang BENAR.

Latar belakang
--------------
r7 sudah tajam & ukurannya pas, tapi semua glyph duduk terlalu rendah.
Bukti terukur dari klien (Screenshot 2026-12-12 124644.png):

    teks "Coins:"  baseline        y = 512
    ikon "$" glyph U+E205          y = 505..518
    -> ikon menjulur 6 px DI BAWAH baseline

Ikon itu di atlas menempel dasar sel (descent Java = 0), artinya dasar sel
glyph BUKAN baseline. Baseline ada sekitar 3 px sel (= 6 px layar) di ATAS
dasar sel.

Rumus lama (salah):
    y = sy + cell - (descent/16)*cell - th
  -> menganggap "descent" = jarak art ke dasar sel. Padahal descent Java
     = height - ascent, diukur dari baseline, bukan dari dasar sel.

Rumus baru:
    baseline = cell - O                    (O = jarak dasar sel ke baseline)
    asc_scaled = ascent * (th / height)
    y = sy + baseline - asc_scaled

  `ascent` = berapa px art naik DI ATAS baseline. Jadi top art cukup
  baseline dikurangi ascent yang sudah diskalakan. `descent` tidak perlu
  dipakai lagi: kalau ascent benar, descent otomatis benar.

O diukur empiris dari klien: 6 px layar / 2 px-sel-per-px-layar = 3 px sel
pada cell 32, jadi O = cell * 3/32.

Catatan: JANGAN pakai (baseline - descent). Itu membalik tanda dan membuat
glyph turun lebih dalam saat descent > 0 (bug yang sempat terjadi di r8
sebelum diperbaiki: npc.png malah turun 4 px).

Halaman tetap 512x512 (ukuran tampil tidak berubah dari r7) dan semua
penskoran tetap NEAREST: tanpa upscale, tanpa gradasi LANCZOS.
"""
from __future__ import annotations

import argparse
import io
import json
import zipfile
from collections import defaultdict
from pathlib import Path

from PIL import Image

BASE_EM = 16          # Java: height font dasar = 16 px per baris
CELL = 32             # sel halaman 512/16
PAGE = CELL * 16      # 512


def load_java_glyphs(zip_path: Path):
    """Kumpulkan glyph PUA per halaman dari font/default.json pack Java."""
    jz = zipfile.ZipFile(zip_path)
    data = json.loads(jz.read("assets/minecraft/font/default.json"))
    per_page = defaultdict(list)

    for prov in data["providers"]:
        ns, _, rel = prov["file"].partition(":")
        try:
            sheet = Image.open(
                io.BytesIO(jz.read(f"assets/{ns}/textures/{rel}"))
            ).convert("RGBA")
        except KeyError:
            continue

        rows = prov.get("chars") or []
        if not rows:
            continue
        cols = max(len(r) for r in rows)
        height = prov.get("height") or 8
        ascent = height if prov.get("ascent") is None else prov["ascent"]

        cw = sheet.width / cols
        ch = sheet.height / max(1, len(rows))

        for ri, row in enumerate(rows):
            for ci, chrom in enumerate(row):
                if len(chrom) != 1:
                    continue
                cp = ord(chrom)
                if not (0xE000 <= cp <= 0xF8FF):
                    continue
                box = (
                    round(ci * cw), round(ri * ch),
                    round((ci + 1) * cw), round((ri + 1) * ch),
                )
                sub = sheet.crop(box)
                if sub.getbbox() is None:
                    continue
                per_page[cp >> 8].append(
                    dict(cp=cp, img=sub, height=height, ascent=ascent, src=rel)
                )
    return per_page


def place(glyphs, cell: int) -> Image.Image:
    page = Image.new("RGBA", (cell * 16, cell * 16), (0, 0, 0, 0))
    off = round(cell * 3 / 32)        # jarak dasar sel -> baseline (px sel)

    for g in glyphs:
        sw, sh = g["img"].size
        h_em = g["height"] / BASE_EM
        if h_em <= 0:
            continue
        w_em = h_em * (sw / sh) if sh else h_em
        if w_em > 1.0:                # sempitkan agar muat 1 sel
            h_em *= 1.0 / w_em
            w_em = 1.0

        tw = max(1, min(cell, round(w_em * cell)))
        th = max(1, min(cell, round(h_em * cell)))

        # tanpa upscale: pixel art dibiarkan pada ukuran aslinya
        if tw > sw:
            tw = sw
        if th > sh:
            th = sh

        art = g["img"] if (tw, th) == (sw, sh) else g["img"].resize(
            (tw, th), Image.NEAREST
        )

        # ascent Java = px art naik di atas baseline -> cukup kurangi baseline
        asc_scaled = g["ascent"] * (th / max(1, g["height"]))

        baseline = cell - off
        y = round(baseline - asc_scaled)

        idx = g["cp"] & 0xFF
        sx = (idx & 0x0F) * cell
        sy = (idx >> 4) * cell

        y = max(sy, min(sy + cell - th, sy + y))       # jepit di dalam sel
        x = sx + (cell - tw) // 2                      # terpusat horizontal
        page.alpha_composite(art, (x, y))
    return page


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--java", required=True, type=Path)
    ap.add_argument("--base", required=True, type=Path,
                    help="mcpack r7 yang jadi dasar (file non-font dipakai apa adanya)")
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()

    per_page = load_java_glyphs(a.java)
    pages = {f"font/glyph_{pg:02X}.png": place(items, CELL)
             for pg, items in per_page.items()}

    base = zipfile.ZipFile(a.base)
    with zipfile.ZipFile(a.out, "w", zipfile.ZIP_DEFLATED) as zo:
        for name in base.namelist():
            blob = base.read(name)
            if name in pages:
                buf = io.BytesIO()
                pages[name].save(buf, "PNG", optimize=True)
                blob = buf.getvalue()
            zo.writestr(name, blob)

    total = sum(len(v) for v in per_page.values())
    print(f"halaman dibangun : {len(pages)}")
    print(f"glyph ditempatkan: {total}")
    print(f"pack             : {a.out} ({a.out.stat().st_size} byte)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
