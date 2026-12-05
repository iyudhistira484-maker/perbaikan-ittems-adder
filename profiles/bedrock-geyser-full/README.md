# Full Java → Bedrock port — data native, equipment dan runtime support

**Target pemilik:** Bedrock **26.66**, melalui **Geyser-Spigot 2.12.1-b1318 (`git-master-dad26db`)**, dengan **ModelEngine R4.0.6**. Versi tepat, mode Geyser dan blueprint sudah diberikan—tidak perlu ditanyakan ulang. Awalan commit Geyser cocok dengan source yang sudah dipin. **JAR ModelEngine dari `main` kini sudah diperiksa untuk hash dan 18 type API terpilih**; [detail R4.0.6 aktual](../../bridge/display/MODELENGINE-R406.md). Binary Geyser, instalasi aktual, perangkat/grafis dan native acceptance tetap belum diperiksa. JAR ModelEngine tidak perlu diunggah ulang.

**Belum ada `.mcpack` atau mapping Geyser siap pakai.** Tahap ikon/equipment menambah **15 kandidat** pada 923 kandidat linker: **938 kandidat regular gabungan**, serta **4 rig worn armor pemain / 16 rute set-slot**. Ada **15 definisi registrasi API Geyser yang kini dikompilasi ke library pendukung**, bukan extension siap pakai atau registrasi aktif. **1.270 konteks regular + 23 occurrence special** tetap pending, tanpa substitusi putih/fullbright/vanilla atau mesh sebagian. Runtime tint, warna GUI dyeable, native slot/camera/rig, registration/state dan integrasi lainnya belum lengkap. Output tidak boleh dipasang sebagai pack, diberi label full port, atau diganti ekstensi menjadi `.mcpack`.

- [Status keseluruhan dan batas pembuktian](../../reports/BEDROCK-FULL-PREFLIGHT.md)
- [Target pemilik](target.json) · [Verifikasi source Geyser](../../reports/bedrock-target-verification.json)
- [Laporan geometri](../../reports/bedrock-geometry-stage.json) · [Indeks model](../../reports/bedrock-geometry-model-index.json.gz) · [Receipt tahap geometri](../../reports/bedrock-geometry-verification.json)
- [Laporan texture/frame/controller](../../reports/bedrock-texture-stage.json) · [Indeks texture/binding](../../reports/bedrock-texture-index.json.gz) · [Receipt tahap texture: 733 tes](../../reports/bedrock-texture-verification.json)
- [Laporan linker attachable](../../reports/bedrock-attachable-stage.json) · [Indeks dasar konteks/link/pending](../../reports/bedrock-attachable-index.json.gz) · [Receipt historis linker: 777 tes](../../reports/bedrock-attachable-verification.json)
- [Laporan ikon/armor/API source](../../reports/bedrock-equipment-stage.json) · [Indeks delta equipment](../../reports/bedrock-equipment-index.json.gz) · [Receipt equipment: 828 tes](../../reports/bedrock-equipment-verification.json)
- [Provenance format/protokol](references.json) · [Body Geyser MIT + LICENSE](target-references.json.gz) · [Provenance animasi/controller](texture-references.json) · [Provenance material/display](binding-references.json) · [32 fingerprint/fakta ikon/armor/API](equipment-references.json)

## Terbaru: producer target R4.0.6 dan lifecycle viewer

[Implementasi dan batas integrasi](../../bridge/r406/README.md) · [Pin SDK/fakta parser](r406-producer-references.json) · [Build report](../../reports/bedrock-r406-producer-stage.json) · [Receipt](../../reports/bedrock-r406-producer-verification.json).

**Adapter sekarang terkompilasi terhadap salinan JAR pemilik**, bukan hanya dibuktikan dari header. Capture berlangsung sebelum parser Java mengonsumsi dirty state; snapshot tidak membawa objek Bukkit/JOML mutable ke thread lain. FIFO tidak menggabungkan target animasi, dan lease viewer mengisolasi disconnect/reconnect/dimension serta ID reuse. Selector lengkap tetap **1.135 threshold / 1.075 target native / 49 holds**, memakai ABI 16 properti. Koreksi left quaternion **Y-π parser v1_20_R1** dan target duration dari flag step ditangani eksplisit; bukan asumsi lintas-versi atau interpolasi client yang sudah selesai.

```sh
.venv/bin/python tools/bedrock_r406_producer.py prepare
.venv/bin/python tools/bedrock_r406_producer.py build \
  --output build/bedrock-work/test5-r406.r406-library.jar
```

`prepare` memulihkan salinan JAR dari commit main yang sudah diketahui bila cache hilang, tanpa upload ulang/switch/merge. SDK/toolchain hanya di cache build; `build` offline, output wajib baru, exit **2**. **26 tes Python baru / 41 skenario JVM / 28.620 checks per build** telah lulus, termasuk dua build byte-identik dan data-holder actual R4.0.6. Tidak ada premium/API dependency class di library hasil.

Regresi terpilih terbaru: **139 lulus / 141,888 detik / 0 skip/error/failure**, bukan full-suite run. Audit independen **0,541 detik** memeriksa 43 class milik proyek dan menjaga **4.368 file non-Markdown lama byte-identik**. Angka 26 tes baru dan 41 skenario JVM di atas adalah cakupan di dalam run/build tersebut, bukan jumlah yang ditambahkan ke 139.

**Belum installable/full pack:** integrasi factory model server sebenarnya, carrier/transport Geyser, client-time/per-viewer semantics, semua modifier/registration dan native acceptance belum selesai. Tidak ada `.mcpack`/registrasi aktif atau perubahan server/Java. Angka coverage **938 / 1.270 pending / 23 special** tidak berubah.

## Milestone sebelumnya: binary ModelEngine dari `main` sudah diterima

Upload **`ModelEngine-4.0.6.jar`** pada `main` **`3b49fff2d72b73db331b1fbe063f55a5c3b571f5`** dibaca offline, tanpa merge/switch branch atau eksekusi plugin. **18 public API types / 361 methods / 91 generic method signatures** tercatat dari file aktual, bukan ditebak dari Javadoc. [Temuan/reproduksi](../../bridge/display/MODELENGINE-R406.md) · [Referensi binary](modelengine-r406-binary-reference.json) · [Laporan](../../reports/bedrock-modelengine.r406-binary-audit.json) · [Receipt](../../reports/bedrock-modelengine-r406-verification.json).

