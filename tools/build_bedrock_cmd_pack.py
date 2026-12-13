#!/usr/bin/env python3
"""
Bangun paket Bedrock untuk CustomModelData pack Java (1.21.4+ format).

Menghasilkan DUA output di dalam satu folder:
  1. `*.mcpack`              -> resource pack: ikon item + item_texture.json
  2. `custom_mappings/*.json` -> mapping Geyser (format_version 2, tipe "legacy")

Sumber data: `assets/minecraft/items/*.json` (model definitions 1.21.4+) yang memakai
`range_dispatch` pada properti `custom_model_data`. Tiap threshold menjadi satu item
Bedrock.

Pakai:
    python3 build_bedrock_cmd_pack.py <pack.zip> -o outdir --namespace premium
"""
import argparse
import hashlib
import json
import re
import shutil
import tempfile
import uuid
import zipfile
from pathlib import Path

from PIL import Image

# base item yang ditampilkan "dipegang" seperti alat/senjata
HANDHELD_BASES = {
    "iron_sword", "wooden_sword", "diamond_sword", "netherite_sword",
    "iron_axe", "wooden_axe", "diamond_axe", "netherite_axe",
    "iron_pickaxe", "wooden_pickaxe", "diamond_pickaxe", "netherite_pickaxe",
    "iron_shovel", "wooden_shovel", "diamond_shovel", "netherite_shovel",
    "iron_hoe", "wooden_hoe", "diamond_hoe", "netherite_hoe",
    "bow", "crossbow", "fishing_rod",
}
# base item yang masuk kategori peralatan di creative inventory
EQUIPMENT_BASES = {"player_head"}


MAX_PATH = 79   # Geyser memperingatkan pada >= 80 karakter, dan Android/iOS lama
                # gagal mengekstrak resource pack dengan path sepanjang itu.


def slugify(s: str) -> str:
    s = s.replace("minecraft:", "").replace(":", "/")
    s = re.sub(r"[^a-zA-Z0-9/_.-]+", "_", s)
    return s.strip("_").lower()


def short_stem(rel: str, namespace: str, digest: str) -> str:
    """Nama file pendek & unik untuk satu ikon.

    Versi lama memakai slug path penuh (`slugify(rel)` dengan '/' -> '_' dan
    '.' -> '_'), sehingga menghasilkan nama seperti
        item_toolskins_celestial_crossbow_crossbow_pulling_0_png
    yang, setelah digabung `textures/items/premium/` + `.png`, menjadi 83
    karakter. Geyser lalu memperingatkan "meets or exceeds 80 characters"
    untuk 14 file, dan sebagian klien Bedrock (Android/iOS lama) gagal
    mengekstrak resource pack seperti itu.

    Sekarang: ekstensi dibuang dulu (sumber sufiks `_png` ganda), slug dipotong
    agar seluruh path <= MAX_PATH, lalu 4 karakter hash ditambahkan supaya
    tetap unik antar toolskin.
    """
    prefix = f"textures/items/{namespace}/"
    budget = MAX_PATH - len(prefix) - len(".png") - len(digest) - 1   # -1 untuk '_'
    stem = rel[:-4] if rel.lower().endswith(".png") else rel
    stem = slugify(stem).replace("/", "_").replace(".", "_").strip("_") or "icon"
    return f"{stem[:budget]}_{digest}"


def find_root(base: Path) -> Path:
    if (base / "assets").is_dir():
        return base
    for cand in base.rglob("assets"):
        if cand.is_dir():
            return cand.parent
    raise SystemExit("ERROR: tidak menemukan folder 'assets/'")


