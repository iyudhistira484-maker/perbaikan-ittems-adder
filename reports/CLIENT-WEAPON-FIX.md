# Perbaikan kapak/hoe vanilla — Doombringer Ultimate dan Avarice Evolution

**Pembaruan:** kandidat client terkini adalah **[ARMORFIX 1.21.11 / TEST5 26.3](CLIENT-ARMOR-FIX.md)**. Perbaikan senjata/portal di bawah dipertahankan persis; WEAPONFIX/TEST4 tetap baseline immutable untuk rekonstruksi/rollback.

## Unduh pengganti lengkap

| Client | File | Baseline |
|---|---|---|
| **Java 1.21.11 / 75.0** | [ItemsAdder-CLIENT-WEAPONFIX-1.21.11.zip](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/346e13444b5d22eee6cd51208f931be50f8ccd3f/deliverables/ItemsAdder-CLIENT-WEAPONFIX-1.21.11.zip) | ENVYFIX + seluruh perbaikan world/atlas v2 |
| **Java 26.3 / 97.1** | [ItemsAdder-CLIENT-TEST4-26.3.zip](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/346e13444b5d22eee6cd51208f931be50f8ccd3f/deliverables/ItemsAdder-CLIENT-TEST4-26.3.zip) | TEST3 + portal Envy + workaround bake TEST2 |

Kedua ZIP dipublikasikan pada commit immutable `346e13444b5d22eee6cd51208f931be50f8ccd3f`. [Descriptor WEAPONFIX](../deliverables/ItemsAdder-CLIENT-WEAPONFIX-1.21.11.zip.download.json) dan [descriptor TEST4](../deliverables/ItemsAdder-CLIENT-TEST4-26.3.zip.download.json) menyimpan checksum/rekonstruksi. Unduhan blob GitHub terautentikasi sudah diverifikasi byte-per-byte dan CRC; anonymous hosting/delivery Minecraft belum diuji. Binary tidak diduplikasi di checkout terbaru, tetapi seluruh input build offline tetap tersedia.

**Dua senjata yang asetnya tersedia diperbaiki. Avarice Evolution 2 tetap hoe vanilla, sesuai pilihan eksplisit pemilik.** Ini bukan klaim ketiga varian atau semua skill sudah dipulihkan.

Pilih ZIP sesuai versi client, **ganti pack lama—jangan ditumpuk**. Keduanya pack client mandiri, bukan `SERVER-FILES` atau overlay. Tidak ada perubahan panel, plugin, hosting, inventori atau world; otomasi tetap dibatalkan.

## Diagnosis dan keputusan pemilik

Permintaan: **“sekarang fix bagian yang masih berbentuk kapak dan hoe”**. Pemeriksaan dua ZIP terakhir menemukan:

| Material / CMD | Model yang seharusnya dipilih | Masalah sebenarnya | Hasil |
|---|---|---|---|
| DIAMOND_AXE **2** | `doombringer_axe:doombringer_axe_model/doombringer_axe_ultimate` | 24 face berluas memakai slot `#missing`; enam face lain nol-luas | **Diperbaiki dan mapping custom dipulihkan** |
| DIAMOND_HOE **2** | `reaper:reaper_model/avarice_scythe_evo` | 2 penutup gagang berluas memakai `#missing` | **Diperbaiki dan mapping custom dipulihkan** |
| DIAMOND_HOE **3** | `reaper:reaper_model/avarice_scythe_evo_2` | File model tidak tersedia | **Tetap hoe vanilla; tidak disamakan ke Evolution 1** |

**Berbeda dari kasus portal Envy:** di sini face yang rusak benar-benar dirender. Fallback lama memiliki alasan untuk melindungi client dari model rusak. Membuka mapping saja tidak memperbaiki slot tersebut. Karena itu model diperbaiki terlebih dahulu, baru dua leaf CMD dikembalikan.

`main` terbaru diperiksa: **`82034e9781889e7fa9c1e5578e27278ceb6ecd2d`**. Arsip awal dan arsip `archive-2026-12-04T225644Z.tar.gz` masing-masing berisi **4.022 file**; keduanya menyertakan dua model rusak di atas tetapi **tidak menyertakan `avarice_scythe_evo_2.json` atau file `.bbmodel`**. Model itu juga tidak ada di kedua ZIP client. Tidak ada unduhan artwork dari luar atau tebakan model pengganti.

Pemilik memilih **`repair_available_only` / “Perbaiki yang tersedia dulu”** setelah diberi opsi menunggu model asli atau memakai Evolution 1 sementara. Guard dan tes secara eksplisit **menolak** penambahan model Evo2 yang tidak direview atau pengalihan CMD 3 ke Evo1. Jika model asli Evo2 tersedia nanti, lakukan pemulihan terpisah.

Identitas material/CMD di atas terbukti dari konfigurasi dan graph pack, bukan pembacaan item hidup pada client pemilik. **Belum ada uji visual setelah perbaikan ini.**

## Bukti perbaikan model

### Doombringer Ultimate — 24 binding, UV tidak diubah

