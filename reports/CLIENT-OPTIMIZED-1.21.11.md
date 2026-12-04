# Arsip OPTIMIZED v1 — client Java 1.21.11

> **DIGANTIKAN OLEH [OPTIMIZED v2](CLIENT-OPTIMIZED-V2-1.21.11.md).** Log client setelah verifikasi ini membuktikan konflik atlas: sprite blok dipilih dari atlas item, sehingga 35 root blok ditolak dan 2 item gagal bake. Checker v1 hanya membuktikan preservasi/binding per atlas, bukan aturan pemilihan atlas runtime. Penambahan duplikat particle spawner di v1 juga keliru: particle dapat memakai atlas item terpisah dari quad blok. **Jangan gunakan panduan v1 ini sebagai rekomendasi pack terbaru.** Receipt/hash di bawah adalah catatan historis, tidak diubah agar bug dan reproduksinya tetap dapat ditelusuri.

> **[Verifikasi ulang terhadap file yang dibagikan di GitHub](CLIENT-OPTIMIZED-RECHECK-1.21.11.md):** body ZIP diunduh kembali dan cocok, 360 tes dijalankan ulang, build dari recovery identik, seluruh PNG didekode dan pendaftaran atlas diperiksa dengan implementasi terpisah. **ZIP tidak direvisi.** Hasil runtime Minecraft/GPU tetap belum teruji.

## Arsip file v1: satu ZIP lengkap, bukan rekomendasi terbaru

**[Unduh `ItemsAdder-CLIENT-OPTIMIZED-1.21.11.zip`](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/85951aea414608e906246fc6d4d38f79c0c5131c/deliverables/ItemsAdder-CLIENT-OPTIMIZED-1.21.11.zip)**

- **20.428.650 byte / 5.661 entri**, resource format **75.0**, untuk **Minecraft Java 1.21.11**.
- Label: **ATLAS OPTIMIZED + WORLD FIX**.
- Sudah termasuk recovery, fallback item yang sebelumnya dipilih, dan perbaikan blockstate WORLDFIX. **Cukup aktifkan pack ini; jangan ditumpuk dengan WORLDFIX/FALLBACK/RECOVERY lama.**
- **Seluruh 2.644 PNG, 2.252 file model, frame/timing animasi, UV, slash, particle, font, suara, shader dan ID tetap identik byte-for-byte dengan WORLDFIX.** Tidak ada downscale, crop, pengurangan frame, penyederhanaan mesh, penghapusan artwork atau efek.
- Hanya **`assets/minecraft/atlases/blocks.json` dan deskripsi `pack.mcmeta`** yang berubah; **5.659 payload member lainnya tetap sama**, tidak ada nama member yang ditambah/dihapus.
- **360 tes lulus; build ulang independen identik.** Tidak ada uji Minecraft/GPU, pengukuran waktu reload/VRAM/FPS atau deployment server/hosting oleh agent.

Ini optimasi terhadap pendaftaran yang berlebihan, **bukan pack “lite” dan bukan jaminan freeze sudah hilang pada semua hardware**. Migrasi server + client 26.3 tetap terpisah.

## Perubahan terukur pada file

| Metrik statis, hanya kontribusi PNG pack | WORLDFIX | OPTIMIZED |
|---|---:|---:|
| PNG unik yang terdaftar pada atlas blok **dan** item | 1.369 | **1** |
| Registrasi sprite pack dalam atlas blok | 1.547 | **179** |
| Luas frame pack dalam atlas blok | 100.516.686 piksel | **15.689.216 piksel** |
| Registrasi sprite pack dalam atlas item | 1.467 | **1.467, tidak berubah** |
| Luas frame pack dalam atlas item | 85.544.158 piksel | **85.544.158 piksel, tidak berubah** |
| Luas frame pack, kedua atlas digabung menurut registrasi | 186.060.844 piksel | **101.233.374 piksel** |
| Registrasi sprite animasi yang mempunyai >1 frame terjadwal | 259 | **142** |
| PNG dalam ZIP | 2.644 | **2.644, semua bytes sama** |
| File model JSON | 2.252 | **2.252, semua bytes sama** |

**Kontribusi luas frame atlas blok turun 84,39%; gabungan kedua atlas turun 45,59%.** Penurunan jumlah *registrasi* animasi bukan pengurangan animasi: **142 PNG animasi unik yang masuk atlas tetap ada**, seluruh 182 metadata animasi dalam inventaris tetap sama. Animasi yang sebelumnya didaftarkan dua kali tidak lagi harus mempunyai registrasi blok tambahan jika tidak dibutuhkan.

