# Cara Pakai CraftEngine — Browser Item

Sumber: `commands.yml` + `config.yml` + `categories.yml` resmi CraftEngine.

---

## 1. Bukti bahwa browser ADA di CraftEngine

```
bukkit/.../command/feature/ItemBrowserPlayerCommand.java
bukkit/.../command/feature/ItemBrowserAdminCommand.java
```

Di `commands.yml`:

| fitur | perintah | permission |
|---|---|---|
| `item_browser_player` | **`/ce`** | `ce.command.player.item_browser` |
| `item_browser_admin` | **`/ce item browser`** | `ce.command.admin.item_browser` |

Catatan: **`/ce`** saja (tanpa argumen) sudah membuka browser untuk player.
Itu yang membuat player biasa bisa lihat katalog.

**Jangan pakai `/browse`** — itu DeluxeMenus, bukan CE.
Jangan pakai `/ce browse` — tidak ada di `commands.yml`.

---

## 2. Cara buka browser

### Player biasa
```
/ce
```

### Admin / OP
```
/ce item browser
```

### Admin, buka untuk orang lain
```
/ce item browser <player>
```
Contoh: `/ce item browser Budi`

**Bedrock:** sama persis. `/ce` dari chat. Kalau chat tidak terbuka,
pakai tombol chat di kiri layar. Jangan pakai command block.

---

## 3. Yang muncul di browser

Isi browser **tidak** diambil dari daftar manual. Semua item CraftEngine
otomatis masuk, dari sumber `all_items` dengan `ignore_vanilla: true`
(`AllItemsCategorySource.java`).

Artinya: **80 furniture-mu sudah otomatis ada di browser**, tanpa perlu
didaftarkan satu per satu.

Test cepat — buka `/ce`, cari nama item berikut. Kalau muncul, browser
sudah benar:

| Nama | Namespace |
|---|---|
| `white_bar_chair` | `iadeco` |
| `red_wooden_sofa_left` | `furnituresplusfree` |
| `starlight_chest` | `starlight` |
| `dracula_chest` | `draculaset` |
| `vladimir_chest` | `vladimir_pack` |

---

## 4. Kalau browsernya terasa aneh / kosong

Browser CE punya judul pakai glyph `<shift:-11>` + `<image:internal:item_browser>`
(`config.yml` baris 1004). Ini memakai offset **NEGATIF** `U+F800..F814`.

Config anti-bentrok **tidak menyentuh** offset negatif. Jadi browser tetap
normal. Kalau judul browser kosong, berarti font belum terkirim — kirim ulang:

```
/ce feature send-pack
```

---

## 5. Kalau furniture tidak muncul di browser

Urutannya:

1. `/ce reload all` — pastikan item terbaca
2. `/ce` — buka browser, cari nama item
3. Kalau tidak ada → cek `categories.yml`:

```yaml
categories:
  mypack:deco:
    priority: 1
    name: "Deco"
    icon: iadeco:white_bar_chair
    source:
      type: all_items
      ignore_vanilla: true
```

Tanpa `categories.yml` sama sekali, browser tetap bisa tampil tapi tanpa
kategori rapi.

---

## 6. Command lain yang berguna

| Perintah | Fungsi |
|---|---|
| `/ce` | browser item (player) |
| `/ce item get <id>` | ambil item ke tangan (admin) |
| `/ce item give <player> <id>` | beri item (admin) |
| `/ce item clear` | hapus item CE dari tangan |
| `/ce reload all` | reload config |
| `/ce workflow` | jalankan workflow resource pack |
| `/ce feature send-pack` | kirim ulang pack ke player |
| `/ce resource list` | lihat resource yang termuat |
| `/search-usage` | cari resep pemakaian item |
| `/search-recipe` | cari resep |
| `/pack` | preferensi pack |

---

## 7. Ringkasan alur

```
1. /ce reload all              -> pastikan 622 gambar, 0 tabrakan
2. /stop  lalu start           -> .cedata dibaca Geyser
3. join Bedrock
4. /ce                          -> browser terbuka
5. cari "white_bar_chair"
6. klik -> furniture masuk inventory
7. tempatkan di tanah
```

Langkah 2 **wajib**. `/ce reload all` hanya membuat `.cedata`; Geyser
membacanya hanya saat start (sudah tercatat di dokumen sebelumnya).
