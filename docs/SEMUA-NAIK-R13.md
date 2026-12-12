# r13 — Semua glyph naik 11 px, badge rank ikut

## Permintaan

> "kurangi 1 px, semuanya emoji, prefix rank, pokoknya semuanya, tolong buat
> naikin 11px, untuk icon/emoji di scoreboard tolong turunin 1 px jadinya 11 px"

## Masalah r12

r12 menaikkan ikon & emoji 12 px, tapi **badge rank tidak ikut naik**. Di
screenshot klien `Screenshot 2026-12-12 135406.png` terlihat baris-baris
scoreboard jadi tidak sejajar: ikon/emoji melayang di atas teksnya, sementara
badge rank masih menempel baseline.

Penyebab: builder punya syarat `sw/sh <= 1.5` (glyph berbentuk persegi) di
dalam `place()`:

```python
if sh > 0 and sw / sh <= 1.5 and lift:
    y -= round(lift * cell)
```

Badge rank berasal dari `king.png` 39×14 (rasio 2.8), `member.png` 56×14
(rasio 4.0) — semuanya **lebar**, jadi tidak pernah kena lift, berapa pun
nilai `--lift`.

## Perbaikan r13

### 1. `--lift-all` — lift berlaku ke semua glyph

```python
kena_lift = bool(lift) and th < cell and (lift_all or sw / sh <= 1.5)
if kena_lift:
    y -= round(lift * cell)
```

### 2. Glyph setinggi sel tidak digeser

`th < cell` mencegah glyph panel/banner (`th` 28–116) ikut digeser. Glyph
setinggi sel sudah menempati sel penuh; menggesernya hanya memindahkan keluar
sel lalu dijepit balik oleh clamp, jadi tidak ada efek — lebih baik dilewati
eksplisit.

Sebaran `th` (tidak berubah dari r10/r11/r12):

| jenis   | th  | jumlah |
|---------|-----|--------|
| lebar   | 3   | 32     |
| lebar   | 6   | 12     |
| lebar   | 7   | 16     |
| lebar   | 12  | 1      |
| lebar   | 14  | 2      |
| lebar   | 28  | 32     |
| lebar   | 32  | 77     |
| persegi | 7   | 19     |
| persegi | 8   | 161    |
| persegi | 9   | 151    |
| persegi | 15  | 1      |
| persegi | 16  | 38     |
| persegi | 32  | 26     |

433 glyph `th <= 16` kena lift; 135 glyph `th > 16` (panel/banner) tidak.

### 3. Nilai lift

11 px = 11/32 sel = **0.34375**.

```bash
python3 tools/build_bedrock_glyphs_v2.py \
  --java "google_drive/PremiumSetupTexturepack-1.21.4+ (1).zip" \
  --base /tmp/base_r7.mcpack \
  --out /tmp/r13.mcpack \
  --lift 0.34375 --lift-all
```

## Hasil terukur (bbox di sel 32, baseline = 29)

| glyph          | r12              | r13              | vs baseline |
|----------------|------------------|------------------|-------------|
| RANK KING      | (6,22,26,29)     | **(6,11,26,18)** | −11         |
| RANK MEMBER    | (2,22,30,29)     | **(2,11,30,18)** | −11         |
| RANK YOUTUBER  | (0,22,32,29)     | **(0,11,32,18)** | −11         |
| RANK STREAMER  | (0,22,32,29)     | **(0,11,32,18)** | −11         |
| ikon `$`       | (12,10,19,17)    | **(12,11,19,18)**| −11         |
| emoji          | (12,10,20,18)    | **(12,11,20,19)**| −10         |
| panel th=116   | (0,0,32,32)      | (0,0,32,32)      | tidak digeser |

**Semua puncak glyph sekarang di y = 11** — badge rank, ikon, dan emoji
sejajar persis. Lihat `docs/SEJAJAR-R13.png`.

## Verifikasi

| item                  | hasil |
|-----------------------|-------|
| jumlah file           | 2059  |
| path ≥ 80 karakter    | 0     |
| panel GUI             | 145   |
| item_texture          | 394, 0 menggantung |
| halaman glyph         | 12 × 512 px |
| glyph terisi          | 567   |
| glyph keluar sel      | 0     |

Ukuran: **2.711.590 byte**
sha256: `eee0da30c8875a13902984c45730cfc53dd8742f0421cb96433c7311a34235a6`

## Yang TIDAK diubah

- Ukuran glyph — tetap seperti r10 yang sudah disetujui ("ukuran segitu").
- Ketajaman — tetap NEAREST, halaman 512 px (r7 diterima).
- Panel/banner `th >= 17` — tidak digeser, tetap seperti sebelumnya.

## Riwayat lift

| rilis | lift   | px | cakupan                     |
|-------|--------|----|-----------------------------|
| r11   | 0.125  | 4  | persegi saja                |
| r12   | 0.375  | 12 | persegi saja                |
| **r13** | **0.34375** | **11** | **semua (ikon, emoji, badge)** |
