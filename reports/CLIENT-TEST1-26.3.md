# Resource pack client 26.3 — TEST 1 historis dari OPTIMIZED v2

> **Update: gunakan [CLIENT TEST 2](CLIENT-TEST2-26.3.md) untuk percobaan berikutnya.** Log pemilik membuktikan TEST 1 gagal bake pada `stone_sword` dan `leather_horse_armor`. TEST 2 menangani pemicu dengan penyesuaian material terarah; hash/build/receipt TEST 1 tetap tersedia untuk reproduksi regresi, bukan dianggap runtime lolos.

**Permintaan terbaru: buat ZIP pack 26.3 dulu, bukan upgrade server sekarang.** Pack ini dibuat langsung dari v2 1.21.11 yang dilaporkan bekerja. Tidak perlu `generated.zip` baru, JAR ItemsAdder, atau akses panel untuk membangun dan mencoba salinan client ini.

## Feedback uji pemilik — item ungu-hitam (belum selesai)

Pemilik mengirim `image-7.png` dengan laporan **“masih banyak yang ini ungu hitam”**, lalu mengonfirmasi **CLIENT TEST1 — Minecraft Java 26.3**. Screenshot memperlihatkan beberapa ikon ungu-hitam pada menu `Item Explorer: Sword` serta hotbar, sementara sebagian senjata lain tampil. Ini **laporan kegagalan visual pada pengujian pemilik**, bukan penerimaan TEST 1. Screenshot tidak menampilkan tooltip/ID item atau daftar resource pack; checksum file client, susunan pack dan komponen item belum diperiksa.

Saat triase screenshot sebelum log diterima, pemeriksaan ulang pada salinan ZIP rilis menghasilkan SHA-256 yang sama dan CRC valid. Auditor atlas-only 26.3 tetap menghasilkan `STATIC_CLIENT_TEST_CANDIDATE_PASS_WITH_LIMITATIONS`: 0 konflik atlas, 0 sumber atlas hilang, 0 dependensi quad hilang dalam cakupannya. **Pemeriksaan itu tidak mencakup batas pembacaan transparansi yang kemudian dibuktikan log.** Jumlah tes sebelumnya tidak membatalkan bukti visual pemilik; receipt build historis tetap disimpan tanpa diganti menjadi klaim runtime lulus.

**Log yang diminta kemudian diterima:** reload TEST 1 pada 07:44:03, lalu `Cannot compute translucency out of bounds` pada 07:44:11 untuk `stone_sword` dan `leather_horse_armor`, sebelum masuk server. Pemeriksa baru menemukan Druid Staff (8 sisi), Shadow Slash (1 sisi), serta kepala hiu (1 sisi) sebagai pemicu. Dua area piksel pertama cocok persis dengan log. **Akar kegagalan bake sekarang teridentifikasi**; tidak perlu menunggu tooltip untuk memperbaiki kasus ini.

**[TEST 2](CLIENT-TEST2-26.3.md)** menambahkan material translucent hanya pada 10 sisi tersebut untuk melewati scan batas bermasalah, tanpa memotong/mengganti PNG, UV, geometri atau animasi. Bukan pemulihan shader armor/emote atau klaim semua komponen selesai; blending dan tepi UV asli tetap perlu tes visual. Auditor berlapis baru membuat **TEST 1 FAIL**, walaupun auditor atlas-only historis masih lolos. Otomasi tetap disabled; tidak ada server/world yang diubah.

## Unduh dan coba

**[Unduh ItemsAdder-CLIENT-TEST1-26.3.zip](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/5148cf11003244e6e9b93a23f5e02f9e7531f5ba/deliverables/ItemsAdder-CLIENT-TEST1-26.3.zip)** — ZIP client lengkap, **20.433.137 byte / 5.669 file**. Bukan ZIP `SERVER-FILES`, bukan patch yang harus ditumpuk dengan v2.

1. Buka **Minecraft Java 26.3**. Jangan gunakan ZIP ini sebagai pack 1.20.1, 1.21.11, atau 26.4 RC.
2. Masukkan ZIP tanpa diekstrak ke folder `resourcepacks` client, lewat **Options → Resource Packs → Open Pack Folder**.
3. **Nonaktifkan v2 dan pack lain untuk tes**, lalu aktifkan **ItemsAdder | CLIENT TEST 1 | Java 26.3**. V2 asli tetap disimpan untuk client 1.21.11.
4. Coba dahulu di **world Creative baru**. Ini tidak perlu mengganti server Paper 1.20.1, config ItemsAdder, atau URL hosting.
5. Periksa world, item biasa/custom, slash, animasi, particle dan suara. Jika ada masalah, kirim `.minecraft/logs/latest.log` dari sesi **26.3 dengan TEST 1** serta screenshot/model yang bermasalah. Data privat dalam log boleh disensor.

Contoh pemeriksaan aset di world uji dengan cheats diaktifkan:

```mcfunction
/give @s minecraft:paper[minecraft:custom_model_data={floats:[8.0f]}]
/give @s minecraft:diamond_sword[minecraft:custom_model_data={floats:[80320.0f]}]
/give @s minecraft:bow[minecraft:custom_model_data={floats:[10000.0f]}]
/give @s minecraft:shield[minecraft:custom_model_data={floats:[10000.0f]}]
```

Mapping pertama adalah `doombringer_axe_flame_slash_1`, kedua `vladimir_sword`; dua berikutnya bow/shield Starlight. **Ini hanya memunculkan aset/state item, tidak menjalankan rangkaian skill atau animasi server.** CMD/floats tetap memakai mapping v2. Pack resource tidak menjalankan skill MythicMobs/ModelEngine sendiri. Command ini tidak dijalankan oleh agent.

