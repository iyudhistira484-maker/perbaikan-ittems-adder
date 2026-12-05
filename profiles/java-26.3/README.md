# Migrasi resource pack ItemsAdder ke Minecraft Java 26.3

> **Untuk ZIP client 26.3 dulu, gunakan [profil CLIENT TEST 1 dari v2](../client-26.3/README.md).** Profil di bawah tetap khusus **sumber server** dan memakai mapping named `item_model` yang berbeda. Client TEST 1 dibuat tanpa menunggu generator/runtime server baru; jangan menganggapnya output `/iazip` dari bundle ini.

> **Runtime pemilik sudah terkonfirmasi masih Paper 1.20.1 build 196 + ItemsAdder 3.5.1.** Ikuti [pemeriksaan dan urutan migrasi manual terbaru](../../reports/CLIENT-26.3-READINESS.md). Otomasi panel dibatalkan. ZIP sumber di bawah meminta 1.055 definisi `item_model` bernama yang tidak ada dalam pack client v2 1.21.11; **jangan memasangkan keduanya hanya dengan mengganti `pack_format`**. Belum ada generated client ZIP 26.3 baru yang diterima/diterbitkan sebagai siap pakai.

> **Audit tekstur lanjutan: BELUM LOLOS.** ZIP server yang dibagikan masih memiliki **145 item dengan dependensi rusak/hilang** (119 model hilang, 22 texture hilang, 4 model memakai slot `#missing`). [Laporan dan CSV lengkap](../../reports/TEXTURE-AUDIT-26.3.md). Angka “0 error struktural” di bawah bukan bukti bebas ungu-pink; hasil `/iazip` dan uji client tetap diperlukan.

**Target yang dipilih: server DAN client Java 26.3. Bukan Bedrock, bukan server 1.20.1 + ViaVersion.**

Paket: `deliverables/ItemsAdder-SERVER-FILES-26.3.zip`.

> **Ini paket sumber untuk SERVER, bukan `generated.zip` untuk pemain.**
> Migrasi file sudah dilakukan, tetapi tidak ada JAR ItemsAdder/Paper atau Minecraft client yang dijalankan di workspace ini. Jangan menganggap nomor format yang cocok sebagai bukti berhasil load.

## Isi migrasi

- Resource pack format **97.1**, sesuai metadata rilis Java 26.3. `pack_format` tetap integer `97`; minor disimpan melalui `min_format: [97, 1]` dan `max_format: [97, 1]`. **Bukan** `pack_format: 26.3` atau `97.1`.
- Seluruh **1.055 ID item** dipertahankan, termasuk permission, lore, enabled, dan perilaku furniture. `resource/model_id` lama diganti dengan **material + item_model bernama**, sesuai metode manual modern ItemsAdder.
- Setiap item mempunyai `assets/<namespace>/items/migrated26_3/<item>.json`. Geometry/texture lama tidak diganti dengan dummy. Item berbasis texture mendapatkan model 2D tersendiri.
- **3 bow, 3 shield, dan 1 fishing rod** mempertahankan state tarik, blocking, dan cast, bukan hanya tampilan diam.
- **16 armor dari 4 set** memakai `equipments` native dan texture equipment humanoid/humanoid_leggings. Material dasar tetap leather, bukan diam-diam menaikkan statistik menjadi iron/diamond. Statistik Starlight dipindah ke `equipment.slot_attribute_modifiers`, durability tetap nilainya.
- Tabel `overrides`/CustomModelData pada addon raw diterjemahkan ke item definition `range_dispatch`, float index 0. Fallback vanilla 26.3 mempertahankan dye dan armor trim. Ini terpisah dari 1.055 item IA yang kini memakai `item_model` bernama.
- Shader kosmetik **`rendertype_leash` dipindah ke interface 26.3**: GLSL 330, include/uniform block, input/output serta fungsi fog modern. Logika vertex-ID dan transparansi asli dipertahankan. Program shader JSON lama tidak disertakan. **Kompilasi di GPU belum diuji.**
- Folder resource lama dinormalisasi dan aset identik dideduplikasi. Jika salinan raw berbeda dari versi aktif `resourcepack/`, versi aktif dipakai dan alternatif disimpan di `migration-backup/` di luar folder plugin. Konflik pada prioritas yang sama menghentikan build, bukan dipilih diam-diam.
- Perbaikan sebelumnya untuk Surthar, Paladin, texture Dragon Warrior, dan animasi ikut terbawa.

