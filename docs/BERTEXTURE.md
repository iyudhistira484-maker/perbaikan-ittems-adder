# "Yang bertexture" — ada dua arti, dan jawabannya beda

Diminta 2026-12-12: *"yang bertexture ih"*

Kata "bertexture" bisa berarti dua hal. Saya jawab dua-duanya, karena
salah pilih = kecewa lagi.

---

## Arti 1: "ada teksturnya, bukan putih/invisible"

**All The Furniture lolos.** 247 furniture, ada tekstur, ada model 3D.

## Arti 2: "teksturnya dibuat sendiri, bukan tekstur vanilla Minecraft"

**All The Furniture TIDAK lolos.** Dan ini bukan tuduhan saya — ini
tertulis di halaman lisensi mereka sendiri.

---

## Bukti: tekstur All The Furniture dari mana

Dari `forevercraft.co/license`, bagian *"MOJANG'S MATERIAL — THE BEDROCK
ADD-ON"*, dikutip apa adanya:

> Of the **898 texture files** its resource pack ships, **649 are
> Minecraft textures**, © Mojang AB — 648 from Mojang's own Bedrock sample
> repository and 1 from Minecraft: Java Edition. **601 are unmodified**,
> some cropped to a single frame of a vanilla animation; **48 are
> recoloured or sliced** into animation frames.
>
> They are there so that furniture matches the vanilla blocks it is built
> from — **a chair made of birch planks has to be birch.**

Jadi:

| komponen | milik siapa |
|---|---|
| geometri / bentuk 3D | **Foreverpal** (asli) |
| sistem (rotate, scale, duduk, storage) | **Foreverpal** (asli) |
| **tekstur permukaan** | **Mojang** (649 dari 898) |
| 247 ikon item | render geometri mereka + tekstur Mojang |

### Ini bukan cacat — ini desain

Justru karena itu mereka bisa punya tombol **Material** dengan **355 blok**:
kursi oak bisa jadi kursi batu karena teksturnya memang tekstur batu asli.

Hasilnya furniture yang **selalu cocok** dengan bangunanmu. Tapi kalau kamu
mau tekstur **karya seniman**, bukan tekstur Minecraft, ini bukan itu.

---

## Jadi, mana yang teksturnya custom?

### GRATIS — Furniture plus

| | |
|---|---|
| isi | sofa, meja, lampu, kursi — 6 koleksi warna |
| tekstur | **buatan sendiri** (Yasss) |
| ukuran | 85,1 KB |
| harga | **gratis** |
| plugin | addon ItemsAdder (kamu sudah punya) |

```
https://www.spigotmc.org/resources/addon-furniture-plus-itemsadder-free-version.100212/
```

Ini satu-satunya pack furniture **gratis** dengan **tekstur custom** yang
saya temukan. Kekurangannya: **85 KB itu kecil** — mungkin belasan sampai
dua puluhan furniture, bukan ratusan.

Penilaian pemain: *"All lovely, exquisite, beautiful decorations…"*,
*"This is just what I needed for my realistic style server!!"*

⚠️ Dibuat 2022 → kemungkinan masih `armor_stand`. Jalankan
`apply_item_display.py` setelah ekstrak.

---

### BERBAYAR — kalau tekstur custom itu wajib dan harus banyak

| pack | isi | tekstur | harga |
|---|---|---|---|
| **Warehouse Furniture** | 52 model voxel (rak, forklift, safe, lampu) | custom, ada file **Blockbench** | **$3.99** |
| **FurniturePack** | **94** item (sofa, lemari, meja, mesin cuci) | custom | $6.99 |
| **Modern Furniture** | 94 model | custom | €11.99 |
| **MedievalCraft** | 50+ prop abad pertengahan | custom | $16 |
| **Furniture & Lighting** | **500+** meja/kursi/lampu/rak buku | campuran | $19.99 |

Semua butuh **ItemsAdder** (sudah punya) + **BedrockBundler** (gratis)
untuk tampil di Bedrock.

Rekomendasi kalau beli: **Warehouse Furniture $3.99** — termurah, ada
Blockbench, dan 13,3 MB berarti teksturnya detail.

---

## Jadi pilihannya

| mau | pilih | kekurangan |
|---|---|---|
| **247 furniture GRATIS** | All The Furniture | tekstur vanilla, bukan custom |
| **tekstur custom GRATIS** | Furniture plus | jumlah sedikit (~85 KB) |
| **tekstur custom + banyak** | beli $3.99–$19.99 | bayar |

**Tidak ada yang gratis, banyak, DAN teksturnya custom.** Kalau ada yang
menjanjikan begitu, curigai teksturnya vanilla juga.

---

## Saran saya

**Pasang dua-duanya.** Tidak ada konflik:

```
All The Furniture   -> 247 furniture, tekstur vanilla (cocok sama build)
Furniture plus      -> furniture tekstur custom untuk spot utama
```

Sama seperti orang mencampur vanilla block dan custom model. Kamu pakai
ATF untuk mengisi kota, dan Furniture plus untuk ruangan yang mau
kelihatan beda.

---

## Yang harus kamu konfirmasi

Mana yang kamu maksud?

**A.** "Aku cuma mau furniture yang jelas kelihatan bentuknya, bukan armor
stand kosong" → **All The Furniture**, beres.

**B.** "Aku mau teksturnya digambar sendiri, bukan tekstur Minecraft" →
**Furniture plus** (gratis, sedikit) atau beli.

Kalau B dan harus gratis, kamu harus terima jumlahnya sedikit.
