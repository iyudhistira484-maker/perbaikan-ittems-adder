# Ikon Item Burik — Penyebab Sebenarnya (r5)

Tanggal: 2026-12-12
Keluhan: "malah makin burik" setelah r3, lalu "ubah jgn g burik"

---

## Ringkasan

"Burik" pada **ikon item** punya sebab yang pasti dan sudah terukur:
**414 dari 442 ikon di-upscale 16×16 → 32×32 memakai LANCZOS.**

Ikon Bedrock vanilla sendiri **16×16**. Tidak ada alasan untuk memperbesar.
Resize LANCZOS pada pixel art merusak: blok tegas jadi tepi kabur dan
bergetar.

---

## Bukti terukur

Diambil dari `custom_mappings/premium.json` (sumber resmi), lalu model
di-resolve ke teksturnya di pack Java:

| Ukuran sumber | Jumlah ikon |
|---|---|
| 16×16 (pixel art) | **414** |
| tidak di-upscale | 28 |

Di pack r2, ke-414 ikon itu tersimpan sebagai **32×32 hasil LANCZOS**.

Contoh: `premium:diamond_axe_50001`
- sumber `assets/minecraft/textures/item/toolskins/atlantis/axe.png` → **16×16**
- pack Bedrock r2 → **32×32** (diperbesar 2×, LANCZOS)

`premium:diamond_sword_50003`, `premium:paper_5712` — sama, semua 16→32.

---

## Sebab di kode

`tools/build_bedrock_cmd_pack.py`:

```python
if im.width < a.cell or im.height < a.cell:          # a.cell default 32
    im = im.resize((max(a.cell, im.width),
                    max(a.cell, im.height)), Image.LANCZOS)
```

Ikon 16×16 memenuhi syarat `im.width < 32`, jadi **selalu** diperbesar ke 32.
Nilai bawaan `--cell 32` itulah sumbernya.

---

## Perbaikan (r5)

1. **`tools/restore_item_icons_native.py`** — menulis ulang 414 ikon dengan
   **byte asli** dari pack Java ke path yang sama. Nama file dan
   `item_texture.json` tidak diubah, jadi tidak ada referensi yang putus.

2. **Builder diperbaiki** — blok upscale dihapus. Sekarang ikon disimpan apa
   adanya (`im.save(dst)` tanpa resize), sehingga build berikutnya tidak
   mengulang bug yang sama.

Hasil: pack **3,58 MB → 2,99 MB**, dan ukuran ikon di dalamnya:

| Ukuran | Jumlah |
|---|---|
| 16×16 | 315 |
| 32×32 | 78 |
| 64×64 | 1 |

(Nilai awal `item_texture.json` ada 394; sebagian ikon dipakai bersama
oleh beberapa identifier, jadi jumlah file unik lebih kecil.)

---

## Yang TIDAK berubah

- 145 panel GUI tetap sama
- 12 halaman glyph tetap cell 32 (r3 yang memperbesar sudah dibatalkan)
- 0 path ≥ 80 karakter
- 0 tekstur menggantung
- 2.059 file, tidak ada yang hilang

---

## Batas: ini baru sebagian dari "burik"

Perbaikan r5 menyentuh **ikon item saja**. Yang **belum** dan **tidak** bisa
dijamin oleh r5:

- **Teks ASCII** (`Vote Crate`, `Start Your Adventure`, `Position:`).
  Ini dirender Bedrock sendiri, bukan dari pack kita, bukan glyph.
- **Panel menu besar** (176×133). Bedrock memberi satu glyph satu sel, jadi
  panel ini tampil ~32 px. Itu batas teknis; jalur 1:1 adalah JSON UI.
- **Tekstur dunia** (blok, entity). Sudah diperiksa: 1.505 PNG hasil konversi
  **identik dimensinya** dengan sumber Java — 0 upscale. Jadi kalau dunia
  masih terlihat blok-blok, itu karakter asli pack Java-nya (pixel art),
  bukan kerusakan konversi.

---

## Belum diverifikasi di klien

r5 belum dipasang dan difoto. Semua bukti di atas adalah perbandingan
PNG di dalam pack. Perlu konfirmasi dari klien Bedrock.
