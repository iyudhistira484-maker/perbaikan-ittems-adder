# Perbaikan Pack dari Log Startup Geyser

Tanggal: 2026-12-12
Branch: `arena/ced528c7-perbaikan-ittems-adder`

Log startup Geyser 2.12.2 yang dikirim user memperlihatkan dua masalah. Keduanya
sudah diperbaiki. **Tidak ada tekstur yang berubah** — hanya nama file dan
definisi mapping.

---

## Ringkas

| # | Temuan di log | Jumlah | Status |
|---|---|---|---|
| 1 | `conflicts with another custom item definition` | 4 | ✅ diperbaiki |
| 2 | `meets or exceeds 80 characters in its path` | 79 (14 file) | ✅ diperbaiki |
| 3 | Hanya `Registered 490` padahal mapping 493 | — | ✅ penjelasan |
| 4 | **Klaim saya "489" ternyata SALAH** | — | ⚠️ dikoreksi |

### Bukti dari log kedua (04:25:18)

Setelah pack r2 dipasang, log Geyser berbunyi:

```
[Geyser-Spigot] Registered 490 custom items
```

**Dan tidak ada satu pun warning.** Dua masalah yang dilaporkan — 79 warning path
panjang dan 4 warning konflik — **hilang total**.

---

## 1. Empat identifier duplikat

### Gejala

```
[WARN] Not registering custom item definition (bedrock identifier=premium:paper_5712):
       conflicts with another custom item definition with the same bedrock identifier
```

Empat warning: `premium:paper_5712`, `5713`, `5714`, `5715`.
Hasil akhir: `Registered 490 custom items` — 489 dari mapping + 1 bawaan Geyser.
(Geyser memang sudah membuang 4 duplikat itu sendiri; itulah sebabnya angkanya
490 di r1 maupun r2. Lihat §4b.)

### Akar masalah — di pack Java, bukan di mapping

Ini bukan salah mapping. Sumbernya ada di pack Java itu sendiri:

`assets/minecraft/items/paper.json` punya **271 entri** `range_dispatch`, dan
threshold `5712..5715` **didefinisikan dua kali**:

| index | threshold | model |
|---|---|---|
| 81 | 5712 | `item/icons/jobs/chest` |
| 82 | 5713 | `item/icons/jobs/chestopen` |
| 83 | 5714 | `item/icons/jobs/chestfull` |
| 84 | 5715 | `item/icons/jobs/chestlocked` |
| 85 | 5712 | `item/icons/deliveries/chest` |
| 86 | 5713 | `item/icons/deliveries/chestopen` |
| 87 | 5714 | `item/icons/deliveries/chestfull` |
| 88 | 5715 | `item/icons/deliveries/chestlocked` |

Artinya **di Java pun** ikon *job chest* tidak akan pernah tampil — yang menang
selalu `deliveries` (entri terakhir), atau `jobs` (entri pertama), tergantung
implementasi. Ikon jobs dan deliveries memakai CMD yang sama, jadi salah satu
pasti tidak bisa tampil di Java.

Di Bedrock, builder lama memetakan keduanya ke identifier yang sama
(`premium:paper_5712`), lalu Geyser membuang yang kedua.

### Perbaikan

**Mapping** (`custom_mappings/premium.json`): definisi duplikat dibuang.
493 → **489** definisi, 0 identifier duplikat.