Model healthy `wrath:wrath_model/doombringer_axe_awakened` menyimpan bagian pembanding:

| Elemen Ultimate | Elemen healthy |
|---:|---:|
| 58 | 94 |
| 59 | 95 |
| 60 | 97 |
| 61 | 98 |

Keempat pasang cuboid memiliki dimensi/axis/angle yang cocok serta **keenam UV dan atribut face yang sama**. Posisi/origin berbeda mengikuti varian model—posisi tersebut **tidak disalin atau diubah**.

Material pembanding `wrath:wrath_texture/main1` dan material yang sudah tersedia `doombringer_axe:doombringer_axe_texture/main1` mempunyai **seluruh piksel RGBA 512×512 identik**, meskipun encoding/hash file PNG berbeda. Jadi 24 rujukan face `#missing` diarahkan ke slot **`#5` yang sudah ada**; bukan memakai texture pertama secara arbitrer.

- Seluruh UV kapak, geometry, display, jumlah elemen/face dan animasinya tetap.
- Enam rujukan `#missing` pada **elemen 0 yang tidak mempunyai luas face** tetap persis, karena renderer melewatinya. Tidak ada alias global `missing` yang bisa menyembunyikan masalah lain.
- Kedua PNG pembanding tetap byte-identik dengan input; tidak ada file gambar yang diganti/disalin ulang ke pack.

### Avarice Evolution — dua penutup gagang direkonstruksi secara terbatas

Elemen **23 dan 24** pada **model yang sama** adalah segmen gagang kongruen: dimensi, axis/angle dan **keempat face samping beserta material/UV-nya sama**. Elemen 23 mempunyai dua cap sehat, sedangkan cap elemen 24 memakai `#missing`.

Hanya face **`up` dan `down` elemen 24** mengikuti cap sehat elemen 23:

- Texture slot menjadi **`#3`**, material `reaper:reaper_texture/main` yang memang sudah digunakan cap gagang lain.
- **Dua persegi panjang UV berubah** menjadi `[8.09375, 3.46875, 7.90625, 3.28125]`, seperti cap sehat. Area piksel asli tersebut opaque; tidak menghilangkan cap dengan memilih area transparan.
- Semua UV lain, face lain, geometry, display dan asset PNG tetap.

**Ini rekonstruksi konsisten dari bagian asli yang sama, bukan klaim menemukan kembali binding asli pembuat yang hilang.** Tidak ada gambar baru, perubahan seluruh skin, atau simplifikasi model. Perbedaan ini sengaja dicatat; berbeda dari pemulihan portal sebelumnya yang tidak mengubah UV sama sekali.

[Manifest pin dan bukti lengkap](../profiles/client-skill-repairs/axe-hoe.json) · [Implementasi](../tools/restore_axe_hoe_models.py) · [Tes regresi](../tests/test_restore_axe_hoe_models.py).

## Perubahan dan preservasi

Hanya **5 payload** berubah pada setiap ZIP:

1. Model `doombringer_axe_ultimate.json` — 24 binding face.
2. Model `avarice_scythe_evo.json` — 2 binding face + 2 UV cap.
3. `assets/minecraft/items/diamond_axe.json` — CMD 2 kembali ke Ultimate.
4. `assets/minecraft/items/diamond_hoe.json` — CMD 2 kembali ke Evolution.
5. `pack.mcmeta` — label pack saja.

Tidak ada penambahan/penghapusan file atau geometry. Kedua model tetap mempunyai **97 + 238 elemen**; seluruh **1.892 face yang melewati aturan renderer** tetap ada. Semua 30 definisi item / 2.316 rentang CMD tetap mempunyai batas dan kontrol yang sama. Interval dua senjata tetap **[2, 3)**; CMD 3 dan seluruh item tetangga/reset vanilla tidak diubah.

| Preservasi | WEAPONFIX 1.21.11 | TEST4 26.3 |
|---|---:|---:|
| Total file ZIP | 5.661 | 5.669 |
| Payload byte-identik dengan baseline | **5.656** | **5.664** |
| Seluruh PNG byte-identik dan didekode ulang | **2.644** | **2.652** |
| Model JSON byte-identik | **2.250 / 2.252** | **2.250 / 2.252** |
| Metadata PNG / animasi | 183 / **182** | 183 / **182** |
| OGG / file shader | 296 / 6 | 296 / 6 |
| Definisi item lain byte-identik | 28 | 28 |

Dua model yang diserialisasi ulang dibandingkan secara semantik dengan input; setelah membalik **hanya 26 binding dan 2 UV cap**, seluruh objek JSON sama. **Tidak ada perubahan angka geometry, rotasi, skala, display, resolusi, alpha PNG, frame/timing, slash, particle, font, suara atau shader.** Tidak ada crop, downscale, padding atau penghapusan efek.

Graph PAPER dengan **tujuh portal Envy yang dipulihkan tetap byte-identik**. Seluruh world/atlas fixes v2 dan tiga material workaround TEST2 dipertahankan. Tidak ada fallback vanilla baru; **152 rentang fallback historis lain tetap**, termasuk Evo2 yang ditahan sesuai pilihan pemilik.