`reports/migration-26.3.json` di dalam paket memuat pemetaan item dan perubahan. `reports/source-validation-26.3.json` memuat warning yang belum terselesaikan.

**Hasil pemeriksaan saat disiapkan:** 81 tes otomatis lulus; validator sumber 26.3 mencatat **0 error struktural dan 163 warning**. Ada **1.065 definisi item modern** (1.055 item IA + 10 tabel addon raw), 4 definisi equipment, dan 2 shader leash. Peringatan mencakup 132 referensi model modern yang tidak tersedia, 27 referensi model/texture lain, risiko atlas, serta uji runtime/GPU yang belum dilakukan. Ini bukan laporan bahwa seluruh artwork lengkap atau pack sudah berhasil dipakai client.

## Prasyarat — jangan memakai runtime lama

1. Buat **server uji/salinan backup**, bukan langsung menimpa server produksi. Backup world, seluruh plugins, konfigurasi, dan data pemain. World yang sudah di-upgrade jangan dibuka ulang dengan server lama; rollback memakai backup utuh.
2. Pasang build Paper **26.3** dan Java yang diwajibkan build tersebut (Paper modern memakai toolchain Java 25; jangan mengikuti instruksi Java 17 dari paket lama 1.20.1).
3. Pasang **build ItemsAdder resmi yang secara eksplisit mendukung 26.3**, beserta dependency yang diwajibkan **build tersebut**. **ItemsAdder 3.5.1 tidak cocok**. Tidak cukup sekadar memilih sembarang “4.x terbaru”.
4. Issue upstream tentang 26.3 masih mencakup build beta/masalah runtime. Paket ini **bukan sertifikasi bahwa setiap versi 5.x atau beta stabil**. Periksa catatan rilis vendor; JAR berlisensi tidak dibundel atau diunduh oleh migrator.
5. Upgrade plugin lain yang membaca item/model (ModelEngine, MythicMobs, kosmetik, dan sebagainya) agar mendukung server baru. Konfigurasi/JAR plugin tersebut tidak ada dalam arsip sumber ini.

Referensi versi dan dokumentasi tersimpan di `sources-26.3.json` dalam paket, serta `profiles/java-26.3/sources.json` di repository.

## Pasang

1. Nyalakan server uji dengan runtime baru terlebih dahulu agar ItemsAdder membuat **config default versi barunya**, lalu stop server.
2. Ekstrak paket di lokasi sementara. Ganti **hanya `plugins/ItemsAdder/contents/`** dengan `ItemsAdder/contents/` dari paket. Jangan merge di atas sumber lama yang masih berisi YAML/resource duplikat; backup folder lama di luar folder plugin.
3. Paket **sengaja tidak membawa `ItemsAdder/config.yml`, storage, cache pemain/blok, atau output pack lama**. Jangan menghapus `storage/` server. Biarkan plugin melakukan migrasi data sesuai petunjuk vendornya.
4. Jangan salin `migration-backup/` ke dalam `plugins/ItemsAdder/`. Itu hanya arsip salinan legacy untuk diperiksa, bukan konten aktif.
5. Atur hosting pada **config baru**. Build 5.x memakai skema `pack_hosting` yang berbeda dari `resource-pack.hosting` 3.5.1. Ikuti key yang dibuat oleh JAR yang dipasang; jangan mengganti config baru dengan backup 3.5.1.
6. Gunakan hanya satu pengirim pack. Atur merge ModelEngine dari sumber **versi barunya** jika diperlukan. Sumber ModelEngine tidak disertakan di sini. Jika runtime menawarkan proteksi ZIP, matikan dulu supaya hasil build bisa diperiksa.
7. Start server, jalankan sebagai admin:

   ```text
   /iareload
   /iazip
   ```

   Tunggu seluruh proses selesai. Ambil `plugins/ItemsAdder/output/generated.zip` (atau path yang dicetak runtime).
8. Unggah **generated.zip yang baru** ke host. Jika memakai Dropbox, hasil `/iazip` tidak otomatis mengganti file Dropbox. Perbarui link di config baru bila URL berubah.
9. Reload konfigurasi/kirim pack ulang atau restart server uji, kemudian reconnect dengan **client Java 26.3**. Jika build beta mengalami exception hash setelah build pertama, itu masalah runtime plugin; gunakan perbaikan vendor, jangan mengubah format pack untuk menyamarkannya.

## Item lama dan plugin skill

Namespace dan ID `/iaget namespace:item` tetap, tetapi representasi grafis berubah dari angka CustomModelData ke komponen `minecraft:item_model`.

