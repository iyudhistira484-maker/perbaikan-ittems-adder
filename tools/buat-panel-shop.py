#!/usr/bin/env python3
"""Panel shop furniture: gambar panel 176 x (H) + daftarkan glyph-nya.

## Kenapa 176 px bukan 176+?

Chest GUI Java selebar **176 px** (9 slot x 18 px + 2 x 7 px tepi).
Panel apa pun yang lebih lebar akan melebar keluar layar.

## Kenapa hanya 7 kolom terlihat di panel bawaan?

Panel `shop/decoration.png` (176x133) punya kotak slot di x = 26, 44, ...
sementara grid chest vanilla di x = 25, 43, ... Jadi cuma 7 kolom yang
benar-benar tertutup panel; 2 kolom pinggir tetap memakai latar vanilla.

Karena itu skrip ini **menggambar panelnya sendiri**: 9 kolom x N baris,
posisi kotak persis grid chest (x = 7 + 18k, lebar 18).

## Tinggi

    tinggi_panel = jumlah_baris * 18 + 28

    3 baris ->  82 px  (27 slot)   menu kategori
    6 baris -> 136 px  (54 slot)   menu utama

## Glyph

Panel ditempel ke judul menu lewat glyph di font/default.json. Skrip ini
mendaftarkannya ke char/panel.png memakai codepoint PUA, lalu menulis
file .menu_title yang siap ditempel ke yml DeluxeMenus.
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import zlib

CODEPOINT = 0xE0F0          # PUA, dipakai utk panel shop furniture
WARNA_TEPI = (58, 58, 58)
WARNA_TEBAL = (24, 24, 24)
WARNA_KOTAK = (63, 63, 63)
WARNA_KOTAK_TEPI = (33, 33, 33)

W = 176
KIRI = 7                    # tepi kiri grid chest


# ------------------------------------------------------------------ PNG tulis
def _png(w, h, piksel):
    """piksel: bytearray RGB per baris, sudah difilter 0."""
    def chunk(tag, data):
        c = tag + data
        return (struct.pack('>I', len(data)) + c
                + struct.pack('>I', zlib.crc32(c) & 0xFFFFFFFF))
    raw = b''.join(b'\x00' + bytes(piksel[y]) for y in range(h))
    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9))
            + chunk(b'IEND', b''))


def gambar_panel(baris, judul_kosong=True):
    """Gambar panel chest: bingkai + kotak slot 9 x baris."""
    h = baris * 18 + 28
    px = [bytearray(W * 3) for _ in range(h)]

    def setp(x, y, c):
        if 0 <= x < W and 0 <= y < h:
            px[y][x * 3:x * 3 + 3] = bytes(c)

    # latar penuh
    for y in range(h):
        for x in range(W):
            setp(x, y, WARNA_TEPI)

    # bingkai luar 2 px
    for y in range(h):
        for x in range(W):
            if x < 2 or x >= W - 2 or y < 2 or y >= h - 2:
                setp(x, y, WARNA_TEBAL)

    # area judul: garis pemisah di bawah judul (y=16..17)
    for y in (16, 17):
        for x in range(2, W - 2):
            setp(x, y, WARNA_TEBAL)

    # kotak slot: PERSIS grid chest (x = 7 + 18k, y = 18 + 18r)
    for r in range(baris):
        for k in range(9):
            x0 = KIRI + k * 18
            y0 = 18 + r * 18
            # tepi kotak 1 px lebih gelap, isi kotak
            for yy in range(y0, y0 + 18):
                for xx in range(x0, x0 + 18):
                    tepi = (xx == x0 or xx == x0 + 17
                            or yy == y0 or yy == y0 + 17)
                    setp(xx, yy, WARNA_KOTAK_TEPI if tepi else WARNA_KOTAK)

    return _png(W, h, px), h


# ------------------------------------------------------------------ font json
def daftarkan_glyph(font_path, codepoint, height, ascent):
    """Tambahkan provider bitmap untuk char/panel.png."""
    if os.path.isfile(font_path):
        data = json.load(open(font_path))
    else:
        data = {"providers": []}
    provs = data.setdefault('providers', [])
    for p in provs:
        ch = p.get('chars')
        if ch and any(c == chr(codepoint) for row in ch for c in row):
            p.update({'file': 'minecraft:char/panel.png', 'height': height,
                      'ascent': ascent, 'type': 'bitmap'})
            return data, False
    provs.append({
        'file': 'minecraft:char/panel.png',
        'chars': [[chr(codepoint)]],
        'height': height,
        'ascent': ascent,
        'type': 'bitmap',
    })
    return data, True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='panel')
    ap.add_argument('--codepoint', type=lambda s: int(s, 0),
                    default=CODEPOINT)
    args = ap.parse_args()

    os.makedirs(os.path.join(args.out, 'char'), exist_ok=True)
    os.makedirs(os.path.join(args.out, 'font'), exist_ok=True)
    laporan = []

    for baris in (3, 6):
        png, h = gambar_panel(baris)
        path = os.path.join(args.out, 'char', f'panel_{baris}.png')
        with open(path, 'wb') as f:
            f.write(png)
        laporan.append((baris, h, path))

    # font default.json: dua provider, codepoint berurutan
    provs = []
    for i, (baris, h, _) in enumerate(laporan):
        cp = args.codepoint + i
        provs.append({
            'file': 'minecraft:char/panel_v.png',
            'chars': [[chr(cp)]],
            'height': h,
            'ascent': 0,
            'type': 'bitmap',
        })

    # gabung semua panel jadi satu lembar vertikal (lebar 176)
    total_h = sum(h for _, h, _ in laporan)
    px = [bytearray(W * 3) for _ in range(total_h)]
    y_off = 0
    for baris, h, path in laporan:
        import zlib as _z
        # baca balik: kita tahu isinya, gambar ulang
        png, _ = gambar_panel(baris)
        # decode ringkas (hanya data mentah dari PNG buatan sendiri)
        i = png.index(b'IDAT')
        ln = struct.unpack('>I', png[i - 4:i])[0]
        raw = _z.decompress(png[i + 4:i + 4 + ln])
        stride = W * 3 + 1
        for y in range(h):
            baris_px = raw[y * stride + 1:(y + 1) * stride]
            px[y_off + y][:] = baris_px
        y_off += h

    with open(os.path.join(args.out, 'char', 'panel.png'), 'wb') as f:
        f.write(_png(W, total_h, px))

    with open(os.path.join(args.out, 'font', 'default.json'), 'w') as f:
        json.dump({'providers': provs}, f, indent=2)

    for i, (baris, h, _) in enumerate(laporan):
        cp = args.codepoint + i
        print(f'  {baris} baris ({baris * 9} slot): panel {W}x{h}  '
              f'glyph U+{cp:04X}')

    # contoh judul
    contoh = (chr(args.codepoint) * 8) + chr(args.codepoint)
    with open(os.path.join(args.out, 'CONTOH-judul.txt'), 'w',
              encoding='utf-8') as f:
        f.write('Tempel ke menu_title (harus karakter pertama):\n')
        f.write(repr(contoh) + '\n')
        f.write(contoh + '\n')
    print(f'\n[OK] {args.out}/char/panel.png + {args.out}/font/default.json')


if __name__ == '__main__':
    main()
