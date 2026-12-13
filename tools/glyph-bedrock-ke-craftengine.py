#!/usr/bin/env python3
"""Pecah halaman glyph pack Bedrock lama jadi config `images:` CraftEngine.

## Kenapa perlu dipecah

Pack Bedrock lama menyimpan ikon sebagai halaman atlas:

    font/glyph_E3.png   512x512, grid 16x16 sel @ 32px
    -> satu halaman = 256 codepoint (U+E300..U+E3FF)

CraftEngine TIDAK menyalin folder `font/` ke pack Bedrock-nya. Yang dia
kenal adalah config `images:` di pack resources:

    images:
      ikon:
        file: glyph/iku.png          # -> assets/<ns>/textures/glyph/iku.png
        font: minecraft:default
        height: 32
        ascent: 0
        chars:
          - '\\ue300'

Lalu `BedrockFontGenerator` menerjemahkan `images:` itu jadi halaman glyph
Bedrock mode native. Jadi ini jalur resmi, bukan tempelan.

## Pemakaian

    python3 tools/glyph-bedrock-ke-craftengine.py \
        deliverables/bedrock-full/PremiumSetup-Bedrock-GUI.mcpack \
        --ke /path/plugins/CraftEngine/resources/glyph-pribadi

Hasil: satu file yml + PNG per ikon.
"""
from __future__ import annotations

import argparse
import os
import struct
import sys
import zipfile
import zlib

SEL = 32          # ukuran sel glyph (diverifikasi: 151/256 sel terisi @32px)
GRID = 16         # 16x16 sel per halaman 512px


def png_ke_rgba(raw):
    """Dekode PNG RGBA/RGB 8-bit (cukup untuk pack ini)."""
    w, h = struct.unpack('>II', raw[16:24])
    depth, ctype = raw[24], raw[25]
    if depth != 8:
        raise ValueError(f'kedalaman {depth} tidak didukung')
    ch = {2: 3, 6: 4}.get(ctype)
    if ch is None:
        raise ValueError(f'warna tipe {ctype} tidak didukung')
    j = raw.index(b'IDAT')
    ln = struct.unpack('>I', raw[j - 4:j])[0]
    data = zlib.decompress(raw[j + 4:j + 4 + ln])
    stride = w * ch + 1
    out = bytearray(w * h * 4)
    prev = bytearray(w * ch)
    pos = 0
    for y in range(h):
        f = data[y * stride]
        line = bytearray(data[y * stride + 1:(y + 1) * stride])
        if f == 1:
            for i in range(ch, len(line)):
                line[i] = (line[i] + line[i - ch]) & 0xFF
        elif f == 2:
            for i in range(len(line)):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif f == 3:
            for i in range(len(line)):
                a = line[i - ch] if i >= ch else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif f == 4:
            for i in range(len(line)):
                a = line[i - ch] if i >= ch else 0
                b = prev[i]
                c = prev[i - ch] if i >= ch else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        prev = line
        for x in range(w):
            s = x * ch
            d = (y * w + x) * 4
            out[d] = line[s]
            out[d + 1] = line[s + 1] if ch > 2 else line[s]
            out[d + 2] = line[s + 2] if ch > 2 else line[s]
            out[d + 3] = line[s + 3] if ch == 4 else 255
    return w, h, out


def _chunk(tag, data):
    c = struct.pack('>I', len(data)) + tag + data
    return c + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF)


def tulis_png(path, w, h, rgba):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += rgba[y * w * 4:(y + 1) * w * 4]
    png = (b'\x89PNG\r\n\x1a\n'
           + _chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
           + _chunk(b'IDAT', zlib.compress(bytes(raw), 9))
           + _chunk(b'IEND', b''))
    with open(path, 'wb') as f:
        f.write(png)


