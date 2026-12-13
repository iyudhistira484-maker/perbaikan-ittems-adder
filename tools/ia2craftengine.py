#!/usr/bin/env python3
"""
Konversi pack furniture ItemsAdder -> CraftEngine (gratis, support Bedrock
lewat ekstensi Geyser resmi).

Input : ZIP pack ItemsAdder (struktur contents/<ns>/resourcepack/assets/<ns>/)
Output: folder siap taruh di plugins/CraftEngine/resources/

Cara pakai:
    python3 tools/ia2craftengine.py 1-KLIK-furniture.zip -o ce-pack/

Hasil:
    ce-pack/
      pack.yml
      assets/<ns>/models/item/*.json     <- model dipindah ke namespace biasa
      assets/<ns>/textures/item/*.png
      configuration/items/*.yml          <- definisi item + behaviour furniture
"""
import argparse
import json
import os
import re
import shutil
import zipfile


def parse_items(yml_text, ns):
    """Ambil item + model_path + material + display_name + furniture_sit."""
    hasil = []
    cur = None
    buf = {}
    in_items = False
    for line in yml_text.splitlines():
        if re.match(r'^items:\s*$', line):
            in_items = True
            continue
        if not in_items:
            continue
        if line and not line.startswith(' '):
            in_items = False
            continue
        m = re.match(r'^  ([A-Za-z0-9_]+):\s*$', line)
        if m:
            if cur:
                hasil.append((cur, buf))
            cur, buf = m.group(1), {}
            continue
        if cur:
            mm = re.match(r'^\s+(model_path|material|display_name|item_name):\s*(.+?)\s*$', line)
            if mm:
                buf[mm.group(1)] = mm.group(2).strip('"\'')
            if re.match(r'^\s+furniture_sit:\s*$', line):
                buf['_sit'] = True
            sh = re.match(r'^\s+sit_height:\s*([\d.]+)', line)
            if sh:
                buf['sit_height'] = sh.group(1)
    if cur:
        hasil.append((cur, buf))
    return [(i, d) for i, d in hasil if d.get('model_path')]


def parse_dictionary(zip_file, names):
    """display-name-x: "White Bar Chair" -> {name-nya -> teks}."""
    kamus = {}
    for p in names:
        if '/dictionaries/' not in p or not p.endswith(('.yml', '.yaml')):
            continue
        for line in zip_file.read(p).decode('utf8', 'replace').splitlines():
            m = re.match(r'^\s{2}([\w.\-]+):\s*(.+?)\s*$', line)
            if m:
                kunci, teks = m.group(1), m.group(2).strip('"\'')
                kamus.setdefault(kunci, teks)
    return kamus


