# Verifikasi ulang r18 — jawaban jujur: TIDAK, belum lengkap semuanya

Diverifikasi 2026-12-12 setelah klien menanyakan
"verifikasi ulang, apakah sudah lengkap semuanya?"

**Jawaban singkat: tidak.** Sebagian bisa saya lengkapi (dan sudah), sebagian
**tidak bisa** karena batas teknis Bedrock. Berikut rinciannya.

---

## Yang SALAH di r16 (saya temukan saat verifikasi ulang)

Saya membuat dua klaim yang keliru di r16. Keduanya sudah diperbaiki di r18.

### Kesalahan 1: saya bilang operator `-` tidak ada di Bedrock

**Itu salah.** Wiki resmi `wiki.bedrock.dev/json-ui/json-ui-intro` mencantumkan:

| Operator | Simbol | Contoh resmi |
|---|---|---|
| Subtraction | `-` | `($text - ' my')` |

Jadi `-` **memang ada** untuk string. Yang benar: `-` membuang **kemunculan
pertama** substring, bukan menghapus semua.

### Kesalahan 2: saya pakai format specifier `'%.9s'` yang belum terbukti

Vanilla `resource_pack/ui` (182 file) **tidak memakai format specifier string
sama sekali**. Semua `%` di sana hanya untuk layout (`%c`, `%sm`, `%x`, `%y`).
Mengandalkan `'%.9s'` berisiko ekspresi gagal dievaluasi.

**r18 membuang seluruh `'%.9s'` / `'%.0s'`** dan memakai operator `-` resmi.

### Kesalahan 3: panel `layer: 4` berada DI BAWAH latar chest

Struktur vanilla `chest_screen.json`:

```
root_panel    layer 1
common_panel  layer 5   <- latar chest (kayu abu-abu)
chest_panel   layer 5   <- isi chest
chest_label   layer 2
flying_item   layer 15
```

Panel r16 `layer: 4` → **kalah dari `common_panel` (5)**. Bahkan jika syarat
`visible` benar, panel akan tertutup latar chest. r18 menaikkan ke **layer 6**
(di atas common_panel 5, di bawah flying_item 15) dan menambah
`enabled: false` supaya panel tidak menelan klik item.

---

## Syarat `visible` yang sekarang dipakai (r18)

Hanya operator yang terdokumentasi resmi: `not`, `and`, `or`, `=`, `-`.

```python
# panel tampil bila judul = 8x七 + karakternya, dan judul tidak kosong
(not ($container_title = '')) and (($container_title - '七七七七七七七七') = '⟻')

# label disembunyikan bila judul = 8x七 + salah satu dari 145 panel
(not ( (($container_title - '七七七七七七七七⟻') = '') or ... × 145 ))
```

`$judul - 'X'` = buang kemunculan pertama `X`.

### Uji 10 kasus judul

| judul | panel | label | benar? |
|---|---|---|---|
| `七七七七七七七七⟻` | tampil | sembunyi | ✅ |
| `七七七七七七七七⤒` | tampil | sembunyi | ✅ |
| `七七七七七七七七⊦` | tampil | sembunyi | ✅ |
| `Warps` / `Skills` / `DailyQuests` | tidak | tampil | ✅ |
| `''` kosong | tidak | tampil | ✅ |
| `七七七七七七七七⟻ Extra` | tidak | tampil | ✅ |
| `七七七七七七七七` (tanpa panel) | tidak | tampil | ✅ |
| `七七七七七七七⟻` (7 padding) | tidak | tampil | ✅ |

## Hasil verifikasi pack r18

| item | nilai |
|---|---|
| jumlah file | 2061 |
| path ≥ 80 karakter | 0 |
| panel `_base` | **147** |
| panel terpasang di `controls` | **147 / 147** (kedua top_half) |
| texture panel hilang | 0 |
| layer panel | 6 (seragam) |
| operator tidak terbukti | **0** |
| item_texture | 394, 0 menggantung |
| halaman glyph | 12 × 512 px |

---

## CAKUPAN — 317 menu DeluxeMenus

