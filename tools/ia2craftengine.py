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
import math
import argparse
import json
import os
import re
import shutil
import struct
import zipfile


# --------------------------------------------------------------- Bedrock
# Bedrock menolak display scale di luar [0, 4]. Yang diuji BUKAN scale
# mentah, tapi scale / geometryScale:
#
#   BedrockItemDisplayBlocks.displayTransforms:
#       new Vector3f(transform.scale()).div(geometryScale)  -> cek > 4
#
# geometryScale = BedrockElementGeometry.fittingScale(cubes) yang bekerja
# pada geometri Bedrock hasil convert(), bukan pada elemen Java mentah.
# Konversi membalik sumbu X (8 - to.x) dan menggeser Z (-8), dan elemen
# yang dirotasi bisa melebar melewati from..to. Jadi port-nya harus persis.
#
# Terverifikasi: dark_throne 4/0.63830 = 6.267 == angka di log CraftEngine.
_RAD = math.pi / 180
_MAXSZ, _MAXC, _MARGIN = 30.0, 22.0, 0.0001


def _konversi_kubus(elemen):
    """Ambil kubus model di ruang Java (from/to apa adanya, sudah diputar).

    CraftEngine memang menghitung AABB di atas geometri Bedrock, tapi dua
    pembalikan sumbu di sana saling meniadakan:

        convert():  origin.x = 8 - to.x ,  z = from.z - 8
        bounds():   point = (8 - point.x, y, point.z + 8)

    8 - (8 - x) = x  dan  (z - 8) + 8 = z  ->  kembali ke ruang Java.
    Jadi di sini JANGAN balik sumbu; cukup pakai from/to mentah.
    """
    keluar = []
    for e in elemen:
        if not e.get('faces'):
            continue
        fr = [float(v) for v in e['from']]
        to = [float(v) for v in e['to']]
        rot = e.get('rotation')
        if rot and rot.get('rescale'):
            # Java mengompensasi supaya kubus yang dirotasi tidak melebar.
            ang = float(rot.get('angle', 0) or 0) * _RAD
            axis = (rot.get('axis') or 'y').lower()
            org = [float(v) for v in rot.get('origin', [8, 8, 8])]
            ax = ang if axis == 'x' else 0.0
            ay = ang if axis == 'y' else 0.0
            az = ang if axis == 'z' else 0.0
            m = _rot_zyx(ax, ay, az)
            sc = [1.0 / max(abs(m[r][0]), abs(m[r][1]), abs(m[r][2]))
                  for r in range(3)]
            for i in range(3):
                fr[i] = (fr[i] - org[i]) * sc[i] + org[i]
                to[i] = (to[i] - org[i]) * sc[i] + org[i]
        size = [to[i] - fr[i] for i in range(3)]
        if size[0] < 0 or size[1] < 0 or size[2] < 0:
            continue  # kubus negatif dipecah jadi planes oleh CE
        pivot = [float(v) for v in rot['origin']] if rot and rot.get('origin') else None
        keluar.append((fr, size, pivot, rot, e))
    return keluar


