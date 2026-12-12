# Pack furniture FINAL — 67 furniture

**3 → 67.** Bukan daftar link. Sudah diunduh, dikonversi, dan diverifikasi.

---

## Download langsung

```
https://drive.google.com/uc?export=download&id=1xq2CEv4v6oR9NDXhK23XmSRTVhBKyXh4
```

`Furniture-67-ItemDisplay.zip`
524.487 B · 273 file · MD5 `ff9874c6014f714de6c88a4386ed8e26`

---

## Isi

| Pack | Furniture | Asal | Lisensi |
|---|---|---|---|
| **iadeco** | **64** | repo resmi `github.com/ItemsAdder/OtherPacks` | publik, dibuat tim ItemsAdder |
| draculaset | 1 | repo sendiri | punyamu |
| starlight | 1 | repo sendiri | punyamu |
| vladimir | 1 | repo sendiri | punyamu |
| **TOTAL** | **67** | | |

### Apa saja dari iadeco

- **16 kursi kayu** (semua warna: oak, spruce, black, white, dll)
- **16 bar chair / stool**
- 1 kursi sekolah, 1 kursi putih, 1 kursi komputer, 1 kursi sederhana
- **9 lukisan** (burst, courbet, graham, match, pool, skull, stage, void, wanderer)
- 3 chandelier (black, black-red, classic)
- Meja: kaca, kayu, komputer, 2 meja lain
- Dekorasi: lampu, lava lamp, TV, monitor, mini fridge, vending machine,
  mesin kopi, jam kuno, peti terbuka, air mancur kecil, dark throne,
  campfire nyala

**38 di antaranya BISA DIDUDUKI** (`furniture_sit`) — kursi benar-benar
bisa dipakai duduk, bukan pajangan.

---

## Semua sudah siap Bedrock

```
furniture     : 67
item_display  : 67   <- 100%
sisa armor_stand : 0
adjust_legacy_model : 67
```

Artinya:

- **Java**: posisi model identik dengan aslinya (`adjust_legacy_model`
  mengompensasi pergeseran armor_stand → item_display)
- **Bedrock**: bisa dirender Geyser, bisa dikonversi BedrockBundler

Tidak ada satu pun yang tertinggal `armor_stand`.

---

## Pasang — 4 langkah

Ekstrak **4 folder** ke `plugins/ItemsAdder/contents/`:

```
plugins/ItemsAdder/contents/
├── draculaset/     (sudah ada dari ZIP sebelumnya — timpa, isinya sama)
├── iadeco/         <- BARU, ini yang berisi 64 furniture
├── starlight/      (sudah ada — timpa)
└── vladimir/       (sudah ada — timpa)
```

Lalu konsol:

```
1. /iareload
2. /iazip
3. restart server       <- WAJIB PENUH
```

`/iareload` memunculkan 67 furniture baru. `/iazip` membangun ulang
resourcepack Java. Restart penuh membuat Geyser + BedrockBundler
membangun ulang bundle Bedrock.

---

## Tes

```
/iagive <namamu> iadeco:simple_chair 1
/iagive <namamu> iadeco:black_wood_chair 1
/iagive <namamu> iadeco:tv 1
```

Klik kanan ke lantai. Kursi → klik kanan lagi untuk **duduk**.

Bedrock: masuk, tunggu pack, lakukan hal yang sama.

---

## Sebelum pasang

Update ProtocolLib dulu:

```
https://github.com/dmulloy2/ProtocolLib/releases/download/dev-build/ProtocolLib.jar
```

Kalau tidak, warning ItemsAdder `Outdated builds break custom entity
mount bones` masih berlaku — dan **mount bones** itu persis yang dipakai
`furniture_sit` untuk duduk. 38 kursi ini bergantung padanya.

---

## Kenapa bukan yang lain

| kandidat | jumlah | kenapa tidak dipakai |
|---|---|---|
| Furniture & Lighting (BuiltByBit) | 500+ | **$19.99**, bukan free |
| Medieval Furnitures Plus | 22 | **$16.00** |
| Rustik Library | 19 | **$14.00** |
| Workshop Six free | 5 | cuma 5, butuh config manual |
| All The Furniture! | 247 | butuh Java 26.3 — server 1.21.11 |
| **iadeco** | **64** | **gratis, resmi, format v4, cocok** |

iadeco satu-satunya yang lolos semua syarat: gratis, banyak, resmi,
format ItemsAdder v4, dan bisa dikonversi ke `item_display`.

---

## PREVIEW (gambar)

### 64 furniture iadeco — semua terlihat
```
https://drive.google.com/file/d/1E0b1l8svp5wFIYpvIrZpoaLrym3f-f1u/view
```
Langsung buka gambarnya:
```
https://drive.google.com/uc?export=download&id=1E0b1l8svp5wFIYpvIrZpoaLrym3f-f1u
```

### 3 chest RPG
```
https://drive.google.com/file/d/1-wtXlUqe8UJj9-ZRSIJqw0387lmWwhol/view
```
```
https://drive.google.com/uc?export=download&id=1-wtXlUqe8UJj9-ZRSIJqw0387lmWwhol
```

File lokal:
- `deliverables/iadeco-ALL-64.png` (1.189 KB, 1968×2420)
- `deliverables/chest-3-preview.png` (204 KB, 1320×654)
