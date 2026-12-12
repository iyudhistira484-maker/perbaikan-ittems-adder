# r14 — Prefix rank diperbaiki: lebih besar, lebih detail, dasar seragam

## Permintaan

> "tolong semua kualitas prefix ranknya perbaiki, ama turunin dari 11px ke 10 px
> (khusus prefix rank aja, itu kurang detail dan hd kaya java untuk kualitas
> tampilan prefix rank, ama kurang besar dikit"

## Diagnosis: kenapa prefix rank burik

Prefix rank ada di `guis/prefixes/*.png` — 16 badge rank, sumber **40–72 × 14 px**,
`height: 7`, `ascent: 7`. Badge rank tertinggi `U+E400` (MEMBER) sampai
`U+E40F` (OWNER).

Builder lama melakukan **dua perusakan sekaligus**:

1. `th = height = 7` → badge dikecilkan **setengah** dari 14 px. Detail hilang.
2. Lebar tetap sebanding, lalu **dipotong 32 px** (batas sel font Bedrock).
   YOUTUBER 72 px → 36 px → dipotong 32 px.

Ditambah **NEAREST** saat mengecilkan: separuh piksel dibuang begitu saja.
Huruf hilang — `DUKE` tetap terbaca "DUKE" tapi `MEMBER` jadi "MEMEER",
`KING` jadi "KING" cacat. Di screenshot klien `140200.png` terlihat badge
DUKE kecil dan kotak-kotak.

**Batas keras sistem:** sel font Bedrock hanya **32 × 32 px**. Satu glyph =
satu sel. Badge YOUTUBER aslinya 72×14 — rasio 5,1 — secara matematis tidak
akan pernah muat utuh di sel 32×32 tanpa dikecilkan.

## Perbaikan r14

### 1. Ukuran maksimal per badge, bukan dipaksa `height`

```python
is_badge = "prefixes/" in g["path"] and g["height"] <= 8
if is_badge:
    b = g["img"].getbbox()
    cw_, ch_ = b.width, b.height
    muat = (cell * ch_) // cw_          # tinggi maks yang masih muat di lebar 32
    th = max(7, min(badge_max_h, muat))
    tw = round(cw_ * th / ch_)
```

`badge_max_h` default **11** — badge pendek tidak lagi dipaksa setinggi tinggi
maksimumnya, dan badge lebar tetap memakai tinggi yang muat.

Efek: badge **pendek dan lebar** (LORD, DUKE, KING, MOD, DEV) naik dari 7 px
ke **11 px** — **2,4× lebih besar**. Badge yang sudah mentok lebar (YOUTUBER,
STREAMER, PALADIN, BUILDER, MANAGER) tetap 7 px karena itu batas fisik.

### 2. LANCZOS khusus badge

```python
art = art.resize((tw, th), Image.LANCZOS)
```

NEAREST membuang separuh piksel saat mengecilkan 14 → 7. LANCZOS melebur
seperti Java sendiri mengecilkan font. **Ikon & emoji TETAP NEAREST** — r7
diterima dengan NEAREST, jangan diubah.

### 3. Dasar badge seragam

Semua 16 badge diletakkan dengan **tepi bawah yang sama** (`badge_bottom`),
bukan dihitung per badge dari `ascent`. Tanpa ini badge 11 px dan 7 px
mendarat di garis berbeda dan baris rank terlihat melompat-lompat.

### 4. Lift: badge 10 px, ikon/emoji tetap 11 px

```bash
--lift 0.34375       # 11 px untuk ikon & emoji
--lift-all
--lift-badge 0.3125  # 10 px khusus prefix rank (permintaan user)
--badge-max-h 11
```

## Hasil terukur

### Ukuran prefix rank (r13 → r14)

| badge    | r13   | r14    | pertumbuhan |
|----------|-------|--------|-------------|
| LORD     | 20×7  | 31×11  | **2,44×**   |
| DUKE     | 20×7  | 31×11  | **2,44×**   |
| KING     | 20×7  | 31×11  | **2,44×**   |
| MOD      | 16×7  | 25×11  | **2,46×**   |
| DEV      | 16×7  | 25×11  | **2,46×**   |
| OWNER    | 24×7  | 32×9   | 1,71×       |
| ADMIN    | 24×7  | 30×9   | 1,61×       |
| MEMBER   | 28×7  | 32×8   | 1,31×       |
| KNIGHT   | 27×7  | 31×8   | 1,31×       |
| HELPER   | 28×7  | 32×8   | 1,31×       |
| SRMOD    | 26×7  | 29×8   | 1,27×       |
| PALADIN  | 32×7  | 32×7   | 1,00×       |
| YOUTUBER | 32×7  | 32×7   | 1,00×       |
| STREAMER | 32×7  | 32×7   | 1,00×       |
| BUILDER  | 32×7  | 32×7   | 1,00×       |
| MANAGER  | 32×7  | 32×7   | 1,00×       |

Semua **dasar y = 19** (seragam). Ikon `$`, emoji, dan emote **identik
dengan r13** — tidak tersentuh.

### Verifikasi pack

| item               | hasil |
|--------------------|-------|
| jumlah file        | 2059  |
| path ≥ 80 karakter | 0     |
| panel GUI          | 145   |
| item_texture       | 394, 0 menggantung |
| halaman glyph      | 12 × 512 px |
| glyph terisi       | 567   |
| glyph keluar sel   | 0     |

Ukuran **2.725.012 byte**
sha256 `4301e9c320d675a408d30d49ba5626451e1f8d3575a4cbadc7264a760274d78c`

## Yang TIDAK diubah

- Ikon, emoji, emote — tetap NEAREST, tetap lift 11 px, bbox identik r13.
- Ukuran halaman 512 px dan ketajaman pixel-art (r7 diterima).
- Panel/banner `th >= 17` — tidak digeser.

## Sisa keterbatasan

Badge yang rasionya ekstrem (YOUTUBER 5,1; STREAMER 5,1; MEMBER 4,0) tetap
7 px karena lebar sel 32 px. Ini batas sistem, bukan bug. Pilihan yang
tersisa kalau mau lebih besar:

1. **Naikkan `--badge-max-h`** — tidak membantu badge lebar, hanya yang pendek.
2. **Pecah badge jadi 2 glyph** — perlu ubah konfigurasi plugin agar rank
   dipecah dua karakter.
3. **PNG sumber lebih tinggi** — perlu redraw badge di resolusi lebih besar.
