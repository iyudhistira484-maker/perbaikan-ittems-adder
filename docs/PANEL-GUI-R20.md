# r20 — paket GUI lengkap: 401 panel, 2 layar

Dibangun 2026-12-12 setelah instruksi **"lengkapinn"**.

r20 menggantikan r16/r18. Saya menemukan bahwa **r16 dan r18 saya salah** karena
saya membangun ulang `chest_screen.json` dengan tangan dan **membuang tool yang
sudah ada dan sudah benar**: `tools/apply_chest_gui_backgrounds.py`.

---

## Kesalahan saya di r16 dan r18

### 1. Saya menulis ulang ekspresi `visible` yang sudah benar

Tool asli memakai idiom yang **terbukti** di klien:

```
lacks(ch) = (judul - 'X') = judul
panel     = not lacks(ch)                      -> tampil bila judul MEMUAT X
label     = lacks(a) and lacks(b) and ...      -> sembunyi bila ada panel
```

Artinya: `-` **membuang SEMUA** kemunculan substring, bukan yang pertama.
Di r16 saya menulis `(judul - 'X') = ''` — salah total.
Di r18 saya menulis `(judul - '七' x8) = 'X'` — juga berbeda dari idiom asli.

### 2. Saya memakai format specifier `'%.9s'` yang tidak ada di vanilla

Sudah dibuang. r20 hanya memakai `-`, `=`, `not`, `and`.

### 3. Saya salah soal `layer`

Saya kira `common_panel` = layer 5, jadi saya naikkan panel ke 6 di r18.
Setelah membaca `ui_common.json` baris 5912:

```
common_panel                      (tanpa layer)
  bg_image@dialog_background      layer 1   <- latar abu chest
chest_panel                       layer 5
  small/large_chest_panel_top_half
    chest_label                   layer 2   <- judul
    <panel kita>                  layer 4   <- >1 dan <5 == BENAR
```

`layer: 4` adalah nilai yang dipakai tool dan VoxelCore. r18 saya (6) tidak
merusak, tapi bukan nilai yang teruji.

### 4. **Saya bilang Auction/Skills/DailyQuests "tidak bisa" — itu salah**

Saya membaca `font/default.json` dengan filter `0xE000..0xF8FF` (Private Use
Area). Panel-panel ini memakai codepoint di luar PUA:

| Menu | Codepoint | File |
|---|---|---|
| Auction House | U+316B `ㅫ` | `guis/menus/auction/auctionmain.png` |
| Skills | U+FE39 `︹` | `guis/menus/skills/skillsmenu.png` |
| Daily Quests | U+1F390 `🎐` | `guis/menus/dailyquests/dailyquests.png` |
| Battle Pass | U+2B42 `⭂` | `guis/menus/battlepass/rewards.png` |
| RPG Grinwood | U+F273 dst | `guis/menus/rpg/grinwoodtown/*` |

Filter itu ada di tool `build_bedrock_glyphs_v2.py`, **bukan** di
`apply_chest_gui_backgrounds.py`. Tool yang benar tidak punya filter itu.

---

## Yang ditambahkan r20

### 1. Semua panel, bukan hanya yang dipakai yml

`--all-panels` (argumen baru). Tanpa ini tool menyaring ke panel yang muncul di
`menu_title` yml DeluxeMenus. Itu melewatkan panel milik plugin lain yang
judulnya dibuat kode plugin, bukan yml.

| | r16/r18 | r20 |
|---|---|---|
| panel | 147 | **401** |
| sumber filter | rebuild tangan | tool resmi + `--all-panels` |

### 2. Layar kedua: `data_driven_container_screen.json`

**Ini gap yang paling besar.** Geyser membuka container **1-6 baris** sebagai
*data driven container*, bukan `chest_screen`.

160 menu DeluxeMenus berukuran 1-3 baris:

| size | baris | jumlah menu |
|---|---|---|
| 18 | 2 | 1 |
| 27 | 3 | 11 |
| 36 | 4 | 22 |
| 45 | 5 | 66 |
| 54 | 6 | 150 |
| 9 | 1 | 20 |

Kontrol-nya ada di `panel_top_half`, dan berkas `desktop_panel` vanilla sudah
berisi 6 entri `requires: $container_rows_N` yang memilih
`$container_top_half_size` secara otomatis:

```
rows 1 -> 176x130     rows 4 -> 176x184
rows 2 -> 176x148     rows 5 -> 176x202
rows 3 -> 176x166     rows 6 -> 176x220
```

Jadi satu `panel_top_half` menutup semua baris. r20 menambal **kedua** layar.

### 3. Potong otomatis di atas baris inventory

Bedrock menyisakan 7 px lebih sedikit antara baris chest dan inventory
dibanding Java, jadi panel utuh menutupi tepi baris inventory pertama.
Tool memotong lewat `uv_size`:

```
visible = inventory_top - panel_top
uv_size = [lebar, tinggi_png * visible / tinggi_tampil]
```

Di r20: **311 dari 401** panel terpotong otomatis, 90 tidak perlu.

---

## Hasil verifikasi

| item | nilai |
|---|---|
| file | 2.316 |
| path ≥ 80 karakter | 0 |
| PNG panel | **401** |
| panel di `chest_screen.json` | **401** |
| panel di `data_driven_container_screen.json` | **401** |
| texture hilang | 0 |
| referensi menggantung | 0 |
| operator tidak terbukti (`%.9s`, `string_*`) | **0** |
| item_texture | 394 |
| halaman glyph | 12 |

### Uji logika `lacks()` — 11 kasus

| judul | panel | label | benar |
|---|---|---|---|
| `七七七七七七七七⟻` (warps) | tampil | sembunyi | ✅ |
| `七七七七七七七七㊐` (factories) | tampil | sembunyi | ✅ |
| `七七七七七七七七ㅫ` (auction) | tampil | sembunyi | ✅ |
| `七七七七七七七七︹` (skills) | tampil | sembunyi | ✅ |
| `七七七七七七七七⭂` (battlepass) | tampil | sembunyi | ✅ |
| `Warps` | tidak | tampil | ✅ |
| `Skills` | tidak | tampil | ✅ |
| `''` | tidak | tampil | ✅ |
| `七七七七七七七七⟻ Extra` | tampil | sembunyi | ✅ |
| `七七七七七七七七` | tidak | tampil | ✅ |
| `七七七七七七七⟻` (7 padding) | tampil | sembunyi | ✅ |

Bukti `$container_title` sampai utuh ke Bedrock: screenshot klien
`144153` menampilkan `七七七七七七七七?` — 8×`七` + 1 karakter panel (jadi `?`
karena glyph-nya tidak ada). Itu bukti langsung bahwa ekspresi bisa membaca
karakter panel dari judul.

---

## Cakupan menu

| | jumlah |
|---|---|
| menu DeluxeMenus total | 317 |
| punya panel | **249** |
| tanpa panel | 68 |

68 sisanya **bukan bug** — menunya memang tanpa panel di Java:

| grup | n | `menu_title` di Java |
|---|---|---|
| rpg | 48 | `rpgaddon` |
| dungeons | 18 | `Default Menu` |
| shop | 1 | `Default Menu` |
| geyser_sell_shop | 1 | `Default Menu` |

Isi 48 berkas rpg: `material: PAPER`, `display_name: 'YOU NEED THE RPG ADDON
TO HAVE THIS FILE'` — stub, bukan menu. Isi 18+2 berkas `Default Menu`:
DIRT/STONE/GRAVEL dengan `permission: deluxemenus.admin` — menu contoh bawaan
DeluxeMenus, bukan menu server.

---

## Yang berubah di repo

- `tools/apply_chest_gui_backgrounds.py`
  - argumen `--all-panels`
  - menambal layar kedua `data_driven_container_screen.json`
  - validasi ikut memeriksa layar kedua
- `deliverables/bedrock-full/PremiumSetup-Bedrock-GUI.mcpack`

**3.663.723 byte**
sha256 `abc5df1bd33e1d1c083ba26d27bb02c7a306e7a970626bb5a26b01f61856cc10`

---

## Yang masih harus diuji klien

Saya tidak bisa menjalankan Minecraft Bedrock di sini.

1. Menu 6 baris (shop, geyser) — panel muncul?
2. Menu 1-3 baris (ranks, warps, teams) — panel muncul lewat layar kedua?
3. Judul `七七七七…` sudah hilang?
4. Item masih bisa diklik?
5. Auction / Skills / Daily Quests — panel muncul?

Kalau ada yang gagal, sebutkan **menu mana** + kirim screenshot. Saya tidak akan
menebak angka lagi.
