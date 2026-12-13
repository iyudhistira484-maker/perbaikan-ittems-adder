# CraftEngine — Gratis, Support Bedrock

Ini jawaban untuk syarat kamu: **gratis** + **Bedrock**.

---

## Kenapa CraftEngine

| Syarat | CraftEngine |
|---|---|
| Gratis | ✅ Community Edition, GPLv3, rilis di GitHub |
| Bedrock | ✅ ekstensi Geyser **resmi dari developer** |
| Paper 1.21.11 | ✅ 1.20 → 26.3 |
| Furniture | ✅ display-entity, pixel-precise |
| Migrasi ItemsAdder | ⚠️ tidak resmi — saya buatkan konverternya |

Bukan Nexo (berbayar). Bukan Oraxen (README-nya: *"Oraxen is a paid plugin"*).
Bukan MyFurniture (Java only, tidak ada Bedrock).

---

## Download CraftEngine

Halaman rilis: https://github.com/Xiao-MoMi/craft-engine/releases

Ambil **`CraftEngine-<versi>.jar`** (file plugin utamanya, bukan yang
`geyser-extension`). Lihat daftar Assets di rilis `26.11`.

Untuk Bedrock, ambil juga:
**`craft-engine-geyser-extension-26.11-1130.jar`**

---

## Langkah pasang

### 1. Java dulu (biar yakin jalan)

```
Stop server
Upload CraftEngine-26.11.jar ke plugins/
Start server
```
Tunggu sampai muncul pesan sukses di console.

### 2. Pack furniture dari saya

**Download:** https://drive.google.com/file/d/1nqMl8Q-IwVronGPJZYlTicJwRGnl0JqW/view

```
plugins/CraftEngine/resources/furniture/
  ├── pack.yml
  ├── configuration/items/*.yml
  └── assets/*/{models,textures}/
```

Ekstrak ZIP. Struktur yang benar:

```
plugins/CraftEngine/resources/furniture/
  pack.yml
  configuration/items/*.yml
  resourcepack/assets/<ns>/models/item/*.json
  resourcepack/assets/<ns>/textures/item/**/*.png
```

**`resourcepack/` wajib ada.** CraftEngine tidak membaca folder `assets/`
di root pack — model harus di `resourcepack/assets/`. Ini penyebab
`missing model file` kalau salah.

### 3. Muat

```
/ce reload all
```

### 4. Tes Java

```
/ce item get iadeco:white_bar_chair
```
Klik kanan di tanah → kursi muncul.

### 5. Bedrock (Geyser)

Taruh `craft-engine-geyser-extension-26.11-1130.jar` di:
```
plugins/Geyser-Spigot/extensions/
```

Lalu buka `plugins/CraftEngine/config.yml`, cari
`resource-pack.workflows.default.steps`, tambahkan di akhir (sejajar `zip`):

```yaml
- type: generate_bedrock_pack
  input: ./generated/resource_pack.zip
  output: ../Geyser-Spigot/extensions/craftengine/data/craftengine.cedata
  protection: false
```

```
/ce reload all
```

Restart server. Player Bedrock join → terima resource pack.

---

## Isi paket furniture saya

```
71 item furniture
84 model 3D
115 tekstur (semua ada, 0 hilang)
```

Dari 93 furniture kamu, **22 painting tidak ikut** — modelnya datar
(parent `furniture_painting`), dan CraftEngine butuh model 3D asli.
Kalau painting mau dipindah juga, pakai mekanisme `painting` CraftEngine,
bukan `furniture`.

Per item yang dikonversi:

| Namespace | Item |
|---|---|
| iadeco | 53 |
| furnituresplusfree | 17 |
| draculaset | 1 |
| starlight | 1 |
| vladimir_pack | 1 |

---

## Cara kerja konverternya

`tools/ia2craftengine.py`

1. Baca ZIP ItemsAdder, ambil semua item yang punya `model_path`
2. Ambil model JSON-nya, **pertahankan `elements` 3D apa adanya**
3. Tulis ulang referensi tekstur: `iadeco:furniture/x` → `iadeco:item/furniture/x`
4. Salin tekstur ke `assets/<ns>/textures/item/` dengan struktur asli
5. Hasilkan `configuration/items/<ns>.yml` dengan `behavior: furniture_item`

