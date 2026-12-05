# Envious Whisper Evolution: portal skill menjadi kertas — 1.21.11 dan 26.3

**Pembaruan:** untuk perbaikan kapak/hoe berikutnya gunakan **[WEAPONFIX 1.21.11 / TEST4 26.3](CLIENT-WEAPON-FIX.md)**. Kedua hasil baru mempertahankan tujuh mapping portal ini. ENVYFIX/TEST3 di bawah tetap baseline historis untuk rekonstruksi/rollback.

## ZIP pengganti lengkap

| Client | Unduh | Dasar yang dipertahankan | Format |
|---|---|---|---|
| **Java 1.21.11** | [ItemsAdder-CLIENT-ENVYFIX-1.21.11.zip](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/be756e5a8659914b43341f1c8c6bb12366138141/deliverables/ItemsAdder-CLIENT-ENVYFIX-1.21.11.zip) | OPTIMIZED v2: world, CMD dan atlas fixes | 75.0 |
| **Java 26.3** | [ItemsAdder-CLIENT-TEST3-26.3.zip](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/be756e5a8659914b43341f1c8c6bb12366138141/deliverables/ItemsAdder-CLIENT-TEST3-26.3.zip) | TEST2: seluruh port 26.3 + perbaikan bake | 97.1 |

Kedua ZIP berada pada commit immutable `be756e5a8659914b43341f1c8c6bb12366138141`. [Descriptor ENVYFIX](../deliverables/ItemsAdder-CLIENT-ENVYFIX-1.21.11.zip.download.json) dan [descriptor TEST3](../deliverables/ItemsAdder-CLIENT-TEST3-26.3.zip.download.json) menyimpan identitas/rekonstruksi. Unduhan blob GitHub terautentikasi sudah dibandingkan byte-per-byte dan CRC valid; anonymous hosting/delivery Minecraft belum diuji. Binary tidak diduplikasi dalam checkout terbaru; semua input build offline tetap tersedia.

**Pilih sesuai versi client, ganti pack lama—jangan ditumpuk.** Keduanya ZIP client mandiri, bukan overlay kecil atau `SERVER-FILES`. Tidak perlu `iazip`, upgrade server, restart atau perubahan world untuk mencoba pack ini.

Status: **tujuh mapping portal asli dipulihkan; tes otomatis dan pemeriksaan file lulus, uji visual skill setelah patch masih diperlukan.** Agent tidak menjalankan Minecraft/GPU. Tidak ada akses panel atau pemasangan otomatis.

## Apa yang terbukti dari pemeriksaan

Pemilik melaporkan skill **Crossbow of Envious Whisper, Evolution stage** masih tampak seperti kertas, dan meminta pemeriksaan **kedua versi**. Log client 26.3 yang diberikan memuat reload `ItemsAdder-CLIENT-TEST2-26.3.zip` pada **08:52:32**. Exception `Cannot compute translucency out of bounds` / `Unable to bake item model` dari TEST1 **tidak ada dalam log yang diberikan**. Itu kemajuan parsial, bukan penerimaan seluruh rendering.

Pemeriksaan ZIP aktual menemukan masalah deterministik yang sama pada v2 dan TEST2:

| Material / CMD | Model asli yang seharusnya dipilih | Sebelum patch |
|---|---|---|
| PAPER **61011** | `minecraft:envy_evo_model/dimensional_portal_1` | `minecraft:item/paper` |
| PAPER **61021** | `minecraft:envy_evo_model/dimensional_portal_2` | `minecraft:item/paper` |
| PAPER **61031** | `minecraft:envy_evo_model/dimensional_portal_3` | `minecraft:item/paper` |
| PAPER **61041** | `minecraft:envy_evo_model/dimensional_portal_4` | `minecraft:item/paper` |
| PAPER **61051** | `minecraft:envy_evo_model/dimensional_portal_5` | `minecraft:item/paper` |
| PAPER **61061** | `minecraft:envy_evo_model/dimensional_portal_6` | `minecraft:item/paper` |
| PAPER **61071** | `minecraft:envy_evo_model/dimensional_portal_7` | `minecraft:item/paper` |

Penyebabnya **fallback lama yang terlalu ketat**, bukan PNG portal hilang. [Catatan substitusi historis](fallback-v1/ItemsAdder-CLIENT-FALLBACK-1.21.11.zip.changes.csv) menunjukkan tujuh leaf tersebut diganti karena `unresolved_texture_variable ... #missing`. Kesalahan fallback ini ikut terbawa melalui v2, TEST1, dan TEST2.

