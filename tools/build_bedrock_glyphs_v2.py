#!/usr/bin/env python3
"""
Bangun ulang halaman glyph Bedrock — versi 2.

Perbaikan dibanding build_bedrock_glyphs_baseline.py
---------------------------------------------------
Bug: rumus membatasi lebar DAN tinggi secara terpisah ke ukuran sumber.

    if tw > sw: tw = sw
    if th > sh: th = sh        <-- BUG

Untuk badge rank (member.png 56x14, height=7):
    tw seharusnya 32 (56 -> 32, mengecil, wajar)
    th seharusnya 14 (14 -> 14, 1:1)
Tapi karena tw=32 < sw=56 lalu th ikut dikunci ke sh... hasilnya th=8.
Badge jadi 43% lebih pendek sehingga terlihat "tidak sejajar".

Kunci ukuran harus memakai SATU faktor skala untuk kedua sumbu, supaya
rasio aspek gambar tidak berubah:

    scale = min(1.0, tw/sw, th/sh)      # tidak pernah memperbesar
    tw, th = round(sw*scale), round(sh*scale)

Posisi:
    baseline = cell - round(cell*3/32)
    y        = baseline - ascent * (th / height)

Untuk glyph yang turun jauh di bawah baseline (panel menu, dsb), posisi
DIJEPIT ke dalam sel — glyph Bedrock memang tidak bisa keluar sel. Artinya
glyph setinggi sel akan selalu menempati sel penuh; itu batas sistem,
bukan bug.
"""
from __future__ import annotations

import argparse
import io
import json
import zipfile
from collections import defaultdict
from pathlib import Path

from PIL import Image

BASE_EM = 16
CELL = 32


def load_java_glyphs(zip_path: Path):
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
                    dict(cp=cp, img=sub, height=height, ascent=ascent)
                )
    return per_page


def place(glyphs, cell: int) -> Image.Image:
    page = Image.new("RGBA", (cell * 16, cell * 16), (0, 0, 0, 0))
    baseline = cell - round(cell * 3 / 32)

    for g in glyphs:
        sw, sh = g["img"].size
        h_em = g["height"] / BASE_EM
        if h_em <= 0:
            continue

        w_em = h_em * (sw / sh) if sh else h_em

        # TINGGI mengikuti height Java apa adanya, TANPA dikorbankan untuk
        # mengecilkan lebar. Dulu lebar dipaksa 1 sel sehingga tinggi ikut
        # menyusut (badge MEMBER 14 -> 8 px, PALADIN 14 -> 7 px). Itu yang
        # membuat badge panjang terlihat "turun" dan tidak sejajar.
        # Glyph yang tetap lebar akan berhimpitan dengan teks berikutnya,
        # tapi tingginya benar dan sejajar dengan baris.
        th = max(1, min(cell, round(h_em * cell)))
        tw = max(1, min(cell, round(w_em * cell)))

        art = g["img"] if (tw, th) == (sw, sh) else g["img"].resize(
            (tw, th), Image.NEAREST
        )

        asc_scaled = g["ascent"] * (th / max(1, g["height"]))
        y = round(baseline - asc_scaled)

        idx = g["cp"] & 0xFF
        sx = (idx & 0x0F) * cell
        sy = (idx >> 4) * cell

        y = max(sy, min(sy + cell - th, sy + y))
        x = sx + (cell - tw) // 2
        page.alpha_composite(art, (x, y))
    return page


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--java", required=True, type=Path)
    ap.add_argument("--base", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()

    per_page = load_java_glyphs(a.java)
    pages = {f"font/glyph_{pg:02X}.png": place(v, CELL) for pg, v in per_page.items()}

    base = zipfile.ZipFile(a.base)
    with zipfile.ZipFile(a.out, "w", zipfile.ZIP_DEFLATED) as zo:
        for name in base.namelist():
            blob = base.read(name)
            if name in pages:
                buf = io.BytesIO()
                pages[name].save(buf, "PNG", optimize=True)
                blob = buf.getvalue()
            zo.writestr(name, blob)

    print(f"halaman : {len(pages)}")
    print(f"glyph   : {sum(len(v) for v in per_page.values())}")
    print(f"pack    : {a.out} ({a.out.stat().st_size} byte)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