def model_ref_from_definition(node, depth=0):
    """Ambil referensi model dari sebuah model definition (bisa bersarang).

    Struktur 1.21.4+ mengenal type: model / condition / range_dispatch / ...
    Untuk condition (mis. bow sedang dipakai) kita ambil cabang `on_false`,
    yaitu tampilan diam — itulah ikon yang benar untuk inventori.
    """
    if depth > 6 or not isinstance(node, dict):
        return None
    t = node.get("type")
    if isinstance(t, str) and t.endswith("model"):
        m = node.get("model")
        return m if isinstance(m, str) else model_ref_from_definition(m, depth + 1)
    if isinstance(t, str) and t.endswith("condition"):
        for key in ("on_false", "on_true"):
            r = model_ref_from_definition(node.get(key), depth + 1)
            if r:
                return r
        return None
    if isinstance(t, str) and t.endswith("range_dispatch"):
        r = model_ref_from_definition(node.get("fallback"), depth + 1)
        if r:
            return r
        for e in node.get("entries") or []:
            r = model_ref_from_definition((e or {}).get("model"), depth + 1)
            if r:
                return r
        return None
    # node tanpa type: mungkin langsung {"model": "..."} atau referensi string
    m = node.get("model")
    if isinstance(m, str):
        return m
    if isinstance(m, dict):
        return model_ref_from_definition(m, depth + 1)
    return None