Single-item `DisplayRenderer.Bone`, `getStep()` **Boolean**, serta `RenderParsers.registerModelParser(Predicate, ModelRendererParser)` terverifikasi sebagai API file itu. `DisplayBone/BoneData` R4.1.0 tidak ada. **Kecocokan nested-bone dengan acuan lama tidak berarti seluruh R4.0.6 identik dengan R4.0.4.** Tidak perlu meminta ulang JAR ModelEngine, versi atau blueprint.

**92 tes terpilih lulus / 5,590 detik / 0 skip/error/failure** (25 baru + 67 regresi), termasuk tiga tes pada JAR pemilik yang benar-benar tersedia. Audit independen 0,737 detik memverifikasi raw classfile dan menjaga 4.361 file non-Markdown lama byte-identik. Bukan rerun full suite/native runtime.

JAR tidak ditambahkan ke branch kerja, hanya metadata/signature fakta tanpa implementasi. Binary Geyser tidak ada pada upload yang diperiksa; source pin yang cocok dengan b1318 tetap acuan. Tidak ada compiler/runtime/producer/transport/native acceptance yang diklaim dari pemeriksaan header ini, atau perubahan coverage/full-pack gate.

## Milestone sebelumnya: target R4.0.6 / b1318 dan qualifier binary read-only

[Observasi pemilik](runtime-observation.json) · [Konfirmasi ModelEngine](modelengine-runtime-target.json) · [Referensi dua bentuk API dan build Geyser](runtime-compatibility-references.json) · [Panduan qualifier](../../bridge/display/RUNTIME-QUALIFICATION.md) · [Laporan current intake](../../reports/bedrock-owner.runtime-qualification.json) · [Receipt tes](../../reports/bedrock-runtime-qualification-verification.json).

Versi tepat kini diketahui. Pemeriksa baru membaca kedua kandidat API yang berbeda pada dokumentasi R4.0.4/R4.1.0, **tanpa menebak salah satunya adalah R4.0.6**, serta lima konstanta core Geyser untuk build 1318/commit penuh. Tidak menjalankan JAR/plugin, tidak meminta ulang versi/blueprint, dan tidak mengubah server. **Pada milestone e846704 ini** binary aktual belum disediakan/diperiksa; audit salinan ModelEngine sekarang dijelaskan di bagian terbaru. Kecocokan fixture bukan bukti runtime. **Tidak menambah coverage atau menghasilkan pack.** `target.json` dan observasi console tetap input historis yang dipin untuk rekonstruksi; referensi binary baru melengkapi, bukan menulis ulang, bukti tersebut.

**125 tes terpilih lulus / 248,069 detik / 0 skip/error/failure**, terdiri dari 32 qualifier baru + 35 probe lama + 37 target/geometri + 21 display. Ini bukan rerun seluruh suite. Source tools/references tidak berubah sepanjang run; rekonstruksi display eksplisit/offline tetap identik.

## Milestone display: adaptor sampel dua rotasi

[Kontrak dokumentasi/classfile R4.1.0 historis](modelengine4-api-contract.json) · [Implementasi sampel transformasi](../../bridge/display/README.md). Kontrak R4.1.0 tersebut **bukan** kontrak otomatis untuk ModelEngine R4.0.6.

Tahap baru memasang hierarchy **`T * L * S * R * item-Y-180°`** pada **1.075 actor / 1.185 part**, memakai **16 properti** dan identifier terpisah dari ABI lama. Seluruh cube/UV/material TEST5 dipertahankan; 1.770 artifact lama byte-identik, termasuk 359 PNG, 558 frame, 1.124 model sumber dan graph 1.135 entri. **49 whole actor holds tetap sama.**

**56 tes baru lulus / 120,563 detik / tanpa skip/error/failure**; 11 skenario JVM mencakup 20.042 sampel/160.336 titik terhadap source JOML asli. Maximum error pose pada titik uji **0,000284 pixel** (dibulatkan), bukan error native. Audit independen 2,667 detik mencocokkan 4.999 hash artifact dan raw geometry/UV dengan error static geometry 0.0. Jalur input eksplisit dan rekonstruksi offline identik. Suite historis 927 dan 48 tetap terpisah.

```sh
.venv/bin/python tools/bedrock_display_transforms.py \
  --actors build/bedrock-conversion/final/test5-native-actors.actor-stage.tar.gz \
  --output build/bedrock-work/test5-dual-rotation.display-stage.tar.gz
# Omit --actors untuk rekonstruksi parent TEST5/actor offline.
```

Exit **2**: internal stage berhasil, bukan full-pack PASS. **Belum producer ModelEngine, Geyser carrier/transport/bootstrap, Java interpolation timing atau native acceptance.** Tidak ada `.mcpack` atau plugin siap pasang; coverage **938 / 1.270 pending / 23 special / 0 registrasi aktif** tetap. [Laporan](../../reports/bedrock-display-stage.json) · [Indeks](../../reports/bedrock-display-index.json.gz) · [Receipt](../../reports/bedrock-display-verification.json) · [Pin math/format](display-references.json) · [Notices](../../bridge/display/THIRD-PARTY.md).

## Milestone actor: renderer TEST5 dan selector CMD

[Implementasi/reproduksi](../../bridge/actors/README.md) · [Laporan](../../reports/bedrock-actor-stage.json) · [Indeks](../../reports/bedrock-actor-index.json.gz) · [Receipt](../../reports/bedrock-actor-verification.json) · [Pin kontrak](actor-references.json).

**1.124 item-piece ModelEngine** kini diproses langsung dari TEST5: **1.075 native client entity definitions / 1.185 material parts / 14.923 face** terikat ke texture dan properti pose/dye; **49 actor / 2.752 face** ditahan seluruhnya (47 signed-size, 2 overscan-UV). Tidak ada penggantian artwork dari blueprint, white fallback, scale averaging atau clamp UV. **359 PNG byte-identik / 42 metadata / 558 slot frame / 41 jadwal animasi texture aktif** tetap terjaga, termasuk UV repair scythe TEST5.