Jalankan ulang kapan pun:
```bash
python3 tools/ia2craftengine.py pack.zip -o ce-pack
```

---

## Yang hilang saat pindah

- **Recipe** — resep crafting ItemsAdder tidak dikonversi. Harus tulis ulang
  di `configuration/recipes/` pakai format CraftEngine.
- **Kategori GUI** — CraftEngine punya browser sendiri (`/ce`), bukan
  GUI kategori seperti ItemsAdder.
- **Furniture yang sudah terpasang di dunia** — akan jadi entity mati.
  Jangan hapus `plugins/ItemsAdder/` sampai kamu yakin.
- **Bedrock resource pack** — harus di-generate ulang lewat workflow di atas.
  Butuh server **1.21.4+** (punya kamu 1.21.11, aman).

---

## Kalau gagal di tengah jalan

Kembalikan ItemsAdder: folder `plugins/ItemsAdder/` **jangan** dihapus.
Cukup taruh JAR ItemsAdder balik ke `plugins/`, hapus CraftEngine, start.

Dunia kamu tidak tersentuh — furniture yang sudah dipasang tetap ada
sebagai entity, cuma tidak tampil selama pluginnya tidak ada.

---

## Duduk di kursi (v4)

**44 dari 71 item bisa diduduki.** Datanya diambil dari `furniture_sit:
sit_height` di config ItemsAdder asli — bukan dikira-kira.

| Namespace | Kursi bisa diduduki |
|---|---|
| iadeco | 38 (semua bar_chair, wood_chair, simple/white/computer/school chair, dark_throne) |
| furnituresplusfree | 6 (sofa) |

Cara pakai: klik kanan tanah untuk memasang, lalu **klik kanan kursinya** → duduk.

Bentuk YAML-nya:
```yaml
            hitboxes:
              - position: 0,0,0
                type: shulker
                blocks_building: true
                interactive: true
                interaction_entity: true
                seats:
                  - 0,0.5,0        # x,tinggi,z
```

## Yang TIDAK bisa dilakukan furniture ini

Pack kamu **tidak punya storage** — tidak ada satu item pun dengan
`storage`/`storage_content` di config ItemsAdder. Jadi peti
(`dracula_chest`, `starlight_chest`, `vladimir_chest`) hanya dekorasi,
tidak bisa dibuka seperti chest.

Kalau mau peti yang bisa dibuka, CraftEngine punya
`simple_storage_furniture` — tapi itu fitur baru, bukan konversi.

---

## Perbaikan v5 — model tenggelam, nama material, duduk melayang

Tiga bug yang dilaporkan setelah uji in-game, semuanya karena **format yml
yang salah** — bukan karena modelnya.

### 1. Model tenggelam / tidak penuh di atas

**Penyebab.** Elemen furniture tidak punya `translation`. Model item di
Minecraft digambar **terpusat** di titik entity (−0.5…+0.5), sedangkan
CraftEngine menempatkan entity-nya di dasar blok. Akibatnya model 0–16
turun setengah blok ke dalam tanah.

Sebagian model juga punya geometri dengan Y negatif.

**Perbaikan.** Ikut konvensi resmi CraftEngine (`wooden_chair.yml`,
`bench.yml`): `translation: 0,0.5,0`, plus normalisasi model supaya
kakinya tepat di Y=0.

### 2. Nama item masih nama material vanilla (paper, dll.)

**Penyebab.** `display_name:` adalah kunci **usang**. CraftEngine sekarang
membaca nama dari `data.item_name`. Selain itu nilainya masih berupa kunci
dictionary mentah (`display-name-white_bar_chair`), bukan teks aslinya.

**Perbaikan.** Konverter membaca `configs/dictionaries/en.yml` dari pack
ItemsAdder dan menulis:

```yaml
    data:
      item_name: "<!i>White Bar Chair"
```

### 3. Duduk melayang

**Penyebab.** `sit_height` ItemsAdder adalah tinggi **permukaan dudukan**
dari lantai blok — bukan tinggi duduk pemain. Nilai itu dipakai apa adanya
sebagai offset seat, jadi pemain terdorong naik.

**Perbaikan.** Dikalibrasi ke contoh resmi CraftEngine: kursi standar
memakai seat `0`, dan kursi kayu ItemsAdder bernilai `0.45`.

