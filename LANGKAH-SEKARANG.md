# LANGKAH SEKARANG

Log kamu jam 14:28 sudah saya baca. Hasilnya **bagus**, tapi Bedrock
belum dapat. Bukan gagal — cuma butuh satu restart lagi.

---

## Yang berhasil

| | |
|---|---|
| item dimuat | **1.153** (dulu 7) |
| resep terdaftar | 80 |
| dikonversi BedrockBundler | **1.204** |
| mode furniture | aktif (Floodgate terdeteksi) |
| ProtocolLib | **sudah versi baru** `f23b365` ✅ |

88 furniture kamu **sudah masuk server.**

---

## Yang memblokir

Lihat urutan jam di log:

```
14:29:35  Geyser mendaftar  58 item      <- bundle LAMA
14:29:48  ItemsAdder memuat 1153 item
14:29:55  Bundler mengonversi 1204 item
```

**Geyser jalan lebih dulu.** Jadi yang dia bawa masih 58 item lama.
BedrockBundler sendiri yang menyuruh:

> *Restart Geyser (or the server running it) so Bedrock players get the new content.*

---

## Kerjakan ini, berurutan

```
1. STOP server                     (bukan /reload, bukan /restart-plugin)
2. START server                    <- ini restart KEDUA, memang perlu
3. Cek log, cari baris ini:
      [bedrockbundler] Loaded BedrockBundler bundle ...: 1204 items, 0 blocks
   -> 1204 = berhasil
   -> 58   = belum kena, ulangi stop/start
4. Masuk Bedrock
5. /iagive <namamu> iadeco:simple_chair 1
6. Klik kanan ke lantai
```

Kursi muncul = **tuntas**. Masih paper = kirim screenshot, saya lanjut
dari situ.

---

## Resep error (7) — sudah diperbaiki

```
[Recipes] 'tv'. Ingredient not found 'iasurvival:plastic_plate'
```

Sebab: `iadeco` dibuat untuk server yang punya pack **iasurvival**.
Server kamu tidak punya. Bukan bug konversi.

Sudah diganti bahan vanilla di repo:

| resep | jadi |
|---|---|
| lava_lamp | LAVA_BUCKET + IRON_INGOT |
| monitor, tv | GRAY_CONCRETE + REDSTONE + IRON_INGOT |
| mini_fridge | IRON_INGOT + STONE_BUTTON + SNOW_BLOCK + REDSTONE |
| vending_machine, coffee_machine | REDSTONE + IRON_INGOT (+ WATER_BUCKET) |
| white_chandeliers | WHITE_STAINED_GLASS + IRON_BARS + IRON_BLOCK |

**Mau versi yang sudah bersih?**

```
https://drive.google.com/uc?export=download&id=16WZr2Y-z9PbcLUf6PLjjwi27DUR0gl3r
```

`PLUGINS-ItemsAdder-contents-v2.zip` · 17,2 MB
MD5 `ab13d3a94f54881f0cd5b60368a0249e`
Ekstrak **di `plugins/`** (berakar `ItemsAdder/`, aman).

Tidak wajib — furniture tetap bisa dipakai lewat `/iagive` walau resep
error. Tapi kalau mau craft, pakai ZIP ini.

---

## Dua hal yang TIDAK saya sentuh

**1. ForcePack kirim URL Dropbox kedaluwarsa**

```
https://www.dropbox.com/scl/fi/x6cbksk4.../PremiumSetupTexturepack-1.21.4.zip?rlkey=...&st=...
```

Ada `rlkey` dan `st` = token sementara. Kalau pemain **Java** gagal
masuk karena pack, ini penyebabnya. Kamu yang set ini sengaja atau
tidak? Saya tidak ubah tanpa jawabanmu.

**2. `warnings.txt` — 1.148 warning**

```
plugins/BedrockBundler/warnings.txt
```

Kalau di dalamnya ada kata **furniture**, kirim isinya ke sini. Itu
bisa jadi alasan kursi tampil sebagai paper.

---

## Status jujur

| klaim | status |
|---|---|
| 88 furniture masuk server | ✅ terbukti dari log |
| konversi ke Bedrock selesai | ✅ terbukti dari log |
| Geyser memuat 1.204 item | ⬜ belum — butuh restart kedua |
| kursi tampil di Bedrock | ⬜ **belum terbukti**, tunggu screenshot |
