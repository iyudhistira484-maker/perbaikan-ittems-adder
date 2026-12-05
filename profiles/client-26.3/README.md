# Profil client Java 26.3 — TEST5 dan rekonstruksi baseline sebelumnya

## Terbaru: TEST5 — armor di badan dan audit ikon

**[ZIP, bukti, batasan dan cara tes](../../reports/CLIENT-ARMOR-FIX.md)** · [Build offline kedua versi dan compiler](../client-armor-repair/README.md).

Penghubung berbasis dye memulihkan jalur texture badan **Null, Darkness, Dracula, Starlight**. Delapan ikon asli Null/Darkness tetap; **delapan PNG ikon Dracula/Starlight hilang dan masih vanilla**. Hanya label pack lama berubah, 9 resource ditambahkan; semua PNG/model/UV/animasi/CMD dan perbaikan lama utuh.

```sh
.venv/bin/python tools/repair_client_armor.py build --version 26.3 \
  --output build/client-test5-rebuilt/ItemsAdder-CLIENT-TEST5-26.3.zip
.venv/bin/python tools/repair_client_armor.py audit --version 26.3 \
  build/client-test5-rebuilt/ItemsAdder-CLIENT-TEST5-26.3.zip
```

Tanpa `--input`, TEST4 direkonstruksi offline dari v2. **639 tes lulus**, termasuk 55 regresi baru. Shader aktual juga dikompilasi/link untuk varian target termasuk glint/OIT; tidak ada uji Minecraft/GPU. Mask outline tetap baseline vanilla, emissive mod/emote dan ikon hilang belum dipulihkan. TEST5 **menggantikan**, bukan ditumpuk di atas TEST4. Tidak ada perubahan server/panel/hosting/world.

## TEST4 — baseline Doombringer Ultimate dan Avarice Evolution

**[ZIP, bukti, keputusan Evo2 dan cara tes](../../reports/CLIENT-WEAPON-FIX.md)** · [Build offline kedua versi](../client-skill-repairs/README.md).

Dua model diperbaiki sebelum mapping DIAMOND_AXE/DIAMOND_HOE CMD 2 dipulihkan. Hanya 26 binding face, dua UV cap scythe, dua leaf dan label pack berubah; seluruh PNG/geometry/animasi tetap. **Avarice Evolution 2 CMD 3 tetap hoe sesuai pilihan pemilik karena modelnya tidak ada.** TEST4 mencakup seluruh pemulihan portal TEST3 dan workaround bake TEST2.

```sh
.venv/bin/python tools/restore_axe_hoe_models.py build --version 26.3 \
  --output build/client-test4-rebuilt/ItemsAdder-CLIENT-TEST4-26.3.zip
.venv/bin/python tools/restore_axe_hoe_models.py audit --version 26.3 \
  build/client-test4-rebuilt/ItemsAdder-CLIENT-TEST4-26.3.zip
```

Baseline TEST3 direkonstruksi offline dari v2 jika `--input` tidak diberikan. **584 tes lulus**, termasuk 34 regresi baru, tetapi uji visual/cast setelah perbaikan belum ada. TEST4 **menggantikan** TEST3, bukan ditumpuk. Shader legacy dan warning lama tetap terbuka; tidak ada perubahan server/panel/hosting/world.

## TEST3 — baseline pemulihan portal Envy Evolution

**[ZIP, diagnosis dan cara tes TEST3](../../reports/CLIENT-ENVY-PORTAL-FIX.md)** · **[Builder/referensi pemulihan portal kedua versi](../client-skill-repairs/README.md)**.

Tujuh leaf PAPER CMD 61011–61071 (langkah 10) masih memakai kertas vanilla pada TEST2. Model/PNG asli lengkap; fallback historis salah menilai `#missing` pada face nol-luas yang dilewati renderer. TEST3 mengembalikan tujuh mapping asli, tanpa mengubah model, PNG, UV, atlas, animasi atau workaround bake TEST2. Label pack membedakan hasil baru. **550 tes keseluruhan lulus, termasuk 35 regresi portal baru.**

