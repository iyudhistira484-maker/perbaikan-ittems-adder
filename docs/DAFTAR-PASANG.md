# Yang harus dipasang — daftar final

Ditanya 2026-12-12: *"yang harus ku pasang plugins apa aja?"*

---

## Jawaban: 2 berkas baru

| # | berkas | taruh di | ukuran |
|---|---|---|---|
| 1 | `BedrockBundler-0.2.1.jar` | `plugins/` | 677.367 B |
| 2 | `BedrockBundlerExtension-0.2.1.jar` | `plugins/Geyser-Spigot/extensions/` | 495.628 B |

Sisanya bukan plugin: 1 addon pack + 1 skrip.

---

## Tabel lengkap

| | barang | jenis | status | tindakan |
|---|---|---|---|---|
| 1 | **ItemsAdder** | plugin | ✅ sudah ada | **jangan disentuh** |
| 2 | **Geyser-Spigot** | plugin | ✅ sudah ada | set `enable-custom-content: true` |
| 3 | **Floodgate** | plugin | ✅ sudah ada | jangan disentuh |
| 4 | **ProtocolLib** | plugin | ✅ sudah ada | jangan disentuh |
| 5 | **BedrockBundler** | plugin | ❌ **baru** | **pasang** → `plugins/` |
| 6 | **BedrockBundlerExtension** | Geyser extension | ❌ **baru** | **pasang** → `extensions/` |
| 7 | **Furniture plus** | addon pack | ❌ baru | taruh → `plugins/ItemsAdder/contents/` |
| 8 | `apply_item_display.py` | skrip | ❌ baru | jalankan sekali (opsional) |
| 9 | **FurnitureLib** | plugin | ⚠️ ada | **rename** → `FurnitureLib-off` |

**Plugin baru: 2. Extension: 1. Addon pack: 1.**

---

## Urutannya (persis)

```
STOP server
│
├─ 1. rename  plugins/FurnitureLib  ->  plugins/FurnitureLib-off
│
├─ 2. taruh   BedrockBundler-0.2.1.jar           ->  plugins/
├─ 3. taruh   BedrockBundlerExtension-0.2.1.jar  ->  plugins/Geyser-Spigot/extensions/
│
START server   (BedrockBundler bikin config.yml sendiri)
│
├─ 4. edit plugins/BedrockBundler/config.yml
├─ 5. edit plugins/Geyser-Spigot/config.yml
│
STOP + START (restart penuh)
│
├─ 6. ekstrak Furniture plus  ->  plugins/ItemsAdder/contents/
├─ 7. /iazip
├─ 8. python3 apply_item_display.py --apply plugins/ItemsAdder/contents
├─ 9. /iazip
│
STOP + START (restart penuh)
│
└─ 10. /bedrockbundler status   ->  harus OK
```

⚠️ Langkah 9 dan langkah 5 wajib **restart penuh**. `/reload` tidak cukup —
Geyser hanya membaca konten saat start.

---

## Isi config yang harus diubah

### `plugins/Geyser-Spigot/config.yml`
```yaml
gameplay:
  enable-custom-content: true
```

### `plugins/BedrockBundler/config.yml`
```yaml
source: ITEMSADDER
auto-convert: true
furniture:
  enabled: true
  yaw-offset: 0
  y-offset: 0
pack-name: "PremiumSetup-Bedrock-v1"
```

### ⚠️ `plugins/Geyser-Spigot/custom_mappings/premium.json`
**Rename** jadi `premium.json.old`.

Kalau extension dipasang **dan** berkas ini tetap ada, Geyser mendaftarkan
item 2× → item duplikat/rusak.

---

## Yang TIDAK perlu dipasang

| | kenapa |
|---|---|
| CraftEngine | kamu sudah punya ItemsAdder — 2 engine = 2 pack berebut |
| Hyengine | 2 ⭐, mati 3 bulan |
| MyFurniture | Bedrock tidak didukung |
| Nexo + Scaffolding | berbayar |
| cutebear's furniture | cuma 13 item |
| Furniture pack berbayar | yang gratis sudah cukup untuk mulai |

---

## Syarat versi — cek dulu sebelum mulai

| kebutuhan | versi | cara cek |
|---|---|---|
| Paper | 1.21.4+ | `/version` |
| Java | 21+ | `/version` |
| Geyser | 2.11+ | `/geyser version` |
| ItemsAdder | 4.0.x | `/ia version` |

Kalau Geyser kamu di bawah 2.11, upgrade dulu — BedrockBundler tidak
akan jalan dan furniture tetap tidak muncul.

---

## Ringkas

```
Pasang  : BedrockBundler.jar + BedrockBundlerExtension.jar   (2 berkas)
Matikan : FurnitureLib                     (rename, jangan hapus)
Tambah  : Furniture plus                   (isi furniture, bukan plugin)
Ubah    : enable-custom-content: true      (Geyser)
Rename  : premium.json -> premium.json.old (cegah dobel)
```

Tidak ada yang perlu dibeli.
