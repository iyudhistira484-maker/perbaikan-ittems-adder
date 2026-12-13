# Diagnosa Log 03:53 (Server Bersih)

## 1. Pack `glyph-ce` TIDAK TERPASANG

Daftar `Loaded pack:` di log:

```
Loaded pack: default_assets
Loaded pack: remove_shulker_head
Loaded pack: internal
Loaded pack: furniture            <-- furniture ADA
Loaded pack: default_templates
Loaded pack: default_feature_populator
Loaded pack: legacy_armor
```

**`glyph-ce` tidak ada di daftar itu.**

Bukti kedua:

```
Loaded images in 6.77ms (55)
```

`55` = jumlah gambar bawaan CraftEngine saja. Kalau pack glyph terbaca,
angkanya **622**. Jadi pack 567 ikon itu **tidak dimuat sama sekali**.

### Kenapa

Kamu bilang "ubah plugins craftengine .bak udah ku ubah normal lagi".
Pack CraftEngine ada di folder **`plugins/CraftEngine/resources/`**,
BUKAN di `plugins/CraftEngine/`.

Struktur yang benar:

```
plugins/CraftEngine/
├── config.yml
├── commands.yml
└── resources/                  <-- pack masuk SINI
    ├── default_assets/
    ├── furniture/              <-- sudah benar
    ├── internal/
    └── glyph-ce/               <-- HARUS DI SINI
        ├── pack.yml
        ├── configuration/
        │   └── glyph.yml
        └── resourcepack/
            └── assets/glyph/textures/glyph/*.png
```

Kalau `glyph-ce/` ditaruh langsung di `plugins/CraftEngine/glyph-ce/`,
CraftEngine **tidak akan menemukannya** dan tidak memberi error.

Cara cek cepat:
```
plugins/CraftEngine/resources/glyph-ce/pack.yml   <- harus ada
```

Kalau `pack.yml` tidak ada di path itu, pack tidak akan pernah terbaca.

---

## 2. Furniture TIDAK muncul karena `items` = 189

```
Loaded items in 156.31ms (189)
Loaded furniture in 25.08ms (86)
```

- `86` furniture = 80 milikmu + 6 bawaan CE. **Furniture-mu TERBACA.**
- `189` items = item bawaan + item lain. Seharusnya **+80** kalau 80
  furniture item-mu terdaftar.

80 furniture-mu adalah `behavior: type: furniture_item`. Furnitur itu
butuh definisi `items:` juga. Kalau `items` cuma 189 tapi furniture 86,
kemungkinan 80 file `configuration/items/*.yml` juga tidak ikut.

**Tapi tunggu** — `furniture` pack ADA di daftar. Jadi pack-nya kebaca.

Kemungkinan lain: `items` 189 memang sudah termasuk 80 milikmu
(109 bawaan + 80). Ini **perlu dikonfirmasi** dari browser: buka `/ce`,
cari `white_bar_chair`. Kalau ada, items sudah benar.

---

## 3. ⚠️ PENYEBAB IKON HILANG — BUKAN GLYPH

Ini yang paling penting, dan **kamu sudah menemukannya sendiri**:

> "permasalah icon tadi ada di pack geyser, aku hapus udah normal"

**Kamu benar.** Dan log ini membuktikan kenapa. Perhatikan:

```
[Geyser-Spigot] [craftengine] Registered 441 custom item variants; skipped=0, failed=0.
[ForcePack] Size of resource pack: 2 MB
[ForcePack] Generated resource pack (https://www.dropbox.com/.../PremiumSetupTexturepack-1.21.4.zip...)
```

### Ada 2 resource pack bertabrakan

| Pack | Isi | Siapa yang kirim |
|---|---|---|
| **ForcePack** | `PremiumSetupTexturepack-1.21.4.zip` | ForcePack (paksa) |
| **CraftEngine** | pack buatan CE | CE `send-on-join` |

Keduanya punya `assets/minecraft/font/default.json`. Yang menang = yang
**terakhir diterapkan** client.

Kalau `PremiumSetupTexturepack` lebih dulu masuk, glyph CE mati.
Kalau dibalik, ikon ForcePack mati.

