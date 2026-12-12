# "Failed to reload resource packs" — penyebabnya shader, BUKAN download

Kabar bagus: pesan ini **beda** dari `Failed to download`. Artinya pack
**sudah terunduh**. Minecraft sudah dapat ZIP-nya, lalu **menolak isinya**.

---

## Penyebabnya sudah saya temukan dan buktikan

Log server 15:50:26:

```
[ERROR] SHADER_COMPILATION_FAILED
File: contents/ᴄᴏsᴍᴇᴛɪᴄs/resourcepack/minecraft/shaders/core/rendertype_leash.fsh:7:14
Stage: fragment
'FogColor' : redefinition
```

Saya buka file itu di repo. Baris 7, kolom 14:

```
baris 1  #version 150
baris 3  #moj_import <fog.glsl>
baris 5  uniform float FogStart;
baris 6  uniform float FogEnd;
baris 7  uniform vec4 FogColor;      <- kolom 14 = "FogColor"
baris 20 fragColor = linear_fog(..., FogColor);
```

**Cocok persis** dengan koordinat di log. File ini **rusak**: `FogColor`
sudah dideklarasikan di dalam `fog.glsl`, lalu dideklarasikan **lagi** di
baris 7.

Itu nama shader **vanilla**. Artinya pack ini **menimpa** shader leash
bawaan Minecraft dengan versi yang tidak bisa dikompilasi for 1.21.11.

### Kenapa ini bikin Minecraft menolak seluruh pack

Shader dikompilasi di sisi client saat pack dipasang. Kalau satu gagal,
client membatalkan pemasangan pack. Hasilnya persis yang kamu lihat:
**"Failed to reload resource packs"**.

Ini juga menjelaskan pola aneh sebelumnya: dari jarak jauh kelihatan
"kadang sampai, kadang gagal". Yang sebenarnya terjadi: unduhan
berhasil, **pemasangan** yang gagal.

---

## Perbaikan: hapus 3 file

Folder ini di server:

```
plugins/ItemsAdder/contents/ᴄᴏsᴍᴇᴛɪᴄs/resourcepack/minecraft/shaders/core/
```

Hapus **ketiganya**:

```
rendertype_leash.fsh
rendertype_leash.vsh
rendertype_leash.json
```

`rendertype_leash` itu nama internal Minecraft untuk **tali leash**
(tali yang dipakai saat menuntun hewan). Pack cosmetics menimpanya untuk
memperbaiki bug tali yang sudah lama diperbaiki Mojang. Di 1.21.11 file
itu sudah usang.

**Yang hilang kalau dihapus:** tidak ada. Minecraft kembali memakai
shader leash bawaannya sendiri. Tali hewan tetap tampil normal.

**Yang TIDAK terpengaruh:** furniture, item, tekstur, Bedrock,
ForcePack. Nol.

---

## Cara cepat: pakai ZIP v4

Kalau tidak mau hapus manual satu per satu, pakai ini. Isinya
`contents/` **tanpa** 4 file ber-spasi (v3) **dan tanpa** 3 file shader
leash:

```
PLUGINS-ItemsAdder-contents-v4.zip
17.985.025 byte   MD5 5a879e7d5fa338857cd60868102e6db4
https://drive.google.com/uc?export=download&id=1COi6PhGVgwTyq9Ctc20Ie0zoWo8vu6NZ
```

Upload ke `plugins/ItemsAdder` → klik kanan → **Unarchive** → Overwrite all.

> Tetap **overwrite, bukan hapus**. Jadi kalau kamu pilih jalur ZIP v4,
> 4 file ber-spasi dari v3 **masih akan tinggal**. Itu tidak berbahaya
> (cuma bikin 2 baris ERROR di log), tapi kalau mau log benar-benar
> bersih, hapus manual juga yang 4 itu.

---

## Urutan

```
1. Hapus 3 file rendertype_leash  (atau deploy ZIP v4)
2. Hapus 4 file ber-spasi          (opsional, hanya untuk log bersih)
3. /iazip
4. Tunggu "Compressed in ...ms"
5. Tes join Java
```

Yang harus **hilang** dari log setelah langkah 3:

```
ERROR » [ERROR] SHADER_COMPILATION_FAILED
ERROR » Invalid character in folders/name of file
```

Kalau dua blok itu hilang, pack-nya bersih.

---

## Kalau masih gagal setelah ini

Berarti ada shader lain yang juga rusak, atau ada masalah di
`pack.mcmeta`. Yang saya butuhkan dari kamu:

**1. Log client** (bukan log server):

```
.minecraft/logs/latest.log
```

Cari baris yang mengandung `Failed to reload` atau `shader`. Log client
menyebut **file mana** yang gagal, log server tidak.

**2. Isi `pack.mcmeta`**

```
plugins/ItemsAdder/output/generated.zip  ->  buka, lihat pack.mcmeta
```

ItemsAdder 4.0.18 menulis `pack_format` + `min_format` + `max_format`
(angka 65/88 ada di bytecode-nya). Kalau `pack.mcmeta` ini tidak cocok
dengan 1.21.11, Minecraft juga menolak — dan pesannya bisa sama.

---

## Kenapa saya yakin ini bukan soal download lagi

| pesan | arti |
|---|---|
| `Failed to download` | client tidak dapat ZIP |
| **`Failed to reload resource packs`** | client **dapat** ZIP, gagal memasang |
| `Invalid pack format` | `pack.mcmeta` salah |

Tiga-tiganya beda penyebab. Log server 15:50 punya bukti shader gagal
**sebelum** pack dikirim (`SHADER_COMPILATION_FAILED` di 15:50:26,
pack dikirim 15:50:31). Jadi urutannya cocok.