Setiap model portal terdiri dari **3 bidang tanpa ketebalan**. Ada 18 face yang ditulis, tetapi hanya **6 face depan/belakang** mempunyai luas; semuanya menunjuk PNG portal asli. **12 face samping berluas nol** memakai `#missing`. Source renderer **kedua versi** melewati face tersebut **sebelum** mencari material/texture. Auditor fallback historis tidak membedakannya, sehingga salah mengganti seluruh portal menjadi kertas.

- Seluruh **7 model + 7 PNG portal 128×128** sudah berada di ZIP, byte-identik dengan sumber `ItemsAdder/contents/sɪɴs ᴏғ ᴇɴᴠʏ ᴇᴠᴏ/resourcepack/`.
- Target model dikonfirmasi oleh **override PAPER legacy yang tetap tersimpan** dan graph CLIENT-RECOVERY, bukan ditebak dari nama PNG.
- Total **42 face portal yang dirender** valid; **84 face nol-luas** tetap disimpan persis. Tidak perlu menghapus face, mengisi slot dengan gambar sembarang, atau mengganti gambar.
- Model senjata utama **STICK CMD 9011** dan **61 part ModelEngine Envy Evolution** pada `leather_horse_armor` CMD 1037–1097 sudah memiliki mapping custom; graph serta bytes model itu tidak diubah. Total keluarga yang diperiksa: 8 model Minecraft (senjata + 7 portal) dan 61 part ModelEngine.
- Warning slot `particle` pada crossbow/ModelEngine **bukan bukti penyebab pemilihan kertas vanilla**. Warning lama tidak ditutupi dengan substitusi tekstur.

**Batas diagnosis runtime:** log pemilik tidak menyertakan material/CMD item yang sedang dipakai skill, checksum ZIP, atau hasil cast setelah patch. Pemeriksaan membuktikan kesalahan tujuh mapping di file kedua pack; belum membuktikan setiap efek yang terlihat sebagai kertas di server pasti memakai ketujuh ID ini. Jika masih tersisa, identitas skill/screenshot dan metadata item efek diperlukan, bukan mengulang asumsi bahwa warning particle penyebabnya.

## Perubahan dan preservasi

Hanya **2 payload berubah pada setiap ZIP**:

1. `assets/minecraft/items/paper.json`: tujuh leaf kembali ke model aslinya.
2. `pack.mcmeta`: label pack supaya versi uji tidak tertukar.

**Tidak ada file ditambah atau dihapus.** Seluruh 839 rentang PAPER, 30 graph item / 2.316 rentang CMD keseluruhan, root float-index-0, fallback tanpa CMD, kontrol graph dan ambang batas tetap sama. Interval tahap terakhir tetap berakhir pada threshold berikutnya **100019**, seperti mapping asli—bukan dipersempit secara sembarang. Angka, urutan tahap dan timing dari server tidak diubah.

| Preservasi | ENVYFIX 1.21.11 vs v2 | TEST3 26.3 vs TEST2 |
|---|---:|---:|
| File dalam ZIP | 5.661 | 5.669 |
| Payload byte-identik | **5.659** | **5.667** |
| PNG byte-identik, semuanya didekode ulang | **2.644** | **2.652** |
| Model JSON byte-identik | **2.252** | **2.252** |
| Metadata PNG / animasi | 183 / **182** | 183 / **182** |
| OGG / file shader | 296 / 6 | 296 / 6 |
| Graph material lain byte-identik | 29 | 29 |

Semua UV, geometri, display transform, PNG alpha, resolusi, slash, particle, font, atlas, suara dan frame/timing metadata tetap. **Tidak ada downscale, crop, padding, pengurangan frame, model simplification, atau fallback baru.** Tujuh fallback kertas yang salah dibatalkan; **154 rentang fallback lain belum diteliti/diubah oleh patch ini**.

TEST3 tetap membawa **10 face / 3 model** dengan material workaround TEST2. UV luar sprite, klasifikasi translucent dan risiko tepi/blending/sorting dari workaround itu tetap ada—bukan diperbaiki atau disembunyikan oleh pemulihan portal.

## Hasil validasi