Katalog yang dikompilasi mempertahankan **semua 1.135 threshold graph carrier**, bukan hanya leaf ModelEngine; vanilla/plugin lain tidak tertimpa pada batas/celah CMD. **13 skenario JVM / 228.477 checks**, termasuk **6.823 boundary/range vectors**, lulus. Library berisi 15 class milik proyek, bukan dependencies/bootstrap/plugin siap pasang.

**48 tes baru lulus, 0 skip/error/failure / 179,126 detik**; build eksplisit dan rekonstruksi offline identik. Audit raw-source terpisah **3,025 detik** memeriksa 4.997 hash artifact serta source model/PNG/frame/geometry/UV/material/class. Suite penuh 927 pada milestone sebelumnya tetap bukti terpisah, bukan klaim suite tunggal 975 dijalankan ulang.

**Batas runtime penting:** pinned Geyser tidak menyediakan translator Java `item_display`, `block_display`, `marker`; spawn event tidak otomatis tersedia untuk tipe tersebut. Producer dengan carrier/translator yang tepat, lifecycle, transform non-TRS/right-quaternion, global clock texture serta native GPU/client acceptance belum selesai. Envelope pose build terbatas dan eksplisit—bukan batas ModelEngine live yang ditebak. Detail ada pada panduan di atas. **Coverage item tetap 938 / 1.270 pending / 23 special; 0 registrasi aktif.**

```sh
.venv/bin/python tools/bedrock_runtime_bridge.py prepare
.venv/bin/python tools/bedrock_actor_bindings.py \
  --input build/bedrock-conversion/source/ItemsAdder-CLIENT-TEST5-26.3.zip \
  --output build/bedrock-work/test5-native.actor-stage.tar.gz
```

Exit **2** berarti data tahap berhasil dibangun, **bukan** full-pack PASS. Tidak ada manifest, bootstrap, pemasangan atau `.mcpack` pada hasil ini.

## Milestone sebelumnya: native rig/clip dan public-API pose library

[Dokumentasi implementasi/reproduksi lengkap](../../bridge/modelengine/README.md) · [Laporan rig/clip](../../reports/bedrock-modelengine-stage.json) · [Indeks model](../../reports/bedrock-modelengine-index.json.gz) · [Laporan library](../../reports/bedrock-runtime-bridge-stage.json) · [Receipt milestone 927 tes](../../reports/bedrock-modelengine-verification.json).

- **312 proyek / 1.737 bone UUID → 430 native geometry parts**, 4.306 part cuboid dan 24.231 deklarasi face yang diperiksa. Source pivots/hierarchy, signed sizes/UV, rotasi dan logical UV texture dipertahankan. Ini data sumber, bukan 312 actor live atau bukti helper/hitbox harus dirender.
- **782 klip lengkap / 7.350 track / 27.764 keyframe** memiliki deklarasi native. **36 klip / 1.886 keyframe** ditahan seluruhnya; tidak mengekspor animasi setengah, menebak retarget, deduplikasi, mengurangi frame atau menjalankan marker script. Semua 818 klip asli tetap tersimpan.
- **632 entri PNG / 397 body PNG unik** dan 312 proyek disalin byte-identik. **563 kandidat texture TEST5** tetap kandidat: tidak mengganti artwork/UV repair TEST5 dengan blueprint yang berbeda.
- Library pose memakai **API publik Geyser**: 9 float transform, 3 int RGB 0–255 dan visibility per actor independen; budget 32 properti diperiksa. Tidak merata-ratakan skala atau mengurangi RGB menjadi 6 bit. Initial properties diberikan lewat `preSpawnConsumer`; callback memeriksa revision/lifetime dan viewer/UUID.
- **Compiler sudah berjalan**: 399 class API/reference dari source asli yang dipin, 11 class library Java-21, 15 definisi item lama ikut dikompilasi. Dependensi/API test doubles tidak masuk library. **19 skenario JVM lulus** pada milestone ini. Actor catalog/controller/texture data merupakan tindak lanjut terpisah di atas; producer ModelEngine, lifecycle bootstrap dan installed-snapshot/native acceptance belum ada.

```sh
# Output internal native, expected exit 2. Omit --input for exact offline TEST5 reconstruction.
.venv/bin/python tools/bedrock_modelengine.py \
  --input build/bedrock-conversion/source/ItemsAdder-CLIENT-TEST5-26.3.zip \
  --output build/bedrock-work/rigs-clips.modelengine-stage.tar.gz

# Explicit build-tool downloads only; no npm/pip hooks or server actions.
.venv/bin/python tools/bedrock_runtime_bridge.py prepare

# Offline compile + JVM tests; new output required, expected exit 2.
.venv/bin/python tools/bedrock_runtime_bridge.py build \
  --output build/bedrock-work/pose-support.runtime-library.jar
```

[Format/reference pins](modelengine-references.json) · [API/toolchain pins](runtime-bridge-references.json) · [802 original API/dependency files + licenses](runtime-api-sources.json.gz) · [Third-party notice](../../bridge/modelengine/THIRD-PARTY.md). Java/compiler binaries stay in excluded build cache. `prepare` currently supplies a pinned **Linux x86_64** build runtime; this does not change or impose a live server upgrade.

**927 tes repository lulus / 1.602,497 detik, tanpa skip/error/failure**, termasuk 47 tes exporter dan 14 tes runtime builder baru. Kedua jalur source native offline/eksplisit identik; library rebuild juga byte-identik. Audit independen **2,545 detik** membaca raw TAR/JSON/JAR tanpa mengimpor kedua tool baru. Pemeriksaan ini bukan eksekusi renderer/GPU/client.

**Belum ada pack/mapping/plugin full siap pasang.** `.modelengine-stage.tar.gz` dan `.runtime-library.jar` sengaja tidak mempunyai bootstrap/manifest installable. Native rig data dan sink pose belum dihubungkan ke producer ModelEngine serta repaired TEST5 renderer. **938 kandidat / 1.270 regular pending / 23 special tetap tidak bertambah atau ditutup.**

## Acuan versi

`tools/bedrock_target.py` memeriksa body source yang dipin berdasarkan commit/Git blob/SHA256, secara offline:

