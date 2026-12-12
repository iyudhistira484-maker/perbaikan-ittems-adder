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
                    dict(cp=cp, img=sub, height=height, ascent=ascent, path=rel)
                )
    return per_page


def snap_to_palette(src: Image.Image, tw: int, th: int) -> Image.Image:
    """Perkecil LANCZOS, lalu kembalikan tiap piksel ke warna PALET SUMBER.

    Kenapa perlu: prefix rank sumbernya hanya 5 warna (pixel-art). LANCZOS
    murni menghasilkan 234-264 warna -> terlihat berbintik/burik di klien.
    Dengan snap, bentuk tetap halus (hasil LANCZOS) tapi warnanya kembali
    tajam 5 warna asli, jadi tidak ada bintik.
    """
    small = src.resize((tw, th), Image.LANCZOS)
    pal = [p for p in src.get_flattened_data() if p[3] > 0]
    if not pal:
        return small
    out = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    for y in range(th):
        for x in range(tw):
            r, g, b, a = small.getpixel((x, y))
            if a < 80:
                continue
            c = min(pal, key=lambda p: (p[0] - r) ** 2 + (p[1] - g) ** 2 + (p[2] - b) ** 2)
            out.putpixel((x, y), (c[0], c[1], c[2], 255))
    return out


def place(glyphs, cell: int, lift: float = 0.0, lift_all: bool = False,
          lift_badge: float | None = None, badge_max_h: int = 11) -> Image.Image:
    page = Image.new("RGBA", (cell * 16, cell * 16), (0, 0, 0, 0))
    baseline = cell - round(cell * 3 / 32)

    # Prefix rank: dasar bersama. Semua badge diletakkan dengan tepi bawah
    # yang sama tinggi, supaya baris rank tidak terlihat melompat-lompat.
    lb_ = lift if lift_badge is None else lift_badge
    badge_bottom = baseline - round(lb_ * cell)
    badge_th = []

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
        # --- Prefix rank (badge nama rank) -------------------------------
        # Badge rank punya masalah khusus: sumbernya 40-72 x 14 px, sedangkan
        # sel Bedrock hanya 32x32. Kalau th dipaksa = height Java (7), badge
        # dikecilkan jadi setengah lalu lebarnya masih dipotong ke 32 -> dua
        # kali dirusak, huruf hilang ("DUKE" -> "DUKE" buram).
        #
        # Aturan badge: ambil tinggi MAKSIMUM yang masih muat di lebar sel,
        # supaya detail tidak hilang sia-sia. Batas bawah 7 (jangan sampai
        # lebih kecil dari sebelumnya), batas atas badge_max_h.
        is_badge = "prefixes/" in g.get("path", "") and g["height"] <= 8
        if is_badge:
            b = g["img"].getbbox() or (0, 0, sw, sh)
            cw_, ch_ = b[2] - b[0], b[3] - b[1]
            muat = (cell * ch_) // max(1, cw_)
            th = max(7, min(badge_max_h, muat))
            tw = max(1, min(cell, round(cw_ * th / max(1, ch_))))
            art = g["img"].crop(b)
            if art.size != (tw, th):
                # Badge dikecilkan ~setengah (14 -> 7..10 px).
                #  NEAREST : membuang separuh piksel -> huruf hilang
                #            ("DUKE" -> "DUKE" cacat, "MEMBER" -> "MEMEER")
                #  LANCZOS : huruf jelas, TAPI 5 warna jadi 234-264 warna
                #            -> berbintik/burik (ditolak klien di r14)
                #  SNAP    : LANCZOS untuk bentuk + snap ke palet asli,
                #            hasilnya 5 warna tetap, bentuk halus. DIPAKAI.
                # Ikon/emoji TETAP NEAREST supaya ketajaman pixel-art-nya
                # tidak berubah (r7 diterima).
                art = snap_to_palette(art, tw, th)
            src_w, src_h = cw_, ch_
            badge_th.append(th)
        else:
            th = max(1, min(cell, round(g["height"] * scale_h)))
            # LEBAR sebanding, dipotong 1 sel.
            tw = max(1, min(cell, round(sw * th / max(1, sh))))
            art = g["img"] if (tw, th) == (sw, sh) else g["img"].resize(
                (tw, th), Image.NEAREST
            )
            src_w, src_h = sw, sh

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
        if is_badge:
            # Semua badge berbagi DASAR yang sama (badge_bottom), supaya
            # badge pendek & tinggi tidak saling meleset seperti r14 awal
            # (LORD/DUKE/KING th=11 dasar 19 vs YOUTUBER th=7 dasar 19+).
            lb = lift if lift_badge is None else lift_badge
            y = badge_bottom - th
        else:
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
    ap.add_argument("--lift-badge", type=float, default=None,
                    help="lift khusus prefix rank (badge). Default ikut --lift.")
    ap.add_argument("--badge-max-h", type=int, default=10,
                    help="tinggi maksimum prefix rank dalam sel (default 10 px).")
    ap.add_argument("--lift-all", action="store_true",
                    help="kenakan lift ke SEMUA glyph, termasuk badge rank/prefix "
                         "lebar. Tanpa ini hanya glyph persegi (ikon/emoji) yang naik.")
    a = ap.parse_args()

    per_page = load_java_glyphs(a.java)
    pages = {
        f"font/glyph_{pg:02X}.png": place(
            v, CELL, a.lift, a.lift_all, a.lift_badge, a.badge_max_h
        )
        for pg, v in per_page.items()
    }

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
