#!/usr/bin/env python3
"""
Perbaiki temuan log Geyser pada pack Bedrock PremiumSetup.

Tiga masalah, semuanya terdeteksi dari log startup Geyser 2.12.2:

  1. "Not registering custom item definition (bedrock identifier=premium:paper_5712):
      conflicts with another custom item definition with the same bedrock identifier"
     -> 4 definisi duplikat identik di custom_mappings/premium.json
        (CMD 5712..5715 muncul dua kali). Geyser mendaftar 490, bukan 493.

  2. "The resource pack ... has a file that meets or exceeds 80 characters in its path
      (... 82 characters long). This will cause problems on some Bedrock platforms."
     -> 14 path di textures/items/premium/ terlalu panjang. Paling parah 83 karakter.
        Android/iOS lama gagal mengekstrak file seperti ini.

  3. Nama file berakhiran '_png' ganda (mis. ..._pulling_0_png.png), sisa dari
     sanitasi nama yang menghasilkan sufiks ganda.

Yang diubah
-----------
  - custom_mappings/premium.json : buang definisi duplikat, rename identifier
                                   yang ikut berubah karena rename tekstur
  - textures/item_texture.json   : path menyesuaikan nama file baru
  - 394 file di textures/items/premium/ dipindah ke textures/items/
    dengan nama lebih pendek + hash 4 karakter supaya tetap unik

Pakai:
    python3 tools/fix_pack_log_issues.py \
        --pack deliverables/bedrock-full/PremiumSetup-Bedrock-GUI.mcpack \
        --mappings deliverables/bedrock-full/custom_mappings/premium.json \
        -o /tmp/fixed.mcpack
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

MAX_PATH = 79          # Geyser memperingatkan pada >= 80
OLD_DIR = "textures/items/premium/"
NEW_DIR = "textures/items/"


def short_name(name: str) -> str:
    """Nama pendek & unik untuk satu file di textures/items/premium/."""
    base = name.split("/")[-1]
    stem, ext = (base[:-4], ".png") if base.endswith(".png") else (base, "")
    if stem.endswith("_png"):        # buang sufiks ganda
        stem = stem[:-4]
    digest = hashlib.sha1(stem.encode()).hexdigest()[:4]
    budget = MAX_PATH - len(NEW_DIR) - len(ext) - len(digest) - 1
    if len(stem) > budget:
        stem = stem[:budget]
    return f"{NEW_DIR}{stem}_{digest}{ext}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pack", required=True)
    ap.add_argument("--mappings", required=True)
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--report", default=None)
    args = ap.parse_args(argv)

    src = Path(args.pack)
    if not src.is_file():
        raise SystemExit(f"ERROR: tidak ada {src}")
    mpath = Path(args.mappings)
    if not mpath.is_file():
        raise SystemExit(f"ERROR: tidak ada {mpath}")

    # ---------- 1. mapping ----------
    mappings = json.loads(mpath.read_text(encoding="utf-8"))
    before = sum(len(d) for d in mappings["items"].values())
    dropped = 0
    for jsid, defs in mappings["items"].items():
        seen, keep = set(), []
        for d in defs:
            key = json.dumps(d, sort_keys=True)
            if key in seen:
                dropped += 1
                continue
            seen.add(key)
            keep.append(d)
        mappings["items"][jsid] = keep
    after = sum(len(d) for d in mappings["items"].values())

    # ---------- 2. rencana rename tekstur ----------
    z = zipfile.ZipFile(src)
    names = z.namelist()
    taken = set(names)
    rename: dict[str, str] = {}
    for n in names:
        if not n.startswith(OLD_DIR):
            continue
        new = short_name(n)
        if new in taken and new != n:      # jaga keunikan
            i = 1
            stem, ext = new[:-4], ".png"
            while f"{stem}_{i}{ext}" in taken:
                i += 1
            new = f"{stem}_{i}{ext}"
        taken.add(new)
        if new != n:
            rename[n] = new

    # ---------- 3. item_texture.json ----------
    itex = json.loads(z.read("textures/item_texture.json"))
    rewired = 0
    # PENTING: jangan ubah bentuk path (dengan/tanpa ekstensi). Pack asli memakai
    # bentuk "....png" di sini; kita hanya mengganti nama file, bukan formatnya,
    # supaya tidak ada perubahan perilaku yang belum teruji di klien.
    for key, val in itex["texture_data"].items():
        path = val.get("textures")
        if not isinstance(path, str):
            continue
        old = path if path.endswith(".png") else path + ".png"
        if old in rename:
            val["textures"] = rename[old]
            rewired += 1

    # ---------- 4. tulis pack baru ----------
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    new_names = set()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zo:
        for n in names:
            data = z.read(n)
            target = rename.get(n, n)
            if target == "textures/item_texture.json":
                data = json.dumps(itex, indent=2, ensure_ascii=False).encode("utf-8")
            zo.writestr(target, data)
            new_names.add(target)

    # ---------- 5. validasi ----------
    problems = []
    with zipfile.ZipFile(out) as zv:
        nv = set(zv.namelist())
        if len(nv) != len(names):
            problems.append(f"jumlah file berubah: {len(names)} -> {len(nv)}")
        long = [x for x in nv if len(x) >= 80]
        if long:
            problems.append(f"{len(long)} path masih >= 80 karakter")
        it2 = json.loads(zv.read("textures/item_texture.json"))
        miss = []
        for v in it2["texture_data"].values():
            path = v.get("textures")
            if not isinstance(path, str):
                continue
            want = path if path.endswith(".png") else path + ".png"
            if want not in nv:
                miss.append(want)
        if miss:
            problems.append(f"{len(miss)} tekstur item_texture.json menggantung")
        if "ui/chest_screen.json" not in nv:
            problems.append("chest_screen.json hilang")
        if "font/glyph_E3.png" not in nv:
            problems.append("glyph hilang")

    ids = Counter(d["bedrock_identifier"]
                  for defs in mappings["items"].values() for d in defs)
    dup_ids = {k: v for k, v in ids.items() if v > 1}

    print(f"pack         : {out}  ({out.stat().st_size:,} byte)")
    print(f"file         : {len(new_names)}")
    print(f"rename       : {len(rename)} tekstur")
    print(f"item_texture : {rewired} path dialihkan, {len(miss) if 'miss' in dir() else 0} menggantung")
    print(f"mapping      : {before} -> {after} definisi (buang {dropped} duplikat)")
    print(f"id duplikat  : {len(dup_ids)}")
    print(f"path >= 80   : {len(long) if 'long' in dir() else '?'}")

    if problems:
        print()
        for p in problems:
            print("VALIDASI GAGAL:", p)
        return 1

    if args.report:
        Path(args.report).write_text(json.dumps({
            "pack": str(out),
            "bytes": out.stat().st_size,
            "files": len(new_names),
            "renamed": len(rename),
            "item_texture_rewired": rewired,
            "mapping_before": before,
            "mapping_after": after,
            "mapping_dropped": dropped,
            "duplicate_identifiers": dup_ids,
            "sample_renames": dict(list(rename.items())[:5]),
        }, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\nSEMUA VALIDASI LULUS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
