# Status: Sudah Full Convert?

Dijawab 2026-12-12, setelah audit ulang pack final.

## Jawaban

**Pack-nya sudah full. Tapi belum di pasang, jadi belum terbukti di klien.**

| Pertanyaan | Jawaban |
|---|---|
| Ada tekstur hilang? | **Tidak. 1449/1449.** |
| Fungsi yang tadinya mati, sudah hidup? | **Ya — #1 dan #2 selesai.** |
| Sisa yang tidak bisa? | **1 saja: furniture (66).** |
| Sudah dites di Bedrock? | **Belum.** Pack belum dipasang. |

---

## Verifikasi pack final

`deliverables/bedrock-full/PremiumSetup-Bedrock-GUI.mcpack`

```
PNG sumber 1449/1449 (SHA-1 per file)   OK
958 tekstur item                         OK
941 tekstur guis                         OK
12 halaman glyph                         OK
394 entri item_texture                   OK
145 panel GUI (JSON UI)                  OK
chest_screen.json valid                  OK
493 mapping CMD                          OK
versi 1.1.0 (UUID sama = update)         OK
2.059 file total
```

SHA-1: **0 dari 1449** PNG sumber yang tidak ditemukan di pack hasil.

---

## Yang tadinya hilang, sekarang

| # | Item | Dulu | Sekarang |
|---|---|---|---|
| 1 | Panel menu (145) | mati, tampil simbol bawaan | **hidup, 100% ukuran asli** |
| 2 | Latar container | mati, latar abu-abu vanilla | **hidup, ukuran asli** |
| 3 | Furniture (66) | mati | **tetap mati** — batas Geyser |

#1 dan #2 ternyata satu solusi (JSON UI), bukan dua pekerjaan terpisah.

---

## Sisa yang tidak bisa: furniture

Bukan pekerjaan yang terlewat. Bedrock **tidak pernah menerima entitasnya**:
Geyser melewati ArmorStand bertanda `Marker:1b` (Can't Fix #1251, #1735).

Jalurnya ganti jenis entitas, bukan pack:
`GeyserDisplayEntity` atau `ModelEngine` (sudah terpasang di server).

---

## Yang harus dilakukan supaya benar-benar terbukti

### 1. Pasang pack + mapping

| # | Komponen | Tujuan |
|---|---|---|
| 1 | `PremiumSetup-Bedrock-GUI.mcpack` | `plugins/Geyser-Spigot/packs/` |
| 2 | `custom_mappings/premium.json` | `plugins/Geyser-Spigot/custom_mappings/` |

Lalu **restart Geyser** (bukan reload). Mapping hanya dibaca saat startup.

Cek log: `Registered 493 custom item`

### 2. Uji 3 hal di klien Bedrock

| Yang diperiksa | Kalau gagal |
|---|---|
| Glyph menu (bendera, ikon) muncul | pack tidak aktif |
| Ikon item CMD muncul | `custom_mappings/` kosong atau Geyser belum restart |
| Panel menu muncul + posisi pas | sesuaikan `PANEL_CENTRE` / `TOP_BASE` |

---

## Kalimat yang jujur

"Full convert" bisa berarti dua hal, dan bedanya penting:

**Kalau artinya "semua yang bisa dikonversi sudah dikonversi"** → ya, selesai.
Nol tekstur hilang, semua glyph ada, panel dan latar sudah ditangani.

**Kalau artinya "sudah terbukti jalan di Bedrock"** → belum. Pack belum pernah
dipasang, dan panel GUI belum pernah dilihat mata manusia di klien.

Yang pertama sudah selesai. Yang kedua butuh satu kali pasang dan satu kali tes.