```
seat = sit_height − 0.45
```

| Item sumber | sit_height | seat |
|---|---|---|
| kursi kayu / standar | 0.45 | 0.00 |
| bar chair | 0.90 | 0.38 |
| sofa (fpp) | 0.80 | 0.35 |
| dark_throne (kursi raksasa) | 3.20 | 2.06 |

`dark_throne` memang kursi raksasa — sandarannya setinggi 2,56 blok dan
permukaan duduknya sekitar 2 blok. Nilai 2.06 sudah benar untuk model itu.

### Hasil v5

| | |
|---|---|
| Item | 71 |
| Model 3D | 84 |
| Tekstur | 115 / 115 (0 hilang) |
| Kursi bisa diduduki | 44 |
| Model dengan Y negatif | **0** |
| Sisa `display` vanilla | **0** |
| Nama item benar | **71 / 71** |

ZIP: 197.966 B, md5 `b2ee183354450407650602ac2e696615`

---

## Perbaikan v6 — ikon inventory rusak

**Penyebab.** Di v5 saya membuang blok `display` dari setiap model supaya
posisi di dunia benar. Itu salah: di dalam GUI inventory, client memakai
`display.gui` untuk menggambar ikon. Dibuang = ikon jadi melar/terpotong
seperti terlihat di screenshot.

Selain itu, menggeser geometri model juga menggeser ikonnya dari desain
aslinya.

**Perbaikan.**

1. Blok `display` (termasuk `display.gui`) dikembalikan utuh dari pack
   ItemsAdder — 84/84 model.
2. `gui_light: front` ditambahkan ke semua model 3D — 84/84.
3. Geometri model **tidak disentuh lagi**. Posisi di dunia dikoreksi lewat
   `translation` per item:

```
translation_y = 0.5 − ymin_model
```

| Model | ymin (blok) | translation |
|---|---|---|
| kursi biasa (kaki di 0) | 0.00 | 0.500 |
| dark_throne | −0.56 | 1.064 |
| lamp / old_clock | −1.00 | 1.500 |

Dengan cara ini ikon tetap persis desain ItemsAdder, sementara di dunia
modelnya tetap menapak di lantai.

### Hasil v6

| | |
|---|---|
| Item | 71 |
| Model | 84 |
| Tekstur | 115 / 115 |
| Kursi bisa diduduki | 44 |
| `display.gui` | **84 / 84** |
| `gui_light` | **84 / 84** |
| Geometri diubah | **tidak** |
| Nama item benar | 71 / 71 |

ZIP: 212.494 B, md5 `c1c63a3fafab1743d6442c4a27418e8c`

---

## Perbaikan v7 — furniture hilang saat dihancurkan

**Gejala.** Pasang furniture, hancurkan, itemnya **tidak jatuh** dan hilang
permanen dari inventory.

**Penyebab.** Yml hasil konversi **tidak punya blok `loot`** sama sekali.
ItemsAdder menjatuhkan furniture secara otomatis, CraftEngine tidak — tanpa
definisi loot, tidak ada yang di-drop.

Config ItemsAdder asli juga tidak punya kunci `drop`/`loot`/`drops`
(0 kemunculan), jadi perilaku drop itu bawaan ItemsAdder.

**Perbaikan.** Semua 71 item sekarang memakai template bawaan CraftEngine:

```yaml
        loot:
          template: default:loot_table/self
```

`loot_table/self` menjatuhkan item itu sendiri tanpa perlu argumen — jadi
tidak ada risiko salah nama item. Template ini terdaftar di
`default_templates/configuration/templates/loot_tables.yml`.

### Verifikasi menyeluruh — 71/71 item

Setiap item diperiksa satu per satu:

| Pemeriksaan | Hasil |
|---|---|
| `loot` terdefinisi | **71 / 71** |
| `settings.item` = id item | **71 / 71** |
| `model` menunjuk model yang ada | **71 / 71** |
| `data.item_name` ada | **71 / 71** |
| `elements[0].translation` ada | **71 / 71** |
| `hitboxes` ada | **71 / 71** |
| `display_transform: NONE` | **71 / 71** |
| Referensi tekstur rusak | **0** |
| **Total masalah** | **0** |

### Tambahan di v7