def _rot_zyx(ax, ay, az):
    """joml Matrix3f.rotationZYX(z, y, x) -> baris-baris 3x3."""
    cz, sz = math.cos(az), math.sin(az)
    cy, sy = math.cos(ay), math.sin(ay)
    cx, sx = math.cos(ax), math.sin(ax)
    # rotationZYX = Rz * Ry * Rx
    return [
        [cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
        [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
        [-sy, cy * sx, cy * cx],
    ]


def _corner_bounds(kubus):
    """AABB model di ruang Java, setelah tiap elemen diputar di origin-nya.

    CATATAN PENTING: walaupun CraftEngine menghitung ini di atas geometri
    Bedrock hasil convert(), dua pembalikan di sana saling meniadakan:

        convert():  origin.x = 8 - to.x     z = from.z - 8
        bounds():   point = (8 - point.x, y, point.z + 8)

    8 - (8 - x) = x  dan  (z - 8) + 8 = z. Hasil akhirnya AABB ruang Java
    biasa. Jadi JANGAN terapkan pembalikan sumbu di sini.

    Rotasi memakai rotationZYX(az, ay, ax) dengan sudut apa adanya.

    Diverifikasi terhadap 3 model yang dilaporkan log CraftEngine:
        dark_throne 6.267 | starlight_chest 5.719 | vladimir_chest 4.363
    ketiganya cocok dalam 0.001.
    """
    mn = [float('inf')] * 3
    mx = [float('-inf')] * 3
    for (origin, size, pivot, rot, _e) in kubus:
        m = None
        if rot:
            ang = float(rot.get('angle', 0) or 0) * _RAD
            axis = (rot.get('axis') or 'y').lower()
            ax = ang if axis == 'x' else 0.0
            ay = ang if axis == 'y' else 0.0
            az = ang if axis == 'z' else 0.0
            m = _rot_zyx(ax, ay, az)
        for c in range(8):
            pt = [origin[i] + (size[i] if (c >> i) & 1 else 0.0) for i in range(3)]
            if m and pivot:
                d = [pt[i] - pivot[i] for i in range(3)]
                pt = [sum(m[r_][k] * d[k] for k in range(3)) + pivot[r_]
                      for r_ in range(3)]
            for i in range(3):
                mn[i] = min(mn[i], pt[i])
                mx[i] = max(mx[i], pt[i])
    return mn, mx


def _centered_scale(mn, mx):
    a, b = mn - 8.0, mx - 8.0
    s = 1.0
    if b - a > _MAXSZ - _MARGIN:
        s = (_MAXSZ - _MARGIN) / (b - a)
    if a < 0:
        s = min(s, (_MAXC - _MARGIN) / -a)
    if b > 0:
        s = min(s, (_MAXC - _MARGIN) / b)
    if a > 0:
        s = min(s, (7 - _MARGIN) / a)
    elif b < 0:
        s = min(s, (7 - _MARGIN) / -b)
    return s


def geometry_scale(elemen):
    """Port BedrockElementGeometry.fittingScale(cubes)."""
    kubus = _konversi_kubus(elemen)
    if not kubus:
        return 1.0
    mn, mx = _corner_bounds(kubus)
    horiz = min(_centered_scale(mn[0], mx[0]), _centered_scale(mn[2], mx[2]))
    return min(horiz, _centered_scale(mn[1], mx[1]))


# Batas keras Bedrock adalah 4. Jangan pakai 4.0 persis: geometryScale
# hasil port Python bisa meleset ~0.006% dari perhitungan Java (float32,
# urutan operasi), dan kalau scale diletakkan tepat di 4.0, error sekecil
# itu langsung membuat nilainya 4.00002 -> DITOLAK.
# Terbukti di starlight_chest: 4.000E+0 masih di-skip.
_BATAS_BEDROCK = 3.9


def batasi_scale_bedrock(data):
    """Kecilkan display scale supaya scale/geometryScale <= 3.9.

    Tanpa ini, furniture besar (throne, peti, dsb) DILEWATI di Bedrock
    dan tidak muncul sama sekali.
    """
    el = data.get('elements') or []
    if not el:
        return None
    geo = geometry_scale(el)
    if geo <= 0:
        return None
    display = data.get('display') or {}
    diubah = []
    for pos, tf in display.items():
        if not isinstance(tf, dict):
            continue
        sc = tf.get('scale')
        if not sc:
            continue
        rasio = max(sc) / geo
        if rasio > _BATAS_BEDROCK:
            faktor = _BATAS_BEDROCK / rasio
            tf['scale'] = [round(v * faktor, 6) for v in sc]
            diubah.append(f'{pos}:{rasio:.2f}->{_BATAS_BEDROCK:.2f}')
    return diubah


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
            # cahaya
            ll = re.match(r'^\s+light_level:\s*(\d+)', line)
            if ll:
                buf['light_level'] = int(ll.group(1))
            # solid (tidak bisa ditembus)
            sd = re.match(r'^\s+solid:\s*(true|false)', line)
            if sd:
                buf['solid'] = (sd.group(1) == 'true')
            # lore (dipakai untuk membedakan item yang namanya sama)
            lo = re.match(r"^\s+-\s*'?\"?(?:&7)?S?5?Z?7?\s*-\s*(.+?)'?\"?\s*$", line)
            if lo and buf.get('_in_lore'):
                buf.setdefault('_lore', []).append(lo.group(1))
            if re.match(r'^\s+lore:\s*$', line):
                buf['_in_lore'] = True
            elif re.match(r'^\s+[a-z_]+:', line) and not re.match(r'^\s+-', line):
                buf['_in_lore'] = False
            # hitbox custom: hitbox: -> length/width/height
            if re.match(r'^\s+hitbox:\s*$', line):
                buf['_hitbox'] = True
            hb = re.match(r'^\s+(length|width|height|length_offset|width_offset):\s*([\d.\-]+)', line)
            if hb and buf.get('_hitbox'):
                buf['hb_' + hb.group(1)] = float(hb.group(2))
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
                # Model flat (painting): ItemsAdder memakai parent internal
                # yang dibuat otomatis dan TIDAK ikut di pack. Bangun sendiri
                # satu bidang setipis mungkin, ukuran dari teksturnya.
                ukuran = None
                for val in (data.get('textures') or {}).values():
                    if not isinstance(val, str) or val.startswith('#'):
                        continue
                    if not val.startswith(ns + ':'):
                        continue
                    tail = val.split(':', 1)[1]           # paintings/burst
                    calon = [c for c in names
                             if c.startswith(root) and c.endswith('/' + tail + '.png')
                             or c.endswith('/' + tail.split('/')[-1] + '.png')]
                    for c in calon:
                        try:
                            png = z.read(c)
                            w, h = struct.unpack('>II', png[16:24])
                            ukuran = (max(1, round(w / 16)), max(1, round(h / 16)))
                            break
                        except Exception:
                            continue
                    if ukuran:
                        break
                if not ukuran:
                    continue
                wb, hb_ = ukuran
                data = {
                    'credit': 'converted from ItemsAdder',
                    'textures': dict(data.get('textures') or {}),
                    'elements': [{
                        'from': [8 - wb * 8, 0, 7.5],
                        'to': [8 + wb * 8, hb_ * 16, 8.5],
                        'faces': {
                            'south': {'uv': [0, 0, wb * 16, hb_ * 16], 'texture': '#0'},
                            'north': {'uv': [0, 0, wb * 16, hb_ * 16], 'texture': '#1'},
                        },
                    }],
                    'gui_light': 'front',
                    'display': {
                        'gui': {'rotation': [30, 225, 0], 'translation': [0, 0, 0],
                                'scale': [0.625, 0.625, 0.625]},
                        'ground': {'rotation': [0, 0, 0], 'translation': [0, 0.5, 0],
                                   'scale': [0.5, 0.5, 0.5]},
                    },
                }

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

            # Bedrock menolak display scale di luar [0,4] -> furniture lenyap.
            ubah = batasi_scale_bedrock(data)
            if ubah:
                print(f'    [scale] {nama_model}: ' + ', '.join(ubah))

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
            # Hitbox. Dua tipe:
            #   shulker     = TIDAK bisa ditembus (solid, bisa dipijak)
            #   interaction = BISA ditembus (kursi, meja kecil, lukisan)
            # Config ItemsAdder: solid: true -> shulker, selain itu interaction.
            lebar_m = geometri_lebar.get((ns, nama_model), (1.0, 1.0))
            solid = bool(d.get('solid'))
            tipe_hb = 'shulker' if solid else 'interaction'

            hitbox = [
                "              - position: 0,0,0",
                f"                type: {tipe_hb}",
            ]
            if tipe_hb == 'shulker':
                skala_hb = max(0.5, min(2.5, round(max(lebar_m) / 1.0, 2)))
                hitbox.append(f"                scale: {skala_hb}")
                hitbox.append("                interaction_entity: true")
            else:
                hitbox.append(f"                width: {round(max(0.3, min(2.0, lebar_m[0])), 2)}")
                # tinggi hitbox = tinggi model nyata, maksimum 3 blok
                hh = (h_model - ymin_m) if (h_model is not None and ymin_m is not None) else 0.8
                hitbox.append(f"                height: {round(max(0.3, min(3.0, hh)), 2)}")
            hitbox += [
                "                blocks_building: true",
                "                interactive: true",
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
            # nama generik (mis. 9 lukisan semuanya "Painting"):
            # pakai lore supaya bisa dibedakan
            if nama_tampil in ('Painting', 'Painting'.lower()) and d.get('_lore'):
                nama_tampil = nama_tampil + ' - ' + d['_lore'][0]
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
            ]
            # cahaya: hanya kalau config asli punya light_level
            if d.get('light_level'):
                baris += [
                    "        behaviors:",
                    "          - type: glowing_furniture",
                    "            lights:",
                    "              - position: 0,0,0",
                    f"                level: {d['light_level']}",
                ]
            baris += [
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