```sh
.venv/bin/python tools/restore_envy_portals.py build --version 26.3 \
  --output build/client-test3-rebuilt/ItemsAdder-CLIENT-TEST3-26.3.zip
.venv/bin/python tools/restore_envy_portals.py audit --version 26.3 \
  build/client-test3-rebuilt/ItemsAdder-CLIENT-TEST3-26.3.zip
```

Tanpa input, TEST2 direkonstruksi offline dari v2 terlebih dahulu. Jika tersedia, `--input` hanya menerima ZIP TEST2 persis. **TEST3 menggantikan TEST2, bukan ditumpuk.** Log TEST2 pemilik berikutnya tidak memuat exception bake TEST1, tetapi masih melaporkan skill seperti kertas. Uji visual setelah pemulihan portal belum ada; shader legacy dan warning lain masih terbuka.

## TEST 2 — baseline perbaikan kegagalan bake item

**[ZIP dan panduan TEST 2](../../reports/CLIENT-TEST2-26.3.md)** · [Receipt](../../deliverables/ItemsAdder-CLIENT-TEST2-26.3.zip.report.json).

Log pemilik menunjukkan exception pembacaan transparansi di luar PNG pada TEST 1. Auditor berlapis baru mereproduksi kedua error dan menguji semua root geometri efektif, bukan hanya dependensi atlas. Patch hanya menambahkan tiga alias material `force_translucent` dan mengganti rujukan **10 sisi di 3 model**, ditambah label pack. PNG, numeric UV, geometri, animasi dan CMD tetap utuh. **Klasifikasi translucent berubah; original UV luar sprite tetap berisiko pada tepi gambar dan wajib tes visual.** Tidak ada klaim penerimaan runtime atau penyelesaian shader armor/emote.

Build **TEST 2 lengkap** langsung dari file/referensi repo, tanpa jaringan/server/Git history setelah dependency terpasang:

```sh
.venv/bin/python tools/client_bake_fix_26_3.py build \
  --output build/client-test2-rebuilt/ItemsAdder-CLIENT-TEST2-26.3.zip
.venv/bin/python tools/client_bake_fix_26_3.py audit \
  build/client-test2-rebuilt/ItemsAdder-CLIENT-TEST2-26.3.zip
.venv/bin/python -m unittest discover -s tests -p 'test_client_bake_fix_26_3.py'
```

Tanpa `--input`, builder merekonstruksi TEST 1 sementara dari v2, memverifikasi checksum, kemudian mempatch salinan. Jika TEST 1 tersedia, `--input path/to/ItemsAdder-CLIENT-TEST1-26.3.zip` diterima hanya dengan SHA-256 tepat. Gunakan output baru; existing ZIP/sidecar dan symlink input ditolak.

TEST 2: **20.433.791 byte / 5.669 file**, SHA-256 `03ddda7f5bad975a9baa2e726f9146018d4125a6c2698eaffa7e92bb33fe2779`, SHA-1 `88b9cffcef96e1a652f8081381bcb20e803bf747`. **48 regresi baru** mencakup kedua error log, pemicu hiu tambahan, pemilihan 10 sisi, opaque shortcut, animasi/float32, preservasi dan output safety.

Referensi tambahan `reference/bake-sources.json.gz` berisi **8 source body** yang diverifikasi terhadap commit runtime yang sama. `reference/bake-rules.json` mengunci hash, aturan dan fixture log yang sudah disanitasi. Bundle 27 source lama tidak diubah. Auditor baru mencakup 6.077 root geometri / 91.045 sisi; TEST 1 gagal, TEST 2 lolos dengan **30 UV luar sprite tetap dilaporkan**. Audit lama di `client_pack_26_3.py` tetap atlas/world-only dan tidak cukup untuk menerima pack.

ZIP TEST 2 disimpan pada [commit immutable `31bda46`](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/31bda461d76e74ccb095feae4b5279fb6e806fee/deliverables/ItemsAdder-CLIENT-TEST2-26.3.zip); [descriptor unduhan](../../deliverables/ItemsAdder-CLIENT-TEST2-26.3.zip.download.json) dan sidecar tetap ada di checkout. Binary baru tidak diduplikasi 20 MB lagi di tree; builder di atas tetap bisa merekonstruksinya offline dari v2. Bytes unduhan GitHub terautentikasi sudah dibandingkan dengan ZIP yang disajikan, bukan bukti anonymous hosting atau delivery Minecraft.