## Perubahan yang benar-benar dibuat

- Metadata khusus **resource format 97.1**, bukan rentang kompatibilitas palsu atau angka desimal pada `pack_format`.
- **72 referensi atlas vanilla** dialihkan ke lokasi baru dengan **Git blob identik**; ID sprite lamanya tetap sama. Data PNG target juga dibandingkan dengan tarball target yang sebenarnya.
- **8 PNG rabbit vanilla lama** disalin utuh ke jalur lamanya karena tidak ada gambar target yang identik. Tidak mengganti artwork custom atau tekstur rabbit baru 26.3.
- **23 leaf special-renderer** mendapatkan transformasi basis versi target: 16 player head (termasuk base display custom), 5 shield, 2 skeleton skull. Transformasi dipasang pada leaf renderer yang sesuai, **bukan pada seluruh graph CMD atau mesh custom**.
- Perbaikan atlas/world dari v2 tetap dibawa. Definisi atlas item tidak diubah, tidak ada pengurangan kualitas atau registrasi custom baru yang dibuang.

**Hanya 5 file asli diubah:** `pack.mcmeta`, atlas `blocks.json`, dan tiga definisi item `player_head`, `shield`, `skeleton_skull`. **5.656 payload asli lain identik**, termasuk **2.644 PNG, 2.252 model JSON, 183 file PNG metadata / 182 animasi, 296 OGG, 3 font, 6 blockstate, dan 6 file shader legacy**. Tidak ada file asli dihapus.

**30 definisi item / 2.316 rentang CMD tetap sama angka, susunan cabang dan mapping-nya.** Tiga definisi yang berubah hanya menambahkan transformasi renderer; 27 lainnya tetap identik byte-per-byte. Resolusi gambar, mesh, UV, frame dan timing animasi asli tidak diubah.

## Verifikasi dan batasan — jangan dianggap sudah diuji dalam game

Pemeriksaan khusus referensi **26.3**, bukan auditor 1.21.11 yang sekadar diganti label:

| Pemeriksaan statis | Hasil |
|---|---:|
| Definisi atlas vanilla target | 12 |
| Root model dari seluruh blockstate/item efektif yang diperiksa | 6.125 |
| Model body yang di-resolve | 6.329 |
| Konflik pemilik atlas | 0 |
| Sumber tekstur atlas hilang | 0 |
| Root model blok ditolak karena atlas item | 0 |
| Leaf item memakai campuran atlas | 0 |
| Dependensi quad hilang | 0 |
| State dari enam keluarga blockstate pack | 2.118; 0 gagal |
| Peringatan slot/sprite particle lama | 1.244; tetap dilaporkan |

Sumber referensi memuat **7.318 JSON vanilla** dan **27 file source renderer yang dipin**. Source renderer merupakan mirror dekompilasi pihak ketiga, **bukan client/JAR Mojang yang dijalankan di sini**. Pemeriksaan byte ZIP terpisah membuktikan preservasi dan relokasi; bukan renderer kedua.

**467 tes otomatis lulus**, termasuk **48 regresi baru**. Build ulang offline menghasilkan bytes ZIP yang identik. [Receipt verifikasi](client-test1-26.3-verification.json) memisahkan tes alat, preservasi byte, dan penerimaan runtime yang belum dilakukan.

### Yang belum selesai

- **Shader armor/emote legacy belum di-port ke pipeline 26.3.** Keenam file aslinya tetap ada, tetapi tidak diikat oleh pipeline vanilla target yang diperiksa. **Menyimpan shader bukan bukti efeknya aktif.** Tidak dilakukan rename buta ke `core/entity`, yang dapat mengubah banyak entity lain. Ini batasan nyata TEST 1, bukan klaim semua efek sudah kompatibel.
- Custom armor berbasis shader warna lama, emote/skin, special renderer, animasi/particle aktual dan skill perlu pemeriksaan dalam client. Tidak ada uji Minecraft, GPU, FPS/RAM atau download-server dalam pekerjaan ini.
- Fallback vanilla yang sebelumnya disetujui, artwork yang memang tidak ada, 10 rujukan sound hilang dari log lama, serta warning frame lama tidak diklaim selesai oleh port ini. File dan timing terkait tidak dihapus untuk membungkam warning.
- **Ini bukan pasangan untuk `ItemsAdder-SERVER-FILES-26.3.zip` berbasis 1.055 nama `item_model` migrasi.** TEST 1 sengaja mempertahankan skema CMD v2. Integrasi server terbaru merupakan tahap terpisah, bukan syarat membuat pack ini.

**Status: kandidat uji lokal, belum penerimaan runtime lengkap.** Otomasi panel tetap dibatalkan. Tidak ada restart, `iazip`, reload config, perubahan world, pemasangan plugin, atau upload ke hosting server.

## Identitas dan rekonstruksi

- SHA-256: `4c1851d5d273f65b16698e2cc0b7a2c6195c5faca7e521472af49044bf18dc70`
- SHA-1: `bab2b95d9986128d00e9bb69029955063b9ab1a7`
- [Receipt build/preservasi](../deliverables/ItemsAdder-CLIENT-TEST1-26.3.zip.report.json)
- [Audit target lengkap, gzip](../deliverables/ItemsAdder-CLIENT-TEST1-26.3.zip.audit.json.gz)
- [Profil dan build ulang offline](../profiles/client-26.3/README.md)

V2 asli tetap tidak diubah. Build ulang TEST 1 dari v2 dan referensi lokal menghasilkan ZIP dengan checksum di atas, tanpa mengambil aset baru dari internet atau generator server.