**Geyser menambah satu lapis lagi.** Pack Bedrock dari Geyser di-*inject*
sebagai pack terpisah. Kalau isinya punya definisi glyph yang sama,
salah satunya tertimpa.

### Konfigurasi yang berbahaya sekarang

```yaml
resource-pack:
  override-uniform-font: true       # menimpa uniform.json
  delivery:
    kick-if-declined: true          # player DITENDANG kalau tolak pack
```

`kick-if-declined: true` + 2 pack bertabrakan = client bisa dapat pack
campur, dan itu yang bikin ikon jadi kotak.

---

## 4. Hal lain yang perlu dibereskan

### BedrockBundler MATI

```
[BedrockBundler] Neither Nexo nor ItemsAdder is installed; BedrockBundler is disabled.
```

Plugin ini **hanya mendukung Nexo & ItemsAdder**. CraftEngine tidak
didukung. Jadi plugin ini tidak berguna dan **bisa dihapus** dari
`plugins/`. Tidak akan ngapa-ngapain.

### `update-skript` versi lama

```
[CraftEngine] Update Skript to v2.15.0 or newer (Current: 2.12.2)
```

Tidak fatal. Hanya beberapa fitur Skript CE tidak aktif.

### Furniture-script Skript jalan normal

```
[Skript] Loaded 21 scripts with a total of 67 structures
[Citizens] Loaded 48 NPCs
```

NPC ada 48. Kalau ikon NPC hilang, itu juga karena font pack, bukan NPC-nya.

---

## Ringkasan tindakan

| # | Masalah | Tindakan |
|---|---|---|
| 1 | `glyph-ce` tidak dimuat | Pindahkan ke `plugins/CraftEngine/resources/glyph-ce/` |
| 2 | Ikon hilang | Sudah beres (kamu hapus pack Geyser) |
| 3 | 2 pack bertabrakan | Matikan ForcePack ATAU arahkan ke pack CE |
| 4 | BedrockBundler sia-sia | Hapus dari `plugins/` |
| 5 | `items` 189 | Cek `/ce`, cari `white_bar_chair` |

### Setelah pack glyph dipasang di tempat benar

```
Loaded images in ... (622)      <- HARUS 622
Loaded pack: glyph-ce           <- HARUS muncul
```

Kalau `622` muncul tapi ikon masih kotak, berarti tabrakan pack (no. 3).
Kalau `55` masih muncul, pack masih di tempat salah (no. 1).

---

# STATUS AKHIR (04:0x) — FURNITURE DIBATALKAN

User: **"gajadi, ga ku kasih furniture"**

Artinya seluruh pipeline furniture + glyph di bawah ini **tidak dipakai**:

| Item | Status |
|---|---|
| `craftengine-furniture.zip` (v11, 80 item) | ❌ tidak dipakai |
| `glyph-ce-untuk-craftengine.zip` (567 ikon) | ❌ tidak dipakai |
| `config-craftengine-BEDROCK.yml` | ❌ tidak dipakai |
| 7 codepoint offset dipindah ke `U+F900..F906` | ❌ tidak perlu |
| Kategori / browser `/ce` | ❌ tidak perlu |

## Yang tetap berlaku

Ikon scoreboard & NPC **sudah normal** karena user menghapus pack
Geyser. Penyebabnya memang tabrakan resource pack, bukan glyph
CraftEngine.

Jadi **tidak ada yang perlu dipasang**. Server sudah kembali normal
tanpa perubahan config CraftEngine sama sekali.

## Pelajaran yang disimpan

1. Pack CraftEngine WAJIB di `plugins/CraftEngine/resources/<nama>/`.
   Salah tempat = tidak error, tidak dimuat.
2. Tabrakan `font/default.json` antar resource pack adalah penyebab
   ikon jadi kotak — bukan kerusakan plugin.
3. `enable: false` pada `image.offset-characters` **crash** (NPE di
   `NetworkTagDataSerializer.writeOffsetFont`). Jangan diulang.
4. `BedrockBundler` hanya mendukung Nexo/ItemsAdder — tidak berguna
   untuk CraftEngine.
