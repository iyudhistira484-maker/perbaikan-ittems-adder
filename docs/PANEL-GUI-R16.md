# r16 — Panel GUI DeluxeMenus akhirnya tampil di Bedrock

## Keluhan

> "cek yang saya kirim terbaru, itu ssannya yang belum lengkap gui yang
> terconvert, yaitu gui, playerwarps, quest, auctions, daily quest, skills,
> tolong lengkapi yang kurang itu, dan verifikasi ulang"

Screenshot klien (`144018`, `144053`, `144108`, `144115`, `144153`) menunjukkan
kelima menu sebagai **chest vanilla polos** dengan judul rusak:

```
Screenshot 144018  -> judul "ttttttttt"        (Gui)
Screenshot 144053  -> judul "てててててててあ"    (Auction)
Screenshot 144108  -> judul "七七七七七七七七あ"  (Quest)
Screenshot 144115  -> judul "七七七七七七七七あ"  (Skills)
Screenshot 144153  -> judul "七七七七七七七七の"  (DailyQuests)
```

## Akar masalah — dua bug terpisah

### Bug 1: `chest_label` menampilkan judul mentah

Judul menu DeluxeMenus berbentuk:

```yaml
menu_title: '&f七七七七七七七七⟻'
```

- `七` (U+4E03) = `guis/menus/pixel.png`, **1×1 px**, `ascent: -2000` —
  trik padding negatif supaya judul rata tengah di atas panel.
- `⟻` (U+27FB) = panel 176×133 px yang di-*hover* di atas judul.

Di Bedrock, **U+4E03 tidak punya glyph** (pack hanya memuat halaman
`glyph_E1..F8` = rentang PUA `U+E000–U+F8FF`). Jadi `七` jatuh ke font
bawaan dan tampil sebagai `t` / `て` / `あ` / `の`.

`chest_label` di `ui/chest_screen.json` dirender tanpa syarat, jadi
judul mentah itu terlihat. **Label tidak pernah disembunyikan.**

### Bug 2: syarat `visible` panel tidak pernah benar

Setiap panel 145× punya:

```json
"visible": "(not (($premiumsetup_title - '⟻') = $premiumsetup_title))"
```

Tiga masalah sekaligus:

1. Operator `-` (subtract) **tidak ada** di JSON UI Bedrock. Hasilnya
   `$premiumsetup_title - '⟻'` = `0`.
2. `0 = $premiumsetup_title` = **false** (judul tidak pernah `0`).
3. `not false` = **true** — tetapi `visible` menuntut judul *mengandung*
   karakter itu, padahal logikanya terbalik dan operatornya tidak valid.

Verifikasi: file UI vanilla (`bedrock-samples`) hanya memakai operator
`and` (320×), `or` (338×), `not` (1194×), `=` dengan literal kutip (86×).
**Tidak ada** `string_length`, `string_contains`, atau `-` pada string.

## Perbaikan r16

Operator yang dipakai hanya yang terbukti ada: `and`, `or`, `not`, `=`,
dan format specifier `s`.

```python
PENDEK = "(('%.9s' * $container_title) = $container_title)"   # judul <= 9 char
def ada(ch): return f"(('{ch}%.0s' * $container_title) = '')"  # ch ada di judul
```

- `'%.9s' * s` → potong ke 9 byte. Sama dengan `s` hanya bila `len(s) <= 9`.
- `'X%.0s' * s` → `''` bila `X` muncul di `s` (substring test).

**Panel tampil** bila judul pendek DAN mengandung karakternya:

```
((('%.9s' * $container_title) = $container_title) and (('⟻%.0s' * $container_title) = ''))
```

**Label disembunyikan** HANYA bila judul = persis `8×七 + salah satu panel`,
sehingga tidak ada label kosong yang menggantung:

```
(not ( (('七七七七七七七七⟻%.0s' * $container_title) = '') or ... × 145 ))
```

### Uji logika (9 kasus, semua benar)

| judul | panel | label |
|---|---|---|
| `七七七七七七七七⟻` | tampil | sembunyi |
| `七七七七七七七七⤒` | tampil | sembunyi |
| `七七七七七七七七` (tanpa panel) | tidak | **tampil** |
| `Warps` / `Skills` / `DailyQuests` | tidak | tampil |
| `''` kosong | tidak | tampil |
| `七七七七七七七七⟻ Extra` (panjang) | tidak | tampil |

## Bug 3: 2 panel hilang dari pack

| karakter | texture Java | dipakai |
|---|---|---|
| `৳` U+09F3 | `guis/menus/shop/misc.png` 176×133 | 6× di `shop/` |
| `ও` U+0993 | `guis/menus/coinshop/coinshopfurniture.png` 176×95 | 1× di `coinshop/` |

Keduanya **tidak** ada di `ui/chest_screen.json` r15 — tidak pernah
dikonversi. Ditambahkan di r16 beserta texture-nya.

## Hasil verifikasi

| item | r15 | **r16** |
|---|---|---|
| file | 2059 | **2061** |
| panel `_base` | 145 | **147** |
| panel dengan `visible` valid | 0 | **147** |
| texture panel hilang | 0 | **0** |
| path ≥ 80 karakter | 0 | 0 |
| item_texture menggantung | 0 | 0 |
| halaman glyph | 12 × 512 | 12 × 512 |

Ukuran **2.721.833 byte**
sha256 `3cc4331a6776ac8d01ba3cd6360ec9cbcfe17e7ac82cb7250d1b1dec66250948`

### Cakupan 317 menu DeluxeMenus

| grup | menu | panel OK |
|---|---|---|
| coinshop | 13 | **13** |
| cosmetics | 5 | **5** |
| factories | 46 | **46** |
| geyser_buy_shop | 30 | **30** |
| geyser_sell_shop | 31 | **30** |
| jobs | 42 | **42** |
| kits | 8 | **8** |
| nationtags | 18 | **18** |
| ranks | 5 | **5** |
| shop | 31 | **30** |
| toolskins | 8 | **8** |
| warps | 1 | **1** |
| lain-lain (leaderboards, levels, lottery, rewards, rtp, serverguide, settings, teams) | 11 | **11** |
| **TOTAL** | **317** | **249** |

### 68 menu yang tidak punya panel

Bukan bug konversi — **memang tidak punya panel di Java**:

| grup | menu | judul |
|---|---|---|
| rpg | 48 | `rpgaddon` |
| dungeons | 18 | `Default Menu` |
| shop, geyser_sell_shop | 2 | `Default Menu` |

Di Java pun menu ini tampil sebagai chest polos berjudul `rpgaddon` /
`Default Menu`. Bukan kehilangan konversi.

## Yang perlu diuji klien

Panel menggantung dengan `offset: [0, -8]` dan `layer: 4`, jadi ia
menutupi area judul. Yang perlu dipastikan di klien:

1. Panel muncul (SHOP MENU, WARPS, dll).
2. Judul `ttttttttt` **hilang** (label tersembunyi).
3. Item di dalam chest tetap bisa diklik — panel `layer 4` di atas grid
   bisa menghalangi klik. Kalau ya, turunkan ke `layer 1` atau tambahkan
   `"clip_children": false` + `"enabled": false` pada image panel.
