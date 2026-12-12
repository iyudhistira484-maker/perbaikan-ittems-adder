#!/usr/bin/env python3
"""
Sisipkan latar container DeluxeMenus ke dalam resource pack Bedrock lewat JSON UI.

## Masalah

Di Java, latar menu DeluxeMenus bukan `container/inventory.png`. Ia sebuah *glyph*
di `menu_title`:

    menu_title: '&f七七七七七七七七⟻'
                  └──────┬──────┘ └┬┘
                 8x pixel.png    panel 176x133
                 1x1, ascii -2000   ascii 18, height 133

`七` (U+4E03) adalah `guis/menus/pixel.png` 1x1 dengan `ascent: -2000` — trik
supaya judul "kosong" dan tertarik rata atas. Panel 176x133 (`⟻`, U+27FB) ditempel
lewat glyph, tingginya dibuat pas setinggi container.

Bedrock tidak bisa menggambar glyph seukuran layar (tiap glyph dipaksa setinggi
satu baris teks). Jadi panelnya hilang dan `七` tampil sebagai huruf Cina.

## Solusi

Geyser meneruskan judul Java apa adanya ke layar chest Bedrock sebagai
`$container_title`, **termasuk karakter PUA-nya**. Jadi kita bisa:

1. Tulis `ui/chest_screen.json` yang menimpa layar chest vanilla.
2. Satu control `image` per panel, ukuran asli (tidak lewat glyph sama sekali).
3. `visible` = "judul memuat karakter panel ini".
4. Sembunyikan label judul selama salah satu karakter panel ada di judul —
   ini sekaligus membuang `七` dan karakter panel supaya tidak tampil sebagai teks.

Hasil: latar menu penuh resolusi, posisi persis 176x133 seperti Java.

Teknik, konstanta tata letak, dan trik ekspresi `visible` mengikuti
VoxelHorizons/VoxelCore `BedrockChestGui` (PR #87), satu-satunya implementasi
publik yang sudah diuji langsung di klien Bedrock.

## Yang TIDAK dilakukan

- Tidak mengubah config DeluxeMenus. Nol perubahan di server.
- Tidak memindahkan codepoint. Tidak ada glyph baru.
- Tidak menyentuh `gui: true` (pack ini tidak memakainya).

## Batas

- Hanya Classic UI. Bedrock Pocket UI punya layar sendiri.
- `七` (U+4E03) tidak bisa dipetakan: Bedrock tidak punya halaman glyph untuk
  U+0400–U+1FFF. Untungnya kontrol `visible` menyembunyikan seluruh label judul,
  jadi ia tidak pernah tergambar.

Pakai:
    # gabungkan ke pack Bedrock yang sudah ada, font diambil dari pack Java
    python3 tools/apply_chest_gui_backgrounds.py \
        --source "google_drive/PremiumSetupTexturepack-1.21.4+ (1).zip" \
        --base deliverables/bedrock-full/PremiumSetup-Bedrock-26.70.mcpack \
        -o deliverables/bedrock-full/PremiumSetup-Bedrock-GUI.mcpack

    # --source boleh folder (mis. hasil unzip /tmp/src)
    # --only  uji satu kelompok menu saja
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

from PIL import Image

# ---------------------------------------------------------------------------
# Konstanta tata letak. Diverifikasi terhadap Mojang/bedrock-samples
# resource_pack/ui/chest_screen.json dan pengukuran VoxelCore di klien nyata.
# ---------------------------------------------------------------------------
NAMESPACE = "chest"
TEXTURE_DIR = "textures/premiumsetup/gui/"
SCREEN_PATH = "ui/chest_screen.json"
TITLE_VAR = "$premiumsetup_title"

# Layar kedua. Geyser membuka container 1-6 baris sebagai *data driven container*
# (data_driven_container_screen.json), BUKAN chest_screen. Struktur JSON UI-nya
# pintar: `desktop_panel` berisi 6 entri `requires: $container_rows_N` yang sudah
# memilih tinggi panel sesuai jumlah baris, jadi satu `panel_top_half` berlaku
# untuk 1..6 baris. Tanpa menambal layar ini, 160 menu DeluxeMenus berukuran
# 1-3 baris tidak pernah mendapat latar.
DDS_PATH = "ui/data_driven_container_screen.json"
DDS_NS = "data_driven_container"
DDS_TOP_HALF = "panel_top_half"
DDS_LABEL = "container_label"

PANEL_CENTRE = 88     # piksel GUI; panel Java lebarnya 176 -> titik tengah 88
TOP_BASE = 6          # piksel GUI; dasar penempatan judul Java

SKIP_FILES = {"guis/negativespace/space_split.png", "guis/menus/pixel.png"}
MIN_PANEL_PX = 128    # gambar >= 128px dianggap panel


# ---------------------------------------------------------------------------
# Ekspresi JSON UI
# ---------------------------------------------------------------------------
def lacks(ch: str) -> str:
    """Ekspresi Bedrock: true bila judul TIDAK memuat karakter ini.

    Trik `(judul - 'X') = judul`: menghapus semua 'X' dari judul tidak mengubah
    apa pun. Kalau judul memuat 'X', hasilnya berubah -> false.
    """
    return f"(({TITLE_VAR} - '{ch}') = {TITLE_VAR})"


def _pair(a: int, b: int):
    return [a, b]


def _pairf(a: float, b: float):
    return [round(float(a), 3), round(float(b), 3)]


def _named(name: str, value: dict) -> dict:
    return {name: value}


# ---------------------------------------------------------------------------
# Ekstraksi panel dari font/default.json
# ---------------------------------------------------------------------------
def _resolve(root: Path, rel: str) -> Path | None:
    for cand in (root / "assets/minecraft/textures" / rel, root / "assets/minecraft" / rel):
        if cand.is_file():
            return cand
    return None


def load_panels(root: Path) -> list[dict]:
    """Semua provider bitmap yang gambarnya >= MIN_PANEL_PX dan bukan spacing."""
    font_json = root / "assets" / "minecraft" / "font" / "default.json"
    if not font_json.is_file():
        raise SystemExit(f"ERROR: tidak ada {font_json}")
    data = json.loads(font_json.read_text(encoding="utf-8"))

    out, seen_cp = [], set()
    for prov in data.get("providers", []):
        if prov.get("type") != "bitmap":
            continue
        rel = (prov.get("file") or "").replace("minecraft:", "")
        height = prov.get("height")
        ascent = prov.get("ascent")
        if not rel or height is None or height <= 0:
            continue  # spacing negatif / bukan gambar
        if rel in SKIP_FILES:
            continue
        png = _resolve(root, rel)
        if png is None:
            continue
        try:
            w, h = Image.open(png).size
        except Exception:
            continue
        if max(w, h) < MIN_PANEL_PX:
            continue
        for row in prov.get("chars") or []:
            for ch in row:
                if not ch or len(ch) != 1:
                    continue
                cp = ord(ch)
                if cp in seen_cp:
                    continue
                seen_cp.add(cp)
                out.append(dict(
                    ch=ch, cp=cp, rel=rel, png=png,
                    img_w=w, img_h=h,
                    height=int(height),
                    ascent=int(ascent if ascent is not None else height),
                ))
    return out


# ---------------------------------------------------------------------------
# Bangun chest_screen.json
# ---------------------------------------------------------------------------
def _container_control(name: str, panel: dict) -> dict:
    return _named(name, {
        "type": "image",
        "texture": f"{TEXTURE_DIR}{panel['cp']:x}",
        "size": _pair(panel["img_w"], panel["height"]),
        "keep_ratio": False,
        "offset": _pair(panel["img_w"] // 2 - PANEL_CENTRE, TOP_BASE - panel["ascent"]),
        "anchor_from": "top_middle",
        "anchor_to": "top_middle",
        "layer": 4,
        TITLE_VAR: "$container_title",
        "visible": f"(not {lacks(panel['ch'])})",
    })


def _cropped_override(panel: dict, large: bool) -> dict:
    """Potong gambar supaya tidak menutupi baris inventory pertama.

    Bedrock menyisakan 7px lebih sedikit antara baris chest dan inventory
    dibanding Java. Panel digambar di atas sel slot, jadi panel utuh menutupi
    tepi atas baris inventory pertama (bug yang dilaporkan VoxelCore saat uji).
    """
    panel_h = 220 if large else 166
    top_half_y = 11 if large else 12
    inventory_top = panel_h - 26 - 54

    top = top_half_y + TOP_BASE - panel["ascent"]
    visible = inventory_top - top
    if visible >= panel["height"]:
        return {}
    if visible <= 0:
        return {"visible": False}
    return {
        "size": _pair(panel["img_w"], visible),
        "uv": _pair(0, 0),
        "uv_size": _pairf(panel["img_w"], panel["img_h"] * visible / panel["height"]),
    }


def build_screens(panels: list[dict]) -> tuple[dict, dict]:
    root: dict = {"namespace": NAMESPACE}

    plain = " and ".join(lacks(p["ch"]) for p in panels)

    # Label judul vanilla: disembunyikan selama salah satu karakter panel ada.
    # Ini sekaligus membuang '七' dan karakter panel dari judul.
    root["chest_label"] = {
        "type": "label",
        "layer": 2,
        "offset": _pair(7, -1),
        "size": ["90%", "default"],
        "anchor_from": "top_left",
        "anchor_to": "top_left",
        "text": "$container_title",
        "color": "$title_text_color",
        "localize": "$localize_title",
        "enable_profanity_filter": True,
        TITLE_VAR: "$container_title",
        "visible": f"({plain})",
    }

    # Satu control gambar per panel. Namanya `..._base` supaya referensi
    # `alias@chest.alias_base` valid (bukan `alias@chest.alias` yang terpotong).
    for p in panels:
        root[f"premiumsetup_gui_{p['cp']:x}_base"] = {
            "type": "image",
            "texture": f"{TEXTURE_DIR}{p['cp']:x}",
            "size": _pair(p["img_w"], p["height"]),
            "keep_ratio": False,
            "offset": _pair(p["img_w"] // 2 - PANEL_CENTRE, TOP_BASE - p["ascent"]),
            "anchor_from": "top_middle",
            "anchor_to": "top_middle",
            "layer": 4,
            TITLE_VAR: "$container_title",
            "visible": f"(not {lacks(p['ch'])})",
        }

    # ---------------------------------------------------------------
    # Layar kedua: data driven container (1-6 baris).
    # Strukturnya sama: label judul + panel tempat panel latar ditempel.
    # `grid` sungguhan ada di panel_top_half, jadi kontrol latar disisipkan ke
    # sana dengan cara yang persis sama seperti chest.
    # ---------------------------------------------------------------
    dds: dict = {"namespace": DDS_NS}
    dds["container_label"] = dict(root["chest_label"])
    # Nama kontrol di layar ini tidak boleh bentrok dengan chest, dan referensi
    # `alias@ns.nama` harus memakai namespace layar ini.
    for p in panels:
        base = f"premiumsetup_gui_{p['cp']:x}_base"
        dds[base] = dict(root[base])
    dds[DDS_TOP_HALF] = {
        "modifications": [{
            "array_name": "controls",
            "operation": "insert_front",
            "value": [
                {f"premiumsetup_gui_{p['cp']:x}@{DDS_NS}.premiumsetup_gui_{p['cp']:x}_base":
                 _cropped_override(p, False)}
                for p in panels
            ],
        }]
    }

    # Sisipkan referensi ke awal small/large_chest_panel_top_half.
    # Geyser membuka menu 1-3 baris sebagai chest kecil, 4-6 baris sebagai besar.
    for large in (False, True):
        name = "large_chest_panel_top_half" if large else "small_chest_panel_top_half"
        controls = []
        for p in panels:
            ctrl = f"premiumsetup_gui_{p['cp']:x}"
            # Referensi control WAJIB berbentuk `alias@namespace.nama` dengan dua
            # bagian setelah titik. Menulis `alias@chest.alias` membuat Bedrock
            # memotongnya di titik pertama dan mencari control bernama `alias`.
            controls.append({f"{ctrl}@{NAMESPACE}.{ctrl}_base": _cropped_override(p, large)})
        root[name] = {
            "modifications": [{
                "array_name": "controls",
                "operation": "insert_front",
                "value": controls,
            }]
        }

    return root, dds


# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------
def ensure_manifest(meta: dict) -> dict:
    meta.setdefault("format_version", 2)
    header = meta.setdefault("header", {})
    header.setdefault("min_engine_version", [1, 26, 70])
    meta.setdefault("modules", [{"type": "resources", "version": [1, 0, 0]}])
    return meta


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", required=True,
                    help="pack Java (.zip) atau folder: sumber font/default.json + PNG panel")
    ap.add_argument("--base", default=None,
                    help="pack Bedrock (.mcpack) yang isinya dipertahankan (opsional)")
    ap.add_argument("-o", "--out", required=True, help=".mcpack hasil")
    ap.add_argument("--only", default=None,
                    help="batasi ke panel yang file-nya memuat kata ini (mis. geyser_buy_shop)")
    ap.add_argument("--configs", default=None,
                    help="folder config DeluxeMenus; kalau diberi, hanya panel yang "
                         "benar-benar dipakai `menu_title` yang disertakan")
    ap.add_argument("--all-panels", action="store_true",
                    help="sertakan SEMUA panel di font/default.json, bukan hanya yang "
                         "dipakai config DeluxeMenus. Perlu untuk menu plugin lain "
                         "(PlayerAuctions, skills, battlepass, rpg) yang judulnya "
                         "dibuat oleh kode plugin, bukan oleh yml.")
    ap.add_argument("--report", default=None, help="tulis laporan JSON ke sini")
    args = ap.parse_args(argv)

    # ---- sumber Java (font/default.json + tekstur panel) ----
    src = Path(args.source)
    if not src.exists():
        raise SystemExit(f"ERROR: tidak ada {src}")

    tmp = Path("/tmp") / "_chestgui"
    if tmp.exists():
        import shutil
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)

    java_root = tmp / "java"
    if src.is_dir():
        import shutil
        shutil.copytree(src, java_root)
    else:
        java_root.mkdir(parents=True)
        with zipfile.ZipFile(src) as z:
            z.extractall(java_root)

    jroot = java_root
    if not (jroot / "assets").is_dir():
        for cand in jroot.rglob("assets"):
            if cand.is_dir():
                jroot = cand.parent
                break

    # ---- basis pack Bedrock (kalau ada) ----
    out_dir = tmp / "out"
    out_dir.mkdir(parents=True)
    base_meta = None
    if args.base:
        bp = Path(args.base)
        if not bp.is_file():
            raise SystemExit(f"ERROR: tidak ada {bp}")
        with zipfile.ZipFile(bp) as z:
            z.extractall(out_dir)
        man = out_dir / "manifest.json"
        if man.is_file():
            base_meta = json.loads(man.read_text(encoding="utf-8"))

    panels = load_panels(jroot)

    # Saring ke panel yang benar-benar dipakai `menu_title`.
    # Tanpa ini, chest_screen.json memuat ratusan kondisi yang tidak akan pernah
    # cocok dan label judul jadi duplikat kontrol yang tidak perlu.
    #
    # --all-panels melewati saringan ini: judul menu plugin (PlayerAuctions,
    # skills, battlepass, rpg) dibuat oleh kode plugin, bukan oleh yml, jadi
    # panelnya tidak akan pernah muncul di pemindaian `menu_title`.
    if args.configs and not args.all_panels:
        cdir = Path(args.configs)
        if not cdir.is_dir():
            raise SystemExit(f"ERROR: tidak ada folder config {cdir}")
        chars = {p["ch"] for p in panels}
        used: set[str] = set()
        for q in cdir.rglob("*.yml"):
            for line in q.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.lstrip().startswith("menu_title"):
                    used.update(c for c in line if c in chars)
                    break
        before = len(panels)
        panels = [p for p in panels if p["ch"] in used]
        print(f"    filter config: {before} panel -> {len(panels)} dipakai")
        if not panels:
            raise SystemExit("ERROR: tidak ada panel yang dipakai config")

    if args.only:
        key = args.only.replace("\\", "/")
        panels = [p for p in panels if key in p["rel"]]
    if not panels:
        raise SystemExit("ERROR: tidak ada panel yang cocok")

    screen, dds_screen = build_screens(panels)
    (out_dir / "ui").mkdir(parents=True, exist_ok=True)
    (out_dir / TEXTURE_DIR).mkdir(parents=True, exist_ok=True)

    # Tulis kedua layar
    (out_dir / SCREEN_PATH).write_text(
        json.dumps(screen, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / DDS_PATH).write_text(
        json.dumps(dds_screen, indent=2, ensure_ascii=False), encoding="utf-8")

    # Salin tekstur panel, nama = codepoint hex (harus cocok dengan control)
    written = 0
    for p in panels:
        dst = out_dir / TEXTURE_DIR / f"{p['cp']:x}.png"
        dst.write_bytes(Path(p["png"]).read_bytes())
        written += 1

    # manifest: pertahankan yang dari --base, kalau tidak ada buat baru
    man_path = out_dir / "manifest.json"
    if base_meta is None:
        import uuid
        base_meta = {"header": {"name": "PremiumSetup Bedrock GUI",
                                "version": [1, 0, 0],
                                "uuid": str(uuid.uuid4())}}
    meta = ensure_manifest(base_meta)
    # Naikkan versi supaya Minecraft memperlakukan ini sebagai UPDATE pack yang
    # UUID-nya sama, bukan pack duplikat yang diabaikan.
    major, minor, patch = meta["header"].get("version", [1, 0, 0])
    meta["header"]["version"] = [major, minor + 1, patch]
    for mod in meta.get("modules", []):
        mj, mn, pt = mod.get("version", [1, 0, 0])
        mod["version"] = [mj, mn + 1, pt]
    man_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    final = Path(args.out)
    if final.suffix.lower() != ".mcpack":
        final = final.with_suffix(".mcpack")
    final.parent.mkdir(parents=True, exist_ok=True)

    # Semua isi out_dir ditulis (termasuk isi pack dasar), urut supaya reproducible.
    with zipfile.ZipFile(final, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out_dir.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(out_dir).as_posix())

    # ---- validasi sebelum melapor sukses ----
    problems = []
    with zipfile.ZipFile(final) as z:
        names = set(z.namelist())
        if SCREEN_PATH not in names:
            problems.append(f"{SCREEN_PATH} tidak ditulis")
        else:
            screen = json.loads(z.read(SCREEN_PATH))
            imgs = {k: v for k, v in screen.items()
                    if isinstance(v, dict) and v.get("type") == "image"}
            if len(imgs) != len(panels):
                problems.append(f"control gambar {len(imgs)} != panel {len(panels)}")
            for k, v in imgs.items():
                if v["texture"] + ".png" not in names:
                    problems.append(f"tekstur hilang untuk {k}")
            for half in ("small_chest_panel_top_half", "large_chest_panel_top_half"):
                for item in screen[half]["modifications"][0]["value"]:
                    for ref in item:
                        target = ref.partition("@")[2]
                        name = target.split(".", 1)[1] if "." in target else ""
                        # referensi `alias@ns.nama` yang namanya tidak ada akan
                        # membuat Bedrock diam-diam tidak menggambar apa pun.
                        if name not in screen:
                            problems.append(f"referensi menggantung: {ref}")
            # layar kedua: pastikan tertulis dan referensinya utuh
            if DDS_PATH not in names:
                problems.append(f"{DDS_PATH} tidak ditulis")
            else:
                dds_screen = json.loads(z.read(DDS_PATH))
                dimgs = {k: v for k, v in dds_screen.items()
                         if isinstance(v, dict) and v.get("type") == "image"}
                if len(dimgs) != len(panels):
                    problems.append(f"dds control gambar {len(dimgs)} != panel {len(panels)}")
                for k, v in dimgs.items():
                    if v["texture"] + ".png" not in names:
                        problems.append(f"dds tekstur hilang untuk {k}")
                if DDS_TOP_HALF not in dds_screen:
                    problems.append("dds panel_top_half tidak ada")
                else:
                    for item in dds_screen[DDS_TOP_HALF]["modifications"][0]["value"]:
                        for ref in item:
                            target = ref.partition("@")[2]
                            nm = target.split(".", 1)[1] if "." in target else ""
                            if nm not in dds_screen:
                                problems.append(f"dds referensi menggantung: {ref}")
    if problems:
        for p in problems[:10]:
            print(f"VALIDASI GAGAL: {p}")
        return 1

    report = {
        "pack": str(final),
        "bytes": final.stat().st_size,
        "panel": len(panels),
        "tekstur": written,
        "layar": [SCREEN_PATH, DDS_PATH],
        "panel_list": [
            {"cp": f"U+{p['cp']:04X}", "char": p["ch"], "src": p["rel"],
             "ukuran": [p["img_w"], p["height"]], "ascent": p["ascent"]}
            for p in panels
        ],
    }
    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"OK  {final}  ({final.stat().st_size:,} byte)")
    print(f"    panel     : {len(panels)}")
    print(f"    tekstur   : {written} di {TEXTURE_DIR}")
    print(f"    layar     : {SCREEN_PATH} + {DDS_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
