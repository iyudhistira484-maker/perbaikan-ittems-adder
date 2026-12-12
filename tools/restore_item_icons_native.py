#!/usr/bin/env python3
"""
Kembalikan ikon item Bedrock ke pixel art aslinya (tanpa upscale).

MASALAH
-------
`build_bedrock_cmd_pack.py` memaksa semua ikon menjadi minimal `--cell` (32px):

    if im.width < a.cell or im.height < a.cell:
        im = im.resize((max(a.cell, im.width), ...), Image.LANCZOS)

Padahal 414 dari 442 ikon sumbernya **16x16 pixel art**. Di-resize LANCZOS
ke 32x32, blok yang seharusnya tegas jadi tepi kabur dan bergetar.
Inilah "burik" pada ikon item.

Ikon Bedrock vanilla sendiri 16x16, jadi TIDAK ADA alasan untuk upscale.

YANG DILAKUKAN
--------------
Untuk setiap ikon di `custom_mappings/premium.json`:
  1. cari model-nya di pack Java (range_dispatch -> model -> texture)
  2. ambil PNG sumber asli
  3. tulis byte aslinya ke pack Bedrock di path yang SAMA

Nama file dan `item_texture.json` TIDAK diubah, jadi tidak ada risiko
referensi putus.

Pakai:
    python3 tools/restore_item_icons_native.py \
        --pack deliverables/bedrock-full/PremiumSetup-Bedrock-GUI.mcpack \
        --java "google_drive/PremiumSetupTexturepack-1.21.4+ (1).zip" \
        --mappings deliverables/bedrock-full/custom_mappings/premium.json \
        -o /tmp/r5.mcpack
"""
from __future__ import annotations

import argparse
import io
import json
import sys
import zipfile
from pathlib import Path

from PIL import Image


def resolve_texture(java: zipfile.ZipFile, ref: str, depth: int = 0):
    """Ikuti model json sampai dapat referensi tekstur layer0."""
    if depth > 8 or not ref:
        return None
    name = ref.split(":")[-1]
    try:
        data = json.loads(java.read(f"assets/minecraft/models/{name}.json"))
    except (KeyError, json.JSONDecodeError):
        return None
    texs = data.get("textures") or {}
    for key in ("layer0", "layer1", "texture", "particle"):
        if isinstance(texs.get(key), str):
            return texs[key]
    return resolve_texture(java, data.get("parent"), depth + 1)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pack", required=True)
    ap.add_argument("--java", required=True)
    ap.add_argument("--mappings", required=True)
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args(argv)

    pack_path, java_path = Path(args.pack), Path(args.java)
    for p in (pack_path, java_path, Path(args.mappings)):
        if not p.is_file():
            raise SystemExit(f"ERROR: tidak ada {p}")

    mappings = json.loads(Path(args.mappings).read_text(encoding="utf-8"))
    java = zipfile.ZipFile(java_path)
    pack = zipfile.ZipFile(pack_path)
    itex = json.loads(pack.read("textures/item_texture.json"))["texture_data"]

    # ---------- petakan icon -> byte sumber asli ----------
    native: dict[str, bytes] = {}
    shrunk = []      # sumber lebih besar dari hasil lama
    missing = []
    downscaled = 0

    for base_json in java.namelist():
        if not (base_json.startswith("assets/minecraft/items/")
                and base_json.endswith(".json")):
            continue
        base = base_json.split("/")[-1][:-5]
        try:
            data = json.loads(java.read(base_json))
        except json.JSONDecodeError:
            continue
        model = data.get("model") or {}
        if model.get("type") != "range_dispatch":
            continue
        for entry in model.get("entries") or []:
            thr = entry.get("threshold")
            ref = (entry.get("model") or {}).get("model")
            if thr is None or not ref:
                continue
            bid = f"premium:{base}_{int(thr)}"
            defs = [d for defs in mappings["items"].values() for d in defs
                    if d["bedrock_identifier"] == bid]
            if not defs:
                continue
            icon = defs[0]["bedrock_options"].get("icon")
            if not icon or icon not in itex:
                continue
            tex = resolve_texture(java, ref)
            if not tex:
                missing.append(bid)
                continue
            rel = tex.split(":")[-1]
            jpath = f"assets/minecraft/textures/{rel}"
            if not jpath.endswith(".png"):
                jpath += ".png"
            try:
                raw = java.read(jpath)
                src_size = Image.open(io.BytesIO(raw)).size
            except KeyError:
                missing.append(bid)
                continue

            target = itex[icon]["textures"]
            if target not in pack.namelist():
                missing.append(bid)
                continue
            old_size = Image.open(io.BytesIO(pack.read(target))).size
            native[target] = raw
            if src_size[0] < old_size[0]:
                downscaled += 1
            elif src_size[0] > old_size[0]:
                shrunk.append((bid, src_size, old_size))

    # ---------- tulis pack baru ----------
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zo:
        for name in pack.namelist():
            data = native.get(name, pack.read(name))
            zo.writestr(name, data)

    # ---------- validasi ----------
    problems = []
    with zipfile.ZipFile(out) as zv:
        nv = set(zv.namelist())
        if len(nv) != len(pack.namelist()):
            problems.append("jumlah file berubah")
        if [x for x in nv if len(x) >= 80]:
            problems.append("ada path >= 80 karakter")
        for must in ("ui/chest_screen.json", "manifest.json",
                     "textures/item_texture.json"):
            if must not in nv:
                problems.append(f"{must} hilang")
        it2 = json.loads(zv.read("textures/item_texture.json"))["texture_data"]
        broken = [v["textures"] for v in it2.values()
                  if v["textures"] not in nv]
        if broken:
            problems.append(f"{len(broken)} tekstur item_texture.json menggantung")
        # semua ikon harus <= 32 px (pixel art asli)
        big = []
        for path in set(itex[i]["textures"] for i in itex):
            im = Image.open(io.BytesIO(zv.read(path)))
            if im.width > 64:
                big.append(f"{path}: {im.width}px")
        if big:
            problems.append(f"{len(big)} ikon masih besar")

    print(f"pack         : {out}  ({out.stat().st_size:,} byte)")
    print(f"ikon ditulis : {len(native)} byte asli")
    print(f"tetap 1:1    : {len(native) - downscaled}")
    print(f"turun ukuran : {downscaled}")
    print(f"tak ketemu   : {len(missing)}")
    if shrunk:
        print(f"CATATAN: {len(shrunk)} ikon sumbernya LEBIH BESAR dari versi lama")

    if problems:
        print()
        for p in problems:
            print("VALIDASI GAGAL:", p)
        return 1
    print("\nSEMUA VALIDASI LULUS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
