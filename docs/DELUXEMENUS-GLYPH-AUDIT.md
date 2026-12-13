# Audit Glyph DeluxeMenus ↔ Bedrock Pack

Sumber: `archive-2026-12-12T032025Z.tar.gz` (317 file menu dari VPS, 03:20 WIB).
Diverifikasi 2026-12-12.

## Kesimpulan: 100% tercakup

```
codepoint PUA dipakai config : 156
tersedia di pack Bedrock     : 156
TIDAK ada                   : 0      <-- nol
```

Semua glyph yang dipakai menu benar-benar ada di halaman `glyph_XX.png` yang
dibangun. Tidak ada kotak kosong.

## Sebaran

| Halaman Bedrock | Codepoint dipakai |
|---|---|
| `glyph_E2.png` | 1 |
| `glyph_E3.png` | **150** (lambang negara di `nationtags/`) |
| `glyph_E4.png` | 5 |

## Pemakaian teratas

| Codepoint | Muncul | File |
|---|---|---|
| `U+E226` | 120× | `kits/kits_previewduke.yml` |
| `U+E332` | 3× | `nationtags/all_nationtags_3.yml` |
| `U+E307` | 3× | `nationtags/all_nationtags_1.yml` |

Total kemunculan: **428** di 28 file dari 317.

## Struktur menu yang dikirim

| Folder | File |
|---|---|
| `rpg` | 48 |
| `factories` | 46 |
| `jobs` | 42 |
| `shop` | 31 |
| `geyser_sell_shop` | 31 |
| `geyser_buy_shop` | 30 |
| `nationtags` | 18 |
| `dungeons` | 18 |
| `coinshop` | 13 |
| `toolskins`, `kits` | 8 + 8 |
| lainnya | 15 |

Catatan: sudah ada folder `geyser_sell_shop` dan `geyser_buy_shop` — artinya menu
untuk pemain Bedrock memang sudah disiapkan terpisah. Bagus.

## Yang tersisa tidak bisa

**279 glyph non-PUA** (`U+22A6`, `U+2704`, `U+3181`, `U+1F381`, dst) dipakai
sebagai **panel latar 176px**. Bedrock tidak punya halaman glyph untuk range itu,
jadi panel besar tidak akan muncul — hanya karakter bawaan Bedrock.

Glyph PUA yang dipakai menu (156 buah) semuanya kecil: bendera, ikon, prefix —
dan semuanya berfungsi.
