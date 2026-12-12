#!/usr/bin/env python3
"""
Bangun SATU resource pack Bedrock lengkap dari pack Java PremiumSetup.

Menggabungkan tiga hasil konversi:
  1. Tekstur vanilla yang dipetakan ulang (block->blocks, gui, entity, dst)
  2. Glyph PUA -> font/glyph_XX.png          (Bedrock tidak pakai default.json)
  3. Ikon CustomModelData -> textures/items/premium/*.png + item_texture.json
     agar ikon yang dirujuk `premium.json` (mapping Geyser) benar-benar ada

Mapping Geyser (`custom_mappings/premium.json`) tetap terpisah — itu bukan file pack.

Pakai:
    python3 build_full_bedrock_pack.py <pack.zip> -o out/PremiumSetup-Bedrock-26.70.mcpack
"""
import argparse
import json
import shutil
import tempfile
import uuid
import zipfile
from pathlib import Path

from PIL import Image

import build_bedrock_glyph_pack as glyphmod
import build_bedrock_cmd_pack as cmdmod

BASE_EM = 16
CELL = 32


def unzip_to(src: Path, dst: Path):
    dst.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(src) as z:
        for m in z.namelist():
            t = (dst / m).resolve()
            if not str(t).startswith(str(dst.resolve())):
                raise SystemExit("ERROR: path tidak aman di dalam zip")
        z.extractall(dst)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("-o", "--output", default="PremiumSetup-Bedrock.mcpack")
    ap.add_argument("-n", "--name", default="PremiumSetup Bedrock")
    ap.add_argument("--namespace", default="premium")
    ap.add_argument("--cell", type=int, default=CELL)
    ap.add_argument("--include-e1", action="store_true", default=True)
    a = ap.parse_args()

    src = Path(a.input)
    out = Path(a.output)
    tmp = Path(tempfile.mkdtemp(prefix="fullpack_"))
    try:
        # ---------- 1. tekstur vanilla via j2b ----------
        sys_j2b = Path(__file__).resolve().parent.parent / "packconv" / "j2b.py"
        if not sys_j2b.is_file():
            sys_j2b = Path("/home/user/packconv/j2b.py")
        import subprocess
        pure = tmp / "pure.mcpack"
        subprocess.run(
            ["python3", str(sys_j2b), str(src), "-o", str(pure),
             "-n", a.name, "--min-engine", "1.26.70"],
            check=True, capture_output=True, text=True)
        pack = tmp / "pack"
        unzip_to(pure, pack)

        work = tmp / "src"
        unzip_to(src, work)
        root = glyphmod.find_pack_root(work)

        # ---------- 2. glyph ----------
        glyphs = glyphmod.load_font(root)
        by_page = {}
        for g in glyphs:
            by_page.setdefault(g["cp"] >> 8, []).append(g)
        (pack / "font").mkdir(exist_ok=True)
        n_glyph = 0
        for pg, items in sorted(by_page.items()):
            page, placed, _ = glyphmod.render_page(items, a.cell)
            page.save(pack / "font" / f"glyph_{pg:02X}.png", optimize=True)
            n_glyph += len(placed)

        # ---------- 3. ikon item ----------
        mine = root / "assets" / "minecraft"
        items_dir, models_dir = mine / "items", mine / "models"
        tex_dir = mine / "textures"
        icon_dir = pack / "textures" / "items" / a.namespace
        icon_dir.mkdir(parents=True, exist_ok=True)
        texture_data = {}
        n_icons = 0
        extracted = subprocess.run(
            ["python3", str(Path(__file__).resolve().parent / "build_bedrock_cmd_pack.py"),
             str(src), "-o", str(tmp / "cmdout"), "--namespace", a.namespace,
             "--cell", str(a.cell)],
            check=True, capture_output=True, text=True)
        cmdout = tmp / "cmdout"
        with zipfile.ZipFile(cmdout / f"{a.namespace}-items.mcpack") as z:
            td = json.loads(z.read("textures/item_texture.json"))
            texture_data.update(td["texture_data"])
            for n in z.namelist():
                if n.startswith("textures/items/"):
                    target = pack / n
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(z.read(n))
                    n_icons += 1

        # gabung item_texture.json
        itp = pack / "textures" / "item_texture.json"
        if itp.is_file():
            try:
                existing = json.loads(itp.read_text(encoding="utf-8"))
                merged = existing.get("texture_data", {})
                merged.update(texture_data)
                texture_data = merged
            except Exception:
                pass
        itp.write_text(json.dumps({
            "resource_pack_name": a.namespace,
            "texture_name": "atlas.items",
            "texture_data": texture_data,
        }, indent=2), encoding="utf-8")

        # ---------- 4. manifest final ----------
        icon = root / "pack.png"
        if icon.is_file():
            shutil.copyfile(icon, pack / "pack_icon.png")
        (pack / "manifest.json").write_text(json.dumps({
            "format_version": 2,
            "header": {
                "name": a.name,
                "description": "PremiumSetup untuk Bedrock 26.70 - tekstur, glyph, ikon item",
                "uuid": str(uuid.uuid4()),
                "version": [1, 0, 0],
                "min_engine_version": [1, 26, 70],
            },
            "modules": [{
                "type": "resources",
                "uuid": str(uuid.uuid4()),
                "version": [1, 0, 0],
            }],
        }, indent=2), encoding="utf-8")

        # ---------- 5. zip ----------
        out.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(pack.rglob("*")):
                if f.is_file():
                    z.write(f, f.relative_to(pack))

        # mapping Geyser disalin ke sebelah output
        gm = out.parent / "custom_mappings"
        gm.mkdir(exist_ok=True)
        shutil.copyfile(cmdout / "custom_mappings" / f"{a.namespace}.json",
                        gm / f"{a.namespace}.json")

        n_files = sum(1 for f in pack.rglob("*") if f.is_file())
        print(json.dumps({
            "output": str(out),
            "size_kb": round(out.stat().st_size / 1024, 1),
            "file_dalam_pack": n_files,
            "tekstur_vanilla": 0,
            "glyph": n_glyph,
            "ikon_item": n_icons,
            "icon_shorthand": len(texture_data),
            "mapping_geyser": str(gm / f"{a.namespace}.json"),
        }, indent=2, ensure_ascii=False))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
