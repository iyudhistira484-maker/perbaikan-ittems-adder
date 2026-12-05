# OPTIMIZED v2 — perbaikan konflik atlas world Java 1.21.11

**Pembaruan:** pemilik kemudian melaporkan skill Envious Whisper Evolution masih seperti kertas. Tujuh mapping portal v2 dipulihkan tanpa mengubah artwork dalam **[ENVYFIX 1.21.11](CLIENT-ENVY-PORTAL-FIX.md)**; gunakan hasil itu untuk uji terbaru. V2 di bawah tetap baseline historis dan input rekonstruksi. Pemasangan otomatis sudah dibatalkan pemilik, bukan masih menunggu setup panel.

**Pada rilis ini v2 menggantikan OPTIMIZED v1.** Log client yang dikirim pemilik membuktikan v1 masih menolak model blok meskipun loading terasa lebih ringan. Rekomendasi lama “tetap gunakan file yang sama” **sudah tidak berlaku**.

**[Unduh ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip](../deliverables/ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip)**

- Satu pack lengkap, **20.426.800 byte / 5.661 entri**, format resource **75.0**, khusus Java **1.21.11**.
- Label pilihan: **OPTIMIZED v2 - ATLAS OWNERSHIP FIX**.
- Sudah mencakup recovery, fallback yang disetujui, WORLDFIX, dan optimasi sebelumnya. **Tidak perlu menumpuk pack lama.**
- Perubahan hanya **`assets/minecraft/atlases/blocks.json`**, **`assets/minecraft/atlases/items.json`**, dan deskripsi **`pack.mcmeta`**.
- **5.658 payload lainnya identik** dengan OPTIMIZED v1: semua **2.644 PNG, 2.252 model JSON, 182 metadata animasi, 296 OGG**, font, shader dan graph item/CMD tidak berubah. Tidak ada downscale, crop, perubahan UV/mesh, frame/timing atau penghapusan efek.

**Status terbaru:** kegagalan v1 berhasil direproduksi oleh checker baru; konflik tersebut menjadi nol setelah patch. **Pemilik kemudian melaporkan “oke work” pada tes lokal v2.** Belum ada log v2 baru atau konfirmasi seluruh skill/sound/particle, dan ini bukan klaim semua artwork/fitur sempurna. [Persiapan pemasangan ItemsAdder](ITEMSADDER-INSTALL-PREFLIGHT.md) memakai folder terbaru di `main`; pemasangan live belum berjalan karena pemilik melaporkan panel lama down. Receipt build di bawah tetap mencatat batas pengujian saat dibuat, bukan ditulis ulang menjadi hasil client oleh agent.

## Penyebab yang sekarang terbukti

Log pemilik mencatat hanya vanilla + `file/ItemsAdder-CLIENT-OPTIMIZED-1.21.11 (1).zip` pada reload yang bermasalah. Pada **22:57:07–22:57:08**, sebelum koneksi server pertama **22:57:46**, muncul:

```text
Rejecting block model minecraft:block/mushroom_stem, since it contains sprites from outside of supported atlas: {minecraft:textures/atlas/items.png=[minecraft:block/mushroom_stem]}
Multiple atlases used in model, expected minecraft:textures/atlas/blocks.png, but also got minecraft:textures/atlas/items.png
```

Satu ID sprite didaftarkan di beberapa atlas. Untuk texture slot model biasa, **lookup 1.21.11 mencoba atlas item dahulu, lalu blok**. Keberadaan PNG dan registrasi di atlas blok saja tidak cukup: registrasi item dapat mengambil alih ID tersebut.

- **Model blok** ditolak jika ada quad yang memakai atlas selain blok.
- **Satu leaf model item** tidak boleh mencampur atlas pada quad-quadnya. Leaf berbeda dalam `composite` boleh memakai atlas berbeda.
- **Slot `particle` terpisah** dari aturan quad. Ia boleh mengambil sprite dari atlas blok atau item; tidak boleh disimpulkan setiap particle harus didaftarkan ulang ke blok.