## TEST 1 historis — untuk regresi/rekonstruksi, bukan hasil yang disarankan

**[ZIP dan diagnosis TEST 1](../../reports/CLIENT-TEST1-26.3.md)** · [Receipt historis](../../deliverables/ItemsAdder-CLIENT-TEST1-26.3.zip.report.json).

Ini **pack client mandiri**, sesuai klarifikasi pemilik: “buat pack kaya tadi, tapi versi 26.3 dulu”. Tidak memerlukan server 26.3/generator baru untuk dibangun. Profil `java-26.3` yang lama adalah migrasi **sumber server** dengan named `item_model`, bukan input build ini. Jangan mencampur kedua mapping.

ZIP lengkap disimpan pada [commit rilis immutable `5148cf1`](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/5148cf11003244e6e9b93a23f5e02f9e7531f5ba/deliverables/ItemsAdder-CLIENT-TEST1-26.3.zip). [Descriptor unduhan](../../deliverables/ItemsAdder-CLIENT-TEST1-26.3.zip.download.json) dan seluruh sidecar tetap ada di tree ini. Binary 20 MB tidak diduplikasi lagi di checkout agar tetap dalam batas penyimpanan; ZIP v2 asli tetap tersedia dan build ulang di bawah tidak memerlukan Git history/jaringan.

## Build ulang offline

Dari root repo, gunakan Python 3.11+ dan dependensi di `requirements-dev.txt`:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python tools/client_pack_26_3.py build \
  --output build/client-test1-rebuilt/ItemsAdder-CLIENT-TEST1-26.3.zip
.venv/bin/python tools/client_pack_26_3.py audit \
  build/client-test1-rebuilt/ItemsAdder-CLIENT-TEST1-26.3.zip