- `gradle.properties` acuan berlabel `2.12.1-SNAPSHOT`.
- `GameProtocol.java` secara eksplisit mendaftarkan **26.66**, memakai `Bedrock_v2225`.
- Label SNAPSHOT sendiri tidak mengidentifikasi commit JAR terpasang. Laporan pemilik terbaru **b1318 / git-master-dad26db** sudah memberi nomor build/prefix yang cocok dengan source pin; hash/ABI binary dan native acceptance tetap belum diperiksa. Tidak ada koneksi/login client.
- Format geometri acuan **1.21.0** mendukung per-face UV rotation. Manifest contoh Bedrock memakai `min_engine_version: [1,26,60]`; UI client 26.66 bukan alasan membuat `[26,66,0]`.
- Body dokumentasi/shader Mojang yang ditinjau untuk tahap ini tidak divendor; manifest menyimpan identitas dan fakta format. Referensi konvensi Blockbench ditinjau, bukan implementasi GPL yang disalin.
- Referensi Java `SpriteContents`/`AnimationMetadataSection` dipakai ulang dari bundle Java yang sudah dipin. Shader Java 26.3 yang ditinjau **mencampur RGBA**, termasuk alpha, dengan bobot float32 yang dikuantisasi ke 1/1000. Bukan algoritma lama RGB-only yang membekukan alpha.

```sh
.venv/bin/python tools/bedrock_target.py
```

## Dependency dan source

Dependency converter tetap `requirements-dev.txt`. Tidak perlu Minecraft, JAR server/plugin atau koneksi internet untuk build setelah dependency tersedia. Untuk **seluruh suite**, dependency automation lama dari `requirements-automation.txt` juga perlu terpasang; memasang dependency tes tidak mengaktifkan otomasi.

Input eksplisit hanya menerima **TEST5 Java 26.3** dengan SHA256:

`0465dd190079ea6d9547f7edd697ed06a5d7fa8c85cbc8e8416c8f66e9f68d81`

Tanpa `--input`, builder armor merekonstruksi TEST5 offline dari v2 yang tetap disimpan di repository. Source dibaca, bukan ditimpa. Pengujian memblokir socket pada kedua jalur build dan memastikan hasil input eksplisit/offline identik.

## Sumber ModelEngine baru dari `main`: permintaan blueprint sudah terpenuhi

Pemilik menambahkan **[`archive-2026-12-05T101828Z.tar.gz`](../../archive-2026-12-05T101828Z.tar.gz)** pada commit `main` **`ed882010d282cd22a3f3dd505cc82b151c2c5f6a`**. File diambil melalui Git, **bukan mengklaim unduhan MediaFire berhasil**. Arsip asli 15.548.358 byte disimpan byte-identik pada branch kerja, dengan [pin sumber/policy](blueprint-source.json); `main` dan sumber Java tidak diubah. File ini adalah **input pemilik**, bukan output pack atau duplikasi hasil build.

**312 proyek `.bbmodel` cocok berdasarkan nama dengan seluruh 312 kelompok ModelEngine / 1.124 konteks item-piece TEST5.** Data asli memuat **1.737 bone, 4.379 cuboid, 818 klip, 29.650 keyframe, dan 632 entri PNG tertanam**. Angka PNG menghitung entri proyek, bukan jumlah artwork unik. Tidak perlu meminta ulang folder blueprints, kedua arsip ItemsAdder, atau ZIP client yang sama.

[`audit_bedrock_blueprints.py`](../../tools/audit_bedrock_blueprints.py) adalah **intake/audit sumber, belum exporter native**. Ia membaca TAR tanpa ekstraksi, membatasi ukuran/depth, menolak path traversal/link/duplikasi, dan mendukung folder Unicode serta group definitions Blockbench 5. Path texture eksternal tidak dibuka; expression/NBT/timeline diperlakukan sebagai data dan tidak dijalankan. Arsip asli tetap menyimpan seluruh field/PNG/animasi, termasuk yang tidak dipakai atau perlu ditinjau.

```sh
# Baca TEST5 eksplisit. Output harus baru.
.venv/bin/python tools/audit_bedrock_blueprints.py \
  --input build/bedrock-conversion/source/ItemsAdder-CLIENT-TEST5-26.3.zip \
  --output build/bedrock-work/modelengine.blueprint-audit.json.gz

# Atau rekonstruksi TEST5 offline dari v2 yang tetap disimpan:
.venv/bin/python tools/audit_bedrock_blueprints.py \
  --output build/bedrock-work-offline/modelengine.blueprint-audit.json.gz
```

Output `.blueprint-audit.json.gz` berisi provenance/hash, hierarchy UUID, metadata tekstur, ringkasan setiap klip, semua konteks item-piece sumber dan diagnostic pointer. **Exit 0 berarti audit input selesai, bukan full-conversion PASS.** `.mcpack`/`.zip` dan penimpaan output ditolak. Tidak ada geometri/controller/registrasi baru dari tool ini.

Hasil durable: [audit rinci](../../reports/bedrock-modelengine.blueprint-audit.json.gz) · [receipt pemeriksaan sumber](../../reports/bedrock-blueprint-source-verification.json) · [pembaruan temuan runtime/sumber](../../reports/bedrock-runtime-source-audit.json).

### Perbedaan sumber tidak disembunyikan

- Terhadap seluruh TEST5: **7 entri PNG byte-identik**, **602 hanya sama pixel RGBA8 hasil decode**, **23 tidak punya full-image match**. Kesamaan pixel bukan kesamaan file/metadata warna atau bukti UV tepat.
- Jika dibatasi ke PNG yang benar-benar dirujuk **kelompok Java yang sama**, **563 entri cocok dan 69 belum cocok**; **22 dari 69** dirujuk face yang dideklarasikan di blueprint. Ini **bukan 69 file PNG hilang**: sebagian entri adalah artwork editor/companion yang tidak dirujuk face. Tidak ada substitusi berdasarkan nama mirip atau match pada kelompok lain. TEST5 tetap baseline visual, tanpa overwrite/crop/downscale otomatis.
- **59 animator** menunjuk UUID bone yang tidak ada pada outliner proyeknya; **49 pasangan channel/waktu duplikat** tetap dicatat (**39 dengan data points identik, 10 berbeda**). Bukan otomatis dinyatakan rusak: semantics loader/plugin perlu ditinjau. Nama bone tidak dipakai untuk menebak retarget; keyframe tidak dihapus.
- Interpolasi: **15.899 linear, 13.709 catmullrom, 41 step, 1 bezier**. Ada **4 marker timeline** yang membutuhkan runtime integration, tidak dieksekusi atau dianggap Molang yang siap dimainkan.

