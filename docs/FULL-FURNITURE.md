# Full furniture — 247 buah, Java + Bedrock, gratis, tanpa ItemsAdder

Diminta 2026-12-12: *"aku pengen full furniture"*

Sebelumnya saya menawarkan barang tanggung: 6 furniture CraftEngine, 13
cutebear, 85 KB Furniture plus. Semua itu **bukan "full"**. Kamu benar.

---

## Yang benar-benar full

**All The Furniture!** (produk Forevercraft) — oleh Foreverpal

| | |
|---|---|
| jumlah | **247 furniture** |
| Java | ✅ **datapack** — bukan plugin |
| Bedrock | ✅ **pack resmi bawaan** — bukan extension pihak ketiga |
| harga | **gratis** |
| ItemsAdder | **tidak dibutuhkan** |
| lisensi | ARR — bebas dipakai di server sendiri, tidak boleh dijual ulang |

```
https://modrinth.com/datapack/all-the-furniture
```

---

## Apa yang kamu dapat

Bukan 247 model statis. **247 furniture yang bisa diatur:**

| fitur | detail |
|---|---|
| putar | 45° per langkah, 8 arah |
| hadapkan | kompas N/NE/E/SE/S/SW/W/NW |
| cermin | balik kiri-kanan untuk pasangan |
| skala | ¼ blok per langkah |
| naik/turun | ½ blok, sampai +4 / −6 |
| **material** | **355 blok** di game — kursi oak bisa jadi kursi birch, batu, dll |
| transform | ganti per-elemen (ganti atas meja tanpa ubah kaki) |
| tinggi | Short (1 blok) / Full (3 blok) |
| tilt & roll | 8 langkah 45° |
| **solid / walk-through** | dibaut = memblokir, atau hiasan saja |
| **display slot** | rak & lemari pajang menampung item asli |
| **api & cahaya** | perapian, brazier, lilin, lentera — menyala = benar-benar terang |
| duduk | kursi, sofa, bangku, stool, kursi lontar, hammock, kasur |
| kasur | siang jadi tempat duduk, malam untuk tidur — lewati malam |
| figurin | patung makhluk, bisa ganti pose/rasa/bayi |
| **pick up** | angkat, semua setelan tersimpan; taruh lagi persis sama |
| crafting | **Furnishing Catalogue**: 1 buku + 1 log → semua furniture |

Sistemnya survival-friendly: tidak ada command, semua lewat menu.

---

## Tanpa plugin sama sekali (untuk Java)

Ini **datapack**, taruh di `world/datapacks/`. Tidak ada `.jar`.

Artinya:
- tidak ada plugin furniture baru
- tidak ada konflik plugin
- tidak butuh ItemsAdder
- tidak butuh CraftEngine

---

## Pasang di Java + Bedrock

### Langkah 1 — Java
```
STOP server
taruh Forevercraft-Furnishings-Java-1.1.1-26.3.zip
   -> world/datapacks/     (JANGAN di-unzip)
START
```

### Langkah 2 — Bedrock
Unzip `Forevercraft-Furnishings-for-Geyser-1.0.0.zip`. Isinya dua folder:

```
packs/            ->  plugins/Geyser-Spigot/packs/
custom_mappings/  ->  plugins/Geyser-Spigot/custom_mappings/
```

Kalau foldernya sudah ada: **gabung**, jangan timpa.

```yaml
# plugins/Geyser-Spigot/config.yml
gameplay:
  enable-custom-content: true
```

**RESTART PENUH** (bukan reload).

### Langkah 3 — nyalakan
| kondisi | tindakan |
|---|---|
| pakai Floodgate | **tidak ada** — nyala sendiri saat Bedrock join |
| tanpa Floodgate | op jalankan `/function evercraft:decor/geyser/on` |

Pemain Bedrock akan diminta unduh pack **±5,6 MB**. Harus diterima.

---

## ⚠️ Syarat versi: server Java **26.3**