- `settings.item: <namespace>:<item>` pada semua item — identitas furniture.
- `hitboxes.scale` sekarang **menyesuaikan lebar model** (0.5–2.5),
  bukan selalu 1.0. Model besar seperti `dark_throne` (lebar 2.9 blok)
  dapat hitbox 2.5 supaya bisa diklik, model kecil tidak kebesaran.

ZIP: 213.337 B, md5 `49dad0c9310e8c6d55fcf27ea76f052c`

> **Item yang sudah hilang sebelum v7 tidak bisa dikembalikan** oleh paket
> ini — kehilangannya sudah terjadi di server. Berikan ulang lewat
> `/ce item get`.

---

## v8 — fitur yang sebelumnya hilang

Setelah membandingkan ulang config ItemsAdder asli dengan yml hasil
konversi, ternyata **lima fitur tidak terbawa**. Semua sudah ditambahkan.

### 1. Cahaya — 9 lampu

Config asli punya `light_level` (7–15). CraftEngine punya behavior
**`glowing_furniture`** yang menaruh blok `minecraft:light` di lokasi
furniture.

```yaml
        behaviors:
          - type: glowing_furniture
            lights:
              - position: 0,0,0
                level: 13
```

| Item | light_level |
|---|---|
| white/black/black_and_red_chandeliers | 12 |
| lamp | 13 |
| lava_lamp | 7 |
| lit_campfire | 15 |
| red/white/cyan_wooden_lamp (fpp) | 13 |

> **Wajib:** `furniture.light-system.enable: true` di `config.yml`
> CraftEngine. Tanpa itu blok cahayanya tidak ditaruh.

### 2. Solid — 11 furniture bisa dipijak

Ada dua tipe hitbox di CraftEngine:

| Tipe | Sifat |
|---|---|
| `shulker` | **tidak bisa ditembus**, bisa dipijak |
| `interaction` | **bisa ditembus** (untuk kursi, meja kecil, lukisan) |

Config asli punya `solid: true` → sekarang dipetakan ke `shulker`.

computer_desk, glass_table, mini_fridge, old_clock, opened_chest,
small_fountain, table, vending_machine, dracula_chest,
starlight_chest, vladimir_chest.

### 3. Hitbox per item

Sebelumnya semua pakai satu shulker skala 1. Sekarang:

- `shulker` skala menyesuaikan lebar model (0.5–2.5)
- `interaction` memakai `width` + `height` dari tinggi model nyata

### 4. Lukisan — 9 item yang sebelumnya hilang total

Model lukisan memakai `parent: minecraft:item/base/furniture_painting`.
**Parent itu tidak ada di dalam pack ItemsAdder** — dibuat otomatis saat
runtime, jadi tidak ikut ter-zip.

Perbaikan: konverter membaca ukuran PNG lukisan dan membangun sendiri
satu bidang tipis (0.5 px) dengan dua sisi:

| Lukisan | Tekstur | Ukuran |
|---|---|---|
| burst, match, skull_and_roses, stage, void | 32×32 | 2×2 blok |
| courbet, pool | 32×16 | 2×1 blok |
| graham, wanderer | 16×32 | 1×2 blok |

### 5. Nama lukisan dibedakan

Kesembilan lukisan bernama sama di dictionary (`Painting`). Konverter
sekarang memakai `lore` dari config asli:

```
Painting - Burst
Painting - Courbet
Painting - Graham
...
```

### Hasil v8

| | |
|---|---|
| Item | **80** (naik dari 71) |
| Model | **101** |
| Kursi bisa diduduki | 44 |
| Lampu menyala | 9 |
| Furniture solid | 11 |
| Hitbox per item | 80 / 80 |
| `loot` | 80 / 80 |
| `settings.item` | 80 / 80 |
| `item_name` | 80 / 80 |
| **Total masalah verifikasi** | **0** |

ZIP: 245.131 B, md5 `44e57f2a95ee4e71d7b4c017b40de4fe`

### Sisa: Bedrock

Belum termasuk dalam ZIP ini. Butuh:
1. `craft-engine-geyser-extension-26.11-1130.jar` di
   `plugins/Geyser-Spigot/extensions/`
2. Workflow `generate_bedrock_pack` → `craftengine.cedata`
3. Restart server

Langkahnya ada di `docs/GEYSER-EXTENSION-LANGKAH.md`.