**38 tes intake lulus / 161,056 detik**, termasuk hasil input eksplisit versus rekonstruksi offline byte-identik dengan socket diblokir. Audit terpisah **36,945 detik**, tanpa mengimpor tool baru, membaca TAR/ZIP mentah dan mencocokkan 312 proyek, 632 PNG, 818 klip serta **1.124 model item/leaf graph**. Suite penuh 828 pada milestone equipment adalah **bukti historis**; tidak dijalankan ulang atau diklaim sebagai suite 866 pada langkah intake ini.

**Kendala upload sumber ModelEngine teratasi; full port belum selesai.** Kecocokan nama bukan bukti rig/UV/runtime parity. **938 kandidat, 1.270 konteks regular pending dan 23 special tetap tidak berubah** sampai binding repaired TEST5, producer/bridge/entity-state/tint, adapter lain, bootstrap registrasi dan uji native selesai. Exporter dan library pendukung kini tersedia seperti dijelaskan pada bagian terbaru; itu tidak mengubah receipt intake historis. Tidak ada pemasangan/plugin/server yang diubah.

## Menjalankan tahap geometri

```sh
.venv/bin/python tools/bedrock_geometry.py \
  --input build/bedrock-conversion/source/ItemsAdder-CLIENT-TEST5-26.3.zip \
  --output build/bedrock-work/geometry.json.gz

# Atau rekonstruksi source offline:
.venv/bin/python tools/bedrock_geometry.py \
  --output build/bedrock-work-offline/geometry.json.gz
```

Ketiga output harus baru:

1. `geometry.json.gz` — dokumen native `format_version: 1.21.0`, rencana binding dan witness face; **bukan pack**.
2. `geometry.report.json` — jumlah, keterbatasan dan hash bundle.
3. `geometry.model-index.json.gz` — indeks ringkas model/part/hash.

Converter mengikuti **30 graph client / 2.316 rentang CMD** hingga parent; tidak menganggap seluruh model sebagai item terdaftar. Cuboid mempertahankan pivot, rotasi, signed sizes, UV/rotasinya dan conservative bounds. Part dipisah berdasarkan sprite/tint/force-translucent/shade. Deklarasi degenerate yang bake Java tidak pancarkan tetap tercatat, tidak diaktifkan ulang. Display settings dicatat, belum diterapkan. Rescale/multi-axis Euler yang belum dibuktikan ditolak, bukan diperkirakan.

Audit numeric round-trip tidak menjalankan schema loader/GPU/lighting/sampler native. **2.118 definisi / 2.832 part / 66.682 face** bukan jumlah item yang sudah terdaftar.

## Menjalankan tahap texture/frame/controller

```sh
.venv/bin/python tools/bedrock_textures.py \
  --input build/bedrock-conversion/source/ItemsAdder-CLIENT-TEST5-26.3.zip \
  --output build/bedrock-work/textures.texture-stage.tar.gz

# Atau rekonstruksi source offline:
.venv/bin/python tools/bedrock_textures.py \
  --output build/bedrock-work-offline/textures.texture-stage.tar.gz
```

Tahap ini memverifikasi indeks geometri durable yang dipin (`reports/bedrock-geometry-model-index.json.gz`) dan hash setiap model sumber. Bundle geometri besar tidak harus masih berada di scratch.

Output baru:

1. `textures.texture-stage.tar.gz` — arsip **internal, bukan resource pack**, berisi:
   - `resource_pack/textures/ia_port/source/`: **2.656 PNG asli byte-identik**, termasuk **21 PNG HUD 16-bit**;
   - `resource_pack/textures/ia_port/frames/`: crop lossless frame animasi, ditambah frame turunan model interpolasi RGBA mip-0 CPU;
   - `resource_pack/render_controllers/ia_port/`: JSON **2.832 render-controller** untuk part authored;
   - `binding_fragments/`: alias geometry/texture, urutan controller, skrip phase dan **kebutuhan material eksternal**—bukan attachable yang siap dipakai;
   - `source_metadata/`: seluruh **183 `.png.mcmeta`** sumber, termasuk satu metadata glint tanpa PNG pasangan yang ditandai unbound;
   - `stage.json`: provenance, jadwal, hash pixel/payload, binding dan release gate;
   - `INTERNAL-STAGE-NOT-A-PACK.txt`: peringatan penggunaan.
2. `textures.texture-stage.report.json` — ringkasan/gate/hash arsip.
3. `textures.texture-stage.index.json.gz` — bukti ringkas yang disimpan di Git sebagai `reports/bedrock-texture-index.json.gz`.

Tidak ada `manifest.json`, attachable/entity definition, material adapter, mapping atau file pemasangan server dalam tahap ini. Konten tidak pernah diekstrak dari tar eksternal; tar hanya ditulis dari artifact yang dibuat dan diperiksa sendiri.

### Jaminan offline yang benar-benar diperiksa

- **1.405 sprite geometri → 1.405 PNG pack yang terdaftar**, memakai aturan item-first dan 12 atlas **Java 26.3**, bukan lookup atlas Java lama. Tidak ada missingno/substitusi vanilla/texture tebakan.
- **182 metadata animasi**, **1.375 slot frame**, **1.370 entri jadwal** dan **3.141 tick deklarasi** dipertahankan. Dua sheet mempunyai satu frame; Java tidak mengaktifkan animasi untuk keduanya. Ada 180 animasi efektif / 3.129 tick aktif.
- Semua slot, termasuk yang tidak dijadwalkan, tetap tersedia. Frame dicrop row-major tanpa resize, flip, recolor atau atlas downscaling. Urutan, durasi per entri, duplikasi frame dan wraparound diperiksa dengan state-machine CPU terpisah.
- **12 `interpolate:true`** dipertahankan. Empat berdurasi satu tick sehingga tidak punya tick antara frame; delapan lainnya menghasilkan **148 frame RGBA turunan**. Alpha tidak dibekukan, RGB transparan tidak dihapus, tidak ada gamma correction tebakan.
- **17 PNG transparan seluruhnya** tetap asli. PNG HUD 16-bit tidak di-reencode dari diagnostic view 8-bit. Hash RGBA untuk file tersebut adalah hash view diagnostik, bukan bukti seluruh bit 16-bit; hash file asli membuktikan byte preservation. Derivasi animasi 16-bit ditolak sampai ada adapter lossless.
- Alias texture/geometri dan jadwal controller diperiksa; material/tint/shade tetap menjadi kebutuhan eksplisit. Source UV/signed-size flags tidak dihapus oleh tahap binding.
- PNG animasi yang benar-benar dipakai geometri: **125**, termasuk **8** berinterpolasi. Angka pack-wide tidak disamakan dengan cakupan model/context yang sudah terikat.
- Arsip/index deterministik, nama/path dibatasi, input/reference tampering ditolak, publikasi hanya fresh output dan rollback tidak menghapus file pemilik yang muncul bersamaan.

