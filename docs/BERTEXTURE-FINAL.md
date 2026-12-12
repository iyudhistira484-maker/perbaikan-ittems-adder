# Tekstur custom, gratis — daftar final

Jawaban **B**: kamu mau teksturnya **digambar sendiri**, bukan tekstur
Minecraft. Oke. Ini yang benar-benar memenuhi.

---

## Peringkat untuk kebutuhanmu

| # | sumber | furniture | tekstur | gratis | catatan |
|---|---|---|---|---|---|
| **1** | **Workshop Six** | sampler **5** + seri bertema | **asli, buatan seniman** | ✅ | kualitas terbaik |
| **2** | **Furniture plus** (Yasss) | ± puluhan | **asli** | ✅ | satu pack, sekaligus |
| **3** | hungry22 Weekly Dot | 6 (Christmas) | asli | ✅ | sebagian besar pixel art |
| ❌ | All The Furniture | 247 | **vanilla Mojang** | ✅ | gugur di syaratmu |

**Tidak ada satu pack gratis dengan ratusan furniture bertekstur asli.**
Itu harus kamu terima. Tapi ada cara mendapatkannya bertahap — lihat
bagian terakhir.

---

## 1. Workshop Six — GRATIS, tekstur kelas komersial

Seorang seniman furniture profesional. Dia merilis **sampler gratis**
supaya orang bisa menilai kualitasnya sebelum beli.

**Free Furniture Sample Pack** — 5 model:

| model | |
|---|---|
| Bed | kasur |
| Small Bookshelf | rak buku kecil |
| Poster | poster dinding |
| String Lights | lampu tali |
| Six Plushie | boneka |

- **1.700+ unduhan**, 7,8k views, rating bagus
- 16x, dibuat untuk **1.21.4**
- config siap untuk **ItemsAdder** dan **Nexo**
- `.json` + `.png` mentah ikut disertakan

```
https://www.planetminecraft.com/texture-pack/free-furniture-sample-pack/
```
```
https://www.workshopsix.net/free-furniture
```

Dia juga punya **seri bertema gratis** di Planet Minecraft:

| pack | isi |
|---|---|
| Fishing Furniture | peralatan memancing |
| Enchanting Station Furniture | meja enchant |
| Cooking Station Furniture | dapur |
| Painting Station Furniture | studio lukis |
| Carpentry Station Furniture | pertukangan |

**Ambil semuanya.** Itu bukan sampel — itu set lengkap per tema, dan
semuanya gratis. Total belasan furniture dengan tekstur asli yang
konsisten gayanya.

### Bonus gratis dari dia juga

**Free Animated Ceiling Fans** — kipas langit-langit **berputar**.
Butuh Nexo + ModelEngine. Kalau kamu belum pakai keduanya, lewati dulu.

---

## 2. Furniture plus (Yasss) — GRATIS, satu pack

85,1 KB, 6 koleksi warna (Jungle summer, Blanka, Red Vide, Gray Acacia,
Steel, Amethyst). Sofa, meja, lampu, kursi.

```
https://www.spigotmc.org/resources/addon-furniture-plus-itemsadder-free-version.100212/
```

Teksturnya custom. Kekurangan: dibuat 2022 → kemungkinan masih
`armor_stand`. Jalankan `apply_item_display.py` setelah ekstrak.

---

## 3. hungry22 — Weekly Dot (Polymart, gratis)

Banyak seri kecil gratis. Yang ada furniture-nya:
**Weekly Dot – Christmas** — 18 item + **6 furniture**.

Sisanya kebanyakan pixel art (item, font, blok), bukan furniture.

```
https://voxel.shop/product/7274/weekly-dot-christmas
```

---

## Yang GUGAUR: All The Furniture

Kamu pilih B, jadi ini keluar dari daftar. Bukan karena jelek — tapi
karena 649 dari 898 teksturnya milik Mojang (tertulis di lisensi mereka
sendiri).

Kalau nanti kamu berubah pikiran: dia tetap pilihan terbaik untuk
**jumlah** (247). Simpan `docs/FULL-FURNITURE.md`.

---

## Rencana yang saya sarankan

### Tahap 1 — gratis, sekarang
```
Workshop Six:   5 model sampler + 5 seri bertema   (~15 furniture)
Furniture plus: 6 koleksi                          (puluhan furniture)
                -> total puluhan, tekstur asli, Rp0
```
Pasang ke `plugins/ItemsAdder/contents/` → `/iazip` →
`apply_item_display.py` → `/iazip`.

### Tahap 2 — kalau mau nambah, murah
```
Warehouse Furniture   $3.99   52 model, ada file Blockbench
FurniturePack         $6.99   94 model
```
Dua-duanya tekstur custom + config ItemsAdder.

### Tahap 3 — kalau serius
Beli satu pack besar dari Workshop Six. Kualitasnya sudah kamu lihat
gratis di Tahap 1 — jadi kamu beli dengan mata terbuka, bukan berharap.

---

## Kenapa saya sarankan mulai dari Workshop Six

Kamu bisa **menilai sendiri** sebelum keluar uang. Download sampler-nya,
lihat di game. Kalau gayanya cocok → beli pack besarnya. Kalau tidak →
kamu hanya kehilangan waktu 10 menit, bukan $20.

Itu jauh lebih aman daripada saya menyuruhmu beli pack $19.99 sekarang.

---

## Catatan Bedrock

Semua di daftar ini adalah **addon ItemsAdder**. Untuk tampil di Bedrock
butuh **BedrockBundler** (gratis) — sudah ada di
`docs/DAFTAR-PASANG.md`.

Dan setelah ekstrak, **selalu** cek:
```yaml
behaviours:
  furniture:
    entity: item_display     # wajib, kalau tidak -> Bedrock buta
```
Kalau masih `armor_stand`/`item_frame` → jalankan
`apply_item_display.py`.

---

## Ringkas

```
GRATIS, tekstur asli:
  Workshop Six sampler + 5 seri bertema   <- mulai sini
  Furniture plus (Yasss)
  Weekly Dot Christmas (6 furniture)

BAYAR, kalau sudah cocok:
  Warehouse $3.99 · FurniturePack $6.99

BUKAN untuk kamu (kamu pilih B):
  All The Furniture (247, tapi tekstur Mojang)
```
