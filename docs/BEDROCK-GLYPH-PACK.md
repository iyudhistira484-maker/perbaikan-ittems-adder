# Bedrock Glyph Pack — PremiumSetup

Dua file `.mcpack` siap pakai, dibangun dari `PremiumSetupTexturepack-1.21.4+ (1).zip`
menggunakan `tools/build_bedrock_glyph_pack.py`.

| File | Glyph | Ukuran | Halaman E0/E1 |
|---|---|---|---|
| `PremiumSetup-Glyphs-Bedrock-26.70.mcpack` | 545 | 376 KB | **dilewati** (aman) |
| `PremiumSetup-Glyphs-Bedrock-26.70-with-emotes.mcpack` | 568 | 380 KB | E1 ditimpa |

Pilih **satu**. Kalau ragu, pakai yang pertama.

---

## Cara kerja

Bedrock merender karakter PUA `U+XX00`–`U+XXFF` dari file `font/glyph_XX.png`:
satu sheet 16×16 sel, 256 karakter per halaman. Karakter `U+E2C5` diambil dari
sel indeks `0xC5` di `glyph_E2.png`.

Bedrock **tidak** memakai `font/default8.json`. Cukup PNG-nya.
Sumber: <https://wiki.bedrock.dev/text/custom-emojis> (dikonfirmasi langsung).

Script mempertahankan ukuran visual relatif terhadap tinggi baris 16 px:

```
tinggi_em = attributes.height / 16
lebar_em  = tinggi_em × (png_width / png_height)
```

`ascent`/`descent` dipakai untuk posisi vertikal di dalam sel.

## Pemetaan halaman

| Halaman | Glyph | Isi |
|---|---|---|
| `glyph_E2.png` | 51 | ikon menu: palu hakim, medali, mahkota, tongkat sihir, tengkorak, jam, koin, castle |
| `glyph_E3.png` | 151 | **lambang bendera** (negara/klan) |
| `glyph_E4.png` | 40 | prefix pangkat: member, knight, lord, paladin, duke, king |
| `glyph_E5.png` | 101 | ikon UI |
| `glyph_E6.png` | 32 | ikon stats RPG + progress bar lebar |
| `glyph_F2.png` | 1 | panel menu 176×116 |
| `glyph_F4.png` | 77 | tag class: warrior, assassin, wizard, archer, ninja, barbarian |
| `glyph_F5.png` | 1 | warriormenu 176×115 |
| `glyph_F6.png` | 6 | ikon kecil |
| `glyph_F7.png` | 7 | panel dialog NPC |
| `glyph_F8.png` | 78 | panel menu NPC (courier, merchant, farmer) + progress bar |

Resolusi sel **32 px** → sheet 512×512. Bisa diubah dengan `--cell 16|32|64|128`.

## Halaman E0 / E1 — baca sebelum memilih

`glyph_E0.png` = tombol kontrol vanilla (A, B, D-pad).
`glyph_E1.png` = ikon vanilla lain (Minecoin, Agent).

Pack versi **tanpa emotes** tidak menyentuh keduanya, sehingga **23 emote**
(`begging`, `clown`, `crying`, `heart`, `skull`, `thumbup`, …) **tidak muncul**.

Pack versi **dengan emotes** menimpa `glyph_E1.png`. Konsekuensinya:

- 23 emote muncul (U+E100–U+E116).
- Ikon vanilla di halaman E1 **hilang**, tapi hanya untuk pemain yang mengaktifkan pack ini.
- Satu-satunya yang benar-benar terlihat di gameplay normal biasanya ikon **Minecoin**
  di layar Store/Inventory. Di server ini kecil kemungkinan dipakai.
- **Tidak merusak apa pun** — halaman E1 bukan bagian dari font teks utama.

> Karakter `U+E1xx` di Bedrock adalah **halaman berbeda** dari `U+E1xx` di Java.
> Di Java, `U+E100` = emote `begging`. Di Bedrock, `U+E100` = ikon vanilla nomor 0.
> Karena itu pack ini menaruh emote di sel yang sama pada halaman E1 — hasilnya
> karakter `U+E100` menampilkan gambar yang sama di kedua platform.

## Batasan yang tidak bisa dihilangkan

1. **198 glyph dipersempit.** Panel menu selebar 176 px dan progress bar 119 px
   punya rasio lebar > 1 sel. Proporsi dipertahankan tapi ukurannya mengecil agar
   muat satu sel. Daftar lengkap ada di output JSON script (`dipersempit`).
   Kalau panel jadi terlalu kecil, naikkan `--cell 64` (sheet 1024×1024, ~4× ukuran file).
2. **Glyph hanya tampil kalau server mengirim karakternya.**
   Bedrock merender `U+XXXX` hanya jika teks yang dikirim server memuat karakter itu.
   Pack ini **tidak** mengubah teks apa pun.
3. **Tidak tampil di Ore UI.** Menu sistem Bedrock versi baru memakai font sendiri.
   Chat, sign, book, nama item, lore, scoreboard, tab — semua tetap bekerja.
4. **"Force Unicode Font" harus MATI.** Kalau pemain menyalakannya
   (Options → Language), Bedrock memakai font fallback dan glyph pack diabaikan.
5. **Hanya PUA.** Provider `nonlatin_european.json` (374 glyph) tidak dikonversi
   karena karakter Latin/Arab/Jepang di Bedrock sudah punya glyph bawaan.

## Instalasi

### Untuk tes lokal (paling cepat)
1. Kirim `.mcpack` ke HP/PC.
2. Buka file → Minecraft mengimpor otomatis.
3. **Settings → Global Resources** → aktifkan pack.

### Untuk semua pemain Bedrock (lewat Geyser)
```
plugins/Geyser-Spigot/packs/PremiumSetup-Glyphs.mcpack
```
Lalu restart server. Geyser mengirim pack ke setiap pemain Bedrock saat join.
Bedrock meminta konfirmasi unduhan — pemain harus menekan **Accept**.

Pack dari Geyser dan pack dari ForcePack bisa **bertabrakan** di halaman yang sama
(keduanya menulis `glyph_E2.png`). Kalau mengaktifkan ForcePack Geyser, jangan
pasang pack ini juga.

## Verifikasi

Isi pack:

```
manifest.json
font/glyph_E2.png … glyph_F8.png   (11 atau 12 halaman, 512×512, RGBA)
```

`manifest.json` memakai `format_version` 2 dan `min_engine_version` `[1,26,70]`.

Indeks 568 glyph (karakter ↔ gambar sumber) ada di `GLYPH-INDEX.md`.

## Regenerasi

```bash
python3 tools/build_bedrock_glyph_pack.py <pack.zip> -o out.mcpack --cell 32
python3 tools/build_bedrock_glyph_pack.py <pack.zip> -o out.mcpack --cell 64   # lebih tajam
python3 tools/build_bedrock_glyph_pack.py <pack.zip> -o out.mcpack --include-e1 # +23 emote
```