Pemeriksaan lama, termasuk verifikasi independennya, menguji preservasi file dan keberadaan binding **per atlas**, tetapi melewatkan aturan pemilihan atlas dan pembatasan quad tersebut. **360 tes yang dulu lulus tidak menangkap bug ini.** Klaim integritas bytes tetap benar; simpulan bahwa itu cukup untuk menerima rendering tidak benar.

[Fixture kasus dari log pemilik](../tests/fixtures/client-atlas-runtime-1.21.11.json) hanya menyimpan bukti teknis yang relevan. Username, UUID, alamat server dan chat pribadi tidak dipublikasikan. [Provenance aturan runtime](../profiles/client-1.21.11/atlas-reference/runtime-rules.json) mencatat source mirror yang diperiksa dan dipin; ini pendukung log, **bukan hasil menjalankan atau mengautentikasi binary client Mojang**.

## Patch yang dilakukan

1. **9 pendaftaran sprite blok dilepas dari `items.json`**, dengan binding aslinya tetap tersedia dalam atlas blok: `brown_mushroom_block`, `red_mushroom_block`, `mushroom_stem`, `note_block`, `chorus_plant`, `dark_oak_planks`, `sea_lantern`, `soul_sand`, `spawner`.
2. **194 pendaftaran bawaan special-atlas dilepas dari `blocks.json`**. Sprite tetap berada di atlas canonical-nya: banner, shield, bed, chest, decorated pot, signs dan shulker boxes. Semua resource fisik tetap sama.
3. Registrasi tambahan **`minecraft:item/empty`** di atlas blok dibatalkan. Sprite tetap di atlas item, PNG dan model spawner tetap identik, serta layer transparan armor tetap memakai atlas item. Penambahan duplikat pada v1 berasal dari asumsi particle yang keliru; model spawner hanya memerlukan **quad**-nya di atlas blok.
4. Seluruh **1.369 pengurangan registrasi optimasi sebelumnya tetap berlaku**. Tidak ada aset yang dimasukkan ulang secara massal atau dikurangi kualitasnya.

Total **204 registrasi duplikat** dilepas, **bukan 204 file artwork**. Semua **5.639 ID sprite global dan dependensi PNG/palette-nya tetap tersedia**. Semua registrasi canonical dari **15 aturan atlas vanilla**, termasuk aturan directory yang mencakup file pack, dipertahankan. Semua 178 registrasi pack block-only yang dipertahankan v1 juga tetap ada.

## Hasil verifikasi baru

| Pemeriksaan statis berbasis aturan runtime | V1 | V2 |
|---|---:|---:|
| ID sprite dengan pemilik atlas ganda, seluruh 15 atlas | 204 | **0** |
| Root model blok dengan quad di atlas yang salah | 35 | **0** |
| Leaf model item dengan quad dari atlas campuran | 2 | **0** |
| Dependensi PNG/palette atlas yang tidak tersedia | 0 | **0** |
| Root aktif dengan texture/slot quad hilang | 0 | **0** |
| ID sprite global yang tetap tersedia | 5.639 | **5.639** |

Checker baru mereproduksi **seluruh 35 root model yang ditolak pada log**, termasuk keluarga jamur, dark oak dan bell. Dua kegagalan item juga cocok: **cartography table dan chorus flower**. Sesudah patch tidak lagi ada pelanggaran aturan tersebut dalam simulasi.

Cakupan: **1.168 definisi blockstate / 2.136 root model blok**, seluruh **1.505 definisi item efektif / 4.014 root model item biasa**, dan lookup parent/particle untuk **64 base special renderer**. Total **5.622 root unik / 5.810 body model**. Semua alternatif weighted, multipart, range, kondisi dan fallback dibaca; tidak hanya model pada screenshot.

