# Konversi Penuh Java → Bedrock 26.70

Satu pack Bedrock berisi **semua** yang bisa dikonversi dari
`PremiumSetupTexturepack-1.21.4+ (1).zip`.

## Hasil

| File | Ukuran | Tujuan |
|---|---|---|
| `PremiumSetup-Bedrock-26.70.mcpack` | **3,0 MB** | `plugins/Geyser-Spigot/packs/` |
| `custom_mappings/premium.json` | 125 KB | `plugins/Geyser-Spigot/custom_mappings/` |

**1.913 file di dalam pack:**

| Bagian | Jumlah | Keterangan |
|---|---|---|
| `textures/guis/` | **941** PNG | emote, ikon menu, prefix, tag, panel RPG |
| `textures/items/` | **958** PNG | ikon item, toolskin, prison, rpg, factories |
| `font/glyph_XX.png` | **12** halaman | 568 glyph PUA |
| `textures/item_texture.json` | 394 shorthand | ikon untuk mapping Geyser |
| `manifest.json` | — | format v2, `min_engine_version [1,26,70]` |

Rekonsiliasi: 941 + 958 + 12 = **1.911 PNG**. Cocok, tidak ada file yatim.

## Yang dikonversi

### 1. Tekstur vanilla (j2b.py)
1.505 file dari `assets/minecraft/textures/`:

| Java | Bedrock |
|---|---|
| `textures/block/` | `textures/blocks/` |
| `textures/item/` | `textures/items/` |
| `textures/gui/` | `textures/gui/` |
| `textures/entity/`, `environment/`, `particle/`, `misc/`, `map/` | nama sama |

`.mcmeta` animasi → `flipbook_textures.json`. `en_us.json` → `texts/en_US.lang`.
**0 file dilewati, 0 nama atlas yang bentrok.**

Satu perbaikan penting: Java memakai `textures/item/` (singular), Bedrock memakai
`textures/items/` (plural). Tanpa normalisasi ini, seluruh 958 tekstur item akan
ditimpa tekstur vanilla Bedrock.

### 2. Glyph PUA → halaman font
568 karakter `U+E100–U+F8FF` dipetakan ke `font/glyph_XX.png` (16×16 sel, 512×512 px,
sel 32 px). Bedrock **tidak** memakai `font/default.json` — hanya PNG halamannya.

Termasuk `glyph_E1.png` = 23 emote (begging, clown, crying, heart, skull, thumbup …).

### 3. Ikon CustomModelData → `textures/items/premium/`
394 ikon unik untuk **493 definisi** (`paper` 271, toolskin 12 base item × 17 = 204,
`wooden_hoe` 1). Setiap `icon` di mapping Geyser diverifikasi ada di
`item_texture.json` — **0 yang hilang**.

## Instalasi

```
1. Stop server
2. Upload:
     plugins/Geyser-Spigot/packs/PremiumSetup-Bedrock-26.70.mcpack
     plugins/Geyser-Spigot/custom_mappings/premium.json
3. plugins/Geyser-Spigot/config.yml:
     gameplay:
       enable-custom-content: true
4. Start server
5. Pemain Bedrock keluar-masuk lagi
```

Langkah 2 bagian `custom_mappings` **wajib** kalau ingin 493 ikon item custom
muncul. Tanpa mapping itu, ikon tetap ada di pack tapi Geyser tidak tahu harus
memasangkannya ke item mana.

## Yang tidak bisa dikonversi — dan alasannya

| Konten | Alasan |
|---|---|
| **315 GUI DeluxeMenus** | Bedrock tidak bisa mengganti latar container inventory. Tidak ada mekanisme di API Bedrock. |
| **66 model furniture** | FurnitureLib memakai ArmorStand + tag `Marker:1b`; Bedrock tidak merender item di armor stand bertanda Marker. Dinyatakan *Can't Fix* oleh Geyser. |
| **Model 3D / animasi** | Semua model di pack ini flat (`item/generated` / `item/handheld`), jadi tidak ada geometri hilang — tapi toolskin tampil sebagai ikon datar, bukan model 3D berayun. |
| **`font/default.json`** | Format Java; Bedrock memakai halaman `glyph_XX.png` (sudah ditangani). |
| **`player_head` (CMD 1)** | Tekstur dinamis dari profil pemain, bukan PNG statis. |
| **Tint / colormap** | Bedrock memakai mekanisme `dyeable` berbeda; tidak dipetakan. |

## Regenerasi

```bash
python3 tools/build_full_bedrock_pack.py <pack.zip> \
        -o out/PremiumSetup-Bedrock-26.70.mcpack \
        -n "PremiumSetup Bedrock 26.70"
```

Skrip ini memanggil `build_bedrock_glyph_pack.py` dan `build_bedrock_cmd_pack.py`
serta `packconv/j2b.py`, lalu menggabungkan ketiga hasilnya menjadi satu pack
dengan satu `manifest.json`.

## Verifikasi

```bash
unzip -l PremiumSetup-Bedrock-26.70.mcpack | tail -3
python3 -c "import json,zipfile;z=zipfile.ZipFile('PremiumSetup-Bedrock-26.70.mcpack');\
print(json.loads(z.read('manifest.json'))['header']['min_engine_version'])"
```
Harus `[1, 26, 70]`.
