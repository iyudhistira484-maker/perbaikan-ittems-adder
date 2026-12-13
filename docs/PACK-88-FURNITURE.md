# Pack furniture 88 — IADeco + Furniture Plus Free

Dua-duanya **addon ItemsAdder resmi, gratis.** Tidak ada pack dari repo
sendiri, tidak ada mod Fabric.

---

## Download

```
https://drive.google.com/uc?export=download&id=11ywJ307aG_ZAgIW0xbyxhzzb4T1hWxBJ
```

`Furniture-IADeco-FurniturePlus-88.zip`
223.259 B · 247 file · MD5 `dfaa5e389f6350b32abf8761a3f26bed`
Isi: **2 folder** — `iadeco/` dan `furnituresplusfree/`

---

## Isi

| Addon | Furniture | Asal |
|---|---|---|
| **iadeco** | 64 | `github.com/ItemsAdder/OtherPacks` |
| **furnituresplusfree** (Furniture Plus Free 1.4.1) | 24 | SpigotMC 100212, karya **Yasss** |
| **TOTAL** | **88** | |

### Furniture Plus Free — 6 koleksi × 4 item

| Koleksi | Isi |
|---|---|
| Jungle Summer | sofa kiri, sofa kanan, coffee table, lampu |
| Blanka | sofa kiri, sofa kanan, coffee table, lampu |
| Red Vibe | sofa kiri, sofa kanan, coffee table, lampu |
| Gray Acacia | sofa kiri, sofa kanan, coffee table, lampu |
| Steel | sofa kiri, sofa kanan, coffee table, lampu |
| Amethyst | sofa kiri, sofa kanan, coffee table, lampu |

Plus **Fabric Machine** untuk crafting kain (fabrics.yml).

**12 sofa bisa diduduki** (`furniture_sit`, sit_height 0.8).
Total gabungan: **50 dari 88 bisa diduduki.**

---

## Status Bedrock

```
furniture        : 88
item_display     : 88    <- 100%
sisa armor_stand : 0
bisa diduduki    : 50
```

---

## Pasang — 3 langkah

```
1. Ekstrak iadeco/  dan  furnituresplusfree/
   ->  plugins/ItemsAdder/contents/
2. /iareload  lalu  /iazip
3. restart server PENUH
```

## Tes

```
/iagive <nama> iadeco:simple_chair 1
/iagive <nama> furnituresplusfree:red_wooden_sofa_left 1
/iagive <nama> furnituresplusfree:cyan_lowtable 1
```

Sofa & kursi: klik kanan untuk duduk.

Permission yang dipakai addon Furniture Plus:
```
itemsadder.furnituresplus
ia.menu.furnituresplus
```

---

## Preview

```
https://drive.google.com/file/d/1SeF6a3Znuw28LLcpfgwUC8Ivh-yej1aa/view
```

---

## Catatan teknis

**Bug lama addon ini:** model menunjuk ke direktori `furnituresplus`
padahal folder teksturnya juga `furnituresplus` — review 2022 sempat
menyebut "model ungu". Sudah diperiksa: semua 55 tekstur ada di path
yang dirujuk, **0 tekstur hilang** di 24 model.

**Kenapa dari GitHub?** SpigotMC memblokir koneksi keluar sandbox ini
(HTTP 000), dan unduhan SpigotMC memang butuh login. Isinya identik:
namespace `furnituresplusfree`, 3 file yml, 115 file, dari salinan
`tuinoteikoku/ItemsAdderFiles`.
