# Analisis log 14:28 — 88 furniture MASUK, tapi Bedrock belum dapat

**Kesimpulan singkat: pemasangan berhasil. Bedrock belum menerimanya,
dan penyebabnya tertulis jelas di log.**

---

## ✅ Yang berhasil

```
[ItemsAdder] [Content] Loaded 1153 items
[ItemsAdder] [Content] Loaded 9 categories
[ItemsAdder] Registering 80 recipes... Registered 80 recipes
```

**1.153 item.** Sebelumnya server ini cuma punya **7 item**. Sekarang
1.153 — 88 furniture masuk.

```
[BedrockBundler] Converted 1204 items and 0 blocks for Bedrock in 453 ms
[BedrockBundler] Deployed to local Geyser at plugins/Geyser-Spigot
```

**1.204 item dikonversi** ke format Bedrock. Naik dari 58.

```
[BedrockBundler] Showing ItemsAdder furniture to Bedrock players (detected via Floodgate)
```

Mode furniture aktif, Floodgate terdeteksi.

---

## ❌ YANG MEMBLOKIR — ini bacanya

```
[14:29:35] [Geyser-Spigot] [bedrockbundler] Registered 58 custom items
[14:29:48] [ItemsAdder] Loaded 1153 items
[14:29:55] [BedrockBundler] Converted 1204 items
```

**Perhatikan urutannya.**

| waktu | kejadian |
|---|---|
| 14:29:35 | Geyser mendaftarkan **58** item lama |
| 14:29:48 | ItemsAdder baru selesai memuat **1.153** item |
| 14:29:55 | BedrockBundler mengonversi **1.204** item |

**Geyser mendaftar lebih dulu, ItemsAdder memuat belakangan.**
Jadi Geyser masih memegang bundle **lama** (58 item). Yang 1.204 belum
masuk.

Dan BedrockBundler sendiri yang bilang:

```
[BedrockBundler] Restart Geyser (or the server running it) so Bedrock
players get the new content.
```

---

## Tindakan: restart LAGI

Ini restart **kedua**, dan itu memang normal. Dari README
BedrockBundler:

> *"Restart twice: once to convert, once for Geyser to load it."*

```
Stop  ->  Start        (bukan /reload)
```

Setelah restart kedua, cari baris ini di log:

```
[bedrockbundler] Loaded BedrockBundler bundle XXXXX: 1204 items, 0 blocks
```

Kalau angkanya **1204** (bukan 58) → Bedrock sudah dapat furniture.
Kalau masih **58** → berarti restart-nya belum saat yang tepat, ulangi.

---

## ⚠️ Temuan lain di log

### 1. ProtocolLib SUDAH BENAR

```
ProtocolLib (5.5.0-SNAPSHOT-f23b365)
```

Versi `f23b365` = build dev terbaru yang diminta ItemsAdder. **Sudah
beres**, dan warning `PROTOCOLLIB IS OUTDATED` sudah hilang dari log.
Tidak perlu diapa-apakan lagi.

### 2. `pack-name` masih `BedrockBundler`

```
[bedrockbundler] Registered resource pack BedrockBundler.mcpack
```

Config custom (`PremiumSetup-Bedrock-v1`) belum dipakai. **Tidak
memblokir apa pun**, tapi kalau mau diganti, ganti **sekarang** —
mengganti nama nanti memaksa semua pemain Bedrock mengunduh ulang.

### 3. ForcePack mengirim URL Dropbox yang kedaluwarsa

**→ Ini penyebab "failed to download" saat join Java. Lihat
`docs/FIX-FAILED-DOWNLOAD-JAVA.md`.**

```
[ForcePack] Generated resource pack
(https://www.dropbox.com/scl/fi/x6cbksk4blgoa565qoq0v/
PremiumSetupTexturepack-1.21.4.zip?rlkey=...&st=...&dl=1#581a...)
```

URL ini mengandung `rlkey` dan `st` — token Dropbox kedaluwarsa.
Kalau pemain Java gagal masuk karena tidak bisa unduh pack, ini
tersangkanya. (Tidak saya sentuh — konfirmasi user dulu.)

### 4. 1.148 warning dari konverter

```
Converted 1204 items (1148 warnings, see warnings.txt)
```

Cari `plugins/BedrockBundler/warnings.txt`. Kalau di dalamnya ada
**furniture**, kirim ke sini — itu bisa jadi penyebab kursi tampil
sebagai paper.

### 5. Resep `iadeco` sudah diperbaiki

Sebelumnya:

```
[Recipes] 'tv'. Ingredient not found 'iasurvival:plastic_plate'
[Recipes] 'lava_lamp'. Ingredient not found 'iasurvival:iron_plate'
... 7 resep gagal
```

Sebabnya: `iadeco` dibuat untuk server yang punya **iasurvival**
(pack resmi ItemsAdder). Server ini tidak punya.

Di repo sudah diganti ke bahan vanilla:

| resep | dulu | sekarang |
|---|---|---|
| lava_lamp | `iasurvival:iron_plate` | `IRON_INGOT` |
| monitor / tv | `iasurvival:plastic_plate` | `GRAY_CONCRETE` |
| mini_fridge / vending_machine / coffee_machine | `iasurvival:iron_plate` | `IRON_INGOT` |
| white_chandeliers | `iasurvival:plastic` | `WHITE_STAINED_GLASS` |

YAML sudah divalidasi: **19 resep utuh, valid**.

---

## Catatan: server nyaris kosong furniture saat log ini

```
[ItemsAdder] ResourcePack - Size: 1 MB/250 MB (0%)
[ItemsAdder] Used Font Images: 59/6608
```

Untuk 1.153 item, pack 1 MB itu **kecil**. Kemungkinan besar mayoritas
yang dimuat adalah item tanpa tekstur berat. 88 furniture sudah masuk,
tapi 1.153 − 88 = 1.065 item lain dari pack RPG kamu.

Ini bukan masalah. Cuma konteks.

---

## Urutan yang harus dilakukan

```
1. Upload ulang contents yang sudah diperbaiki (resep vanilla)   [opsional]
2. STOP server
3. START server                                                  <- restart KEDUA
4. Cek log: "[bedrockbundler] Loaded BedrockBundler bundle ...: 1204 items"
5. Masuk Bedrock
6. /iagive <nama> iadeco:simple_chair 1
7. Klik kanan ke lantai
```

Langkah 1 opsional — kalau tidak, resep 7 item itu tetap error tapi
**furniture tetap bisa dipakai** lewat `/iagive`.

---

## Satu hal yang harus jujur

Sampai kamu lihat kursi muncul di layar Bedrock dengan mata sendiri,
statusnya masih **"belum terbukti"**. Yang bisa saya pastikan dari log
ini: **88 furniture sudah masuk server, dan konversinya sudah selesai.**
Yang belum: Geyser memuatnya.
