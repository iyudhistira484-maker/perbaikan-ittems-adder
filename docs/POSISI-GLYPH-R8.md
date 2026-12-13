# Posisi Glyph Terlalu Rendah — r8

Tanggal: 2026-12-12
Keluhan: "kurang posisinya aja yang kurang ke atas"
Screenshot acuan: `Screenshot 2026-12-12 124644.png` (r7, 1920×1080)

---

## Gejalanya

Bukan cuma emoji NPC. **Semua** glyph turun dari baseline:

- ikon `$`, koin, level, pedang di sidebar
- emoji NPC
- ikon item

Contoh terukur (ikon `$`, glyph U+E205 dari `guis/icons/money.png`):

| | nilai |
|---|---|
| baseline teks "Coins:" | y = 512 |
| ikon `$` | y = 505..518 |
| selisih | ikon **6 px di bawah baseline** |

## Sebabnya

Rumus penempatan saya memakai `descent` sebagai jarak art ke **dasar sel**:

```python
y = sy + cell - (descent/16)*cell - th
```

Padahal di font Java, `descent = height - ascent` diukur dari **baseline**,
bukan dari dasar sel. Dua kesalahan:

1. `descent` dipakai relatif ke dasar sel (seharusnya relatif ke baseline).
2. Saat descent > 0, glyph justru terdorong **ke atas** dari dasar sel —
   jadi untuk glyph yang punya descent, arahnya malah terbalik.

Selain itu: **dasar sel glyph Bedrock bukan baseline.** Dari pengukuran
klien, baseline ada 3 px sel di atas dasar sel (cell 32), yaitu 6 px layar.

## Rumus yang benar

```python
baseline   = cell - O                    # O = cell * 3/32
asc_scaled = ascent * (th / height)
y          = sy + baseline - asc_scaled
```

`ascent` = berapa px art naik di atas baseline. Cukup kurangi baseline.
`descent` tidak perlu dipakai — kalau ascent benar, descent otomatis benar.

**Jangan** pakai `baseline - descent`. Itu membalik tanda dan membuat glyph
turun makin dalam saat descent > 0. Sempat terjadi di percobaan pertama r8:
`npc.png` malah turun 4 px sebelum diperbaiki.

## Hasil verifikasi (bukan klaim)

| Glyph | ascent | bbox di sel | Hasil |
|---|---|---|---|
| `coin` (h 7) | 7 | `(12,22,19,29)` | dasar = 29 = baseline ✓ |
| `happy` (h 8) | 7 | `(8,15,24,31)` | 2 px di bawah baseline ✓ |
| `npc` (h 16) | 9 | `(8,17,24,30)` | ~1 px di bawah baseline ✓ |

- 0 glyph keluar dari selnya.
- Glyph yang menyentuh dasar sel turun dari 94 → 26 (lebih sedikit yang
  menggantung di bawah baseline).
- Halaman tetap **512×512** semua (12 halaman) → ukuran tampil **sama
  dengan r7**, tidak ada pembesaran.
- Semua tetap NEAREST, tanpa upscale, tanpa gradasi.

Pack: 2.736.199 byte, 2.059 file, 145 panel, 0 path ≥ 80.

## Batas yang masih ada

- Ukuran glyph tidak berubah (halaman tetap 512). Kalau ingin lebih besar
  sekaligus tajam, sudah terbukti tidak bisa lewat jalur glyph — lihat
  `TAJAM-TANPA-BESAR-R7.md`.
- Panel 176 px tetap tidak bisa 1:1 lewat glyph (satu glyph = satu sel).
  Jalurnya JSON UI.

## Belum diuji

r8 **belum diverifikasi di klien.** Perlu screenshot menu yang sama untuk
konfirmasi posisi.