Perhitungan RGBA8 dari luas frame kedua atlas adalah sekitar **709,77 → 386,17 MiB**, sebelum piksel vanilla, lubang packing, mipmap dan overhead driver. Akuntansi seluruh sheet per registrasi turun **1.069,22 → 568,52 MiB**, tetapi **bukan peak RAM yang diukur**. Perhitungan jadwal upload frame pada 20 tick/detik turun sekitar 49,36%, juga **bukan pengukuran bandwidth GPU/FPS**.

**Jangan membaca angka 45,59% sebagai “loading pasti 45,59% lebih cepat” atau “FPS naik 45,59%”.** Atlas item masih besar; CPU, GPU/VRAM, heap/native memory, driver, mip level dan shader dapat tetap menjadi hambatan. Ukuran ZIP hanya turun **808 byte**, karena gambar dan model sengaja tidak dikurangi. Penghematan yang ditargetkan adalah pekerjaan saat pemuatan dan penggunaan atlas, bukan ukuran unduhan.

## Apa tepatnya yang dioptimalkan?

1. **1.369 registrasi pack-backed yang identik di atlas item dilepas dari atlas blok**, setelah memastikan tidak dibutuhkan oleh konsumen blok/special-base yang diperiksa. PNG-nya, ID sprite di atlas item, metadata animasi dan semua model tetap ada.
2. Source `directory: entity` lama diganti dengan daftar **single yang eksplisit** untuk registrasi yang tetap harus dipertahankan. Ini mencegah source directory mendaftarkan ulang duplikasi yang baru dilepas. Aliases, resource fisik dan metadata PNG tetap sama.
3. **Semua 1.120 sprite dalam definisi atlas blok vanilla dipertahankan**, termasuk yang dipakai renderer hardcoded, bukan hanya yang ditemukan dalam graph model.
4. **Semua registrasi vanilla-only serta 178 registrasi PNG pack yang hanya ada di atlas blok dipertahankan**, meskipun belum ditemukan konsumen aktifnya. Contohnya `modelengine:entity/pasted` dan `modelengine:entity/ps_ec_soul_demonic_vfx_1_e` tidak dihapus. Tidak menganggap varian `_e`, shader, atau texture yang tidak dijangkau graph item sebagai aman dibuang.
5. Audit lebih luas menemukan `minecraft:block/spawner` meminta sprite particle **`minecraft:item/empty`** yang belum didaftarkan di atlas blok lama. **Satu registrasi kecil ini ditambahkan memakai PNG 16×16 yang memang sudah ada**, tanpa mengubah PNG atau model spawner. Inilah satu PNG yang masih sengaja terdaftar pada kedua atlas setelah optimasi. Tidak mengganti partikel dengan artwork lain.

Dengan demikian, **1.369 registrasi lama dilepas dan satu registrasi dependensi ditambahkan**; bukan 1.369 file tekstur dihapus. Tidak ada perubahan pada `items.json`, file blockstate, model, animasi atau sumber server.

Daftar lengkap setiap registrasi yang dilepas, binding item yang tetap sama, dan SHA-256 PNG-nya ada dalam [CSV perubahan atlas](optimized-v1/ItemsAdder-CLIENT-OPTIMIZED-1.21.11.zip.atlas-changes.csv).

## Pemeriksaan dependensi, bukan sekadar menebak berdasarkan folder

Referensi tambahan bersifat offline dan dipin ke **assets 1.21.11 `c5b876288e0df01b5cd5798434b066ab97eff88c`**. [Bundle referensi](../profiles/client-1.21.11/atlas-reference/README.md) menyimpan 6.465 body JSON vanilla, setiap body diverifikasi dengan Git blob/SHA-256 dan keanggotaannya cocok dengan index aset lengkap yang sudah dipakai sebelumnya.

Optimizer menelusuri:

- **1.168 definisi blockstate** gabungan vanilla + override pack;
- **2.136 root model** dari seluruh variant, alternatif weighted dan multipart—tidak hanya pilihan pertama atau enam keluarga sebelumnya;
- **2.307 model** dalam rantai parent blok, mempertahankan seluruh literal texture declaration/face, bahkan deklarasi parent yang mungkin dioverride child;
- **17 base model** dari renderer special yang ditinjau: player head, skeleton head dan shield;
- seluruh registry atlas blok vanilla serta semua registrasi block-only/vanilla-only.

