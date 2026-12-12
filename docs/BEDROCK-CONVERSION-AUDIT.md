# Audit Kelengkapan Konversi

Diverifikasi 2026-12-12 dengan membandingkan SHA-1 setiap PNG sumber vs pack hasil.

## Ringkasan

| Pertanyaan | Jawaban |
|---|---|
| Semua PNG sumber masuk pack? | **YA — 1449 dari 1449 (100%)** |
| Semua file sumber dikonversi? | **Tidak — 565 JSON tidak bisa** (format Java) |
| Semua konten tampil di Bedrock? | **Tidak — dan tidak akan pernah bisa** |

## Bukti

```
PNG unik sumber                : 1449
PNG unik hasil                 : 1855
PNG sumber TIDAK ada di hasil  : 0      <-- nol
```

File sumber: **2087** (1505 PNG + 581 JSON + 1 mcmeta).
Hasil: **1913** file (1911 PNG + manifest + item_texture).

## Yang BERHASIL dikonversi

| Bagian | Jumlah |
|---|---|
| `textures/guis/` | 941 PNG |
| `textures/items/` | 958 PNG |
| `font/glyph_XX.png` | 12 halaman · 568 glyph PUA |
| `textures/item_texture.json` | 394 shorthand |
| `custom_mappings/premium.json` | 493 definisi CMD |

## Yang TIDAK dikonversi

| # | Konten | Jumlah | Bisa? | Alasan |
|---|---|---|---|---|
| 1 | `models/*.json` + `items/*.json` | 565 | ❌ | Format model Java. **Efeknya** digantikan mapping Geyser (493 CMD). |
| 2 | Glyph non-PUA BMP | **279** | ❌ | Bedrock tidak punya halaman glyph untuk range di luar PUA (U+22A6, U+2704, U+3181, U+4E03, …) |
| 3 | Glyph non-PUA astral | **104** | ❌ | Bedrock tidak bisa merender codepoint > U+FFFF sama sekali |
| 4 | Latar menu DeluxeMenus | 315 menu | ❌ | Bedrock tidak punya API mengganti latar container inventory |
| 5 | Model furniture | 66 | ❌ | FurnitureLib pakai ArmorStand + `Marker:1b`; Geyser melabeli "Can't Fix" |

### Catatan penting soal #2

279 glyph non-PUA itu **bukan hiasan** — semuanya panel menu 176px:

```
⊦  U+22A6  guis/menus/ranks/knightrank.png
✄  U+2704  guis/menus/warps/warps.png
ㆁ  U+3181  guis/menus/crates/rarecrate.png
🎁  U+1F381 guis/menus/serverguide/serverguide.png
```

Di Java, panel menu digambar sebagai **glyph overlay**, bukan tekstur container.
Di Bedrock, karakter itu dirender dengan glyph bawaan Bedrock → pemain Bedrock
akan melihat **simbol matematika / emoji** di tempat panel menu seharusnya.

Ini gejala kosmetik yang perlu diketahui, bukan kerusakan pack.

## Kesimpulan

- **Konversi pack: selesai 100%** untuk semua yang bisa dikonversi.
- **Konten tampil di Bedrock: tidak lengkap**, karena 4 dari 5 kategori di atas
  adalah batas arsitektur Bedrock, bukan pekerjaan yang terlewat.
