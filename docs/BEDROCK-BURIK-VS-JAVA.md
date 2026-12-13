# Bedrock Burik vs Java — Penyebab & Perbaikan

Tanggal: 2026-12-12
Laporan: "burik banget anjir resolusi icon dan emoji dan ranknya" (screenshot Bedrock)

> ## ⚠️ PERBAIKAN r3 DI DOKUMEN INI SALAH — SUDAH DIBATALKAN
>
> Bagian di bawah ini menjelaskan r3 (glyph diperbesar 4x). **r3 terbukti
> membuat pack MALAH LEBIH BURIK di klien** (screenshot 2026-12-12 12:05).
>
> Sebabnya: hampir semua glyph sumber adalah **pixel art kecil** —
> emoji 16×16, prefix 7×7, ikon ~16×16. Di r2 semua itu dirender **1:1 =
> tajam**. Dengan sel 64/128, semuanya di-**upscale** lalu di-resize
> LANCZOS, sehingga blok tegas berubah jadi tepi kabur.
>
> Bukti terukur:
>
> | Glyph | Sumber | r2 (cell 32) | r3 (cell 64) |
> |---|---|---|---|
> | emoji | 16×16 | 16 px → **1:1 TAJAM** | 32 px → **upscale 2× BUBUR** |
> | prefix | 7×7 | 8 px → 1:1 | 16 px → upscale |
> | panel menu | 176×133 | 32 px → turun 5× | 64 px → **masih blur, tapi lebih besar** |
>
> Jadi trade-off-nya: sedikit tambahan ketajaman panel dibayar dengan
> **seluruh emoji/ikon jadi bubur**. Itu kerugian besar.
>
> `tools/build_bedrock_glyphs_hires.py` sekarang **menolak berjalan**
> kecuali diberi `--force`.
>
> **r4 = kembali ke pengaturan r2** (cell 32, pixel art 1:1).
>
> Baca bagian di bawah sebagai catatan sejarah, bukan sebagai rekomendasi.

---

## Ringkas

Keluhan user: di **Bedrock** ikon, emoji, dan rank terlihat burik/blok-blok.
Di **Java** semuanya normal.

Penyebabnya **bukan** pack rusak. Penyebabnya: **glyph Bedrock dirender
terlalu kecil** dibanding ukuran aslinya.

| | Java | Bedrock (r2) |
|---|---|---|
| Panel menu 176×133 px | ditampilkan 176×133 | dirender **32×24 px** |
| Badge rank 176×75 px | 176×75 | dirender **32×14 px** |
| Emoji 16×16 px | 16×16 | dirender **16×16** (pas) |

Panel menu turun **~5,5×** ukurannya. Dari 176 px jadi 32 px. Itu yang
membuat teks di dalam panel ("COURIER", "QUESTS") tidak terbaca.

---

## Sebab teknis

### Bagaimana Java melakukannya

`default.json` di pack Java mendaftarkan **951 provider bitmap**. Satu glyph
boleh berupa gambar besar — misalnya:

```json
{"type":"bitmap","file":"minecraft:guis/menus/shop/weapons.png",
 "ascent":33,"height":133,"chars":["\u27fc"]}
```

`height: 133` artinya glyph ini digambar **133 px** di layar — selebar
panel GUI Java. Lebar PNG-nya 176 px, jadi tampil 1:1, tajam.

### Kenapa Bedrock tidak bisa begitu

Bedrock **tidak** membaca `default.json`. Bedrock memakai halaman
`font/glyph_XX.png` berisi grid **16×16 sel**. Karakter `U+XX00..U+XXFF`
dilayani halaman `XX`.

Konsekuensinya: **satu glyph hanya mendapat SATU sel.** Ukuran sel harus
sekurang-kurangnya sebesar glyph tertinggi di halaman itu, kalau tidak
glyph akan diperkecil (dan jadi burik).

### Kesalahan builder sebelumnya

`tools/build_bedrock_glyph_pack.py` memakai:

```python
DEFAULT_CELL = 32     # semua halaman dipaksa 32
```

Padahal halaman F8 berisi panel setinggi **116 px** dan halaman F4 berisi
gambar **256 px**. Dirender ke sel 32 px → turun 4–8×. Dari sinilah
"burik"-nya.

Yang lebih parah: kode lama **mengecilkan glyph** agar muat 1 sel:

```python
h_em = g["height"] / BASE_EM
w_em = h_em * (sw / sh)
if w_em > 1.0:
    h_em *= 1.0 / w_em      # dipaksa muat 1 sel
```

