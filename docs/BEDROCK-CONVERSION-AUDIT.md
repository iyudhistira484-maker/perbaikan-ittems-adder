# Audit Kelengkapan Konversi

Diverifikasi 2026-12-12. SHA-1 setiap PNG sumber dibandingkan dengan pack hasil.

## Jawaban singkat

| Pertanyaan | Jawaban |
|---|---|
| Tekstur hilang dari pack? | **Tidak. 1449/1449 (100%) masuk.** |
| Semua *fungsi* tersedia di Bedrock? | **Tidak. 3 hal hilang** (lihat bawah). |
| Bisa diperbaiki lagi? | **Tidak, tanpa menyentuh config di server.** |

## Bukti cakupan file

```
PNG unik sumber               : 1449
PNG unik hasil                : 1855
PNG sumber TIDAK ada di hasil : 0
```

Sumber: 2087 file (1505 PNG + 581 JSON + 1 mcmeta).
Hasil : 1913 file (1911 PNG + manifest + item_texture).

## Yang berhasil

| Bagian | Jumlah |
|---|---|
| `textures/guis/` | 941 PNG |
| `textures/items/` | 958 PNG |
| `font/glyph_XX.png` | 12 halaman · 568 glyph PUA |
| `textures/item_texture.json` | 394 shorthand |
| `custom_mappings/premium.json` | 493 definisi CMD |

## Yang HILANG — hanya 3 hal

Sebelumnya saya menulis "5 kategori". Itu keliru: nomor 1 dan 3 di daftar lama
**bukan kerugian** karena ikonnya sudah sampai ke Bedrock lewat jalur lain.
Yang benar-benar hilang hanya tiga:

### 1. Panel menu besar — 372 glyph (~380 gambar `guis/menus/`)

Panel 176px yang di Java digambar sebagai glyph **non-PUA**:

```
⊦ U+22A6  guis/menus/ranks/knightrank.png
✄ U+2704  guis/menus/warps/warps.png
ㆁ U+3181  guis/menus/crates/rarecrate.png
🎁 U+1F381 guis/menus/serverguide/serverguide.png
```

Rincian: **279** codepoint BMP (U+2000–U+FFFF) + **104** emoji astral (>U+FFFF).
Bedrock tidak punya halaman glyph untuk kedua range ini.

**Akibatnya:** pemain Bedrock melihat simbol bawaan Bedrock (⊦ ✄ 🎁) di tempat
panel menu. Ini bukan tekstur yang hilang — pack tetap memuat gambarnya, tapi
Bedrock tidak punya slot glyph untuk menampilkannya.

### 2. Latar container inventory

Bedrock tidak punya API untuk mengganti latar GUI container. Tidak ada kaitan
dengan pack. Semua `guis/menus/*` tetap terkirim; Bedrock hanya mengabaikannya
sebagai latar container.

### 3. Model furniture (66 model)

FurnitureLib menaruh model di ArmorStand dengan tag `Marker:1b`.
Geyser tidak merender item pada armor stand bertanda Marker — status *Can't Fix*.

## Yang dikonversi lewat jalur BERBEDA (bukan hilang)

| Konten | Cara sampai ke Bedrock |
|---|---|
| Ikon item 267 CMD (`paper`, toolskin, prison, rpg) | `custom_mappings/premium.json` → Geyser memasangkannya |
| 565 `models/*.json` + `items/*.json` | Digantikan mapping Geyser di atas; file JSON-nya sendiri format Java |
| Emote & bendera & prefix (568 glyph PUA) | `font/glyph_XX.png` |

## Kesimpulan

- **Pack: 100% lengkap.** Nol tekstur hilang.
- **Fungsi: 3 hal tidak bisa** — semuanya batas arsitektur Bedrock / Geyser,
  bukan pekerjaan yang terlewat.

> **KOREKSI 2026-12-12:** bagian ini keliru. Slot PUA yang kosong ada
> **5.577 dari 6.144** — cukup untuk 145 panel yang benar-benar dipakai.
> Perbaikan **realistis** dan bisa dikerjakan: 1 baris per file, 236 file.
> Lihat [`APA-YANG-HILANG.md`](APA-YANG-HILANG.md) untuk analisis lengkap.