Sprite hanya bisa dilepas jika **ID sprite dan resource PNG fisiknya sama persis** di atlas item, PNG berasal dari pack, dan tidak masuk daftar yang dilindungi. Memiliki PNG yang sama dengan **nama sprite berbeda tidak cukup**. Source generated/palette tidak ditebak sebagai single.

### Temuan baseline yang tetap dinyatakan terbuka

Checker dependensi generik terhadap seluruh root menghasilkan **21 temuan sebelum / 20 sesudah**. Satu yang diperbaiki adalah particle spawner tadi. Dua puluh sisanya adalah hasil checker terhadap kasus vanilla seperti builtin `missingno`, marker barrier/light/structure-void dan referensi face heavy-core. Semua definisi dan binding yang sudah ada untuk kasus tersebut dipertahankan.

Ini **bukan klaim 20 bug rendering baru**, dan juga **bukan klaim seluruh renderer vanilla sudah disertifikasi**. Checker generik tidak sepenuhnya memodelkan semua kasus builtin/special. Bukti yang ditegakkan adalah **tidak ada temuan dependensi baru atau konsumen blok yang kehilangan binding lama**; daftar sebelum/sesudah tetap ditulis dalam receipt.

Audit khusus enam keluarga WORLDFIX tetap memeriksa **1.918 kombinasi state: 0 tidak terpetakan, 0 ambigu, 0 masalah dependensi dalam cakupan tersebut**. Audit item tetap **2.316 rentang CMD / 0 rentang bermasalah**. **44 temuan inventaris model lama tetap dilaporkan FAIL** di luar graph item yang diaudit, tidak dihapus agar laporan tampak bersih.

**Batasan lama tetap berlaku:** 161 substitusi fallback sebelumnya, termasuk tampilan COAL vanilla, tetap seperti yang sudah dipilih pemilik; optimasi ini tidak mengembalikan artwork yang tidak tersedia. Shader armor/emote lama tidak diport ulang dan fungsi skill/particle live belum diuji. Preservasi di sini berarti tidak ada pengurangan baru dibanding WORLDFIX, bukan pemulihan semua fitur yang sebelumnya sudah bermasalah.

## Cara uji pada tahap v1 — historis, gunakan panduan v2 di atas

1. Gunakan **client vanilla Java 1.21.11** terlebih dahulu, tanpa pack tambahan/mod/shader yang dapat menimpa pengujian.
2. Masukkan **ZIP OPTIMIZED utuh** ke folder `resourcepacks`, **jangan diekstrak**.
3. Nonaktifkan **WORLDFIX, FALLBACK dan RECOVERY** lama. Aktifkan hanya **ATLAS OPTIMIZED + WORLD FIX**.
4. Biarkan reload pertama selesai; **jangan menekan F3+T berulang kali saat masih loading**. Catat kira-kira berapa lama loading dan apakah masih freeze. Bila perlu reload manual, lakukan sekali setelah client siap.
5. Uji singleplayer untuk loading/blok biasa. Setelah itu uji lokasi server yang sebelumnya ungu-hitam serta item/efek yang memang tersedia: slash, model 3D, animasi, particle, font, suara, bow/shield/fishing state. Skill berbasis plugin tidak bisa diuji sepenuhnya di singleplayer.

**Jangan biarkan pack server lama menimpa tes lokal.** Bila server tidak mewajibkan pack, *Server Resource Packs: Disabled* bisa dipakai sementara untuk tes lokal. Bila pack wajib, gunakan lingkungan tes/maintenance; jangan melemahkan aturan server publik.

Jika masih freeze, kirim `logs/latest.log` **client** dari sesi ini, GPU/VRAM, RAM total dan alokasi Minecraft, tahap freeze dan durasinya. Baris atlas `blocks.png`/`items.png`, dimensi/mip, alokasi texture/OpenGL, shader serta OOM membantu membedakan masalahnya. Jangan menyimpulkan tidak ada masalah memori hanya karena log tidak menulis OOM.

**Tidak perlu menghapus world/chunk, storage atau item pemain. Tidak perlu menjalankan `iazip`.**

## Hosting dan rollback

Belum ada perubahan live. Setelah tampilan dan loading diterima, gunakan **bytes ZIP OPTIMIZED yang sama** untuk hosting, lalu URL/hash runtime sesuai versi plugin. Cadangkan URL/config/pack lama terlebih dahulu. Untuk menguji delivery sebenarnya, nonaktifkan pack lokal, aktifkan resource pack server dan reconnect. Uji lokal tidak membuktikan unduhan hosting.

