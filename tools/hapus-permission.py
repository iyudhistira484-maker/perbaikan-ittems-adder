#!/usr/bin/env python3
"""
Hapus semua baris `permission:` dari config ItemsAdder supaya GUI tidak
menampilkan gembok (lock overlay).

Gembok muncul HANYA kalau item punya `permission:` dan player tidak punya
izinnya. Baris permission dihapus -> item bebas dipakai semua player ->
tidak ada gembok yang bisa muncul.

Pakai:
    python3 tools/hapus-permission.py plugins/ItemsAdder/contents
    python3 tools/hapus-permission.py plugins/ItemsAdder/contents --dry-run

--dry-run  : hanya hitung, tidak mengubah file
"""
import argparse
import os
import re
import shutil
import sys
import time

# baris permission di dalam config item/category, contoh:
#     permission: starlight.battle_axe
#   permission: ia.menu.seecategory.all
PERM_LINE = re.compile(r'^(\s*)permission:\s*\S.*$', re.MULTILINE)


def scan(root: str):
    """Kembalikan daftar (path, jumlah_permission)."""
    hasil = []
    for dirpath, _dirnames, filenames in os.walk(root):
        for nama in filenames:
            if not nama.lower().endswith((".yml", ".yaml")):
                continue
            path = os.path.join(dirpath, nama)
            try:
                with open(path, encoding="utf-8", errors="replace") as f:
                    isi = f.read()
            except OSError:
                continue
            n = len(PERM_LINE.findall(isi))
            if n:
                hasil.append((path, n))
    return hasil


def bersihkan(path: str) -> int:
    with open(path, encoding="utf-8", errors="replace") as f:
        isi = f.read()
    baru, n = PERM_LINE.subn("", isi)
    if n:
        # rapikan baris kosong ganda yang mungkin muncul
        baru = re.sub(r'\n{3,}', '\n\n', baru)
        with open(path, "w", encoding="utf-8") as f:
            f.write(baru)
    return n


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder", help="folder contents ItemsAdder")
    p.add_argument("--dry-run", action="store_true", help="hanya hitung")
    args = p.parse_args()

    if not os.path.isdir(args.folder):
        sys.exit(f"[X] folder tidak ada: {args.folder}")

    daftar = scan(args.folder)
    total = sum(n for _p, n in daftar)

    print(f"Folder   : {args.folder}")
    print(f"File     : {len(daftar)} berisi permission")
    print(f"Total    : {total} baris permission")
    print()

    if total == 0:
        print("[OK] Sudah bersih. Tidak ada gembok yang mungkin muncul.")
        return

    for path, n in sorted(daftar, key=lambda x: -x[1])[:15]:
        print(f"  {n:4d}  {os.path.relpath(path, args.folder)}")
    if len(daftar) > 15:
        print(f"  ... dan {len(daftar) - 15} file lain")

    if args.dry_run:
        print("\n[dry-run] tidak ada file diubah.")
        return

    cadangan = f"{args.folder.rstrip('/')}.backup-{time.strftime('%Y%m%d-%H%M%S')}"
    shutil.copytree(args.folder, cadangan)
    print(f"\nBackup dibuat: {cadangan}")

    dihapus = 0
    for path, _ in daftar:
        dihapus += bersihkan(path)

    print(f"[OK] {dihapus} baris permission dihapus dari {len(daftar)} file.")
    print("Lanjut: /iareload  lalu  /iazip  lalu restart server.")


if __name__ == "__main__":
    main()
