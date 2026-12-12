#!/usr/bin/env python3
"""
Olahan cepat: terima ZIP/folder addon ItemsAdder APA PUN -> siap Bedrock.

Kegunaan:
  Addon seperti "Furniture plus - Free Version" (SpigotMC) tidak bisa
  diunduh otomatis (butuh login). Kamu unduh sendiri, taruh di sini,
  skrip ini yang mengerjakan sisanya:
    1. cari semua .yml
    2. ubah setiap furniture armor_stand/item_frame -> item_display
       + adjust_legacy_model (posisi Java tidak berubah)
    3. hasilkan ZIP baru yang siap diekstrak ke plugins/ItemsAdder/contents/

Cara pakai:
    python3 process_addon.py /path/ke/AddonFree.zip
    python3 process_addon.py /path/ke/folder_addon/
    python3 process_addon.py /path/ke/AddonFree.zip --out Hasil.zip

Hasil: <nama>-ItemDisplay.zip di folder kerja.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
CONVERT = os.path.join(HERE, "apply_item_display.py")


def run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", help="file .zip atau folder addon ItemsAdder")
    ap.add_argument("--out", default=None, help="nama ZIP hasil")
    a = ap.parse_args()

    if not os.path.exists(a.source):
        sys.exit(f"tidak ada: {a.source}")

    work = tempfile.mkdtemp(prefix="iaaddon_")
    try:
        if os.path.isdir(a.source):
            root = os.path.join(work, "addon")
            shutil.copytree(a.source, root)
        else:
            with zipfile.ZipFile(a.source) as z:
                z.extractall(work)
            entries = [e for e in os.listdir(work) if os.path.isdir(os.path.join(work, e))]
            root = os.path.join(work, entries[0]) if len(entries) == 1 else work

        # buang sampah
        for dp, dn, fn in os.walk(root):
            for f in list(fn):
                if f.endswith(".bak") or f == "Thumbs.db":
                    os.remove(os.path.join(dp, f))
            if "__MACOSX" in dn:
                shutil.rmtree(os.path.join(dp, "__MACOSX"), ignore_errors=True)

        # cari namespace (folder yang punya configs/ atau resourcepack/)
        names = []
        for e in sorted(os.listdir(root)):
            p = os.path.join(root, e)
            if not os.path.isdir(p):
                continue
            if os.path.isdir(os.path.join(p, "configs")) or os.path.isdir(os.path.join(p, "resourcepack")) \
               or os.path.isdir(os.path.join(p, "resource_pack")) or os.path.isdir(os.path.join(p, "items_packs")):
                names.append(e)
        if not names:
            names = [d for d in sorted(os.listdir(root))
                     if os.path.isdir(os.path.join(root, d)) and d not in ("__MACOSX",)]

        if not names:
            sys.exit("tidak menemukan folder addon (configs/ atau resourcepack/)")

        print(f"addon terdeteksi: {', '.join(names)}")
        for n in names:
            print(f"  {n}: {sum(len(f) for _,_,f in os.walk(os.path.join(root,n)))} file")

        # konversi
        print("\nkonversi ke item_display ...")
        rc, out = run([sys.executable, CONVERT, "--apply", root])
        print(out.strip())
        if rc != 0:
            sys.exit("konversi gagal")

        # verifikasi
        fur = dis = arm = 0
        for dp, _, fn in os.walk(root):
            for f in fn:
                if not f.endswith((".yml", ".yaml")):
                    continue
                t = open(os.path.join(dp, f), encoding="utf-8", errors="ignore").read()
                fur += t.count("furniture:")
                dis += t.count("entity: item_display")
                arm += t.count("entity: armor_stand")
        print(f"\nfurniture     : {fur}")
        print(f"item_display  : {dis}")
        print(f"sisa armor_stand : {arm}")

        out_name = a.out or (os.path.splitext(os.path.basename(a.source.rstrip('/')))[0] + "-ItemDisplay.zip")
        out_path = os.path.join(os.getcwd(), out_name)
        with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
            for n in names:
                base = os.path.join(root, n)
                for dp, _, fn in os.walk(base):
                    for f in fn:
                        full = os.path.join(dp, f)
                        arc = os.path.join(n, os.path.relpath(full, base))
                        z.write(full, arc)

        sz = os.path.getsize(out_path)
        print(f"\nSELESAI: {out_path}  ({sz:,} B)")
        print("Ekstrak isinya ke plugins/ItemsAdder/contents/ lalu /iazip lalu restart penuh.")
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
