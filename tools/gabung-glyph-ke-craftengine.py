#!/usr/bin/env python3
"""Gabungkan glyph & UI dari pack Bedrock lama ke pack CraftEngine.

## Masalah yang diperbaiki

Setelah step `generate_bedrock_pack` diaktifkan, CraftEngine mengirim
pack Bedrock-nya sendiri. Pack itu MENGGANTIKAN pack Bedrock lain yang
dulu dipakai (mis. PremiumSetup-Bedrock-GUI.mcpack).

Akibatnya glyph yang dulu ada di pack lama -- ikon scoreboard, ikon NPC,
panel GUI -- hilang, karena CraftEngine tidak tahu soal file itu.

## Yang dilakukan

    pack-lama.mcpack  ->  <pack-ce>/textures/font/glyph_XX.png
                          <pack-ce>/ui/*.json   (opsional)

CraftEngine menyusun pack-nya dari folder resources, jadi file yang
ditaruh di situ akan ikut terkirim.

## Pemakaian

    python3 tools/gabung-glyph-ke-craftengine.py \
        deliverables/bedrock-full/PremiumSetup-Bedrock-GUI.mcpack \
        --ke /path/plugins/CraftEngine/resources/glyph-pribadi

Lalu `/ce reload all`.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import zipfile

# Di pack Bedrock, halaman glyph dibaca dari textures/font/glyph_XX.png
TUJUAN_GLYPH = 'textures/font'
TUJUAN_UI = 'ui'


def baca(z, nama):
    with z.open(nama) as f:
        return f.read()


def main():
    ap = argparse.ArgumentParser(
        description='Gabungkan glyph/UI pack Bedrock lama ke pack CE')
    ap.add_argument('sumber', help='file .mcpack / .zip pack Bedrock lama')
    ap.add_argument('--ke', required=True,
                    help='folder resources CE, mis. '
                         'plugins/CraftEngine/resources/glyph-pribadi')
    ap.add_argument('--ui', action='store_true',
                    help='ikut sertakan folder ui/*.json (menimpa UI CE)')
    ap.add_argument('--kering', action='store_true',
                    help='hanya tampilkan rencana, tidak menulis apa pun')
    args = ap.parse_args()

    if not os.path.isfile(args.sumber):
        sys.exit(f'Tidak ada: {args.sumber}')

    z = zipfile.ZipFile(args.sumber)
    glyph = [n for n in z.namelist()
             if n.startswith('font/') and n.lower().endswith('.png')]
    ui = [n for n in z.namelist()
          if n.startswith('ui/') and n.lower().endswith('.json')]

    if not glyph:
        sys.exit('Pack sumber tidak punya font/glyph_*.png')

    print(f'sumber : {args.sumber}')
    print(f'tujuan : {args.ke}')
    print(f'glyph  : {len(glyph)} file')
    for n in sorted(glyph):
        print(f'    {n}  ({z.getinfo(n).file_size} B)')
    if args.ui:
        print(f'ui     : {len(ui)} file')
        for n in sorted(ui):
            print(f'    {n}  ({z.getinfo(n).file_size} B)')
    else:
        print(f'ui     : dilewati ({len(ui)} file, pakai --ui untuk ikut)')

    if args.kering:
        print('\n(--kering: tidak ada yang ditulis)')
        return

    # pack.yml wajib ada supaya CraftEngine mengenali folder sebagai pack
    os.makedirs(args.ke, exist_ok=True)
    pack_yml = os.path.join(args.ke, 'pack.yml')
    if not os.path.isfile(pack_yml):
        with open(pack_yml, 'w') as f:
            f.write('enable: true\n')
        print(f'\n[+] {pack_yml}')

    dst_glyph = os.path.join(args.ke, TUJUAN_GLYPH)
    os.makedirs(dst_glyph, exist_ok=True)
    for n in glyph:
        out = os.path.join(dst_glyph, os.path.basename(n))
        with open(out, 'wb') as f:
            f.write(baca(z, n))
    print(f'\n[OK] {len(glyph)} glyph -> {dst_glyph}')

    if args.ui:
        dst_ui = os.path.join(args.ke, TUJUAN_UI)
        os.makedirs(dst_ui, exist_ok=True)
        for n in ui:
            out = os.path.join(dst_ui, os.path.basename(n))
            with open(out, 'wb') as f:
                f.write(baca(z, n))
        print(f'[OK] {len(ui)} ui -> {dst_ui}')

    print('\nLangkah berikut:')
    print('  /ce reload all')
    print('  pastikan log tidak ada error soal pack baru')
    print('  /stop lalu start (wajib untuk Bedrock)')


if __name__ == '__main__':
    main()