- Graph pack **30 definisi / 2.316 rentang CMD** tetap byte-identical; tidak ada perubahan angka ID atau pemilihan item.
- Enam keluarga WORLDFIX: **1.918 kombinasi state**, tetap 0 tanpa pemetaan / ambigu / masalah dependensi dalam cakupannya.
- ZIP dibaca ulang untuk CRC dan seluruh payload. Semua **2.644 PNG didekode penuh**. Ada **183 file `.png.mcmeta`** yang dipertahankan: **182 metadata animasi** ditambah metadata glint legacy non-animasi.
- **419 tes lulus dalam 222,128 detik**, termasuk **59 tes regresi atlas v2**. Waktu ini adalah waktu suite Python, bukan waktu loading Minecraft. Pemeriksaan independen dan identitas output dicatat dalam [receipt verifikasi](client-atlas-ownership-verification-1.21.11.json).
- Build baru melalui CLI menghasilkan ZIP identik; seluruh tahap historis direkonstruksi offline dari recovery dengan hash yang dikunci, bukan bergantung pada cache/Git history.

Auditor: [`audit_atlas_ownership_1_21_11.py`](../tools/audit_atlas_ownership_1_21_11.py). **Auditor item-only lama bukan validator penerimaan v2**: texture model item boleh berasal dari atlas blok, asalkan seluruh quad leaf konsisten. Tidak boleh menambahkan ulang sprite blok ke atlas item hanya untuk membuat checker lama terlihat lulus.

## Peringatan lain tetap terbuka

- Checker mencatat **1.244 root dengan slot model `particle` yang tidak terselesaikan**, sama sebelum/sesudah patch. Ini bukan bukti seluruh slash/efeknya hilang, tetapi juga tidak boleh dianggap semua fungsi particle sudah sempurna. File model tidak diberi texture tebakan untuk membungkam warning.
- **10 rujukan file sound tidak ditemukan** pada log yang diberikan. Semua 296 OGG tetap dipertahankan; patch atlas tidak mengklaim memperbaiki suara tersebut.
- Dua warning **unused animation frame index 3** tetap bukan izin membuang frame atau mengubah timing.
- **44 temuan inventaris lama** tetap tercatat dalam receipt historis; artwork yang tidak tersedia, fallback COAL yang sudah disetujui, dan shader armor/emote lama tidak dipulihkan oleh patch ini.
- Error **Realms/skin/network** dan kick **GrimAC** terjadi pada jalur berbeda. Tidak ada update plugin, pengubahan anticheat/login, atau tindakan terhadap akun/server.
- Log v1 mencatat atlas **blocks 8192×4096×0** dan **items 16384×8192×0**. Ini ukuran yang benar-benar dilaporkan pada sesi **v1**, bukan ukuran v2 atau pengukuran keseluruhan RAM/VRAM. Atlas item tetap besar; tidak ada janji FPS/loading lebih cepat lagi.

## Langkah uji lokal v2 — referensi untuk regresi

Pemilik sudah melaporkan keberhasilan lokal; **tidak perlu mengulang tahapan ini hanya karena upload folder terbaru**. Pemasangan/delivery dari ItemsAdder mengikuti [preflight pemasangan](ITEMSADDER-INSTALL-PREFLIGHT.md) dan menunggu panel yang aktif.