```

Setelah dependensi tersedia, **build tidak menggunakan jaringan**, panel, Secrets, `iazip`, JAR berlisensi atau folder sementara dari sesi sebelumnya. ZIP v2 dan seluruh referensi ada di tree repo. Output dan sidecar harus **baru**; file yang sudah ada tidak ditimpa. `build/` hanya untuk output rekonstruksi, bukan satu-satunya salinan referensi.

Input terkunci pada `deliverables/ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip`, SHA-256 `bfc13e1843f22e7f48fcdfdc6c021307d806043b3e6fdbfc46781094892951fe`.

Output TEST 1:

- 20.433.137 byte / 5.669 file.
- SHA-256 `4c1851d5d273f65b16698e2cc0b7a2c6195c5faca7e521472af49044bf18dc70`.
- SHA-1 `bab2b95d9986128d00e9bb69029955063b9ab1a7`.
- Preservasi 5.656 payload asli; 5 file asli diubah dan 8 gambar vanilla lama ditambahkan. Tidak ada penghapusan.
- Header ZIP lama dipertahankan; file baru mempunyai waktu tetap dan kompresi DEFLATE. Exact ZIP diuji dengan Python 3.11 / zlib yang dicatat di receipt verifikasi; implementasi kompresi lain dapat memerlukan pemeriksaan checksum ulang.

## Mengapa auditor terpisah?

`tools/client_pack_26_3.py` memakai **referensi target** untuk seluruh atlas, blockstate, item, parent models dan property domains. Hanya fungsi geometri/graph versi sebelumnya yang telah dibandingkan dengan source target yang digunakan ulang.

Perbedaan penting:

- 12 atlas target, bukan 15; palette IDs memakai `textures/palettes/`.
- Material model menerima bentuk `{sprite, force_translucent}`. Flag dicatat/diterima tanpa menganggapnya sebagai pemilihan atlas. JSON asli tidak dinormalisasi dalam ZIP.
- Lookup normal tetap **items dahulu, lalu blocks**, tetapi `minecraft:missingno` eksplisit kini langsung memakai fallback **blocks**, berbeda dari pemeriksaan 1.21.11.
- Block quad harus memakai atlas blocks; setiap leaf cuboid item harus homogen. Particle dan special-renderer internals terpisah.
- Domain note block sekarang 27 instrumen; seluruh enam keluarga override mencakup **2.118** state, bukan 1.918 state versi lama.
- Basis transformasi special head/shield diambil dari item definitions vanilla target. Base custom player-head tetap memakai geometry renderer `minecraft:player_head`; display/mesh file asli tidak ditulis ulang. Custom **regular** item meshes tidak diputar/diubah.

## Isi referensi yang dipin

Identitas, jumlah, Git blob, ukuran dan SHA-256 berada di [`reference/sources.json`](reference/sources.json).

- `vanilla-consumers.json.gz`: referensi target **7.318 body JSON** dari asset commit `79962f2b091fb6213b425b277a8725d737f3def8`; mencakup semua file dalam tujuh folder yang dinyatakan. Untuk menghindari duplikasi, file ini menyimpan 1.235 body baru/berubah dan daftar 6.083 body yang **terbukti byte-identik pada tree target** lalu dibaca dari bundle 1.21.11 yang sudah ada. Hash bundle lama dan peta Git blob target dikunci. Ini deduplikasi penyimpanan, **bukan asumsi aturan renderer lama masih benar**. Tidak membawa ribuan PNG vanilla ke pack.
- `runtime-sources.json.gz`: 27 body source terverifikasi Git blob dari mirror `0khs/minecraft_source_26.3` commit `74720c2890f22942b72d7d84958eff1b3f72b95b`. **Mirror pihak ketiga, bukan client resmi yang dieksekusi**; digunakan sebagai bukti aturan terbatas, tidak untuk klaim runtime.
- Index aset lengkap dipakai bersama dari `profiles/java-26.3/reference/vanilla-file-index.json`, dengan checksum terkunci.
- `atlas-transitions.json`: 72 pemindahan ke PNG byte-identik dan 8 gambar rabbit vanilla lama tanpa padanan identik. Seluruh ID sprite tetap dipertahankan.
- `legacy-compat/`: delapan PNG tersebut, Git-blob/SHA-256 terverifikasi, untuk build tanpa jaringan. Tidak ada PNG custom yang di-resample/crop.
- `block-properties.json`: subset enam domain blockstate dari summary commit `d96c75fec200c4580dd75e033a76341521165461`; `version.json` mengunci 97.1.

## Tes dan batas klaim

```sh
.venv/bin/python -m unittest discover -s tests -p 'test_client_pack_26_3.py' -v
# Untuk seluruh suite, dependency tes automation lama juga diperlukan.
# Instal dependency saja TIDAK mengaktifkan panel/workflow:
.venv/bin/pip install --only-binary=:all: --require-hashes -r requirements-automation.txt
.venv/bin/python -m unittest discover -s tests
```

**48 regresi baru** mencakup perubahan material/missingno, palsu metadata-only, 80 sumber atlas lama, transformasi per leaf, unknown-loader rejection, preservasi semua aset, checksum, build ulang, output collision/tamper dan keselamatan input.

**Agent belum menjalankan Minecraft/GPU; pemilik mencoba TEST 1 / 26.3 dan log berikutnya membuktikan kegagalan bake transparansi.** Bagian di atas dan [panduan TEST 2](../../reports/CLIENT-TEST2-26.3.md) menjelaskan perbaikannya. Penerimaan runtime setelah patch belum tercapai; hasil atlas-only TEST 1 tidak cukup untuk menerima rendering.

Pada baseline TEST1–TEST4, enam shader armor/emote legacy tetap byte-identik tetapi tidak dipakai pipeline vanilla 26.3 yang diperiksa. TEST5 menambah penghubung armor yang dibatasi dan diverifikasi compiler, bukan rename shader legacy ke `core/entity`; emote/efek lain serta penerimaan runtime tetap terbuka. Ini belum terbukti sebagai penyebab ikon senjata ungu-hitam. Warning particle/sound/artwork lama tetap terbuka. Lihat [panduan utama](../../reports/CLIENT-TEST1-26.3.md) sebelum mencoba.

Tidak ada perubahan server, world, hosting atau request automation. Runtime/generator server baru baru dibutuhkan untuk integrasi/migrasi server berikutnya, **bukan untuk menghasilkan kandidat client ini**.