### Yang belum dibuktikan oleh tahap ini

Controller memakai phase accumulator per source/cycle, diinisialisasi dan diperbarui dengan `query.delta_time * 20`, sekali per PNG dalam satu model. Ini **belum** clock resource global Java: phase saat spawn, antar-instance, pause/reload, framerate dan perilaku Molang masih perlu integrasi/uji native.

Frame interpolasi dihitung dengan model float32 RGBA8_UNORM mip nol dan round-nearest-even CPU. Java membuat mip dan menginterpolasi setiap mip di GPU; Bedrock membentuk mip/sampling melalui pipeline lain. **Kesamaan GPU rounding, alpha cutoff, filtering, mipmap, blending, shader/tint dan kualitas akhir belum dibuktikan.** Tidak boleh merilis output ini sebagai konversi 1:1 berdasarkan hash mip nol saja.

## Menjalankan tahap material/display/attachable

```sh
.venv/bin/python tools/bedrock_attachables.py \
  --input build/bedrock-conversion/source/ItemsAdder-CLIENT-TEST5-26.3.zip \
  --output build/bedrock-work/bindings.attachable-stage.tar.gz

# Atau rekonstruksi TEST5 offline:
.venv/bin/python tools/bedrock_attachables.py \
  --output build/bedrock-work-offline/bindings.attachable-stage.tar.gz
```

Linker merekonstruksi geometri/texture secara offline dan mencocokkannya dengan kedua indeks durable yang dipin; tidak bergantung pada arsip scratch tahap sebelumnya. Output wajib baru:

1. `bindings.attachable-stage.tar.gz` — **arsip internal, bukan pack**, memuat:
   - seluruh PNG/frame/metadata yang sama dengan tahap texture, tanpa re-encode file asli;
   - `resource_pack/attachables/ia_port/`: **923 kandidat** dengan identifier non-vanilla, texture/material/geometry/animation aliases dan controller yang terhubung;
   - `resource_pack/models/entity/ia_port/`: mesh face-preserving, dipartisi per sprite/tint/shade/pipeline alpha, dibungkus hierarchy pose;
   - `resource_pack/render_controllers/ia_port/`: **1.514 controller** kandidat dengan glint/non-glint material dan jadwal frame;
   - `resource_pack/animations/ia_port/`: **4.615 pose** untuk first-/third-person right/left dan head;
   - `resource_pack/materials/ia_port.material`: kandidat minimal alphablend+GLINT, **dukungan/hasil native belum terbukti**;
   - `stage.json`: hash sumber/artifact, klasifikasi seluruh face, setiap occurrence graph, display/tint intent dan semua alasan pending;
   - `INTERNAL-ATTACHABLE-STAGE-NOT-A-PACK.txt`: larangan menganggapnya pack siap pakai.
2. `bindings.attachable-stage.report.json` — ringkasan/gate/hash.
3. `bindings.attachable-stage.index.json.gz` — indeks ringkas seluruh konteks/link/pending; copy durable di `reports/bedrock-attachable-index.json.gz`.

### Material dan tint: tidak dipilih berdasarkan nama texture

**66.682 face / 2.118 authored models** diperiksa dengan aturan alpha UV-region Java 26.3, termasuk forced/opaque/full-sprite short circuits. Klasifikasi sumber: 36.678 opaque, 19.460 cutout, 10.544 translucent. **BakedQuad memilih pipeline item cutout untuk opaque maupun cutout**; keduanya tidak dipecah menjadi draw tambahan tanpa alasan. Hasilnya **2.946 refined parts**, bukan 3.294 part dari build awal sebelum koreksi routing. Sepuluh face TEST2 tetap forced-translucent.

Kandidat memakai native `entity_alphatest`/`entity_alphablend`, glint varian dan satu inherited custom material. Ini **bukan bukti native alpha cutoff 0,1, OIT, culling, lighting, mipmap atau glint sama dengan Java**. Dependensi engine `textures/misc/enchanted_item_glint` dipin sebagai native allowlist; bukan pasangan tebakan untuk metadata Java yang unbound.

Setiap leaf graph mengikat tint provider miliknya, bukan memakai tintindex model sebagai alasan mewarnai semua item. Tint layer absent/out-of-range benar-benar white ARGB −1 pada source. **1.131 konteks dye + 8 potion runtime** tetap membutuhkan adapter; nilai `default` bukan warna konstan yang boleh menggantikan komponen runtime. `customColor` dari Geyser belum membuktikan akses warna pada Molang held item.

Shade=false bukan fullbright. Seluruh konteks yang memuat shade=false, signed-size, outside-UV atau tint unresolved ditahan; tidak membuat setengah model yang terlihat “berhasil”. Hitungan alasan pending saling tumpang-tindih; total konteks pending **1.285**, ditambah **23 occurrence special**.

### Display dan batas pose

Left-hand→right-hand fallback diterapkan **pada tiap ancestor sebelum lookup parent**, sesuai source. Translation float32 dibagi 16 lalu clamp ±5 blok; scale clamp ±4; tanda translation X dan rotation Y/Z dibalik untuk kiri. Hierarchy single-axis mempertahankan urutan `T * Rx * Ry * Rz * S * center` dalam evaluator CPU konvensi lokal. Seluruh setting `gui`, `ground`, `fixed`, `on_shelf` disimpan tetapi **bukan dianggap slot attachable**.