Panel 176×133 punya `w_em = 8.3`, jadi diperkecil 8× lebih dulu, lalu
digambar di sel 32 px. Dua kali diperkecil.

---

## Perbaikan (r3)

Skrip baru `tools/build_bedrock_glyphs_hires.py`:

1. **Cell per halaman, bukan seragam.** Tiap halaman mendapat sel sebesar
   glyph tertinggi di halaman itu (dibulatkan ke pangkat dua, min 64,
   maks 256).
2. **Ukuran glyph tidak diubah.** `height`/`ascent` tetap dipakai apa
   adanya, jadi proporsi di layar sama seperti Java — hanya ketajaman
   yang naik.

Hasil:

| Halaman | Isi | Cell r2 | Cell r3 | Ketajaman |
|---|---|---|---|---|
| E1 | emoji/prefix | 32 | **64** | 2× |
| E2 | ikon gui | 32 | **64** | 2× |
| E3 | panel/ikon | 32 | **64** | 2× |
| E4 | ikon | 32 | **64** | 2× |
| E5 | panel | 32 | **64** | 2× |
| E6 | ikon | 32 | **64** | 2× |
| F2 | panel | 32 | **128** | 4× |
| F4 | NPC skin 256px | 32 | **128** | 4× |
| F5 | panel | 32 | **128** | 4× |
| F6 | ikon | 32 | **64** | 2× |
| F7 | panel | 32 | **128** | 4× |
| F8 | panel menu | 32 | **128** | 4× |

Ukuran pack: 3,58 MB → **5,10 MB**.

---

## Bukti

Perbandingan panel `guis/menus/rpg/grinwoodtown/courier/menu_one.png`
(U+F821) — kiri r2, kanan r3:

- r2 (sel 32): teks "COURIER" dan "QUESTS" **tidak terbaca sama sekali**,
  hanya bercak.
- r3 (sel 128): "COURIER" dan "QUESTS" **terbaca jelas**, ikon quest
  merah, kotak oranye, dan karakter NPC semuanya tajam.

Verifikasi posisi: 567 sel terisi di r2, 567 di r3, **set sel identik**.
Tidak ada glyph yang bergeser atau hilang.

Verifikasi pack: 2.059 file, 0 path ≥80 karakter, 145 panel GUI,
`ui/chest_screen.json` ada, 12 halaman glyph, `item_texture.json` 394
entri, 0 tekstur menggantung.

---

## Batas yang tetap ada (jangan diklaim berlebih)

Karena satu glyph = satu sel, **panel 176×133 px tidak akan pernah 1:1 di
Bedrock.** Yang naik adalah ketajaman, bukan ukuran. Di Bedrock panel itu
tetap tampil sekitar 32 px di layar (dan akan lebih tajam karena selnya
128 px).

Kalau panel ingin tampil 176 px utuh seperti Java, jalurnya **bukan glyph**
tapi **JSON UI** — itu sudah dipakai untuk `ui/chest_screen.json`
(145 panel).

---

## Temuan kedua: 383 glyph tidak pernah masuk Bedrock

Dari 951 provider di `default.json`:

| | Jumlah |
|---|---|
| Glyph PUA (`U+E000..U+F8FF`) | 568 |
| **Glyph NON-PUA** | **383** |

Builder hanya memproses PUA:

```python
if not (0xE000 <= cp <= 0xF8FF):
    continue      # hanya Private Use Area
```

Yang ikut terbuang (383 glyph):

| Kategori | Jumlah |
|---|---|
| Panel/ilustrasi menu | 350 |
| Ikon crate | 24 |
| Badge rank menu (⊦ ⊧ ⊨ ⊩ ⊪) | 6 |
| Negatif spasi (layout) | 2 |
| Lain | 1 |

Termasuk di dalamnya: `⊦ ⊧ ⊨ ⊩ ⊪` (badge rank menu), `🎁 🔮 🎥 🎉`
(ikon menu), `✄` (warps), dan `ㆁ` (crate).

**Ini belum diperbaiki di r3.** Menambahkannya berarti menulis halaman
glyph untuk kode karakter yang dipakai vanilla (ASCII, Yunani, emoji, CJK),
dan tanpa bisa diuji di klien risikonya lebih besar daripada manfaatnya.

Catatan penting: **badge rank yang terlihat di screenshot BUKAN glyph.**
Itu model NPC Citizens. Jadi memperbaiki halaman glyph tidak akan
mengubah badge rank di NPC.

---

## Yang belum terbukti

Perbaikan r3 **belum terlihat di klien.** Bukti di atas adalah perbandingan
PNG di dalam pack, bukan tangkapan layar Bedrock. Perlu dipasang dan
difoto ulang.
