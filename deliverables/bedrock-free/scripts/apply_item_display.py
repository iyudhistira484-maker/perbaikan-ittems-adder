#!/usr/bin/env python3
"""
Ubah furniture ItemsAdder dari armor_stand/item_frame -> item_display
TANPA merusak posisi/rotasi model, berkat `adjust_legacy_model`.

Kenapa perlu:
  - armor_stand / item_frame TIDAK bisa dirender Bedrock
  - item_display bisa dirender Java (1.19.4+) DAN Bedrock (Geyser >= 2.11)
  - tanpa adjust_legacy_model, pindah entity bikin posisi model meleset
    (bug resmi ItemsAdder #3821)

Cara pakai:
    python3 apply_item_display.py --dry-run  /path/ke/ItemsAdder/contents
    python3 apply_item_display.py --apply    /path/ke/ItemsAdder/contents
    python3 apply_item_display.py --revert   /path/ke/ItemsAdder/contents

Aman:
  - idempoten (dijalankan 2x hasilnya sama)
  - tidak butuh PyYAML
  - menyimpan .bak sebelum menulis
  - hanya menyentuh blok `behaviours.furniture`, tidak yang lain
"""
import argparse
import os
import re
import shutil
import sys

ITEM_KEY = re.compile(r"^  ([A-Za-z0-9_\-]+):\s*$")
FURNITURE = re.compile(r"^(\s+)furniture:\s*$")
# entitas lama yang didukung -> akan jadi item_display
LEGACY = ("armor_stand", "item_frame")


def entity_in_block(block_lines):
    """Cari 'entity: X' di dalam blok furniture (indent lebih dalam dari furniture:)."""
    for ln in block_lines:
        m = re.match(r"^(\s+)entity:\s*(\S+)\s*$", ln)
        if m:
            return m.group(2).strip("'\"")
    return None  # tidak ada entity: -> ItemsAdder default = armor_stand


def process(path, mode):
    """Kembalikan (changed, notes)."""
    with open(path, encoding="utf-8") as f:
        lines = f.readlines()

    notes = []
    out = []
    i = 0
    changed = False
    cur_item = None

    while i < len(lines):
        ln = lines[i]
        mk = ITEM_KEY.match(ln)
        if mk:
            cur_item = mk.group(1)

        mf = FURNITURE.match(ln)
        if not mf:
            out.append(ln)
            i += 1
            continue

        # kumpulkan seluruh blok furniture (indent > indent 'furniture:')
        find = len(mf.group(1))
        j = i + 1
        block = []
        while j < len(lines):
            nxt = lines[j]
            if nxt.strip() and (len(nxt) - len(nxt.lstrip())) <= find:
                break
            block.append(nxt)
            j += 1

        old = entity_in_block(block)

        if mode == "revert":
            # buang 'entity: item_display' + 'adjust_legacy_model' hasil skrip
            if old == "item_display":
                kept = []
                for bl in block:
                    if re.match(r"^\s+entity:\s*item_display\s*$", bl):
                        continue
                    ma = re.match(r"^(\s+)adjust_legacy_model:\s*(\S+)\s*$", bl)
                    if ma:
                        # kembalikan entitas lama
                        kept.append(f"{ma.group(1)}entity: {ma.group(2)}\n")
                        continue
                    kept.append(bl)
                block = kept
                changed = True
                notes.append(f"  revert  {cur_item}: -> {entity_in_block(block) or 'armor_stand(default)'}")
            out.append(ln)
            out.extend(block)
            i = j
            continue

        # mode apply
        if old in LEGACY:
            legacy = old
        elif old is None:
            legacy = "armor_stand"  # default ItemsAdder
        else:
            # sudah item_display (dan mungkin sudah punya adjust_legacy_model)
            legacy = None

        if legacy is None:
            already = any("adjust_legacy_model" in b for b in block)
            if not already:
                notes.append(f"  skip    {cur_item}: sudah item_display, tanpa field legacy")
            out.append(ln)
            out.extend(block)
            i = j
            continue

        # tulis ulang blok: pastikan ada entity: item_display + adjust_legacy_model
        has_entity_line = old is not None
        new_block = []
        inserted = False
        for bl in block:
            if has_entity_line and re.match(r"^\s+entity:\s*" + legacy + r"\s*$", bl):
                indent = bl[: len(bl) - len(bl.lstrip())]
                new_block.append(f"{indent}entity: item_display\n")
                continue
            if re.match(r"^\s+adjust_legacy_model:\s*", bl):
                continue  # buang yang lama, tulis ulang nanti
            new_block.append(bl)
            if not inserted and bl is block[0]:
                # sisipkan adjust_legacy_model tepat setelah baris pertama
                indent = bl[: len(bl) - len(bl.lstrip())]
                if not has_entity_line:
                    new_block.insert(0, f"{indent}entity: item_display\n")
                new_block.append(f"{indent}adjust_legacy_model: {legacy}\n")
                inserted = True
        if not inserted:
            indent = mf.group(1) + "  "
            if not has_entity_line:
                new_block.insert(0, f"{indent}entity: item_display\n")
            new_block.insert(len(new_block), f"{indent}adjust_legacy_model: {legacy}\n")

        changed = True
        notes.append(f"  ubah    {cur_item}: {legacy} -> item_display (adjust_legacy_model: {legacy})")
        out.append(ln)
        out.extend(new_block)
        i = j

    if changed:
        with open(path, "w", encoding="utf-8") as f:
            f.writelines(out)
    return changed, notes


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true", help="lihat apa yang akan diubah")
    g.add_argument("--apply", action="store_true", help="tulis perubahan (+ .bak)")
    g.add_argument("--revert", action="store_true", help="kembalikan ke armor_stand/item_frame")
    ap.add_argument("root", help="folder items/contents ItemsAdder")
    a = ap.parse_args()

    if not os.path.isdir(a.root):
        sys.exit(f"bukan folder: {a.root}")

    mode = "revert" if a.revert else "apply"
    total = 0
    for dirpath, _, files in os.walk(a.root):
        for fn in files:
            if not fn.endswith((".yml", ".yaml")):
                continue
            p = os.path.join(dirpath, fn)
            try:
                txt = open(p, encoding="utf-8").read()
            except Exception:
                continue
            if "furniture:" not in txt:
                continue

            if a.dry_run:
                tmp = p + ".__dry"
                shutil.copy2(p, tmp)
                ch, notes = process(tmp, mode)
                os.remove(tmp)
            else:
                if mode == "apply" and not os.path.exists(p + ".bak"):
                    shutil.copy2(p, p + ".bak")
                ch, notes = process(p, mode)

            if ch:
                total += 1
                print(f"\n{p}")
                for n in notes:
                    print(n)

    verb = "akan diubah" if a.dry_run else "diubah"
    print(f"\n{total} berkas {verb}.")
    if a.dry_run:
        print("Jalankan lagi dengan --apply untuk menyimpan.")
    else:
        print("Backup .bak dibuat. Jangan lupa /iazip setelah ini.")


if __name__ == "__main__":
    main()