def sel_kosong(rgba, W, cx, cy):
    for y in range(cy * SEL, cy * SEL + SEL):
        for x in range(cx * SEL, cx * SEL + SEL):
            if rgba[(y * W + x) * 4 + 3] > 8:
                return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('sumber')
    ap.add_argument('--ke', required=True)
    ap.add_argument('--font', default='minecraft:default')
    ap.add_argument('--kering', action='store_true')
    args = ap.parse_args()

    if not os.path.isfile(args.sumber):
        sys.exit(f'Tidak ada: {args.sumber}')
    z = zipfile.ZipFile(args.sumber)
    halaman = sorted(n for n in z.namelist()
                     if n.startswith('font/glyph_') and n.endswith('.png'))
    if not halaman:
        sys.exit('Tidak ada font/glyph_*.png di paket')

    entries = []
    total = 0
    for nama in halaman:
        kode = os.path.basename(nama)[len('glyph_'):-4]
        try:
            page = int(kode, 16)
        except ValueError:
            print(f'  lewati {nama} (nama halaman bukan hex)')
            continue
        W, H, rgba = png_ke_rgba(z.read(nama))
        if W != SEL * GRID or H != SEL * GRID:
            print(f'  {nama}: {W}x{H} bukan {SEL * GRID}, dilewati')
            continue
        n_isi = 0
        for cy in range(GRID):
            for cx in range(GRID):
                if sel_kosong(rgba, W, cx, cy):
                    continue
                cp = page * 256 + cy * GRID + cx
                px = bytearray(SEL * SEL * 4)
                for y in range(SEL):
                    src = ((cy * SEL + y) * W + cx * SEL) * 4
                    dst = y * SEL * 4
                    px[dst:dst + SEL * 4] = rgba[src:src + SEL * 4]
                base = f'assets/glyph/textures/glyph/glyph{cp:04x}.png'
                entries.append((cp, base, SEL, SEL, px))
                n_isi += 1
        total += n_isi
        print(f'  {nama}: halaman 0x{page:02X} -> {n_isi} ikon')

    if not entries:
        sys.exit('Tidak ada ikon yang bisa diambil')

    print(f'\ntotal ikon: {total}')
    if args.kering:
        print('(--kering: tidak menulis)')
        return

    # Struktur pack CE: config di configuration/, aset di resourcepack/assets/
    ns = 'glyph'
    dir_yml = os.path.join(args.ke, 'configuration')
    dir_tex = os.path.join(args.ke, 'resourcepack', 'assets', ns, 'textures', 'glyph')
    os.makedirs(dir_yml, exist_ok=True)
    os.makedirs(dir_tex, exist_ok=True)

    for cp, base, w, h, px in entries:
        tulis_png(os.path.join(dir_tex, f'glyph{cp:04x}.png'), w, h, px)

    yml = ['# Ikon dari pack Bedrock lama, dipecah per glyph.',
           '# Dibuat oleh tools/glyph-bedrock-ke-craftengine.py',
           'images:']
    for cp, base, w, h, px in entries:
        # Kunci WAJIB punya namespace: <ns>:<id>
        yml.append(f'  {ns}:glyph_{cp:04x}:')
        yml.append(f'    file: {ns}:glyph/glyph{cp:04x}.png')
        yml.append(f'    font: minecraft:default')
        yml.append(f'    height: {h}')
        yml.append('    ascent: 0')
        yml.append('    chars:')
        yml.append(f"      - '\\u{cp:04x}'")

    pack_yml = os.path.join(args.ke, 'pack.yml')
    if not os.path.isfile(pack_yml):
        with open(pack_yml, 'w') as f:
            f.write(f'namespace: {ns}\n')
    out = os.path.join(dir_yml, 'glyph.yml')
    with open(out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(yml) + '\n')
    print(f'\n[OK] {total} PNG di {dir_tex}')
    print(f'[OK] {out}')
    print(f'[OK] {pack_yml} (namespace: {ns})')


if __name__ == '__main__':
    main()