Lima slot kandidat menggunakan `query.item_slot_to_bone_name(context.item_slot)`. Pemeriksaan numeric **tidak mengeksekusi engine**, tidak menetapkan offset tulang actor/kamera, main-hand versus physical-right, dropped item, atau rig worn armor. Pose/material tetap eksperimen sampai diuji di client. Clock dibagi per PNG dalam kandidat, bukan digandakan per material part; phase resource-global masih pending.

## Menjalankan tahap generated-icon / armor pemain / API source

```sh
.venv/bin/python tools/bedrock_equipment.py \
  --input build/bedrock-conversion/source/ItemsAdder-CLIENT-TEST5-26.3.zip \
  --output build/bedrock-work/icons-armor.equipment-stage.tar.gz

# Atau rekonstruksi TEST5 offline:
.venv/bin/python tools/bedrock_equipment.py \
  --output build/bedrock-work-offline/icons-armor.equipment-stage.tar.gz
```

Kode: [`bedrock_generated.py`](../../tools/bedrock_generated.py) dan [`bedrock_equipment.py`](../../tools/bedrock_equipment.py). Builder membangun ulang linker dan memeriksa indeks dasar SHA256 `ae112c73465a9fe1022e4898da5eecbbdc130b3f32dd795e81b532a31bea01b2`. Arsip scratch sebelumnya tidak diperlukan. Ketiga output wajib baru:

1. `icons-armor.equipment-stage.tar.gz` — **arsip internal, bukan pack**, berisi semua **8.055 artifact sebelumnya byte-identik**, ditambah:
   - 15 kelompok attachable/geometry/controller/animation generated item; **23 controller dan 75 pose** baru;
   - `resource_pack/textures/item_texture.json`: 15 entri ikon yang menunjuk **PNG asli**, bukan screenshot mesh atau artwork baru;
   - delapan PNG worn hasil crop **128×64**, empat rig sumber dan empat router attachable armor pemain;
   - `geyser_registration_sources/org/itemsadder/port/GeneratedItems.java`: source registrasi untuk **15 kandidat baru saja**, dengan notice **NOT-INSTALLABLE**;
   - `equipment-stage.json`: ledger gabungan. **`stage.json` tetap ledger linker sebelumnya**, bukan ringkasan terbaru.
2. `icons-armor.equipment-stage.report.json` — ringkasan/gate/hash baru.
3. `icons-armor.equipment-stage.index.json.gz` — **indeks delta**, dipakai bersama indeks linker yang dipin, bukan pengganti daftar seluruh konteks. Copy durable: `reports/bedrock-equipment-index.json.gz`.

### Ikon asli dan ekstrusi: bukan meratakan model 3D

**15 konteks custom generated** mencakup tujuh ikon internal dan delapan ikon Null/Darkness yang tersedia. Resolusi ikon **16×16 / 32×32** tetap asli. **23 layer → 46 face permukaan + 1.212 face tepi pixel = 1.258 face**; total ledger authored+generated **67.940 face**. Face worn rig terpisah dari hitungan ini.

Aturan Java 26.3: layer0–4 berhenti pada gap pertama; tintindex per layer; tepi merupakan union transisi alpha dari frame aktif; **satu quad per pixel/direction**, bukan merged spans lama. UV inset 0,1 texel dihitung float32. LEFT/RIGHT yang source Y-nya terbalik dinormalisasi dengan mempertahankan setiap pasangan vertex–UV dan normal, **bukan `abs(size)` untuk authored meshes**.

Delapan layer armor sumber memang seluruh sheet-nya alpha nol. Hanya draw tersebut dinonaktifkan; PNG, dua face permukaan dan intent tint runtime-nya tetap tercatat. Layer terlihat tidak diubah menjadi putih. Generated alpha >8-bit, live tint terlihat, ikon multi-layer, GUI transform nonidentity, metadata animasi atau aspect ratio yang belum ditangani ditolak, bukan di-downsample/dibekukan/diratakan.

**26 konteks generated vanilla** masih pending karena PNG vanilla tidak berada dalam pack sumber; bukan dianggap artwork custom hilang atau diberi gambar tebakan. Delapan ikon Dracula/Starlight yang memang tidak tersedia tidak dibuat dari crop worn.

### Worn armor: kandidat pemain, bukan penerimaan visual

Empat set / 16 rute menggunakan **reserved dye RGB sumber**, independen dari CMD. Leather biasa dengan warna yang sama juga memilih set custom, seperti bridge Java. Crop berasal dari atlas worn asli; logical UV basis **64×32** tidak berarti PNG **128×64** diperkecil. Inflate source Java memakai outer 1, inner 0,5, leg −0,1 dan hat +0,5, bukan mengalias ukuran torso/leg armor vanilla Bedrock yang berbeda.

Branch leather biasa, enchanted dan native trim dipertahankan. Texture engine yang tidak dibundel dipin sebagai allowlist (glint actor dan dua leather TGA). Custom dyeable attachable memakai format minimum **1.21.30**, mengikuti persyaratan tertulis dokumentasi yang ditinjau; contoh JSON lengkap pada dokumentasi tersebut masih memakai nomor lama yang tidak konsisten.

**Rig baru hanya kandidat adult-player.** Parent bone, slim pose, hand↔worn switching, trim, material/dye dan wearer lain belum diterima lewat client. Warna `query.armor_color_slot` adalah bukti untuk equipment slot, **bukan akses umum warna item di tangan**.

### Registrasi Geyser: batas atas nyata, masih source-only

Setiap leaf direct-CMD memakai `customModelData(0, lower)` **AND** `customModelData(0, upper).negate()`, dengan upper eksklusif sesuai entry graph berikutnya. Bukan JSON `expected:false` untuk range—reader yang ditinjau hanya menanganinya untuk condition. Boolean/nonfinite, pembulatan batas, overlap, ID duplikat dan source leaf berubah ditolak.

API source memakai carrier/item-definition yang benar, bukan ID mesh sebagai `item_model`. **Pada milestone equipment belum dikompilasi.** Tindak lanjut library kini mengompilasi 15 definisi tersebut byte-identik; **belum ada event bootstrap/plugin installable**, belum dimuat atau diintegrasikan dengan seluruh state, komponen server dan kandidat authored. Source ini **tidak meregistrasi Doombringer/Avarice atau 923 kandidat lama**. Evo2 hoe CMD 3–<4 tetap vanilla, tidak dialias.