def build(zip_path, out_dir):
    z = zipfile.ZipFile(zip_path)
    names = z.namelist()

    # namespace tiap folder
    nsmap = {}
    for p in names:
        if p.endswith(('.yml', '.yaml')) and p.startswith('contents/'):
            folder = p.split('/')[1]
            t = z.read(p).decode('utf8', 'replace')
            m = re.search(r'namespace:\s*["\']?([\w.\-]+)', t)
            if m:
                nsmap[folder] = m.group(1)

    kamus = parse_dictionary(z, names)
    geometri = {}
    geometri_lebar = {}
    os.makedirs(os.path.join(out_dir, 'configuration', 'items'), exist_ok=True)
    os.makedirs(os.path.join(out_dir, 'resourcepack', 'assets'), exist_ok=True)

    total = 0
    laporan = []

    for folder, ns in sorted(nsmap.items()):
        root = None
        for cand in (f'contents/{folder}/resourcepack/assets/{ns}/',
                     f'contents/{folder}/resource_pack/assets/{ns}/'):
            if any(x.startswith(cand) for x in names):
                root = cand
                break
        if not root:
            continue

        dst_models = os.path.join(out_dir, 'resourcepack', 'assets', ns, 'models', 'item')
        dst_tex = os.path.join(out_dir, 'resourcepack', 'assets', ns, 'textures', 'item')
        os.makedirs(dst_models, exist_ok=True)
        os.makedirs(dst_tex, exist_ok=True)

        # salin model + tekstur, dan tulis ulang referensi tekstur
        model_files = {p: p[len(root) + len('models/'):-5]
                       for p in names
                       if p.startswith(root + 'models/') and p.endswith('.json')}

        for src, rel in model_files.items():
            data = json.loads(z.read(src))
            if not data.get('elements'):
                continue  # model flat (painting / fabric) dilewati

            # pindahkan referensi namespace sendiri -> assets/<ns>/textures/item/
            texmap = {}
            for key, val in list((data.get('textures') or {}).items()):
                if not isinstance(val, str) or val.startswith('#'):
                    continue
                if val.startswith(ns + ':'):
                    texmap[key] = f'{ns}:item/' + val.split(':', 1)[1]
                # vanila (tanpa ':') dibiarkan apa adanya
            data['textures'] = {k: texmap.get(k, v) for k, v in (data.get('textures') or {}).items()}

            nama_model = rel.replace('/', '_')

            # Ikon GUI: pastikan transform "gui" ada, kalau tidak client
            # memakai default yang bisa membuat ikon melar/terlalu besar.
            disp = data.setdefault('display', {})
            if 'gui' not in disp:
                disp['gui'] = {"rotation": [30, 225, 0],
                               "translation": [0, 0, 0],
                               "scale": [0.625, 0.625, 0.625]}
            # Model ber-elemen 3D lebih enak dilihat dengan gui_light front.
            data.setdefault('gui_light', 'front')

            # JANGAN ubah geometri model dan JANGAN buang blok "display".
            # - Di GUI inventory, client memakai display.gui -> itu yang
            #   menggambar ikon. Dibuang = ikon rusak.
            # - Geometri digeser = ikon bergeser dari desain aslinya.
            # Posisi di dunia dikoreksi lewat "translation" per item
            # (lihat perhitungan di bawah), bukan dengan menggeser model.

            with open(os.path.join(dst_models, nama_model + '.json'), 'w') as f:
                json.dump(data, f, indent=2)

            # salin tekstur yang dirujuk
            for key, val in (data.get('textures') or {}).items():
                if not isinstance(val, str) or not val.startswith(ns + ':item/'):
                    continue
                asli = val[len(ns + ':item/'):]
                cand = f'{root}textures/{asli}.png'
                if cand in names:
                    tujuan = os.path.join(dst_tex, asli + '.png')
                    os.makedirs(os.path.dirname(tujuan), exist_ok=True)
                    with open(tujuan, 'wb') as f:
                        f.write(z.read(cand))

            el2 = data.get('elements') or []
            if el2:
                ymin_m = min(e['from'][1] for e in el2)
                ymax_m = max(e['to'][1] for e in el2)
                geometri[(ns, nama_model)] = (ymin_m / 16, ymax_m / 16)
                geometri_lebar[(ns, nama_model)] = (
                    (max(e['to'][0] for e in el2) - min(e['from'][0] for e in el2)) / 16,
                    (max(e['to'][2] for e in el2) - min(e['from'][2] for e in el2)) / 16)
            laporan.append((ns, rel, nama_model))

        # tulis yml per namespace
        items_all = []
        for p in names:
            if not p.startswith(f'contents/{folder}/') or not p.endswith(('.yml', '.yaml')):
                continue
            items_all += parse_items(z.read(p).decode('utf8', 'replace'), ns)

        satuan = []
        for item_id, d in items_all:
            mp = d['model_path']
            nama_model = mp.replace('/', '_')
            if not any(l[1] == mp for l in laporan if l[0] == ns):
                continue
            mat = (d.get('material') or 'PAPER').lower()

            # Posisi vertical di dunia = 0.5 + ymin model.
            # Item model digambar TERPUSAT di titik entity (-0.5..+0.5), jadi
            # model yang kakinya di Y=0 perlu digeser +0.5 agar menapak di
            # lantai. Model dengan geometri negatif (dark_throne Ymin -0.56)
            # butuh geser lebih besar.
            ymin_m, h_model = geometri.get((ns, nama_model), (0.0, None))
            geser = round(0.5 - ymin_m, 3)

            # sit_height IA = tinggi permukaan dudukan dari lantai blok.
            # Kalibrasi: contoh resmi CraftEngine (wooden_chair.yml) memakai
            # seat 0 untuk kursi standar. Kursi kayu IA = 0.45.
            # Jadi offset = 0.45. Ketinggian lain digeser sebesar selisihnya,
            # supaya pemain duduk PAS di permukaan dudukannya.
            try:
                mentah = float(d.get('sit_height', 0.45))
            except ValueError:
                mentah = 0.45
            tinggi = round(mentah - 0.45, 2)
            # jangan sampai duduknya di atas sandaran
            if h_model and ymin_m is not None:
                total_h = h_model - ymin_m
                if tinggi > total_h - 0.5:
                    tinggi = round(max(-0.1, total_h - 0.5), 2)
            tinggi = max(-0.1, tinggi)
            # Hitbox harus mencakup model. Kalau terlalu kecil, item
            # "nyangkut" di dalam tanah dan susah diklik.
            lebar_m = geometri_lebar.get((ns, nama_model), (1.0, 1.0))
            skala_hb = round(max(lebar_m) / 1.0, 2)
            skala_hb = max(0.5, min(2.5, skala_hb))
            hitbox = [
                "              - position: 0,0,0",
                "                type: shulker",
                f"                scale: {skala_hb}",
                "                blocks_building: true",
                "                interactive: true",
                "                interaction_entity: true",
            ]
            if d.get('_sit'):
                hitbox.append(f"                seats:")
                hitbox.append(f"                  - 0,{tinggi},0")
            # nama tampilan: resolve lewat dictionary ItemsAdder
            nama_tampil = None
            for kunci in ('display_name', 'item_name'):
                mentah = d.get(kunci)
                if not mentah:
                    continue
                nama_tampil = kamus.get(mentah, mentah)
                if nama_tampil.startswith('display-name-'):
                    nama_tampil = nama_tampil[len('display-name-'):].replace('_', ' ').title()
                break
            baris = [
                f"  {ns}:{item_id}:",
                f"    material: {mat}",
            ]
            if nama_tampil:
                baris.append(f'    data:')
                baris.append(f'      item_name: "<!i>{nama_tampil}"')
            baris += [
                f"    model: {ns}:item/{nama_model}",
                "    behavior:",
                "      type: furniture_item",
                "      rules:",
                "        ground:",
                "          rotation: four",
                "          alignment: center",
                "      furniture:",
                "        settings:",
                f"          item: {ns}:{item_id}",
                "        variants:",
                "          ground:",
                "            elements:",
                "              - type: item_display",
                f"                item: {ns}:{item_id}",
                "                display_transform: NONE",
                "                billboard: FIXED",
                f"                translation: 0,{geser},0",
                "            hitboxes:",
            ] + hitbox + [
                # WAJIB: tanpa loot, furniture yang dihancurkan TIDAK drop
                # apa pun -> item hilang permanen.
                # loot_table/self otomatis menjatuhkan item itu sendiri.
                "        loot:",
                "          template: default:loot_table/self",
            ]
            satuan.append('\n'.join(baris))
            total += 1

        if satuan:
            with open(os.path.join(out_dir, 'configuration', 'items', f'{ns}.yml'), 'w') as f:
                f.write("items:\n")
                f.write('\n'.join(satuan))
                f.write('\n')

    with open(os.path.join(out_dir, 'pack.yml'), 'w') as f:
        f.write('author: itemsadder-converter\n')
        f.write('version: 1.0\n')
        f.write('description: Furniture hasil konversi dari ItemsAdder\n')
        f.write('namespace: furniture\n')

    print(f"[OK] {total} item furniture -> {out_dir}")
    print(f"     model dikonversi: {len(laporan)}")
    return total


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('zip')
    ap.add_argument('-o', '--out', default='ce-pack')
    a = ap.parse_args()
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    build(a.zip, a.out)
