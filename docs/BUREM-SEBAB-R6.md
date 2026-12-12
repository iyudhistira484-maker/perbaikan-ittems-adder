# Burem di Bedrock — Sebab Sebenarnya (r6)

Tanggal: 2026-12-12
Keluhan: "burem jir, masih burem, cek drive ssannya, yang bener atuh burem gitu, sama in kek java"

---

## Ringkasan

Saya salah dua kali berturut-turut. Yang benar:

**Bukan soal resolusi sumber. Soal SKALA RENDER di klien Bedrock.**

Dari screenshot 2026-12-12 12:22, emoji `smiling` (sumber **16×16 px**)
tampil **~110 px** di layar 1917×1078. Artinya Bedrock memperbesar glyph
**~7×** mengikuti GUI scale otomatis.

Sumber 16 px di-scale 7× → satu blok sumber jadi blok 7 px di layar. Kalau
atlasnya juga kecil, klien harus menginterpolasi → **burem**.

---

## Dua kesalahan saya sebelumnya

### r3 — memperbesar tanpa ganti filter

Saya naikkan sel 32 → 64/128 tapi memakai **`Image.LANCZOS`**.
LANCZOS menganalisis tetangga piksel dan menghasilkan gradasi.
Pada pixel art, itu = **tepi kabur + halo**.

Saya lalu menyimpulkan "memperbesar sel itu salah" (r4) — **kesimpulan itu
juga salah.** Yang salah adalah filter-nya, bukan ukurannya.

### r5 — memperbaiki ikon item (ini benar, tapi bukan penyebab utama)

r5 membetulkan 414 ikon item yang di-upscale LANCZOS. Itu memang bug nyata
dan hasilnya lebih baik (pack 3,58 → 2,99 MB, ikon 16 px asli).

Tapi **glyph emoji/panel/ikon GUI belum disentuh** — masih cell 32 dari
r2. Jadi wajar masih burem.

---

## Perbaikan r6

`tools/build_bedrock_glyphs_hires.py`:

| Sebelum (r3) | Sekarang (r6) |
|---|---|
| `Image.LANCZOS` | **`Image.NEAREST`** |

Semua penskalaan memakai NEAREST — blok pixel art dipertahankan tegas,
tidak ada gradasi buatan.

Sel per halaman:

| Halaman | Isi | cell |
|---|---|---|
| E1–E6, F6 | emoji, prefix, ikon | **64** |
| F2, F4, F5, F7, F8 | panel menu, NPC skin | **128** |

Hasil ukuran font: **404 KB → 483 KB** (bukan 2 MB seperti r3 — karena
NEAREST menghasilkan blok seragam yang jauh lebih mampat).

---

## Bukti

### Emoji `smiling`

| | Sumber | r5 (cell 32) | r6 (cell 64 NEAREST) |
|---|---|---|---|
| ukuran atlas | 16 px | 16 px di sel 32 | 32 px di sel 64 |
| hasil di klien | — | blok 2px diperbesar 7× → bergerigi | blok 4px → lebih halus & tegas |

### Panel NPC `courier/menu_one.png`

| | r5 (cell 32) | r6 (cell 128 NEAREST) |
|---|---|---|
| teks "COURIER" | tidak terbaca | **terbaca** |
| ikon quest | bercak merah | tegas |
| karakter NPC | tidak jelas | jelas |

---

## Yang TIDAK berubah

- 145 panel GUI, 12 halaman glyph, 2.059 file
- 0 path ≥ 80 karakter, 0 tekstur menggantung
- Ikon item tetap 16 px asli (perbaikan r5 dipertahankan)

---

## Batas yang tetap ada

- **Teks ASCII** (`Server Store`, `Earth Survival`, `Position:`) dirender
  Bedrock sendiri dari font bawaannya. Pack kita **tidak** menyentuhnya.
  Kalau teks itu terlihat bergerigi, itu pengaturan GUI scale di klien,
  bukan pack.
- **Panel 176×133** tetap tidak bisa 1:1 (satu glyph = satu sel). Dengan
  cell 128, panel itu tampil jauh lebih tajam, tapi ukurannya di layar
  tetap ~32 px.
- **Tekstur dunia** (blok) sudah diperiksa: 1.505 PNG identik dimensi
  dengan pack Java, 0 upscale. Kalau blok terlihat berblok-blok, itu
  karakter asli pack Java (pixel art), sama seperti di Java.

---

## Belum diverifikasi di klien

r6 belum dipasang. Semua bukti di atas adalah perbandingan di dalam pack,
bukan tangkapan layar Bedrock.