1. Unduh ZIP **v2** di atas; simpan utuh di folder `resourcepacks`, **jangan diekstrak**.
2. Nonaktifkan **OPTIMIZED v1**, termasuk salinan bernama `(1)`, serta WORLDFIX/FALLBACK/RECOVERY. Pilih hanya **OPTIMIZED v2 - ATLAS OWNERSHIP FIX**.
3. Tetap gunakan Java **1.21.11** dan kondisi uji lokal yang sama: pack server dinonaktifkan sesuai konfirmasi pemilik, tanpa menumpuk pack lain. Tidak perlu mengganti launcher untuk membuktikan perbaikan atlas ini.
4. Tunggu reload sekali sampai selesai, jangan spam F3+T. Periksa lokasi jamur yang tadi ungu, dark oak, note block, chorus, sea lantern, soul sand dan spawner; cek juga item cartography table/chorus flower.
5. Kirim screenshot hasil dan `logs/latest.log` dari sesi **v2**. Baris `Reloading ResourceManager` harus menyebut file v2. Periksa apakah `Rejecting block model`, `Multiple atlases used in model`, dan `Duplicate sprite` masih muncul. Jika masih ada, jangan menutupi dengan pack tambahan; kirim lognya.

Singleplayer dapat dipakai jika anticheat mengganggu pengujian blok. Skill/plugin tetap perlu pengujian server yang terpisah. **Tidak perlu menghapus world, chunk, storage, cache unduhan server, atau menjalankan `iazip`.** Tidak ada perubahan server/hosting/otomasi oleh agent. Upgrade server + client **26.3 tetap tugas terpisah**, belum selesai oleh patch Java 1.21.11 ini.

## Hash dan artefak

```text
File:    ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip
Bytes:   20426800
SHA-256: bfc13e1843f22e7f48fcdfdc6c021307d806043b3e6fdbfc46781094892951fe
SHA-1:   2392388018eaf10f5b011989e28acac0bcaa8243
```

- [Receipt patch/preservasi](../deliverables/ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip.report.json)
- [Audit lengkap sebelum/sesudah, JSON gzip](../deliverables/ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip.atlas-audit.json.gz)
- [204 perubahan registrasi](../deliverables/ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip.atlas-changes.csv)
- [Verifikasi dan tes](client-atlas-ownership-verification-1.21.11.json)

**V1 disimpan untuk forensik/reproduksi, bukan direkomendasikan sebagai solusi world normal:** [ZIP immutable v1](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/85951aea414608e906246fc6d4d38f79c0c5131c/deliverables/ItemsAdder-CLIENT-OPTIMIZED-1.21.11.zip), [receipt v1 tanpa perubahan](optimized-v1/). ZIP 20 MB lama tidak diduplikasi lagi dalam tree terbaru. Tidak perlu mengubah world untuk mengganti pack lokal.

## Reproduksi offline

Gunakan direktori output **baru**; semua builder menolak menimpa file lama. Pasang dependency dari `requirements-dev.txt`, dan `requirements-automation.txt` untuk seluruh suite.

```bash
.venv/bin/python tools/fallback_client_1_21_11.py \
  deliverables/ItemsAdder-CLIENT-RECOVERY-1.21.11.zip \
  --output build/repro-v2/fallback.zip --accept-vanilla-fallback
.venv/bin/python tools/fix_world_blocks_1_21_11.py \
  build/repro-v2/fallback.zip --output build/repro-v2/worldfix.zip
.venv/bin/python tools/optimize_atlases_1_21_11.py \
  build/repro-v2/worldfix.zip --output build/repro-v2/optimized-v1.zip
# V1 di atas hanya tahap antara; jangan dipakai sebagai hasil akhir.
.venv/bin/python tools/fix_atlas_ownership_1_21_11.py \
  build/repro-v2/optimized-v1.zip --output build/repro-v2/optimized-v2.zip
.venv/bin/python tools/audit_atlas_ownership_1_21_11.py \
  build/repro-v2/optimized-v2.zip --output build/repro-v2/ownership.json
.venv/bin/python -m unittest discover -s tests -v
```

Builder v2 hanya menerima SHA-256 OPTIMIZED v1 **`f9f95aa3781f747352e5ce9dec478b53af4108e8d41497317ab64167a49c2744`**. Output `iazip` baru, pack yang sudah dipatch atau pack arbitrer memerlukan audit baru. Tidak ada patching/deployment otomatis ke panel atau hosting.
