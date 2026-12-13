#!/usr/bin/env python3
"""Generator menu shop furniture DeluxeMenus untuk CraftEngine.

Baca configuration/items/*.yml hasil konversi, lalu tulis menu
furniture_shop*.yml ke folder tujuan.

Kunci format (diverifikasi dari sumber, bukan tebakan):
  - item CraftEngine : material: 'craftengine-<namespace>:<id>'
    (SalyyS1/DeluxeMenus Custom-Item-Hooks.md, build utk Paper 1.21.11)
  - NBT TIDAK dipakai : tidak didukung DeluxeMenus di 1.21.4+
  - ambil uang       : [takemoney] <jumlah>        (ActionType.TAKE_MONEY, Vault)
  - cek saldo        : requirement type: has money
"""
import glob
import os
import re as _re
import sys

import yaml

# ---------------------------------------------------------------- harga
# Harga dasar per kategori. Furniture mahal = lebih banyak bahan.
HARGA = {
    'kursi': 2500,
    'meja': 6000,
    'lampu': 4500,
    'penyimpanan': 9000,
    'dapur': 7500,
    'hiburan': 8000,
    'dekorasi': 3000,
}

# item khusus yang lebih mahal
HARGA_KHUSUS = {
    'dark_throne': 45000,
    'vending_machine': 25000,
    'small_fountain': 30000,
    'computer_desk': 18000,
    'tv': 15000,
    'monitor': 12000,
    'coffee_machine': 12000,
    'old_clock': 14000,
}

KATEGORI = [
    ('kursi', 'Kursi & Sofa', 'OAK_STAIRS'),
    ('meja', 'Meja', 'OAK_FENCE'),
    ('lampu', 'Lampu', 'LANTERN'),
    ('penyimpanan', 'Penyimpanan', 'CHEST'),
    ('dapur', 'Dapur', 'CAULDRON'),
    ('hiburan', 'Hiburan', 'JUKEBOX'),
    ('dekorasi', 'Dekorasi', 'PAINTING'),
]

PER_HALAMAN = 28          # 4 baris x 7 kolom (slot 10..43)
SLOT_MULAI = 10

# Glyph panel (didaftarkan tools/buat-panel-shop.py). Huruf pertama judul
# menentukan panel mana yang tampil. WAJIB karakter pertama.
PANEL_6 = '\ue0f1'        # panel 176x136 (54 slot) - menu utama
PANEL_3 = '\ue0f0'        # panel 176x82  (27 slot) - menu kategori


def klasifikasi(iid, entri):
    """Tentukan kategori satu item."""
    nm = iid.split(':', 1)[1]
    fu = entri['behavior']['furniture']
    hb = fu['variants']['ground']['hitboxes'][0]
    if hb.get('seats'):
        return 'kursi'
    if fu.get('behaviors'):
        return 'lampu'
    if any(k in nm for k in ('chest', 'fridge', 'vending', 'fountain')):
        return 'penyimpanan'
    if any(k in nm for k in ('table', 'desk')):
        return 'meja'
    if any(k in nm for k in ('coffee', 'hotdog', 'campfire')):
        return 'dapur'
    if any(k in nm for k in ('tv', 'monitor', 'computer', 'throne',
                             'clock', 'painting', 'chandelier')):
        return 'hiburan'
    return 'dekorasi'


def harga_item(iid, kat):
    nm = iid.split(':', 1)[1]
    for kunci, harga in HARGA_KHUSUS.items():
        if nm.startswith(kunci) or nm == kunci:
            return harga
    return HARGA[kat]


_WARNA = _re.compile(r'&[0-9a-fk-or]', _re.I)


def nama_rapi(entri):
    """Buang tag MiniMessage dan kode warna &x dari nama ItemsAdder."""
    raw = (entri.get('data') or {}).get('item_name', '')
    raw = raw.replace('<!i>', '')
    raw = _WARNA.sub('', raw).strip()
    return raw or 'Furniture'


SEMUA = {}