## Validasi

- **Seluruh 584 tes lulus dalam 433,904 detik**, termasuk reproduksi/checksum semua tahap historis.
- **34 tes regresi baru lulus** (78,032 detik), termasuk rekonstruksi dua baseline dan hasil akhir offline dengan socket dilarang, bukti material/cuboid, dua UV cap, preservasi, no-CMD/tetangga/reset, batas float32, keputusan Evo2, tamper/symlink dan output safety.
- Audit senjata: **0 → 2 model diperbaiki dan terpilih**, face berluas yang tidak punya slot **26 → 0**. **Satu varian hilang tetap dinyatakan belum selesai.**
- Audit Envy: seluruh **7 portal** tetap dipilih.
- Konflik atlas, sumber atlas hilang, root blok ditolak, item mixed-atlas dan dependensi quad hilang: **0** di kedua versi.
- **1.918 state world** pada 1.21.11 / **2.118 state** pada 26.3 tetap lolos.
- Bake 26.3: **6.086 root / 92.979 face authored yang dirender**, **0 kegagalan bounds / 0 definisi item terinvalidasi**. Sepuluh force-translucent bypass, 20 opaque shortcuts dan semua 30 UV luar sprite TEST2 tetap sama; bukan dibuat bersih dengan menghapusnya.
- **1.244 warning particle** tetap identik. Shader armor/emote dan sound warning lama belum diselesaikan.
- Pemeriksaan ZIP/JSON/hashlib/Pillow terpisah, **tanpa mengimpor patch, auditor, atau manifest repair**, membuktikan CRC, JSON, seluruh PNG, lima payload berubah saja, dua leaf, 26 binding, dua UV, serta keputusan Evo2 yang tetap dipertahankan.

[Receipt verifikasi termasuk hasil integrasi seluruh suite](client-weapon-verification.json) · [Build ulang offline](../profiles/client-skill-repairs/README.md).

Semua itu tes file/alat, **bukan menjalankan Minecraft/GPU** atau membuktikan cast semua skill. Blending, tampilan cap hasil rekonstruksi, animasi saat dimainkan dan data CMD yang dikirim server tetap perlu uji pemilik. TEST2 masih membawa risiko sampling/sorting dari UV luar sprite yang dipertahankan.

## Cara mencoba

1. Letakkan ZIP utuh yang sesuai versi di `.minecraft/resourcepacks/`; tidak perlu diekstrak.
2. Nonaktifkan ENVYFIX/TEST3 dan pack lama yang menggantikan aset sama, lalu aktifkan **WEAPON FIX 1.21.11** atau **CLIENT TEST 4 26.3**. Ini sudah membawa patch sebelumnya; jangan ditumpuk.
3. Pada uji pack lokal, pertahankan **Server Resource Packs: Disabled** supaya hasil tidak ditimpa pack server lama.
4. Cek **Doombringer Ultimate**, **Avarice Evolution**, portal Envy, dan world. **Avarice Evolution 2 masih hoe merupakan kondisi yang sengaja dipertahankan**, bukan hasil yang diklaim diperbaiki.
5. Untuk isolasi di **single-player Creative dengan cheats** pada versi client target:

   ```mcfunction
   /give @s minecraft:diamond_axe[minecraft:custom_model_data={floats:[2.0f]}] 1
   /give @s minecraft:diamond_hoe[minecraft:custom_model_data={floats:[2.0f]}] 1
   ```

   Ini sintaks dunia lokal modern, **bukan console server Paper 1.20.1 lama**. Item lokal tidak menjalankan seluruh skill/plugin server.
6. Jika salah satu dari **dua model yang diperbaiki** masih kapak/hoe vanilla atau mempunyai bagian aneh, kirim screenshot dan nama item/CMD jika tersedia. Untuk Evo2, diperlukan model asli beserta tekstur yang dirujuk; jangan menggandakan Evo1 diam-diam.

Tidak perlu menjalankan `iazip`, upgrade plugin, restart, menghapus cache/world atau mengganti folder ItemsAdder untuk uji ZIP client ini. Sumber server lama tetap tidak diubah, sehingga generator lama bukan jalan untuk mereproduksi perbaikan client; gunakan builder offline di atas.

## Identitas hasil

**WEAPONFIX 1.21.11 — 20.430.119 byte**

```text
SHA-256 697296e626bb2a11e966d49a2d99f12b456f3c36a5e154f37c990be9dc415c03
SHA-1   8e9e7137f6f363e1fffb76f37d3556f1a6c0fe96
```

**TEST4 26.3 — 20.437.148 byte**

```text
SHA-256 57c624dbec0838f36b4976bd1d34f32178736261ba98103af7f7d4b6acc36736
SHA-1   d2a399c27f9c7496d750e2419049dec9efe72457
```

**Tidak ada pemasangan live atau penerimaan visual setelah patch.** Satu varian hoe masih menunggu sumber asli sesuai pilihan pemilik; jangan mengartikan kelulusan audit dua model ini sebagai semua artwork/efek sudah selesai.