**Builder** (`tools/build_bedrock_cmd_pack.py`): sekarang mendeteksi threshold
ganda per base item, mempertahankan entri pertama (sesuai perilaku "entri
pertama menang"), dan mencatat sisanya ke `konflik_threshold` di output.
Jadi kalau pack sumber dibangun ulang, hasilnya otomatis 489 — bukan 493 dengan
4 duplikat.

**Konsekuensi yang harus diketahui:** empat ikon `deliveries/*` (chest,
chestopen, chestfull, chestlocked) **tidak punya ikon Bedrock sendiri**.
Keempatnya memakai ikon `jobs/*`. Di Java pun sama — hanya satu set yang bisa
tampil. Ini bukan regresi Bedrock, ini bug data di pack Java.

### Kalau mau ikon deliveries tampil

Perlu ubah CMD di pack Java ke nomor yang belum dipakai (mis. 5716..5719),
lalu rebuild. **Belum dikerjakan** karena mengubah pack Java di luar lingkup
dan akan mengubah tampilan pemain Java juga.

---

## 2. Path ≥ 80 karakter

### Gejala

```
[WARN] The resource pack PremiumSetup-Bedrock-GUI.mcpack has a file that meets or
       exceeds 80 characters in its path (... 82 characters long). This will cause
       problems on some Bedrock platforms.
```

79 warning, berasal dari **14 file**. Path terpanjang 83 karakter:

```
textures/items/premium/item_toolskins_celestial_crossbow_crossbow_pulling_0_png.png
textures/items/premium/item_toolskins_halloween_crossbow_crossbow_pulling_0_png.png
textures/items/premium/item_toolskins_atlantis_crossbow_crossbow_pulling_0_png.png
textures/items/premium/item_toolskins_twilight_crossbow_crossbow_pulling_0_png.png
textures/items/premium/item_toolskins_crimson_crossbow_crossbow_pulling_0_png.png
...
```

### Akar masalah — dua bug penamaan

1. **Prefiks folder berlebihan.** Builder menyimpan semua ikon CMD ke
   `textures/items/premium/` (23 karakter) padahal teksurnya sudah diklasifikasi.
2. **Sufiks `_png` ganda.** Kode lama:
   ```python
   stem = slugify(rel).replace("/", "_").replace(".", "_")
   ```
   `slugify` *tidak* membuang ekstensi, jadi `crossbow_pulling_0.png`
   menjadi `..._png`, lalu `.png` ditambahkan lagi → `..._png.png`.

### Perbaikan

**Builder** (`tools/build_bedrock_cmd_pack.py`): fungsi baru `short_stem()`.

- ekstensi `.png` dibuang lebih dulu;
- slug dipotong agar seluruh path ≤ 79 karakter (`MAX_PATH`);
- 4 karakter hash ditambahkan supaya nama tetap unik antar toolskin.

**Pack** (`tools/fix_pack_log_issues.py`): 394 file di
`textures/items/premium/` dipindah ke `textures/items/` dengan nama pendek.
`item_texture.json` ikut diperbarui.

Sekarang:
```
textures/items/item_toolskins_celestial_crossbow_crossbow_pulling_0_20e1.png   → 76 char
textures/items/item_toolskins_atlantis_crossbow_crossbow_pulling_0_9f34.png    → 75 char
```

Path terpanjang di seluruh pack: **76 karakter**. Warning ≥80: **0**.

Bentuk nilai `item_texture.json` **tidak diubah** (tetap menyertakan `.png`
seperti paket asli) — risiko regresi dihindari.

### Bukti tidak ada tekstur yang berubah

- 2056 file PNG di pack lama dan baru dibandingkan **satu per satu** lewat
  hash sha256: kumpulan hash identik. **Nol pixel berubah.**
- Byte pack: 3.583.159 → 3.579.234 (hanya nama file yang lebih pendek → zip
  lebih mampat).

---

## 3. Verifikasi pack hasil perbaikan

| Item | Nilai |
|---|---|
| Total file | 2.059 (sama seperti sebelumnya) |
| Path ≥ 80 karakter | **0** (sebelumnya 14) |
| Path terpanjang | **76** |
| Panel GUI (`textures/premiumsetup/`) | 145 |
| `ui/chest_screen.json` | ada |
| Glyph (`font/glyph_*.png`) | 12 |
| `item_texture.json` | 394 entri |
| Tekstur menggantung | **0** |
| Definisi mapping | **489** |
| Identifier unik | **489** |
| Dicetak Geyser | **490** (= 489 + 1 bawaan) |

Hasil log klien 04:25:18 — `Registered 490 custom items`, **0 warning**.

---

## 4. Yang harus dilakukan saat pasang

Karena **nama file di dalam pack berubah**, ini bukan update kecil:

1. Hapus pack lama di Minecraft (Settings → Storage → Resource Packs).
2. Impor `PremiumSetup-Bedrock-GUI-r2.mcpack`.
3. Ganti `plugins/Geyser-Spigot/custom_mappings/premium.json` dengan versi baru.
4. **Restart** Geyser — bukan reload. Mapping hanya dibaca saat startup.

Log yang benar setelah restart:

```
[INFO] Registered 490 custom items
```

(Catatan: angka ini sama di r1 dan r2 — lihat §4b. Bukti bersihnya adalah
hilangnya warning, bukan angkanya.)

Yang **tidak boleh** muncul lagi:

```
[WARN] ... conflicts with another custom item definition ...
[WARN] ... meets or exceeds 80 characters ...
```

---

## 4b. Koreksi: angka "489" yang saya sebut SALAH

Sebelumnya saya menulis bahwa setelah perbaikan log akan berbunyi
`Registered 489 custom items`. **Itu salah.** Angkanya tetap **490**, dan 490
memang angka yang benar.

Sebabnya ada di kode Geyser (`BuiltInMappings.registerItems()`), yang selalu
mendaftarkan satu item tambahan di luar mapping kita:

```java
event.register(Identifier.of("furnace_minecart"),
    CustomItemDefinition.builder(Identifier.of("geysermc", "furnace_minecart"), ...)
```

Karena itu hitungan aslinya:

| Sumber | Jumlah |
|---|---|
| Definisi di `premium.json` (setelah dibersihkan) | 489 |
| Item bawaan Geyser `geysermc:furnace_minecart` | 1 |
| **Yang dicetak `Registered N custom items`** | **490** |

Dan angka 490 di r1 juga 490 — tapi bukan karena mapping-nya benar: Geyser
mendaftarkan 489, membuang 4 duplikat dengan warning, lalu `customItems.size()`
tetap melaporkan 489. Jadi **angka 490 sama sekali bukan bukti berhasil.**

Bukti berhasil yang sah adalah **tidak adanya warning**. Perhatikan bahwa di
r1 pun log mencetak 490, sehingga kalau hanya berpatokan pada angka, perbaikan
ini tidak akan pernah bisa dibuktikan.

Kesalahan menyebut 489 sudah dicatat di sini, bukan disamarkan.

---

## 5. Batasan yang tetap berlaku

Perbaikan ini hanya menyentuh **nama file** dan **definisi mapping**. Tidak
menyentuh dan tidak memperbaiki:

- panel GUI belum pernah terbukti tampil di klien;
- furniture (`armor stand`) tetap tidak bisa tampil — lihat
  `docs/KENAPA-FURNITURE-GAGAL.md`;
- ikon `deliveries/*` tetap tidak bisa tampil (batasan Java, lihat §1).
