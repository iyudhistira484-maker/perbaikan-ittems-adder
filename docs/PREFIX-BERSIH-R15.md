# r15 — Prefix rank tidak burik lagi, turun 1 px

## Permintaan

> "masih burik, ama terlalu egde, turunin 1 pixel, biar ga segede itu"

## Diagnosis: kenapa r14 masih burik

Bukan masalah ukuran. **Masalah warna.**

`king.png` sumbernya hanya punya **5 warna**:

| warna                | piksel |
|----------------------|--------|
| (61, 49, 0)  gelap   | 163    |
| (242, 201, 0) terang | 118    |
| (193, 158, 0)        | 116    |
| (160, 133, 0)        | 102    |
| (237, 210, 90)       | 47     |

r14 memakai `Image.LANCZOS` untuk mengecilkan 39×14 → 31×11. Hasilnya:

| metode       | warna unik |
|--------------|------------|
| NEAREST      | 5          |
| LANCZOS      | **264**    |
| BILINEAR     | 140        |
| BOX          | 15         |

264 warna itu **bintik-bintik**. Di klien terlihat burik, apalagi di layar
kecil yang diperbesar. NEAREST menyimpan 5 warna tapi membuang separuh piksel
sehingga huruf hilang.

## Perbaikan r15: LANCZOS + SNAP ke palet asli

```python
def snap_to_palette(src, tw, th):
    small = src.resize((tw, th), Image.LANCZOS)   # bentuk halus
    pal = [p for p in src.get_flattened_data() if p[3] > 0]
    out = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    for y in range(th):
        for x in range(tw):
            r, g, b, a = small.getpixel((x, y))
            if a < 80:
                continue
            c = min(pal, key=lambda p: (p[0]-r)**2 + (p[1]-g)**2 + (p[2]-b)**2)
            out.putpixel((x, y), (c[0], c[1], c[2], 255))
    return out
```

Bentuk diambil dari LANCZOS (huruf tetap terbaca), warna dikembalikan ke
palet asli (tidak ada bintik). Hasil: **4–8 warna**, bukan 104–264.

### Ukuran turun 1 px

`--badge-max-h` **11 → 10**. Badge yang tadinya 11 px sekarang 10 px.

### Dasar badge tetap y = 19

Lift badge dikembalikan ke **0.3125 (10 px)** — sama seperti r14. Tanpa ini,
badge yang turun 1 px dasarnya ikut naik ke 18 dan melompat dari r14.

## Hasil terukur

| badge    | r14            | r15            |
|----------|----------------|----------------|
| MEMBER   | 32×8 / 104 w   | 32×8 / **5 w** |
| KNIGHT   | 31×8 / 206 w   | 31×8 / **5 w** |
| LORD     | 31×11 / 181 w  | 29×10 / **5 w**|
| PALADIN  | 32×7 / 156 w   | 32×7 / **4 w** |
| DUKE     | 31×11 / 256 w  | 29×10 / **5 w**|
| KING     | 31×11 / 264 w  | 28×10 / **5 w**|
| YOUTUBER | 32×7 / 214 w   | 32×7 / **8 w** |
| STREAMER | 32×7 / 219 w   | 32×7 / **8 w** |
| HELPER   | 32×8 / 160 w   | 32×8 / **5 w** |
| BUILDER  | 32×7 / 176 w   | 32×7 / **4 w** |
| MOD      | 25×11 / 178 w  | 23×10 / **5 w**|
| SRMOD    | 29×8 / 185 w   | 29×8 / **4 w** |
| ADMIN    | 30×9 / 180 w   | 30×9 / **5 w** |
| DEV      | 25×11 / 224 w  | 23×10 / **5 w**|
| MANAGER  | 32×7 / 181 w   | 32×7 / **4 w** |
| OWNER    | 32×9 / 172 w   | 32×9 / **5 w** |

**Semua dasar badge y = 19** (sama dengan r14, tidak melompat).

Ikon `$`, emoji, emote **identik dengan r14** — bbox `(12,11,19,18)` dan
`(12,11,20,19)` tidak berubah sama sekali.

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

Ukuran **2.715.483 byte**
sha256 `32f3f233eac0d2fa78128d5294230ecadc851545388cd3ef0c1bb238780bca27`

## Riwayat prefix rank

| rilis | th        | filter          | warna | catatan |
|-------|-----------|-----------------|-------|---------|
| ≤r13  | 7 (paksa) | NEAREST         | 4     | huruf hilang |
| r14   | maks 11   | LANCZOS         | 104–264 | **burik** |
| **r15** | **maks 10** | **LANCZOS+SNAP** | **4–8** | bersih |

## Sisa keterbatasan

Badge lebar (YOUTUBER, STREAMER, PALADIN, BUILDER, MANAGER) tetap 7 px dan
32 px lebar — rasio aslinya 5,1 sehingga mustahil masuk sel 32 px. Untuk
YOUTUBER/STREAMER warna 8 karena sumbernya memang punya 8 warna (bukan 5).
