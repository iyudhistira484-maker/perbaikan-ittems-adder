# Hasil pemasangan — 2026-12-12 13:32

Dari log server setelah BedrockBundler dipasang.

---

## ✅ BERHASIL

Bukti dari log:

```
[BedrockBundler] Bedrock bundles go to: local Geyser at plugins/Geyser-Spigot
[BedrockBundler] Showing ItemsAdder furniture to Bedrock players (detected via Floodgate)
[BedrockBundler] Converting ItemsAdder content for Bedrock
```

```
[Geyser-Spigot] Enabled extension BedrockBundler
[Geyser-Spigot] Loaded 1 extension(s)
[Geyser-Spigot] [bedrockbundler] Loaded BedrockBundler bundle 2039c1d88d62: 58 items, 0 blocks
[Geyser-Spigot] [bedrockbundler] Registered 58 custom items
[Geyser-Spigot] [bedrockbundler] Registered resource pack BedrockBundler.mcpack
```

```
[BedrockBundler-Converter] Content is unchanged; Bedrock bundle is up to date.
```

| cek | status |
|---|---|
| plugin dimuat | ✅ BedrockBundler 0.2.1 |
| extension dimuat | ✅ 1 extension |
| bundle dibuat | ✅ `2039c1d88d62` |
| isi bundle | 58 item, 0 blok |
| dikirim ke Geyser lokal | ✅ `plugins/Geyser-Spigot` |
| pack terdaftar | ✅ `BedrockBundler.mcpack` |
| furniture mode | ✅ aktif (Floodgate terdeteksi) |

**Tidak ada error dari BedrockBundler sama sekali.**

---

## ⚠️ 1. DiceFurniture ikut mati

```
Could not load 'plugins/.paper-remapped/DiceFurniture-3.9.4 (1).jar'
Unknown/missing dependency plugins: [FurnitureLib]
```

**DiceFurniture adalah addon FurnitureLib** — dependensi keras, bukan
soft. Karena FurnitureLib di-rename, DiceFurniture ikut gagal.

### Dan ini penting

Halaman resmi FurnitureLib sendiri menulis:

> **Incompatible: Geyser** — The default Settings turn of all Furniture
> Models for bedrock Players because the limited Bedrock Armorstand
> Position make it impossible to generate Models.

Jadi FurnitureLib — dan semua yang dibangun di atasnya termasuk
DiceFurniture — **memang tidak bisa tampil di Bedrock.** Bukan karena
konfigurasi kita.

**Tindakan:** hapus juga DiceFurniture.
```
plugins/DiceFurniture-3.9.4 (1).jar  ->  hapus / pindah keluar
```

Atau kalau kamu masih mau DiceFurniture di Java: kembalikan FurnitureLib.
Tapi pemain Bedrock tetap tidak akan melihatnya.

---

## ⚠️ 2. Server cuma punya 7 item ItemsAdder

```
ItemsAdder » [Content] Loaded 7 items
ItemsAdder » Used Font Images: 27/6608
ItemsAdder » [Content] Loaded 1 categories
ItemsAdder » [Content] Contents loaded successfully!
ItemsAdder » ResourcePack - Size: 1 MB/250 MB (0%)
```

**Tujuh item. Satu kategori. Pack 1 MB.**

Isi repo (`ItemsAdder/contents/` 49 folder, 2.118 definisi model,
489 CMD) **tidak ada di server ini.** Server ini ItemsAdder-nya
praktis kosong.

### Konsekuensinya

- BedrockBundler bekerja benar — dia mengonversi **apa pun yang ada**.
- Yang ada cuma 7 item → bundle 58 item (termasuk varian).
- **`dracula_chest`, `vladimir_chest`, `starlight_chest` tidak ada di
  server ini.** Jadi belum ada furniture untuk ditampilkan.

Ini bukan kegagalan. Ini artinya langkah berikutnya jelas: **pasang
pack furniture dulu**, baru ada yang bisa dilihat Bedrock.

---

## ⚠️ 3. ProtocolLib kedaluwarsa — ini bisa merusak furniture

```
ItemsAdder » ██  PROTOCOLLIB IS OUTDATED
ItemsAdder » ██  Installed: 5.5.0-SNAPSHOT
ItemsAdder » ██  Latest GitHub build: 5.5.0-SNAPSHOT [Development Build, ref f23b365]
ItemsAdder » ██  Outdated builds break custom entity mount bones and cleanup.
```

**"break custom entity mount bones"** — itu persis bagian yang dipakai
furniture dan tempat duduk. Kalau nanti furniture duduknya aneh di
Bedrock, ini tersangka pertama.

**Tindakan:** unduh build terbaru dari link yang disebut ItemsAdder:
```
https://github.com/dmulloy2/ProtocolLib/releases/download/dev-build/ProtocolLib.jar
```
Ganti `plugins/ProtocolLib.jar`, restart.

---

## ℹ️ 4. Nama pack masih default

```
Registered resource pack BedrockBundler.mcpack
```

`pack-name` masih `BedrockBundler` (default), bukan
`PremiumSetup-Bedrock-v1`. **Tidak masalah** — jalannya sama.

Kalau mau diganti, lakukan **sekarang** sebelum pemain banyak, karena
ganti nama memaksa semua pemain Bedrock mengunduh ulang.

---

## Yang belum terbukti

| | status |
|---|---|
| BedrockBundler jalan | ✅ terbukti dari log |
| Pack terkirim ke Geyser lokal | ✅ terbukti |
| Pemain Bedrock menerima pack | ❌ belum ada bukti |
| Furniture tampil di Bedrock | ❌ **belum bisa** — server belum punya furniture |

---

## Langkah berikutnya, urut

```
1. Hapus DiceFurniture          (addon FurnitureLib, mati permanen di Bedrock)
2. Update ProtocolLib           (ItemsAdder bilang merusak mount bones)
3. Pasang pack furniture        -> plugins/ItemsAdder/contents/
4. scan_furniture.py contents/  -> lihat entity-nya apa
5. apply_item_display.py --apply contents/
6. /iazip
7. RESTART PENUH
8. Masuk Bedrock, cek apakah pack baru terunduh
9. Cari furniture-nya di world
```

Langkah 3–7 baru bisa mengisi kekosongan 7 item itu.