Delapan definisi leather meneruskan kebutuhan dyeable dengan default `0xA06540`. `CustomItemIcons` memakai default icon jika dyed icon tidak diberikan. **PNG asli yang tidak diubah belum membuktikan GUI native tidak ikut diwarnai** sementara warna worn harus tetap terkirim. Ini gate eksplisit; tidak dibuat grayscale/repainted icon untuk menutupinya.

## Pengujian dan status keluaran — milestone equipment historis

```sh
.venv/bin/python -m unittest discover -s tests -p 'test_bedrock_equipment.py' -v
.venv/bin/python -m unittest discover -s tests -v
```

**828 tes lulus (1.237,245 detik)**: 639 regresi sebelumnya + 37 target/geometri + 57 texture/frame/binding + 44 linker + **51 generated/equipment/API-source**. Fokus equipment: **51 tes / 190,521 detik**. Input eksplisit dan rekonstruksi offline, dengan socket diblokir, menghasilkan archive/report/index identik. Tes mencakup batas CMD float32, UV/winding ekstrusi, layer gap/transparansi/tint, resolusi ikon/crop, material/slot dependencies, refusal/tampering dan publikasi atomik.

Audit arsip baru terpisah **5,210 detik** memeriksa **8.140 artifact**, hash **5.678 payload source**, dan membandingkan seluruh **8.055 artifact lama** langsung dengan arsip milestone sebelumnya. Ia juga memeriksa ulang 2.656 PNG asli, 1.375 crop, hash 148 intermediate, 1.258 face baru, 8 crop worn, 32 body reference dan **17.770 evaluasi batas graph/float32** tanpa memanggil converter baru. Tidak ada eksekusi client/Molang/GPU, login Geyser atau compiler Java.

[Receipt 777 tes linker](../../reports/bedrock-attachable-verification.json) dan audit 66.682 alpha witness-nya tetap bukti historis yang tidak diubah. Receipt baru tidak menyamakan preservasi hasil lama dengan menjalankan renderer native.

Keempat CLI stage memakai exit **2** untuk “tahap selesai, full port masih blocked”; exit **1** berarti ditolak/gagal. Tidak ada `--force`, tidak menimpa file/symlink, `.mcpack`/`.zip` ditolak. Suffix `.texture-stage.tar.gz`, `.attachable-stage.tar.gz` dan `.equipment-stage.tar.gz` mencegah arsip internal disamarkan sebagai pack.

Output besar tetap scratch `build/`, tidak diduplikasi ke Git. Kode, referensi/fakta, indeks ringkas dan receipt tersimpan; build dapat direproduksi jika scratch hilang.

## Yang masih menghalangi full pack

**1.270 konteks regular + 23 special occurrence** masih pending. Di antaranya **26 generated vanilla** tersisa dari 41 konteks tahap sebelumnya; 15 custom generated baru ditangani tanpa mengarang PNG vanilla. Model kosong/special-base, authored GUI, kalibrasi display/slot/handedness, rig worn/native dyeable GUI/wearer lain, runtime dye/potion dan shade=false, native material/GPU parity, clock global/mip/sampling, routing/state/fallback Geyser, font/UI, audio/plugin-effect integration dan uji client tetap diperlukan. **938 kandidat dan 15 definisi yang kini lolos kompilasi bukan 938 registrasi item yang selesai.**

**51 model signed-size / 4 model UV luar sprite** tetap perlu review/uji native; tidak di-clamp. Linker mencatat seluruh face/material tetapi tidak mengeluarkan attachable parsial untuk konteks tersebut. Intent TEST2 force-translucent tetap ada untuk 10 face dalam tiga part, bukan material target yang sudah terbukti.

Delapan ikon yang memang tidak ada tetap memakai fallback yang diterima; Avarice Evo2 CMD 3–<4 tetap hoe, tidak dialias ke Evo1. Tidak ada artwork baru/efek pengganti. Tidak ada pemasangan, panel/API/Secrets/workflow perubahan, `iazip`, reload, restart, world atau inventory. Otomasi tetap nonaktif.

## Tindak lanjut: ModelEngine Add/Remove events (observer only)

[`R406ModelEngineEvents`](../../bridge/r406-geyser/src/main/java/org/itemsadder/port/r406/geyser/R406ModelEngineEvents.java) kini menjadi listener opsional yang harus diregistrasikan oleh host plugin; ia memakai `AddModelEvent` dan `RemoveModelEvent` **R4.0.6 aktual**, `MONITOR`, `ignoreCancelled=true`. Audit read-only bytecode owner JAR `5ace59c01bde6344feb8d5e244c3e73b0525c951a1a31b96c019df4eabd27ca0` menunjukkan keduanya **sebelum commit**: add event mendahului `setModeledEntity`/`generateModel`/insert, dan remove event mendahului map removal/`setRemoved(true)`. Event callback karenanya menyampaikan request, bukan state akhir. Callback berjalan pada thread dispatch yang sama (tidak diasumsikan selalu primary server thread); observer error runtime tidak dibiarkan membatalkan operasi ModelEngine.

**12 tes Python Geyser selesai / 28,947 detik**, termasuk dua build offline byte-identik. Self-test Java event memakai dua kelas event nyata dari JAR pemilik dan mencakup **6 skenario / 44 checks**; total unit test Java Geyser yang lama tetap **7 / 321 checks**. Test menjalankan `Bukkit.setServer` terhadap proxy, meregistrasikan listener dan memanggil `ModelEngineAPI.callEvent` terhadap proxy `PluginManager`; **tidak menjalankan server, live plugin dispatch, Geyser core/binary atau client**.

Batas utama tidak berubah: event listener belum dibootstrap, tidak mengganti/mengintersep `ActiveModel` renderer factory atau callback parser, tidak membuat/mengganti carrier, tidak menyelesaikan spawn untuk viewer yang sudah ada, dan tidak melakukan registrasi live. Library tetap non-deployable, tidak ada `.mcpack`, dan **938 kandidat / 1.270 regular pending / 23 special pending / 0 active registrations** tetap.
