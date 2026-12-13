# Shop Furniture — DeluxeMenus + CraftEngine + Vault

Menu shop khusus furniture. 80 item, 7 kategori, harga pakai uang
economy (Vault).

**Unduh (lengkap, dengan panel):** https://drive.google.com/file/d/1_-63OcUYUDE2w6UKWwTgr9OUhhX4vUJI/view

---

## Prasyarat

| Plugin | Kenapa |
|---|---|
| **DeluxeMenus** | mesin menu |
| **Vault** | jembatan ke economy |
| **Economy** (EssentialsX / CMI / dll) | pemegang saldo |
| **PlaceholderAPI** | dibutuhkan DeluxeMenus |

⚠️ **Versi DeluxeMenus wajib mendukung hook CraftEngine.**

Hook `craftengine-<id>` tidak ada di DeluxeMenus rilis lama. Yang
diverifikasi punya hook ini: build yang dikompilasi terhadap
CraftEngine `26.6.2` dan diuji di **Paper 1.21.11** (sama dengan
server ini).

Kalau menu tampil sebagai `PAPER` polos, berarti DeluxeMenus kamu
belum punya hook CraftEngine → upgrade dulu.

> **Jangan pakai `nbt_int` / `model_data`.** NBT sudah **tidak didukung
> DeluxeMenus di 1.21.4+**, dan server ini 1.21.11. Satu-satunya cara
> yang benar adalah hook `craftengine-`.

---

## Cara pasang

1. Ekstrak ZIP ke `plugins/DeluxeMenus/gui_menus/`
   Hasilnya 9 file:

```
plugins/DeluxeMenus/gui_menus/
  furniture_shop.yml     <- menu utama
  kursi_1.yml  kursi_2.yml
  meja_1.yml
  lampu_1.yml
  penyimpanan_1.yml
  dapur_1.yml
  hiburan_1.yml
  dekorasi_1.yml
```

2. `/dm reload`

3. Uji: `/furnitureshop`

---

## Perintah

| Perintah | Fungsi |
|---|---|
| `/furnitureshop` | buka menu |
| `/fshop` | alias |
| `/shopfurniture` | alias |

---

## Struktur menu

```
furniture_shop.yml        menu utama, 7 kategori
├── kursi_1 / kursi_2     44 item (kursi + sofa)
├── meja_1                 6 item
├── lampu_1                9 item
├── penyimpanan_1          7 item
├── dapur_1                1 item
├── hiburan_1             12 item
└── dekorasi_1             1 item
```

Kategori kursi dipecah 2 halaman (28 + 16) karena 44 item tidak
muat dalam satu chest 54 slot.

Navigasi: **panah kiri** (48) = halaman sebelumnya, **panah kanan** (50)
= berikutnya, **panah bawah** (49) = kembali ke kategori,
**barrier** (45) = tutup.

---

## Harga

| Kategori | Harga dasar |
|---|---|
| Kursi & Sofa | 2.500 |
| Dekorasi | 3.000 |
| Lampu | 4.500 |
| Meja | 6.000 |
| Dapur | 7.500 |
| Hiburan | 8.000 |
| Penyimpanan | 9.000 |

Item khusus lebih mahal:

| Item | Harga |
|---|---|
| dark_throne | 45.000 |
| small_fountain | 30.000 |
| vending_machine | 25.000 |
| computer_desk | 18.000 |
| tv | 15.000 |
| old_clock | 14.000 |
| monitor, coffee_machine | 12.000 |

Total nilai seluruh katalog: **469.000 coins**.

Mau ganti harga? Edit `HARGA` / `HARGA_KHUSUS` di
`tools/buat-menu-shop.py`, jalankan ulang, atau edit langsung yml-nya
(ada di 2 tempat per item: `amount` dan `[takemoney]`).

---

## Cara kerja pembelian

```yaml
left_click_requirement:
  requirements:
    punya_uang:
      type: has money
      amount: 2500
  deny_commands:
    - '[message] &cUangmu tidak cukup...'
    - '[sound] ENTITY_VILLAGER_NO;1;1'
left_click_commands:
  - '[takemoney] 2500'
  - '[console] ce item get iadeco:white_bar_chair 1 %player_name%'
  - '[message] &aBerhasil membeli...'
  - '[sound] ENTITY_PLAYER_LEVELUP;0.6;1.6'
```

1. `has money` memblokir klik kalau saldo kurang — **uang tidak terpotong**.
2. `[takemoney]` memotong saldo lewat Vault.
3. `ce item get` menaruh furniture ke inventory pemain.

**Urutan ini penting.** Kalau `[takemoney]` ditaruh sebelum requirement
berhasil, pemain bisa kehilangan uang tanpa dapat barang.

---

## Kenapa item di GUI tampil sebagai furniture

Properti `material` menu memakai hook:

```yaml
material: 'craftengine-iadeco:white_bar_chair'
```

DeluxeMenus meminta CraftEngine membangun item itu, jadi yang muncul
adalah model 3D + nama + lore **asli dari CraftEngine**, bukan `PAPER`.

Kalau ingin nama/lore dari menu yang dipakai (bukan punya CraftEngine),
tambahkan:

```yaml
lore_append_mode: OVERRIDE   # IGNORE / OVERRIDE / TOP / BOTTOM
```