- Audit mapping khusus sekarang menemukan **7 kertas sebelum patch → 7 portal sesudah patch**, di kedua versi. Audit geometri saja dahulu lolos karena kertas vanilla merupakan model valid; itu tidak cukup untuk memastikan model yang dipilih benar.
- Konflik atlas, sumber atlas hilang, root blok ditolak, model item campuran dan dependensi quad hilang: **0** di kedua hasil.
- Cakupan world: **1.918 state** (1.21.11) / **2.118 state** (26.3), tetap lolos.
- Audit bake 26.3: **6.084 root geometri / 91.087 face authored yang dirender**; **0 face gagal / 0 definisi item terinvalidasi**. Sepuluh force-translucent bypass dan 20 opaque shortcuts TEST2 tetap sama.
- **1.244 warning slot/sprite particle** tetap identik; bukan dianggap selesai.
- **Seluruh 550 tes lulus dalam 349,046 detik**, termasuk tes historis yang tetap mereproduksi rilis sebelumnya.
- **35 tes regresi baru lulus** (run terarah 62,766 detik), mencakup bukti fallback salah, asli-vs-pengganti, sisi nol-luas, batas float32/rentang CMD, tetangga/no-CMD, preservasi semua komponen, input/output safety, checksum dan rekonstruksi offline dengan akses socket dilarang.
- Pemeriksaan terpisah menggunakan ZIP/JSON/hashlib/Pillow, **tanpa mengimpor implementasi patch/auditor**, mengonfirmasi CRC, semua JSON, decoding seluruh PNG, dua payload berubah saja dan kesamaan model/gambar dengan sumber.
- Rekonstruksi offline dari v2 menghasilkan bytes dan checksum yang sama dengan kedua ZIP yang diberikan.

[Receipt verifikasi dan integrasi suite](client-envy-portal-verification.json) · [Builder dan cara reproduksi](../profiles/client-skill-repairs/README.md) · [Manifest bukti/pin](../profiles/client-skill-repairs/envy-evolution.json) · [Observasi pemilik yang disanitasi](../tests/fixtures/client-envy-paper-runtime.json).

Auditor dan builder historis tetap dipertahankan untuk mereproduksi rilis lama secara persis. Auditor fallback lama masih akan menganggap tujuh `#missing` nol-luas itu rusak; **jangan menjalankan fallback lama lagi pada hasil ini**. Gunakan auditor mapping + atlas/world/bake yang dijelaskan pada profil baru.

## Cara mencoba

1. Pilih **ENVYFIX untuk Java 1.21.11**, atau **TEST3 untuk Java 26.3**.
2. Letakkan ZIP utuh di `.minecraft/resourcepacks/`. Nonaktifkan v2/TEST1/TEST2/FALLBACK/pack lama yang menggantikan aset sama; aktifkan hanya hasil yang sesuai versi. Tidak perlu mengekstrak ZIP.
3. Pada uji pack lokal, pertahankan **Server Resource Packs: Disabled** agar hasil tes tidak ditimpa pack server lama. Reload resource atau masuk ulang.
4. Gunakan **Envious Whisper Evolution**, lalu ulangi skill yang sebelumnya menampilkan kertas. Periksa semua tahap portal, model senjata, panah/rantai/efek lain, serta world yang sebelumnya sudah benar.
5. Opsional, untuk isolasi mapping di **single-player Creative dengan cheats** pada client target, berikan PAPER CMD 61011–61071 dan lihat pada perspektif/armor stand yang sesuai. Contoh perintah client modern di dunia lokal:

   ```mcfunction
   /give @s minecraft:paper[minecraft:custom_model_data={floats:[61011.0f]}] 1
   ```

   Ganti hanya angkanya dengan tujuh CMD pada tabel. **Jangan pakai sintaks modern ini di console server Paper 1.20.1 lama.** Uji item lokal hanya memeriksa pemilihan model; tidak menjalankan animasi/cast skill dari plugin server.
6. Jika skill masih menampilkan kertas, kirim screenshot saat efek itu muncul dan nama/cara memicu skill. Bila tersedia, sertakan material + CustomModelData item efek dari konfigurasi skill; log yang sudah diberikan tidak memiliki data itu.

Tidak ada instruksi menghapus world/cache/inventory, mengganti seluruh folder plugin, atau menjalankan `iazip`. Otomasi tetap disabled; versi server yang terakhir dilaporkan tidak diubah.

## Ukuran dan checksum

**ENVYFIX 1.21.11 — 20.426.810 byte**

```text
SHA-256 be54ae2a4ae6d18c338b4465e31e08d40e295d961143dd2f7fa5422f9ae1cd56
SHA-1   a97b40b801d17689f69eec556ca24b029c0fd621
```

**TEST3 26.3 — 20.433.836 byte**

```text
SHA-256 5a8e1a16946174e42c60b11d0a23ccff7df150f151f6b282d3addcf9e3760ee2
SHA-1   66a882953e83a8aff5b489472598586462a4497a
```

**Belum ada uji Minecraft/GPU oleh agent atau penerimaan visual setelah pemulihan portal.** Shader armor/emote legacy belum di-port penuh; warning particle/sound dan fallback lain masih terbuka. Pemulihan mapping bukan klaim semua skill, server translation, komponen atau FPS sudah benar.
