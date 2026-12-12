# Setup contents — 91 furniture siap Bedrock

`ItemsAdder/contents/` di repo ini sekarang **sudah lengkap dan siap pakai.**
Tidak perlu ekstrak ZIP apa pun lagi kalau kamu deploy dari repo.

---

## Status akhir

```
Pack di contents      : 51
Berkas .yml           : 107
Furniture total       : 91
  siap Bedrock        : 91   <- 100%
  perlu diubah        : 0
Bisa diduduki         : 50
Tidak ada file .bak
```

### Rincian 91 furniture

| Pack | Furniture | Asal |
|---|---|---|
| `iadeco` | **64** | repo resmi `ItemsAdder/OtherPacks` |
| `furnituresplusfree` | **24** | Furniture Plus Free 1.4.1 (Yasss) |
| `draculaset` | 1 | pack kamu sendiri |
| `starlight` | 1 | pack kamu sendiri |
| `vladimir` | 1 | pack kamu sendiri |
| **TOTAL** | **91** | |

Semua 91 sudah `entity: item_display` + `adjust_legacy_model`, jadi:
- **Java** — posisi identik dengan aslinya (tidak meleset)
- **Bedrock** — bisa dirender Geyser + dikonversi BedrockBundler

---

## Cara pakai

### Kalau deploy dari repo (paling mudah)

Salin seluruh isi `ItemsAdder/contents/` ke server:

```
repo:  ItemsAdder/contents/*  ->  server: plugins/ItemsAdder/contents/
```

Lalu di konsol:

```
/iareload
/iazip
restart server        <- WAJIB PENUH
```

### Kalau mau satu berkas

```
deliverables/PLUGINS-ItemsAdder-contents-v2.zip
17,2 MB · 51 pack · MD5 ab13d3a94f54881f0cd5b60368a0249e
https://drive.google.com/uc?export=download&id=16WZr2Y-z9PbcLUf6PLjjwi27DUR0gl3r
```

Isinya = seluruh `ItemsAdder/contents/` (51 pack), **dan 7 resep `iadeco`
yang dulu error sudah diganti bahan vanilla**. Berakar di `ItemsAdder/`,
jadi ekstrak **di `plugins/`** (bukan di `contents/`).

### Kalau cuma mau furniture-nya

```
deliverables/Furniture-IADeco-FurniturePlus-88.zip
223.259 B · MD5 dfaa5e389f6350b32abf8761a3f26bed
2 folder: iadeco/ + furnituresplusfree/
```

---

## Kejujuran soal workflow Pterodactyl

Repo ini punya `.github/workflows/pterodactyl-pack.yml`, tapi itu **bukan
alat deploy**:

- hanya berjalan di branch `arena/e44025bc-perbaikan-ittems-adder`
  (bukan branch ini)
- operasinya **read-only** — workflow-nya sendiri menulis:
  *"No /iazip, console commands, server restart, live deployment or
  hosting update was performed."*
- hasilnya artefak terenkripsi, bukan deploy

Jadi `setupkan` tidak bisa berarti "pasang otomatis ke server". Yang
sudah dilakukan: **pasang semua konten di repo**, siap kamu tarik ke server.

---

## Urutan aman di server

```
1. Backup plugins/ItemsAdder/contents/ dulu
2. Salin isi contents baru
3. Update ProtocolLib
        https://github.com/dmulloy2/ProtocolLib/releases/download/dev-build/ProtocolLib.jar
4. Hapus DiceFurniture      (gagal load tanpa FurnitureLib, dan tidak
                             akan pernah tampil di Bedrock)
5. /iareload
6. /iazip
7. RESTART PENUH
```

Langkah 3 penting: 50 kursi bergantung pada `furniture_sit`, dan
ItemsAdder memperingatkan *"Outdated builds break custom entity mount
bones"*.

---

## Tes

```
/iagive <nama> iadeco:simple_chair 1
/iagive <nama> iadeco:tv 1
/iagive <nama> furnituresplusfree:red_wooden_sofa_left 1
```

Klik kanan ke lantai. Kursi/sofa: klik kanan lagi untuk duduk.