def resolve_texture(models_dir: Path, model_ref: str, depth=0):
    """Telusuri parent hingga menemukan textures.layer0. Kembalikan path tekstur."""
    if depth > 8 or not model_ref:
        return None
    p = models_dir / (model_ref.split(":")[-1] + ".json")
    if not p.is_file():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    texs = d.get("textures") or {}
    for key in ("layer0", "layer1", "texture", "particle"):
        if isinstance(texs.get(key), str):
            return texs[key]
    parent = d.get("parent")
    if parent:
        return resolve_texture(models_dir, parent, depth + 1)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("-o", "--outdir", default="bedrock_cmd_pack")
    ap.add_argument("--namespace", default="premium")
    ap.add_argument("--pack-name", default="PremiumSetup Items")
    ap.add_argument("--cell", type=int, default=32,
                    help="ukuran ikon Bedrock (16 atau 32)")
    a = ap.parse_args()

    tmp = Path(tempfile.mkdtemp(prefix="cmd_"))
    try:
        work = tmp / "src"
        if a.input.endswith(".zip"):
            work.mkdir(parents=True)
            with zipfile.ZipFile(a.input) as z:
                for m in z.namelist():
                    t = (work / m).resolve()
                    if not str(t).startswith(str(work.resolve())):
                        raise SystemExit("ERROR: path tidak aman")
                z.extractall(work)
        else:
            shutil.copytree(a.input, work)
        root = find_root(work)
        mine = root / "assets" / "minecraft"
        items_dir, models_dir = mine / "items", mine / "models"
        textures_dir = mine / "textures"

        outdir = Path(a.outdir)
        rp = outdir / "resource_pack"
        (rp / "textures" / "items" / a.namespace).mkdir(parents=True, exist_ok=True)
        (outdir / "custom_mappings").mkdir(parents=True, exist_ok=True)

        mappings = {}
        texture_data = {}
        used_hash = {}       # sha256 -> icon shorthand  (dedupe)
        stats = {"threshold": 0, "icon": 0, "dilewati": [], "item": {},
                 "konflik": []}

        for f in sorted(items_dir.glob("*.json")):
            base_item = f.stem
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            model = d.get("model") or {}
            if model.get("type") != "range_dispatch":
                continue
            if model.get("property") != "custom_model_data":
                continue
            entries = model.get("entries") or []
            if not entries:
                continue

            defs = []
            seen_thr = {}        # threshold -> (model, icon). Sumber bisa punya
                                 # threshold ganda; lihat catatan di bawah.
            for e in entries:
                thr = e.get("threshold")
                mref = model_ref_from_definition(e.get("model"))
                if thr is None or not mref:
                    continue
                tex = resolve_texture(models_dir, mref)
                if not tex:
                    stats["dilewati"].append(f"{base_item}:{thr} -> model {mref} tanpa tekstur")
                    continue
                if ":" in tex:
                    _ns, rel = tex.split(":", 1)
                else:
                    rel = tex
                if not Path(rel).suffix:
                    rel = rel + ".png"
                src = textures_dir / rel
                if not src.is_file():
                    stats["dilewati"].append(f"{base_item}:{thr} -> png hilang {tex}")
                    continue

                raw = src.read_bytes()
                h = hashlib.sha256(raw).hexdigest()[:16]
                if h in used_hash:
                    icon = used_hash[h]
                else:
                    # nama pendek + hash, supaya path tetap < 80 karakter
                    stem = short_stem(rel, a.namespace, h[:4])
                    icon = f"{a.namespace}.{stem}"
                    dst = rp / "textures" / "items" / a.namespace / f"{stem}.png"
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    # JANGAN di-upscale. Ikon Bedrock vanilla 16x16, dan 414 dari
                    # 442 ikon sumber di pack ini adalah pixel art 16x16.
                    # Versi lama memaksa semuanya minimal 32px dengan LANCZOS
                    # ("if im.width < a.cell: resize(..., Image.LANCZOS)"), sehingga
                    # blok tegas berubah jadi tepi kabur -- inilah "burik" pada ikon
                    # item yang dilaporkan user (dibuktikan 2026-12-12).
                    # Kalau suatu saat ada ikon yang memang lebih kecil, cukup
                    # disimpan apa adanya; jangan diperbesar.
                    with Image.open(src) as im:
                        im = im.convert("RGBA")
                        im.save(dst)
                    texture_data[icon] = {
                        "textures": f"textures/items/{a.namespace}/{dst.name}"
                    }
                    used_hash[h] = icon
                    stats["icon"] += 1

                bid = f"{a.namespace}:{slugify(base_item).replace('/', '_')}_{int(thr)}"

                # Threshold ganda untuk base item yang sama adalah BUG di pack sumber.
                # Contoh nyata di PremiumSetup 1.21.4: assets/minecraft/items/paper.json
                # mendefinisikan 5712..5715 dua kali (item/icons/jobs/* lalu
                # item/icons/deliveries/*), jadi ikon deliveries menimpa ikon jobs.
                # Geyser hanya memakai definisi pertama dan membuang sisanya dengan
                # warning "conflicts with another custom item definition".
                # Di sini entri pertama dipertahankan (sesuai perilaku Java: entri
                # pertama yang menang), sisanya dicatat sebagai konflik.
                if thr in seen_thr:
                    prev_model, _prev_icon = seen_thr[thr]
                    stats["konflik"].append(
                        f"{base_item}:{int(thr)} -> {mref} "
                        f"(dibuang, sudah dipakai {prev_model})"
                    )
                    continue
                seen_thr[thr] = (mref, icon)

                opts = {"icon": icon}
                if base_item in HANDHELD_BASES:
                    opts["display_handheld"] = True
                defs.append({
                    "type": "legacy",
                    "custom_model_data": float(thr),
                    "bedrock_identifier": bid,
                    "bedrock_options": opts,
                })
                stats["threshold"] += 1
            if defs:
                mappings.setdefault(f"minecraft:{base_item}", []).extend(defs)
                stats["item"][base_item] = len(defs)

        if not mappings:
            raise SystemExit("ERROR: tidak ada custom_model_data yang bisa dipetakan")

        # item_texture.json
        (rp / "textures").mkdir(exist_ok=True)
        (rp / "textures" / "item_texture.json").write_text(json.dumps({
            "resource_pack_name": a.namespace,
            "texture_name": "atlas.items",
            "texture_data": texture_data,
        }, indent=2), encoding="utf-8")

        # manifest
        (rp / "manifest.json").write_text(json.dumps({
            "format_version": 2,
            "header": {
                "name": a.pack_name,
                "description": "Ikon CustomModelData untuk pemain Bedrock via Geyser",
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

        # mcpack
        mcpack = outdir / f"{a.namespace}-items.mcpack"
        with zipfile.ZipFile(mcpack, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(rp.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(rp))
        shutil.rmtree(rp)

        # mapping Geyser
        mapping_file = outdir / "custom_mappings" / f"{a.namespace}.json"
        mapping_file.write_text(json.dumps(
            {"format_version": 2, "items": mappings}, indent=2), encoding="utf-8")

        print(json.dumps({
            "mcpack": str(mcpack),
            "mcpack_kb": round(mcpack.stat().st_size / 1024, 1),
            "mapping": str(mapping_file),
            "threshold_dipetakan": stats["threshold"],
            "ikon_unik": stats["icon"],
            "base_item": stats["item"],
            "dilewati": stats["dilewati"][:15],
            "dilewati_total": len(stats["dilewati"]),
            "konflik_threshold": stats["konflik"][:15],
            "konflik_threshold_total": len(stats["konflik"]),
        }, indent=2, ensure_ascii=False))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