**Build dahulu, patch terakhir. Jangan menjalankan `iazip` sesudahnya lalu meng-host output yang belum dipatch.** Builder optimasi sengaja menolak hash input yang tidak sama dengan WORLDFIX yang telah ditinjau; pack baru dari generator perlu diaudit ulang, tidak otomatis dianggap aman.

**WORLDFIX lama tetap bisa diunduh untuk rollback:**
[unduh WORLDFIX v1 dari commit `c05ad9152`](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/c05ad9152babea4582bd416c82b5cfb88adebebe/deliverables/ItemsAdder-CLIENT-WORLDFIX-1.21.11.zip).

Untuk menghindari menumpuk duplikat ZIP 20 MB, versi v1 tidak disimpan lagi dalam tree terbaru. Byte-nya tetap di Git pada commit tersebut; [receipt dan checksumnya](worldfix-v1/) dipindahkan **tanpa perubahan**. Tes membangun ulang fallback → WORLDFIX offline dari recovery dan mengharuskan SHA-256 v1 tetap **`5306baf8fdbf0c83650f695883de6f8e0d1f5a2bc2ded11d8fa9b9ef6570c6b4`**. Recovery dan kedua ZIP server tidak berubah.

Rollback cukup nonaktifkan OPTIMIZED lalu pilih WORLDFIX v1 atau kembalikan URL lama yang dicadangkan—**bukan menghapus world**.

## Hash dan bukti build

```text
File:   ItemsAdder-CLIENT-OPTIMIZED-1.21.11.zip
Bytes:  20428650
SHA-256 f9f95aa3781f747352e5ce9dec478b53af4108e8d41497317ab64167a49c2744
SHA-1   4b8ec692c3baa9423f04b0932f864ca0e3f93613
```

- [Receipt perubahan, bukti seluruh konsumen blok dan metrik sebelum/sesudah](optimized-v1/ItemsAdder-CLIENT-OPTIMIZED-1.21.11.zip.report.json).
- [Audit item, tetap terpisah dari dunia/performa](optimized-v1/ItemsAdder-CLIENT-OPTIMIZED-1.21.11.zip.items-audit.json).
- [Inventaris performa hasil, bukan benchmark Minecraft](optimized-v1/ItemsAdder-CLIENT-OPTIMIZED-1.21.11.zip.performance.json).
- [Verifikasi preservasi, CRC, tes dan reproduksi](client-optimized-verification-1.21.11.json).

**360 tes lulus dalam 130,306 detik**, termasuk **41 tes optimasi baru**. Meliputi seluruh cabang root/parent, pemisahan atlas, pemeliharaan block-only/vanilla-only, penolakan loader/special renderer yang tidak ditinjau, hashes referensi, input/output yang tidak boleh ditimpa, cleanup publikasi yang gagal, seluruh bytes aset dan build ulang identik. Tes ini tidak menjalankan Minecraft atau mengukur FPS.

## Reproduksi offline v1 untuk regresi/forensik

Hasil rangkaian ini masih mengandung bug atlas yang dicatat di atas. Untuk output pemakaian, lanjutkan dengan `fix_atlas_ownership_1_21_11.py` sesuai panduan v2.

Dengan dependency development/automation untuk suite tes sudah terpasang, gunakan **direktori output baru**:

```bash
.venv/bin/python tools/fallback_client_1_21_11.py \
  deliverables/ItemsAdder-CLIENT-RECOVERY-1.21.11.zip \
  --output build/repro-optimized/fallback-v1.zip --accept-vanilla-fallback

.venv/bin/python tools/fix_world_blocks_1_21_11.py \
  build/repro-optimized/fallback-v1.zip \
  --output build/repro-optimized/ItemsAdder-CLIENT-WORLDFIX-1.21.11.zip

.venv/bin/python tools/optimize_atlases_1_21_11.py \
  build/repro-optimized/ItemsAdder-CLIENT-WORLDFIX-1.21.11.zip \
  --output build/repro-optimized/ItemsAdder-CLIENT-OPTIMIZED-1.21.11.zip

.venv/bin/python -m unittest discover -s tests -v
```

Tool menolak input selain WORLDFIX yang hash-nya telah ditinjau, input yang sudah dioptimalkan, serta output ZIP/sidecar yang sudah ada. Tidak membutuhkan akses panel/Secrets, network atau Git history untuk build ulang dari recovery yang tetap disimpan.
