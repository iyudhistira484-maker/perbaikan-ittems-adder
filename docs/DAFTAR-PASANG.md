# Daftar pasang FINAL

Ditanya lagi 2026-12-12. Ini versi ringkas setelah semua keputusan diambil.

---

## Jawaban: **2 file**

| # | file | taruh di | ukuran |
|---|---|---|---|
| 1 | `BedrockBundler-0.2.1.jar` | `plugins/` | 677.367 B |
| 2 | `BedrockBundlerExtension-0.2.1.jar` | `plugins/Geyser-Spigot/extensions/` | 495.628 B |

Itu **satu-satunya plugin baru**. Selesai.

---

## Sudah ada — jangan disentuh

| plugin | status |
|---|---|
| **ItemsAdder 4.0.18** | ada di Drive kamu (MD5 `817e0a1e…`) |
| **Geyser-Spigot** | ada |
| **Floodgate** | ada |
| **ProtocolLib** | ada |

---

## Dimatikan

| | tindakan |
|---|---|
| **FurnitureLib** | rename → `FurnitureLib-OFF` |

2.522 armor stand tanpa model 3D. Tak bisa diselamatkan.

---

## Bukan plugin — tapi wajib

| # | barang | taruh di |
|---|---|---|
| 3 | **furniture pack bertekstur** (Workshop Six / Furniture plus) | `plugins/ItemsAdder/contents/` |
| 4 | `scan_furniture.py` + `apply_item_display.py` | mana saja, lalu jalankan |

---

## Mengubah config

```yaml
# plugins/Geyser-Spigot/config.yml
gameplay:
  enable-custom-content: true
```

```yaml
# plugins/BedrockBundler/config.yml
source: ITEMSADDER
auto-convert: true
furniture:
  enabled: true
pack-name: "PremiumSetup-Bedrock-v1"
```

```
rename: plugins/Geyser-Spigot/custom_mappings/premium.json  ->  premium.json.old
```

⚠️ Kalau tidak di-rename: extension + `premium.json` (489 CMD) = Geyser
mendaftarkan item **2×** → duplikat.

---

## Yang TIDAK perlu

| | kenapa |
|---|---|
| CraftEngine | 2 engine = 2 pack berebut |
| Hyengine | 2 ⭐, mati 3 bulan |
| MyFurniture | Bedrock tidak didukung |
| Nexo + Scaffolding | berbayar |
| cutebear's furniture | 13 item saja |
| BedrockBundler | ← ini **perlu**, jangan dikira tidak |

---

## Cek versi dulu

| | butuh | perintah |
|---|---|---|
| Java | 21+ | `/version` |
| Geyser | **2.11+** | `/geyser version` |
| ItemsAdder | 4.0.x | `/ia version` |

Geyser di bawah 2.11 → BedrockBundler diam saja.

---

## Ringkas satu blok

```
PASANG   BedrockBundler.jar              -> plugins/
         BedrockBundlerExtension.jar     -> extensions/
MATIKAN  FurnitureLib                    -> rename -OFF
TARUH    furniture pack                  -> ItemsAdder/contents/
UBAH     Geyser enable-custom-content    -> true
UBAH     BedrockBundler config           -> source: ITEMSADDER
RENAME   premium.json                    -> .old
JALANKAN scan_furniture.py, apply_item_display.py
         /iazip
RESTART PENUH
```

Biaya: **Rp0**
