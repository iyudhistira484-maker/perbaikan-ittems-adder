#!/usr/bin/env python3
"""
Pindai folder ItemsAdder/contents/ dan laporkan status Bedrock setiap furniture.

Untuk setiap furniture, dilaporkan entitas yang dipakai:
  item_display  -> TAMPIL di Java DAN Bedrock        (yang kita mau)
  armor_stand   -> Java ya, Bedrock TIDAK
  item_frame    -> Java ya, Bedrock TIDAK
  (kosong)      -> default ItemsAdder = armor_stand  -> Bedrock TIDAK

Cara pakai:
    python3 scan_furniture.py /path/ke/plugins/ItemsAdder/contents
    python3 scan_furniture.py /path/... --quiet      # hanya ringkasan
    python3 scan_furniture.py /path/... --only-bad   # hanya yang bermasalah

Keluaran: ringkasan + daftar furniture yang perlu diubah, dan saran perintah.

Tidak mengubah apa pun. Baca saja.
"""
import argparse
import os
import re
import sys

ITEM_KEY = re.compile(r"^  ([A-Za-z0-9_\-]+):\s*$")
FURNITURE = re.compile(r"^(\s+)furniture:\s*$")

OK = "item_display"
DEFAULT_ENTITY = "armor_stand"  # default ItemsAdder bila entity: tidak ditulis


def analyze_file(path):
    """Kembalikan list of (item_id, entity, has_adjust) untuk tiap furniture."""
    try:
        lines = open(path, encoding="utf-8").readlines()
    except Exception:
        return []

    found = []
    cur_item = None
    i = 0
    while i < len(lines):
        ln = lines[i]
        mk = ITEM_KEY.match(ln)
        if mk:
            cur_item = mk.group(1)

        mf = FURNITURE.match(ln)
        if not mf:
            i += 1
            continue

        find = len(mf.group(1))
        j = i + 1
        entity = None
        has_adjust = False
        while j < len(lines):
            nxt = lines[j]
            if nxt.strip() and (len(nxt) - len(nxt.lstrip())) <= find:
                break
            me = re.match(r"^\s+entity:\s*(\S+)\s*$", nxt)
            if me and entity is None:
                entity = me.group(1).strip("'\"")
            if re.match(r"^\s+adjust_legacy_model:\s*", nxt):
                has_adjust = True
            j += 1

        found.append((cur_item or "?", entity, has_adjust))
        i = j
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", help="folder items/contents ItemsAdder")
    ap.add_argument("--quiet", action="store_true", help="hanya ringkasan")
    ap.add_argument("--only-bad", action="store_true", help="hanya yang belum siap Bedrock")
    a = ap.parse_args()

    if not os.path.isdir(a.root):
        sys.exit(f"bukan folder: {a.root}")

    rows = []          # (pack, item, entity, has_adjust, filepath)
    scanned = 0
    for dirpath, _, files in os.walk(a.root):
        for fn in sorted(files):
            if not fn.endswith((".yml", ".yaml")):
                continue
            p = os.path.join(dirpath, fn)
            scanned += 1
            try:
                txt = open(p, encoding="utf-8").read()
            except Exception:
                continue
            if "furniture:" not in txt:
                continue
            pack = os.path.relpath(p, a.root).split(os.sep)[0]
            for item, ent, adj in analyze_file(p):
                rows.append((pack, item, ent, adj, p))

    if not rows:
        print(f"Tidak ada furniture ditemukan di {a.root}")
        print(f"({scanned} berkas .yml dipindai)")
        print()
        print("Artinya: pack furniture belum diekstrak ke contents/,")
        print("atau memang belum ada furniture sama sekali (kondisimu sekarang).")
        return

    # klasifikasi
    good, bad = [], []
    for pack, item, ent, adj, p in rows:
        eff = ent or DEFAULT_ENTITY
        (good if eff == OK else bad).append((pack, item, eff, adj, p))

    print(f"Dipindai : {scanned} berkas .yml")
    print(f"Furniture: {len(rows)}")
    print(f"  siap Bedrock (item_display) : {len(good)}")
    print(f"  PERLU diubah                : {len(bad)}")
    print()

    if bad:
        print("== Perlu diubah ke item_display ==")
        cur_pack = None
        for pack, item, eff, adj, p in bad:
            if pack != cur_pack:
                print(f"\n[{pack}]")
                cur_pack = pack
            tag = " (default, entity tidak ditulis)" if eff == DEFAULT_ENTITY else ""
            print(f"  - {item}: {eff}{tag}")
        print()

    if good and not a.only_bad:
        print("== Sudah siap Bedrock ==")
        cur_pack = None
        for pack, item, eff, adj, p in good:
            if pack != cur_pack:
                print(f"\n[{pack}]")
                cur_pack = pack
            warn = "" if adj or True else ""
            print(f"  - {item}: {eff}")
        print()

    # pack mana yang punya furniture
    packs = sorted({r[0] for r in rows})
    print(f"== Pack yang punya furniture ({len(packs)}) ==")
    for pk in packs:
        n = sum(1 for r in rows if r[0] == pk)
        print(f"  {pk}  ({n} furniture)")
    print()

    # saran
    if bad:
        print("LANGKAH BERIKUT:")
        print(f"  python3 apply_item_display.py --dry-run {a.root}")
        print(f"  python3 apply_item_display.py --apply   {a.root}")
        print("  lalu /iazip")
        print()
        print("Yang TIDAK punya 'adjust_legacy_model' akan meleset posisinya")
        print("setelah entity diganti (bug ItemsAdder #3821). Skrip di atas")
        print("menambahkan field itu otomatis.")
    else:
        print("Semua furniture sudah item_display. Tidak ada yang perlu diubah.")


if __name__ == "__main__":
    main()