def buat_halaman(daftar, kategori, judul, ikon, halaman_ke, total_halaman,
                 berkas_kembali):
    """Satu file menu = satu halaman kategori."""
    items = {}

    # --- tombol kembali / navigasi ---
    items['kembali'] = {
        'material': 'ARROW',
        'slot': 49,
        'display_name': '&e&lKembali',
        'lore': ['&7Ke daftar kategori'],
        'left_click_commands': [
            '[openmenu] furniture_shop',
            '[sound] BLOCK_NOTE_BLOCK_BIT;1;1.2',
        ],
    }
    items['tutup'] = {
        'material': 'BARRIER',
        'slot': 45,
        'display_name': '&c&lTutup',
        'left_click_commands': ['[close]'],
    }

    if halaman_ke > 0:
        items['sebelumnya'] = {
            'material': 'SPECTRAL_ARROW',
            'slot': 48,
            'display_name': '&e&l« Halaman sebelumnya',
            'left_click_commands': [
                f'[openmenu] {berkas_kembali}_{halaman_ke}'],
        }
    if halaman_ke + 1 < total_halaman:
        items['berikutnya'] = {
            'material': 'SPECTRAL_ARROW',
            'slot': 50,
            'display_name': '&e&lHalaman berikutnya »',
            'left_click_commands': [
                f'[openmenu] {berkas_kembali}_{halaman_ke + 2}'],
        }

    # --- isi: item furniture ---
    for n, iid in enumerate(daftar):
        entri = SEMUA[iid]
        harga = harga_item(iid, kategori)
        slot = SLOT_MULAI + n + (n // 7) * 2      # sisip baris kosong
        items[f'item_{n}'] = {
            'material': f'craftengine-{iid}',
            'slot': slot,
            'display_name': f'&f{nama_rapi(entri)}',
            'lore': [
                '',
                f'&7Harga : &a{harga:,}'.replace(',', '.') + ' &2coins',
                '',
                '&eKlik kiri &7untuk membeli',
            ],
            'left_click_requirement': {
                'requirements': {
                    'punya_uang': {
                        'type': 'has money',
                        'amount': harga,
                    },
                },
                'deny_commands': [
                    '[message] &cUangmu tidak cukup. Butuh &e'
                    + f'{harga:,}'.replace(',', '.') + ' &ccoins.',
                    '[sound] ENTITY_VILLAGER_NO;1;1',
                ],
            },
            'left_click_commands': [
                f'[takemoney] {harga}',
                f'[console] ce item get {iid} 1 %player_name%',
                '[message] &aBerhasil membeli &f' + nama_rapi(entri) + '&a!',
                '[sound] ENTITY_PLAYER_LEVELUP;0.6;1.6',
            ],
        }

    judul_hal = judul
    if total_halaman > 1:
        judul_hal += f' &8({halaman_ke + 1}/{total_halaman})'

    return {
        'menu_title': PANEL_6 + f'&8&l▸ &6&lSHOP FURNITURE &8| &f{judul_hal}',
        'open_command': [],
        'size': 54,
        'update_interval': 20,
        'items': items,
    }


def buat_menu_utama(kategori_ada):
    items = {}
    slot = 20
    for kat, judul, ikon in KATEGORI:
        if kat not in kategori_ada:
            continue
        jml = kategori_ada[kat]
        items[f'kat_{kat}'] = {
            'material': ikon,
            'slot': slot,
            'display_name': f'&6&l{judul}',
            'lore': [
                '',
                f'&7Tersedia &f{jml} &7item',
                '',
                '&eKlik kiri &7untuk membuka',
            ],
            'left_click_commands': [
                f'[openmenu] {kat}_1' if jml > PER_HALAMAN else
                f'[openmenu] {kat}_1',
                '[sound] UI_BUTTON_CLICK;1;1',
            ],
        }
        items[f'kat_{kat}']['left_click_commands'] = [
            f'[openmenu] {kat}_1',
            '[sound] UI_BUTTON_CLICK;1;1',
        ]
        slot += 1
        if slot == 25:
            slot = 29

    items['tutup'] = {
        'material': 'BARRIER',
        'slot': 49,
        'display_name': '&c&lTutup',
        'left_click_commands': ['[close]'],
    }
    items['info'] = {
        'material': 'BOOK',
        'slot': 4,
        'display_name': '&e&lInfo',
        'lore': [
            '',
            '&7Beli furniture di sini.',
            '&7Item langsung masuk inventory.',
            '',
            '&7Harga dalam &acoin &7(economy Vault).',
        ],
    }
    return {
        'menu_title': PANEL_6 + '&8&l▸ &6&lSHOP FURNITURE',
        'open_command': ['furnitureshop', 'fshop', 'shopfurniture'],
        'open_commands': [
            '[sound] BLOCK_CHEST_OPEN;0.6;1.2',
        ],
        'size': 54,
        'update_interval': 20,
        'items': items,
    }


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else '.'
    out = sys.argv[2] if len(sys.argv) > 2 else 'deliverables/menus'

    entri = {}
    for f in glob.glob(os.path.join(src, 'configuration', 'items', '*.yml')):
        with open(f) as fh:
            entri.update(yaml.safe_load(fh)['items'])
    if not entri:
        raise SystemExit(f'Tidak ada item di {src}/configuration/items/')

    global SEMUA
    SEMUA = entri

    per_kat = {k: [] for k, _, _ in KATEGORI}
    for iid in sorted(entri):
        per_kat[klasifikasi(iid, entri[iid])].append(iid)

    os.makedirs(out, exist_ok=True)
    jumlah_ada = {}
    total_menu = 0

    for kat, judul, ikon in KATEGORI:
        daftar = per_kat[kat]
        if not daftar:
            continue
        jumlah_ada[kat] = len(daftar)
        halaman = [daftar[i:i + PER_HALAMAN]
                   for i in range(0, len(daftar), PER_HALAMAN)]
        for h, isi in enumerate(halaman):
            menu = buat_halaman(isi, kat, judul, ikon, h, len(halaman), kat)
            path = os.path.join(out, f'{kat}_{h + 1}.yml')
            with open(path, 'w') as fh:
                fh.write('# dibuat otomatis oleh '
                         'tools/buat-menu-shop.py\n')
                yaml.safe_dump(menu, fh, sort_keys=False,
                               allow_unicode=True, width=1000)
            total_menu += 1

    menu_utama = buat_menu_utama(jumlah_ada)
    with open(os.path.join(out, 'furniture_shop.yml'), 'w') as fh:
        fh.write('# dibuat otomatis oleh tools/buat-menu-shop.py\n')
        yaml.safe_dump(menu_utama, fh, sort_keys=False,
                       allow_unicode=True, width=1000)
    total_menu += 1

    print(f'[OK] {total_menu} file menu -> {out}')
    for kat, n in jumlah_ada.items():
        hal = (n + PER_HALAMAN - 1) // PER_HALAMAN
        print(f'     {kat:14s} {n:3d} item  ({hal} halaman)')
    print(f'     total item: {sum(jumlah_ada.values())}')


if __name__ == '__main__':
    main()
