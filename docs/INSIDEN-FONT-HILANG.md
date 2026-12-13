# Ikon Scoreboard & NPC Hilang — Penyebab & Perbaikan

Status: **ditemukan, sudah diperbaiki**. Berlaku untuk paket panel shop
sebelum 2026-12-13 02:31.

## Gejala

- Ikon di scoreboard jadi kosong / kotak
- Ikon di NPC jadi kosong
- Teks biasa **masih normal** (huruf a-z, angka)
- Muncul setelah resource pack dipasang ulang

## Penyebab

Paket `panel-shop` lama berisi:

| | |
|---|---|
| File gambar | `char/panel.png` |
| Yang dirujuk provider | `minecraft:char/panel_v.png` |

Namanya **tidak sama**. `panel_v.png` tidak pernah ada di dalam paket.

Minecraft memperlakukan bitmap provider yang teksturnya hilang sebagai
**error**, bukan warning. Provider yang gagal mengakibatkan **seluruh
file font dibuang**.

Karena itu `assets/minecraft/font/default.json` — font **default**
Minecraft — ikut tidak terpakai. Semua teks lalu jatuh ke font cadangan
yang isinya cuma ASCII, jadi:

- huruf dan angka → masih tampil
- karakter PUA (semua ikon custom) → **hilang**

Itulah kenapa hanya ikon yang rusak, bukan seluruh teks.

## Bug kedua (lebih halus)

Versi berikutnya sempat memakai **satu** PNG 176x218 untuk **dua**
provider dengan `height` 82 dan 136.

Bitmap font membagi PNG jadi grid sesuai larik `chars`. Dengan
`chars = [[glyph]]` (1x1), sel = seukuran PNG penuh. Jadi provider
`height: 82` memakai sel 176x218 dan provider `height: 136` memakai sel
176x218 juga. Hasilnya glyph **gepeng**.

Yang benar: **satu file per tinggi**, sel = 176 x tinggi panelnya,
grid 1x1, skala 1:1.

## Perbaikan

`tools/buat-panel-shop.py` sekarang menulis:

```
char/panel_82.png     176x82    -> glyph U+E0F0
char/panel_136.png    176x136   -> glyph U+E0F1
font/default.json     dua provider, file-nya cocok
```

Diverifikasi:

| Cek | Hasil |
|---|---|
| Setiap `file` di provider benar-benar ada | ✅ |
| `ascent` <= `height` | ✅ 0 <= 82/136 |
| Grid tiap PNG 1x1 (tidak gepeng) | ✅ |
| Isi PNG tidak kosong | ✅ |

## Kalau sudah terlanjur pasang versi lama

Buka `assets/minecraft/font/default.json` di resource pack kamu, **hapus**
dua provider yang menunjuk `minecraft:char/panel_v.png` atau
`minecraft:char/panel.png`. Simpan, kirim ulang pack.

Ikon akan langsung kembali. Setelah itu baru pasang versi yang benar.

## Kalau di BEDROCK yang hilang

Ini kasus berbeda. Glyph bitmap Java **tidak** ikut diterjemahkan ke
Bedrock. Kalau hanya Bedrock yang kehilangan ikon, penyebabnya bukan
paket panel ini. Yang perlu dicek:

1. `.cedata` versi terbaru (lihat `docs/SETUP-BEDROCK-TUNTAS.md`)
2. Versi ekstensi Geyser == versi core CraftEngine
3. Log `BedrockFontGenerator` / `Skipped` saat `/ce reload all`

## Kesalahan proses saya

Paket ini saya kirim tanpa memvalidasi bahwa setiap provider font
menunjuk file yang benar-benar ada. Pemeriksaan nama file tidak saya
lakukan. Itu penyebab insiden ini.
