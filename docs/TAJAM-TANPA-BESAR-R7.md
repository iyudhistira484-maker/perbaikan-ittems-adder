# Tajam Tanpa Membesar — r7

Tanggal: 2026-12-12
Keluhan: "udah ga burem tapi besar banget"

---

## Ringkasan

r6 berhasil menghilangkan burem, tapi **membesarkan** semua glyph.

Sebabnya sudah terukur dan tidak bisa diakali: **Bedrock menskalakan glyph
berdasarkan ukuran HALAMAN, bukan rasio isi-sel.**

Bukti dari klien:

| Pack | Halaman | Isi emoji | Hasil di layar |
|---|---|---|---|
| r5 | 512 px (sel 32) | 16 px = 50% sel | emoji ≈ 1× tinggi teks |
| r6 | 1024 px (sel 64) | 32 px = 50% sel | emoji **3,16×** tinggi teks |

Rasio isi/sel **sama** (50%) di kedua versi, tapi hasilnya beda 3×. Jadi
yang menentukan adalah ukuran halaman.

**Kesimpulan: tidak mungkin menaikkan resolusi glyph lewat ukuran halaman
tanpa ikut memperbesar tampilannya.**

---

## Yang dikerjakan r7

Halaman **dikembalikan ke 512 px** (semua 12 halaman), jadi **ukuran
tampilan identik dengan r5** — yang kamu bilang sudah pas.

Tapi gradasi LANCZOS dibuang: semua glyph digambar ulang dengan **NEAREST**
pada ukuran aslinya, tanpa di-upscale.

Bukti terukur (jumlah warna unik per sel — makin sedikit = makin tegas):

| Glyph | r5 | r7 |
|---|---|---|
| panel | 362 warna | **44 warna** |
| ikon | 277 warna | **11 warna** |
| emoji | 7 warna | 7 warna (memang sudah 1:1) |

Gradasi LANCZOS itulah yang membuat tepi terlihat "burem". Dengan NEAREST,
blok pixel art kembali tegas **tanpa** mengubah ukuran.

Verifikasi posisi: bbox emoji `U+E106` di r5 `(8,14,24,30)`, di r7
`(8,14,24,30)` — **identik**. Tidak ada glyph yang bergeser.

Ukuran halaman: semua **512×512** (sama dengan r5). Pack 2,74 MB.

---

## Kenapa tidak bisa lebih tajam lagi

Dari 568 glyph:

| Sumber | Jumlah | Status di sel 32 |
|---|---|---|
| ≤ 16 px (pixel art) | 353 (62%) | **1:1 sempurna** |
| panel 176×116 | 79 | diperkecil (batas sel) |
| lain-lain | 136 | campuran |

62% glyph sudah 1:1 di sel 32. Sisanya panel besar yang **tidak mungkin**
1:1 karena satu glyph = satu sel.

Panel 176 px hanya bisa tajam kalau halaman dinaikkan — dan itu
memperbesar tampilan (terbukti di r6). **Jadi ini batas keras.**

---

## Jalur yang benar untuk panel 1:1: JSON UI

Untuk panel menu (145 panel di `textures/premiumsetup/`), jalur yang benar
**bukan glyph** tapi **JSON UI** — sudah dipakai untuk `ui/chest_screen.json`
(149 control). JSON UI bisa menampilkan gambar 176×133 dengan ukuran dan
posisi persis, tanpa batas satu sel.

Itu pekerjaan terpisah dan belum dikerjakan.

---

## Yang perlu diketahui

- Teks ASCII (`Server Store`, `Earth Survival`) dirender Bedrock sendiri,
  bukan dari pack kita.
- Tekstur dunia sudah diaudit: 1.505 PNG identik dimensi dengan Java.
- r7 belum diuji di klien.