- Uji dengan item **baru** hasil `/iaget` pada server baru.
- Item lama di inventory/world tidak otomatis mendapatkan komponen baru hanya karena ZIP diganti. Gunakan prosedur pembaruan item resmi ItemsAdder atau berikan ulang item pada server uji; jangan menghapus inventory/storage secara global.
- Plugin skill yang membuat vanilla PAPER/COAL dengan angka CMD secara langsung perlu dipindah ke ID ItemsAdder atau diberi `item_model` yang tercatat di manifest. Mapping native menggunakan `custom_model_data.floats[0]` hanya untuk addon raw yang memang memiliki tabel override sendiri.
- Emissive/animasi armor melalui shader lama/OptiFine tidak dijanjikan oleh native equipment. Texture `_e` tetap tersedia, tetapi efek tersebut tergantung renderer/mod yang kompatibel. Layer armor statis utama tetap dipertahankan.

## Verifikasi, bukan sekadar nomor pack

Dari checkout repo, menggunakan Python environment yang sudah dipasang:

```bash
# Sumber hasil migrasi
.venv/bin/python tools/check_itemsadder.py source build/java-26.3/ItemsAdder \
  --minecraft 26.3 --report reports/source-validation-26.3.json

# Hasil /iazip aktual dari server baru
.venv/bin/python tools/check_itemsadder.py zip /path/ke/generated.zip \
  --minecraft 26.3 --report reports/generated-26.3.json

# File yang BENAR-BENAR didownload pemain harus identik dengan build baru
.venv/bin/python tools/check_itemsadder.py url 'URL_PACK_BARU' \
  --minecraft 26.3 --download build/downloaded-26.3.zip \
  --expected /path/ke/generated.zip --report reports/hosted-26.3.json
```

Di Windows pakai `.venv\Scripts\python.exe`. Validator 1.20.1 tetap default; **wajib pilih `--minecraft 26.3`** untuk hasil migrasi. Pemeriksa 26.3 membaca overlay aktif untuk 97.1 dan memeriksa struktur item modern. Pemeriksa bukan implementasi renderer atau seluruh schema ItemsAdder.

Checklist client:

- [ ] Java 26.3 vanilla, tanpa mod/shader/resource pack lain untuk baseline.
- [ ] `generated.zip` yang sama berhasil dipasang lokal melalui Resource Packs dan reload `F3+T`.
- [ ] File host identik dengan build baru; reconnect mengunduh dan menerapkan pack baru.
- [ ] Uji Surthar/Paladin, 3 tahap bow, shield blocking, fishing cast, dye kosmetik, dan 4 set armor.
- [ ] Log client tidak memuat kegagalan resource reload, shader, atau atlas.

## Masalah sumber yang upgrade versi tidak bisa menyelesaikan sendiri

Arsip asal kekurangan banyak model icon skill dan texture icon armor; sebagian model lain merujuk texture yang juga tidak ada. **Migrator tidak membuat placeholder untuk menyembunyikannya.** Definisi modern yang valid masih dapat menunjukkan missing texture jika artwork asli tidak lengkap. Lihat laporan lengkap.

Texture besar masih dapat membebani atlas/GPU. Kompresi ZIP bukan solusi ukuran atlas. Core shader sudah diport secara struktural, tetapi harus dites di GPU Minecraft. Plugin dapat menambah shader/overlay sendiri saat `/iazip`; itulah sebabnya hasil build aktual tetap perlu diperiksa.

Jika gagal, kirim **generated.zip dari server 26.3**, **log `/iazip`**, versi ItemsAdder yang dipasang, dan **`.minecraft/logs/latest.log` client 26.3** setelah mencoba. Jangan hanya mengirim pesan “URL is valid”.

## Reproduksi build (repository)

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
# Diperlukan jika menjalankan seluruh suite repo yang kini mencakup automation:
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r requirements-automation.txt
.venv/bin/python tools/migrate_26_3.py \
  --source ItemsAdder \
  --output build/java-26.3 \
  --archive deliverables/ItemsAdder-SERVER-FILES-26.3.zip
.venv/bin/python -m unittest discover -s tests -v
```

Output harus folder **baru**; migrator menolak menimpa folder yang sudah ada atau sumber. Untuk build berikutnya pilih `--output build/java-26.3-rebuild`. Aset referensi kecil dipin ke 26.3 sehingga migrasi tidak perlu internet. Sumber/paket 1.20.1 tetap tersedia dan tidak diubah oleh migrator.
