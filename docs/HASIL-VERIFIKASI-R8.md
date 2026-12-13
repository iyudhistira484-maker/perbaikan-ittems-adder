# Hasil Verifikasi Klien — r8

Tanggal: 2026-12-12
Screenshot acuan: `image-11.png` (1920×1080)

---

## ✅ Yang sudah berhasil: posisi glyph

Ini terukur dari piksel, bukan perkiraan.

| Elemen | Sebelum (r7) | Sesudah (r8) |
|---|---|---|
| baseline teks "Coins:" | y 512 | y 512 |
| ikon `$` (U+E205) | y 505..**518** | y 499..**512** |
| selisih | **+6 px menembus** | **0 px, tepat di baseline** |

Ikon `$`, koin emas, pedang, uang — semuanya sekarang duduk pas di
baseline, sejajar dengan teks di sebelahnya.

**Perbaikan baseline r8 berhasil dan tidak perlu diulang.**

---

## ❌ Dua masalah baru (bukan dari r8)

### 1. Badge rank hilang — bukan dari pack kita

Badge emas "Lifetime" di screenshot **bukan glyph kita**. Bedrock merender
teks itu dengan gaya bawaan klien; badge kita tidak muncul sama sekali.

Sebabnya: 5 badge rank memakai karakter **non-PUA** yang tidak punya
halaman glyph di Bedrock:

| File | Karakter | Unicode name |
|---|---|---|
| `knightrank.png` | U+22A6 `⊦` | ASSERTION |
| `lordrank.png` | U+22A7 `⊧` | MODELS |
| `paladinrank.png` | U+22A8 `⊨` | TRUE |
| `dukerank.png` | U+22A9 `⊩` | FORCES |
| `kingrank.png` | U+22AA `⊪` | TRIPLE VERTICAL BAR |

Bedrock hanya punya halaman glyph `E0`–`F8`. Karakter U+22A6 berada di luar
rentang itu, jadi **tidak mungkin** ada halaman `glyph_22.png`.

Total glyph non-PUA yang hilang: **383** (350 panel factories/skyblock/jobs/
dungeons/shop, 24 crate, 5 badge rank, sisanya lain).

### 2. Ukuran badge rank mustahil lewat glyph

Bahkan kalau karakternya dipindah ke PUA, badge rank sumbernya **176×75 px**
dengan `height: 75` (≈9,4 baris teks). Bedrock memberi **satu glyph = satu
sel**. Dikecilkan ke satu sel, badge jadi ~32 px dan teks "Lifetime" di
atasnya akan menutupinya — persis yang terlihat di screenshot.

**Jalur glyph tidak bisa menyelesaikan badge rank.** Ini sama seperti kasus
panel 176 px: jalurnya JSON UI, atau ganti pendekatan badge (teks berwarna,
bukan gambar).

---

## Catatan lain

- Emoji NPC tidak bisa diukur dari screenshot ini (kamera terlalu dekat,
  NPC lain menutupi). Perlu screenshot dari jarak seperti sebelumnya.
- Rank "Lifetime" menimpa nama NPC "PiuPiuu" — ini isu Citizens/TAB di
  server, **bukan** resource pack. Perlu config-nya untuk ditelusuri.
- Teks ASCII (`PiuPiuu`, `Rank NPC`, `Click to View`) dirender Bedrock
  sendiri, bukan dari pack kita.

---

## Kesimpulan

r8 **berhasil** untuk yang diminta: posisi glyph sudah duduk di baseline.

Yang tersisa bukan soal posisi lagi, tapi **glyph yang tidak ada sama
sekali** (383 non-PUA) dan **badge rank yang terlalu besar untuk sistem
glyph** — keduanya butuh jalur berbeda, bukan penyesuaian rumus.