| grup | menu | punya panel | kurang |
|---|---|---|---|
| coinshop | 13 | 13 | 0 |
| cosmetics | 5 | 5 | 0 |
| factories | 46 | 46 | 0 |
| geyser_buy_shop | 30 | 30 | 0 |
| geyser_sell_shop | 31 | 30 | 1 |
| jobs | 42 | 42 | 0 |
| kits | 8 | 8 | 0 |
| leaderboards | 1 | 1 | 0 |
| levels | 2 | 2 | 0 |
| lottery | 2 | 2 | 0 |
| nationtags | 18 | 18 | 0 |
| ranks | 5 | 5 | 0 |
| rewards | 1 | 1 | 0 |
| rtp | 2 | 2 | 0 |
| serverguide | 2 | 2 | 0 |
| settings | 2 | 2 | 0 |
| shop | 31 | 30 | 1 |
| teams | 1 | 1 | 0 |
| toolskins | 8 | 8 | 0 |
| warps | 1 | **1** | 0 |
| dungeons | 18 | 0 | **18** |
| rpg | 48 | 0 | **48** |
| **TOTAL** | **317** | **249** | **68** |

**68 yang kurang bukan bug konversi** — menunya memang tanpa panel di Java:

| grup | menu | `menu_title` di Java |
|---|---|---|
| rpg | 48 | `rpgaddon` |
| dungeons | 18 | `Default Menu` |
| shop, geyser_sell_shop | 2 | `Default Menu` |

Di server Java pun menu ini tampil chest polos dengan judul itu.

---

## Yang TIDAK BISA diselesaikan lewat resource pack

Ini bagian yang harus saya sampaikan terus terang. Menu yang Anda lihat di
screenshot **bukan** DeluxeMenus, jadi tidak akan pernah berubah lewat pack.

| Menu di screenshot | Plugin pemilik | Bisa lewat pack? |
|---|---|---|
| Auction | **PlayerAuctions** | ❌ tidak |
| Skills | **AureliumSkills / mcMMO** | ❌ tidak |
| DailyQuests | **O'DailyQuests** | ❌ tidak |
| Gui (kosong) | kemungkinan `/gui` plugin lain | ❌ tidak |
| Quest | DeluxeMenus `dungeons/*` (`Default Menu`) | ❌ memang tanpa panel |
| PlayerWarps | **DeluxeMenus `warps/warps.yml`** | ✅ **sudah** |

### Kenapa PlayerAuctions / Skills / DailyQuests tidak bisa

Ketiganya menggambar GUI dari **kode plugin**, bukan dari config DeluxeMenus:

- Judul inventory dibuat dinamis oleh plugin (`Bid Master`, dll).
- Tidak ada `menu_title` yang bisa saya petakan ke glyph.
- Resource pack Bedrock hanya bisa mengubah `ui/chest_screen.json` dan
  glyph font. Ia **tidak tahu** plugin apa yang membuka inventory.

Screenshot `144053` (Auction) judulnya `てててててててあ` — pola padding 7
karakter + 1 panel, tapi karakter panel itu milik plugin PlayerAuctions,
bukan texture pack Java yang kita konversi.

### Yang bisa dilakukan kalau ini penting

1. **Cari tahu plugin pastinya** — kirim output `/plugins` atau nama jar-nya.
2. Kalau plugin itu punya config GUI (mis. PlayerAuctions `guis.yml`),
   saya bisa audit apakah ia memakai glyph dari pack.
3. Kalau tidak punya, satu-satunya jalan adalah **plugin pembuka menu
   berbasis DeluxeMenus** — buat menu DeluxeMenus sendiri meniru tampilan
   Auction/Skills, lalu arahkan command-nya ke situ. Itu pekerjaan config,
   bukan pekerjaan pack.

---

## Ringkas

| Pertanyaan | Jawaban |
|---|---|
| Panel DeluxeMenus lengkap? | **249/317 menu**; 68 memang tanpa panel di Java |
| 147 panel bisa tampil? | Syarat `visible` sekarang pakai operator resmi; **layer sudah benar** |
| Judul `ttttttttt` hilang? | Ya, bila `visible` berfungsi seperti seharusnya |
| Auction / Skills / DailyQuests? | **Tidak** — bukan DeluxeMenus, tidak bisa lewat pack |

## Yang harus diuji klien

Saya tidak bisa menjalankan Minecraft Bedrock di sini. Tiga hal ini **harus**
dikonfirmasi dari screenshot:

1. Panel muncul (WARPS, SHOP MENU, dll).
2. Judul `ttttttttt` hilang.
3. Item di chest masih bisa diklik.

Kalau salah satu gagal, kirim screenshot + sebut yang mana — saya perbaiki
angka `layer`/syaratnya, bukan menebak.

Ukuran **2.721.824 byte**
sha256 `88d673b12c3f040c5f732c3a5277f982e3a6ac876d52284daaccb57fc7ec5bd0`
