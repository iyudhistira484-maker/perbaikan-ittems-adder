# Bug Logika Tinggi Glyph — r10

Tanggal: 2026-12-12
Keluhan: "rank prefixnya terlalu kebawah tidak sejajar dengan username"

---

## Kesalahpahaman saya yang sebenarnya

Saya mengira `height` di font bitmap Java adalah **pengali** (berapa em
tinggi glyph). **Itu salah.** `height` adalah **tinggi render dalam px**
pada kanvas 16 px = 1 em.

Bukti dari pack itu sendiri:

| File | Sumber | `height` | Di Java digambar |
|---|---|---|---|
| `begging.png` | 16×16 | 8 | **16 px** (= ukuran sumber) |
| `coin.png` | 7×7 | 7 | **7 px** (= ukuran sumber) |
| `king.png` | 39×14 | 7 | **7 px** (= setengah sumber) |

`king.png` sumbernya 14 px tapi `height: 7` → Java MENGGAMBAR 7 px.
Saya menggambarnya 14 px → **2× terlalu tinggi**.

## Bukti dari klien

Screenshot r9 (`Screenshot 2026-12-12 132011.png`):

| | tinggi di layar |
|---|---|
| Badge KING | 36 px |
| Teks "Rank NPC" | 25 px |
| **Rasio** | **1,44** |

Seharusnya (Java): `height` 7 : 8 = **0,88**. Selisih 1,64×.

## Bug yang menutupi masalah

Rumus lama:

```python
th = round(h_em * cell)        # 7/16*32 = 14
if th > src_h: th = src_h      # pengaman
```

| Glyph | hitungan | pengaman | hasil |
|---|---|---|---|
| `coin` 7×7 | 14 | 14 > 7 → **7** | kebetulan **benar** |
| `king` 39×14 | 14 | 14 > 14? tidak | **14** ❌ |

Pengaman ukuran-sumber itu **menutupi bug** untuk ikon kecil, tapi tidak
menolong badge. Itu sebabnya ikon terlihat benar sedangkan badge tidak.

## Perbaikan r10

Tinggi = `height` px apa adanya:

```python
th = max(1, min(cell, round(g["height"] * 1.0)))
tw = max(1, min(cell, round(sw * th / sh)))
```

Hasil terukur:

| Glyph | `height` | tinggi di atlas | dasar | rasio vs teks 8 |
|---|---|---|---|---|
| MEMBER, KNIGHT, KING, YOUTUBER, MOD, ADMIN | 7 | **7** | 29 = baseline | **0,88** ✓ |
| `coin` | 7 | 7 | 29 | 0,88 ✓ |
| `begging` (teks) | 8 | 8 | 30 | 1,00 ✓ |

Rasio badge:teks **0,88 — persis seperti Java.**

## Verifikasi regresi

- 2.608 sel identik dengan r9
- 464 sel berubah — **semua jadi lebih kecil**, 0 membesar, 0 hilang
- Ikon item tetap 315×16 + 78×32 + 1×64
- 0 glyph keluar sel, 0 path ≥ 80, 0 tekstur menggantung, 145 panel
- Halaman tetap 512 px (12 halaman)

Pack: 2.711.560 byte, sha256 `aa3abd3d8ebc87db0a452b98ad08b2b99f8abf855c0a44594a97a61d497cb597`

## ⚠️ Risiko yang harus diketahui

Dengan tinggi 7 px (bukan 14), badge jadi **lebih kecil** — sama seperti
di Java (badge memang lebih pendek dari teks). Tapi karena lebar dipotong
ke 1 sel (32 px), teks di dalam badge bisa **kurang terbaca**.

Kalau ternyata terlalu kecil, alternatifnya: naikkan `height` khusus badge
di sisi server (DeluxeMenus/TAB), atau pakai badge teks berwarna.

## Belum diuji

r10 **belum diverifikasi di klien.** Angka di atas dari atlas pack,
bukan dari layar.
