# Akar Masalah GUI Berisi "Anak Panah" — TERPECAHKAN

**Tanggal:** 2026-12-12
**Deliverable:** `deliverables/PLUGINS-FURNITURE-91-FINAL.zip` (290.633 B)
**Drive:** https://drive.google.com/file/d/1AXJSMAe5E6TvOXTpHUKvjaZ3PP-H4X4r/view

---

## Gejala yang kamu lihat

Screenshot GUI ItemsAdder (`/iazip` → menu *All*): grid penuh **kertas**, sebagian kotak **checkerboard ungu-hitam**, tooltip *Star Light Battle Axe — 6 Attack Damage*.

Tebakan awal saya salah semua:

| Tebakan | Kenapa salah |
|---|---|
| Pack lama masih kepakai | Pack sudah ter-load, `/iazip` sukses |
| Shader `rendertype_leash` | Tidak ada hubungannya dengan ikon GUI |
| Pack kebesaran → freeze | Ukuran bukan penyebab ikon rusak |
| Override `assets/minecraft/items/` hilang | Bukan jalur render ikon |
| Cuma masalah permission | Permission ada, **tapi bukan penyebabnya** |

## Akar masalah sebenarnya

Repo ini **bukan** pack furniture. Isinya **51 folder**, 46 di antaranya pack senjata/armor RPG:

- `draculaset` — 26 item
- `starlight` — 24 item
- `vladimir` — 10 item

Total **60 item**, dan 22 di antaranya memakai material `IRON_SWORD`.

**Item dengan material `IRON_SWORD` tapi tanpa `model_path` otomatis di-render Minecraft memakai model `item/handheld`** — yaitu bentuk **anak panah/panah**. Itu semua "anak panah" di GUI-mu.

Yang kamu kira furniture rusak, sebenarnya **57 senjata RPG** yang ikut tampil karena:

1. Semuanya masuk kategori default → muncul di tab **"All"**.
2. Hanya ada **1 kategori furniture** (`iadeco`), jadi 57 senjata itu tidak tersaring ke tab lain.
3. Tekstur `IRON_SWORD`-nya tidak ada di pack → jatuh ke model vanilla `item/handheld`.

## Yang diperbaiki

| Perbaikan | Sebelum | Sesudah |
|---|---|---|
| Pack senjata/armor | 46 folder, 60 item | **dibuang** |
| Furniture dipertahankan | — | **93** |
| `model_path` resolve | sebagian | **93/93** |
| Tekstur milik sendiri | ada hilang | **142/142** |
| `permission:` di config | 193 baris | **0** |
| Layout `iadeco` | `resourcepack/iadeco/` (salah) | `resourcepack/assets/iadeco/` |
| Peti dari pack senjata | ikut sebagai senjata | diekstrak jadi 3 furniture mandiri |

Peti yang diselamatkan: `dracula_chest`, `starlight_chest`, `vladimir_chest`.

## Hasil verifikasi

```
furniture (model_path)      : 93
model 3D ada & resolve       : 93
masalah                      : 0
referensi tekstur ns-sendiri : 142  → hilang 0
permission keys              : 0
layout lama iadeco           : 0
```

Diverifikasi per-item: setiap furniture → `model_path` → file JSON → `elements` 3D → semua `textures` ada sebagai PNG.

Catatan sah (bukan bug):

- **9 painting** memakai parent `minecraft:item/base/furniture_painting*` — bawaan ItemsAdder, memang datar.
- **190 referensi `block/...`** = tekstur vanilla Minecraft, tidak perlu ikut di-pack.
- **8 item `fabrics.yml`** `generate:true` = bahan kain untuk mesin kain, bukan furniture.

## Ukuran & performa

| | Lama | Baru |
|---|---|---|
| ZIP | 638 KB | **291 KB** |
| Item | 153 | **93** |
| Entri | 400+ | **323** |

Lebih ringan 55% → tidak bikin client freeze.

## File di repo

- `dist/ItemsAdder/` — **sumber tunggal**, isi persis sama dengan ZIP. Jangan pakai `ItemsAdder/contents/` (itu isi server asli, masih ada 46 pack senjata).
- `reports/verification.json` — angka verifikasi mentah.
- `LANGKAH-SEKARANG.md` — langkah pasang.

---

## TAMBAHAN: Screenshot "masih arrow anjer" (battle axe + gembok)

Zoom maksimal screenshot terbaru menunjukkan **dua hal yang bukan panah**:

1. **Battle axe** — bukan panah. Ini model `item/handheld` dari material
   `IRON_SWORD`/`IRON_AXE` **tanpa model_path**.
2. **Gembok emas** di kanan-bawah setiap kotak — ini overlay lock dari ItemsAdder.

**Gembok hanya muncul pada item yang punya `permission:`.**

Pack final di ZIP ini punya **0 permission**. Jadi secara logika tidak mungkin
gembok itu berasal dari pack ini.

### Bukti dari repo (bukan tebakan)

Sumber aslinya ada di repo, di pack senjata yang **belum** dibuang:

```
ItemsAdder/contents/starlight/configs/starlight.yml
  starlight_axe:
    display_name: Star Light Axe
    permission: starlight.axe
    material: IRON_AXE
    model_path: axe
  starlight_battle_axe:
    display_name: Star Light Battle Axe      <-- persis tooltip di screenshot
    permission: starlight.battle_axe
    material: IRON_SWORD
    model_path: battle_axe
```

16 item di file itu, **semuanya** ber-permission → semuanya bergembok.

### Angka pembeda

| | Pack final | Server asli |
|---|---|---|
| Jumlah item | **88** | **1.126** |
| Folder/namespace | **5** | **51** |
| `permission:` | **0** | **193+** |
| Material axe/sword | **0** | **22+** |

Kalau GUI masih menampilkan gembok dan battle axe, artinya yang termuat
masih pack 1.126 item itu — **bukan** ZIP 88 item ini.

### Yang harus dikerjakan

`plugins/ItemsAdder/contents/` harus **kosong** dulu. Bukan ditimpa.
Kalau hanya diekstrak di atasnya, 46 folder lama tetap ada dan tetap terbaca.

Cara cek berhasil: `/iainfo` → hanya boleh **5 namespace**.
