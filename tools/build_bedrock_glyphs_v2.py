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


def place(glyphs, cell: int, lift: float = 0.0, lift_all: bool = False) -> Image.Image:
    page = Image.new("RGBA", (cell * 16, cell * 16), (0, 0, 0, 0))
    baseline = cell - round(cell * 3 / 32)

    for g in glyphs:
        sw, sh = g["img"].size
        h_em = g["height"] / BASE_EM
        if h_em <= 0:
            continue

        w_em = h_em * (sw / sh) if sh else h_em

        # Skala Bedrock vs Java. Cell 32 vs kanvas 16 -> 2x untuk teks,
        # TAPI `height` sudah dalam px render Java, jadi dipakai apa adanya
        # lewat scale_h supaya rasio badge:teks tetap 7:8 seperti Java.
        scale_h = 1.0

        # TINGGI: WAJIB mengikuti `height` Java (h_em), bukan ukuran sumber.
        #
        # Riwayat dua kesalahan, jangan diulang:
        #  v1: th dikunci ke ukuran sumber -> badge MEMBER 14 -> 8 px
        #      (tinggi menyusut karena lebar dipaksa 1 sel)
        #  v2: th diambil dari ukuran sumber (src 14 px) -> badge jadi 14 px
        #      padahal height:7 artinya Java MENGGAMBAR 7 px. Hasilnya badge
        #      2x lebih tinggi dari teks (terukur 36 px vs 25 px di klien).
        #
        # Tinggi yang benar = h_em * cell. Tidak dibatasi src.
        # TINGGI = `height` px APA ADANYA.
        #
        # `height` di font bitmap Java BUKAN pengali: itu tinggi render
        # dalam px (kanvas 16 px = 1 em). Bukti dari pack ini sendiri:
        #   begging.png 16x16 h=8 -> digambar 16 px (= ukuran sumber)
        #   coin.png     7x7  h=7 -> digambar  7 px (= ukuran sumber)
        #   king.png    39x14 h=7 -> digambar  7 px (= SETENGAH sumber)
        #
        # Bug sebelumnya: th = height/16*cell (=14) lalu ada pengaman
        # `if th > sh: th = sh`. Pengaman itu menutupi bug:
        #   coin 7x7  : 14 > 7  -> th jadi 7  (kebetulan BENAR)
        #   king 39x14: 14 > 14 ? tidak -> th tetap 14 (SALAH, 2x)
        # Itu sebabnya ikon benar tapi badge 2x terlalu tinggi.
        th = max(1, min(cell, round(g["height"] * scale_h)))

        # LEBAR sebanding, dipotong 1 sel.
        tw = max(1, min(cell, round(sw * th / max(1, sh))))

        art = g["img"] if (tw, th) == (sw, sh) else g["img"].resize(
            (tw, th), Image.NEAREST
        )

        asc_scaled = g["ascent"] * (th / max(1, g["height"]))
        y = round(baseline - asc_scaled)

        # Semua glyph punya ruang kosong di dasar sel, sehingga visual
        # center-nya terasa turun walau dasarnya sudah di baseline.
        #
        # r11/r12: lift dibatasi ke glyph persegi (sw/sh <= 1.5). Hasilnya
        # badge rank tetap menempel baseline sementara ikon/emoji melayang
        # di atasnya -> user melihat baris rank & baris ikon tidak sejajar.
        #
        # r13: lift berlaku ke SEMUA glyph (ikon, emoji, badge rank, prefix).
        # `--lift-all` memaksa lift untuk glyph lebar juga.
        #
        # Keamanan: glyph yang lebih tinggi dari sel (panel/banner, th >= 17)
        # TIDAK digeser. Glyph setinggi sel sudah menempati sel penuh, jadi
        # menggeser hanya memindahkannya keluar sel dan akan dijepit balik
        # (lihat clamp di bawah) — tidak ada efek, jadi dilewati.
        kena_lift = bool(lift) and th < cell and (lift_all or sw / sh <= 1.5)
        if kena_lift:
            y -= round(lift * cell)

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
    ap.add_argument("--lift", type=float, default=0.0,
                    help="geser glyph NAIK sebesar ini x cell. 0 = duduk di baseline. "
                         "0.125 = naik 1/8 sel.")
    ap.add_argument("--lift-all", action="store_true",
                    help="kenakan lift ke SEMUA glyph, termasuk badge rank/prefix "
                         "lebar. Tanpa ini hanya glyph persegi (ikon/emoji) yang naik.")
    a = ap.parse_args()

    per_page = load_java_glyphs(a.java)
    pages = {f"font/glyph_{pg:02X}.png": place(v, CELL, a.lift, a.lift_all)
             for pg, v in per_page.items()}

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