---

## Menyesuaikan tampilan

Judul menu:
```yaml
menu_title: '&8&l▸ &6&lSHOP FURNITURE &8| &fKursi &8(1/2)'
```

Latar kosong (filler): tambahkan item dengan `slots` rentang, misalnya

```yaml
  filler:
    material: GRAY_STAINED_GLASS_PANE
    slots: [0-9, 17-18, 26-27, 35-36, 44]
    display_name: ' '
```

Kalau server punya panel GUI kustom (JSON UI / glyph), cukup ganti
`material` filler-nya — tidak perlu ubah struktur.

---

## Kalau ada masalah

| Gejala | Penyebab | Perbaikan |
|---|---|---|
| Item tampil `PAPER` polos | DeluxeMenus tanpa hook CraftEngine | Upgrade DeluxeMenus |
| `/furnitureshop` tidak dikenal | menu tidak ter-load | cek `/dm reload`, lihat console |
| Menu kosong | id item salah / paket CE belum ke-load | cek `ce item get <id>` manual |
| Klik tidak memotong uang | Vault belum terhubung | pastikan Vault + plugin economy |
| Uang terpotong tapi barang tidak masuk | `ce item get` gagal | cek nama pemain; pastikan command `ce` aktif |
| Harga tampil beda dengan yang dipotong | edit hanya 1 dari 2 tempat | `amount` **dan** `[takemoney]` harus sama |

---

## Regenerate

Menu ini hasil generate, bukan ditulis tangan:

```bash
python3 tools/buat-menu-shop.py <folder-ce-pack> deliverables/menus
```

`<folder-ce-pack>` = folder yang punya `configuration/items/`.
Kalau katalog furniture bertambah, cukup jalankan ulang.

---

## Panel bergambar (latar menu)

Menu ini **pakai panel bergambar**, bukan chest GUI polos.

Server sudah punya sistem panel: panel digambar lewat glyph di `menu_title`
lalu ditangkap menjadi latar container. Panel itu **bukan** dibuat tangan —
`tools/buat-panel-shop.py` menggambarnya.

### Kenapa digambar sendiri

Panel milik server (`shop/decoration.png`, 176×133) saya ukur piksel demi
piksel. Hasilnya:

| | Posisi kotak slot |
|---|---|
| Panel bawaan | x = **26**, 44, 62, 80, 98, 116, 134 |
| Grid chest Java | x = **25**, 43, 61, 79, 97, 115, 133 |

Selisih 1 px, dan **hanya 7 kolom** — panelnya memang cuma 7 kolom.
Dua kolom pinggir (slot 0, 8, 9, 17, ...) tetap berlatar vanilla.

Panel baru yang saya gambar: **9 kolom penuh**, kotak persis di
x = 7 + 18k.

### Ukuran

| Baris | Panel | Slot |
|---|---|---|
| 3 | 176 × 82 | 27 |
| 6 | 176 × 136 | 54 |

Lebar 176 px tetap — chest Java memang 176 px
(9 × 18 px + 2 × 7 px tepi). Lebih lebar akan melebar keluar layar.

### Cara pasang

ZIP paket berisi `panel-shop/`:

```
panel-shop/char/panel.png        dua panel digabung vertikal
panel-shop/font/default.json     glyph U+E0F0 (3 baris), U+E0F1 (6 baris)
panel-shop/CARA-PASANG.txt
```

1. `char/panel.png` → `assets/minecraft/char/panel.png`
2. **Gabungkan** `providers` dari `font/default.json` ke
   `assets/minecraft/font/default.json` — jangan ditimpa.
3. Kirim ulang resource pack.

### Karakter pertama judul WAJIB

```yaml
menu_title: '\ue0f1&8&l▸ &6&lSHOP FURNITURE'
             ^^^^^^ panel 54 slot
```

Sudah otomatis dipasang di 9 menu. Kalau karakternya bukan di awal,
panel tidak tampil.

- `U+E0F1` → panel 54 slot (menu utama + semua kategori)
- `U+E0F0` → panel 27 slot

### Bedrock

Bedrock tidak memakai glyph ini. Di sana panel digambar lewat JSON UI
(`tools/apply_chest_gui_backgrounds.py`) yang **mendeteksi karakter di
judul**. Jadi karakter `U+E0F1` tetap harus ada — dan sudah ada.

Panel Bedrock yang cocok untuk shop furniture:
`textures/guis/menus/coinshop/coinshopfurniture.png` (176×95, "COINSHOP:
FURNITURE") sudah ada di pack Bedrock. Tapi 176×95 = 3 baris.

---

## Yang masih perlu kamu lakukan

Panel ini **saya gambar dan daftarkan, tapi belum bisa saya uji di klien**.
Saya tidak bisa menjalankan Minecraft di sini.

Yang perlu dicek saat uji:

1. Panel muncul menutup seluruh chest (bukan cuma sebagian)
2. Kotak slot sejajar dengan item (tidak bergeser)
3. Judul menu tetap terbaca di bar atas panel
4. Di Bedrock, panel JSON UI tetap mendeteksi judul

Kalau kotak slot bergeser, kirim screenshot — saya punya angka
pikselnya, jadi bisa saya geser presisi.
