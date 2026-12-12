# Ikon & Emoji Digeser Naik — r11

Tanggal: 2026-12-12
Keluhan: "ukuran segitu, posisi icon dan emoji lebih taro ke atas parah"

---

## Kondisi awal (r10) — terukur dari klien

Screenshot `Screenshot 2026-12-12 132843.png` (1920×1080):

Baris sidebar "Coins:":

| | y range |
|---|---|
| Teks "Coins:" | 502..512 (baseline 512) |
| Ikon `$` (U+E205) | 499..512 |

**Dasar ikon = 512 = baseline.** Secara matematis sudah sejajar, selisih 0.
Tapi secara **visual** terasa turun, karena ikon menempati bagian bawah sel
(ruang kosong 3 px di bawah art) sehingga pusat visualnya lebih rendah
daripada teks.

## Perbaikan r11

Glyph bersumber **persegi** (ikon & emoji) digeser naik **4 px** (= 1/8 sel).
Glyph **lebar** (badge rank/banner) **tidak** digeser — sudah sejajar, dan
menggesernya akan membuat badge menonjol ke atas (kejadian di r9).

Hasil terukur (atlas, cell 32):

| Glyph | r10 | r11 | geser |
|---|---|---|---|
| ikon `$` (U+E205) | (12,22,19,29) | (12,**18**,19,**25**) | **+4 px** |
| `money` | (12,22,19,29) | (12,18,19,25) | +4 px |
| emoji `happy` | (12,22,20,30) | (12,18,20,26) | +4 px |
| badge KING | (6,22,26,29) | (6,22,26,29) | **0** |
| badge MEMBER | (2,22,30,29) | (2,22,30,29) | **0** |

Tidak ada glyph yang keluar dari sel.

## Parameter yang bisa disetel

Geseran dikendalikan satu argumen, jadi tidak perlu ubah kode lagi:

```bash
python3 tools/build_bedrock_glyphs_v2.py \
    --java "<pack java>.zip" \
    --base /tmp/base_r7.mcpack \
    --out /tmp/r11.mcpack \
    --lift 0.125      # 0.125 sel = 4 px di cell 32
```

| `--lift` | geseran (cell 32) |
|---|---|
| 0 | 0 px (duduk di baseline, seperti r10) |
| 0.0625 | 2 px |
| **0.125** | **4 px (dipakai r11)** |
| 0.1875 | 6 px |
| 0.25 | 8 px |

Kalau 4 px masih kurang tinggi atau justru kelebihan, cukup sebut angkanya.

## Verifikasi

- 2.059 file, 145 panel, 394 item_texture, 0 menggantung
- 0 path ≥ 80, 0 glyph keluar sel
- Ikon item tetap 315×16 + 78×32 + 1×64
- Halaman tetap 512 px (12 halaman) → ukuran tampil tidak berubah
- Badge rank tetap 7 px seperti r10 (tidak tersentuh)

Pack: 2.711.698 byte, sha256 `9636dba0b298677bc4e9a5042fc6031d78604cf0cee41544940f14f960d0e165`

## Belum diuji

r11 **belum diverifikasi di klien** — geseran 4 px adalah perkiraan
berdasarkan selisih pusat visual, bukan hasil pengukuran setelah dipasang.