Datapack ini memakai kemampuan block model yang baru ada di **26.3**.

Cek dulu: `/version` → harus **26.3**.

Kalau kamu masih di 1.21.11:
- datapack **tidak akan jalan**
- jangan paksa — tunggu atau upgrade

---

## ⚠️ Satu masalah nyata di Bedrock

Ada laporan resmi (issue GitHub #1) di server Paper 26.3:

```
[Geyser-Spigot] The resource pack Forevercraft-Furnishings-Geyser.mcpack
has a file in it that meets or exceeds 80 characters in its path
(render_controllers/furnishings_geyser/stone_kitchen_counter.render_controllers.json,
83 characters long)
This will cause problems on some Bedrock platforms.
```

**24 berkas** kena. Yang perlu kamu tahu:

| platform Bedrock | status |
|---|---|
| Windows / PC Bedrock | biasanya **aman** |
| Android / iOS | berisiko gagal |
| **Switch / Xbox / PlayStation** | **paling berisiko** |
| Realms | tidak relevan |

Artinya: pemain PC Bedrock-mu kemungkinan besar baik-baik saja. Kalau
server-mu banyak pemain mobile, **tes dulu satu pemain** sebelum umumkan.

Tidak ada obat resmi sampai Foreverpal memperpendek nama berkasnya.

---

## FurnitureLib tetap harus mati

Datapack ini tidak menyentuh FurnitureLib. 2.522 armor stand itu tetap
ada dan tetap jelek.

```
plugins/FurnitureLib  ->  plugins/FurnitureLib-OFF
```

---

## Boleh tetap pakai ItemsAdder

Tidak ada konflik. Datapack ini menulis di `world/datapacks/`, ItemsAdder
di `plugins/ItemsAdder/`.

| | ItemsAdder | All The Furniture |
|---|---|---|
| isi | armor, senjata, GUI, glyph | furniture |
| Java | ✅ | ✅ |
| Bedrock | ✅ (sudah jalan) | ✅ pack resmi |

Jadi: **armor & senjata tetap dari ItemsAdder, furniture dari
All The Furniture.** Tidak perlu migrasi, tidak perlu buang 49 pack.

---

## Berapa pack yang dikirim ke Bedrock?

Setelah semua terpasang, pemain Bedrock menerima:

| pack | isi | ukuran |
|---|---|---|
| pack ItemsAdder (via BedrockBundler) | item, armor, glyph | ~3,6 MB |
| **Forevercraft-Furnishings-Geyser** | 247 furniture | **~5,6 MB** |

Total ~9 MB. Pemain harus terima dua-duanya saat join.

Kalau terasa berat, urutan prioritas:
1. Forevercraft (furniture) — yang kamu minta
2. BedrockBundler (item) — sudah jalan sebelumnya

---

## Ringkas

```
KEEP    ItemsAdder       -> armor & senjata, sudah jalan di Bedrock
MATIKAN FurnitureLib     -> rename jadi -OFF
TAMBAH  All The Furniture -> 247 furniture, Java + Bedrock, gratis
        (datapack, bukan plugin)
CEK     /version = 26.3  -> wajib
TES     1 pemain Bedrock -> terutama kalau ada pemain mobile
```

**Rp0. Tanpa plugin baru. Tanpa migrasi 49 pack.**

---

## Kalau 26.3 belum bisa

| pilihan | furniture | Bedrock | catatan |
|---|---|---|---|
| **MyFurniture** | 277 | ❌ | paling banyak, tapi Bedrock buta |
| **ItemsAdder + Furniture plus** | puluhan | ✅ | perlu BedrockBundler |
| **cutebear's furniture** | 13 | ✅ | sedikit |
| **CraftEngine bawaan** | 6 | ⚠️ | cuma contoh |

Dari semua itu, **All The Furniture satu-satunya yang "full" sekaligus
Bedrock-native.** Kalau bukan itu, tidak ada yang layak disebut full.
