# Full port Bedrock — target 26.66 / Geyser-Spigot 2.12.1-b1318 / ModelEngine R4.0.6

## Status terbaru

**Nomor tepat sudah diterima.** Bukti terbaru pemilik: **ModelEngine R4.0.6 / Ticxo** dan **Geyser 2.12.1-b1318 (`git-master-dad26db`)**, label protokol Java **26.3**, Bedrock **26.40–26.66**, `No updates available.` Target client tetap **Bedrock 26.66**. Awalan commit cocok dengan source pin, bukan autentikasi hash binary. Label Java Geyser tidak membuktikan upgrade Paper/JVM. **Tidak perlu meminta ulang perintah versi atau blueprint.** Tidak ada permintaan panel/token/instalasi/upgrade server.

**Full conversion belum selesai. Belum ada `.mcpack` atau mapping Geyser siap pakai.** Tahap baru menambahkan **15 kandidat generated-item dengan ikon asli** pada 923 kandidat linker sebelumnya: **938 kandidat regular gabungan**. Ada pula **4 rig worn armor pemain / 16 rute set-slot** dan **15 definisi registrasi API Geyser yang kini dikompilasi dalam library pendukung**, belum bootstrap/plugin installable atau registrasi aktif. **1.270 konteks regular + 23 occurrence special** masih pending. Semua output tetap bahan integrasi internal, bukan full pack siap pasang; tidak ada substitusi putih/fullbright/vanilla atau pemotongan model untuk menyembunyikan bagian yang belum ditangani.

[Target/profile](../profiles/bedrock-geyser-full/target.json) · [Verifikasi kompatibilitas source](bedrock-target-verification.json) · [Laporan geometri](bedrock-geometry-stage.json) · [Indeks model](bedrock-geometry-model-index.json.gz) · [Laporan texture/controller](bedrock-texture-stage.json) · [Indeks texture/binding](bedrock-texture-index.json.gz) · [Laporan linker sebelumnya](bedrock-attachable-stage.json) · [Indeks dasar konteks/link/pending](bedrock-attachable-index.json.gz) · [Laporan ikon/armor/API source](bedrock-equipment-stage.json) · [Indeks delta equipment](bedrock-equipment-index.json.gz) · [Receipt equipment: 828 tes](bedrock-equipment-verification.json) · [Build ulang offline](../profiles/bedrock-geyser-full/README.md).

## Terbaru: producer target R4.0.6 benar-benar diimplementasikan

[Source/cara build/batas integrasi](../bridge/r406/README.md) · [Pin SDK dan fakta parser](../profiles/bedrock-geyser-full/r406-producer-references.json) · [Build report](bedrock-r406-producer-stage.json) · [Receipt](bedrock-r406-producer-verification.json) · [Evidence](bedrock-r406-producer-evidence.json.gz).

Kendala kompilasi Bukkit sebelumnya **sudah diatasi tanpa stub**. Adapter sekarang dikompilasi dengan JAR **R4.0.6 aktual** dan SDK 1.20.1 yang dipin; sembilan surface Bukkit dicocokkan pada dua mirror. Producer factory menyalin tracker di callback parser asli, tetap meneruskan parser Java, dan menyediakan FIFO immutable serta lifetime connection/world/viewer. Tidak ada mutasi dirty/queue saat capture, polling model di thread asing, atau reflection ke registry/private fields.

Koreksi khusus **v1_20_R1** telah diterapkan: raw left tracker dipost-multiply Y-π **sebelum signed scale**, berbeda dari child item-renderer Y-π **setelah right quaternion**. Step tetap Boolean, dengan target duration 0/1 menurut parser ini; waktu receive/start/slerp client belum diimplementasikan. **1.135 threshold** terhubung ke **1.075 target native ABI 16 properti + 49 whole holds**; tidak ada perubahan PNG/geometry/UV atau substitusi warna.

**26 tes Python baru** lulus, termasuk **dua build offline byte-identik**. Per build: **41 skenario JVM / 28.620 checks**, menggunakan data-holder asli dari JAR pemilik, 6.823 boundary vectors serta **1.000 target packet / 8.000 titik affine**. Toleransi uji CPU 0,00002 blok bukan hasil GPU/client. Plugin entrypoint/NMS parser/server/client tidak dijalankan.

Regresi terpilih terbaru: **139 lulus / 141,888 detik / 0 skip/error/failure**, bukan full-suite run. Audit independen **0,541 detik** memeriksa 43 class milik proyek dan menjaga **4.368 file non-Markdown lama byte-identik**. Angka 26 tes baru dan 41 skenario JVM di atas adalah cakupan di dalam run/build tersebut, bukan jumlah yang ditambahkan ke 139.

**Bukan full completion:** wrapper perlu dihubungkan ke factory model yang benar-benar dipakai server; belum ada hook global bagi model yang sudah dibuat, carrier/spawn/transport Geyser, timing/modifier/behavior lengkap, full registration atau native acceptance. CI Geyser pada commit tepat ditemukan, tetapi download artefak berhenti di blob-storage luar akses sandbox; tidak ada SDK binary Geyser baru atau carrier tebakan. **Belum `.mcpack`, 0 registrasi aktif, coverage item 938 / 1.270 pending / 23 special tetap.** Tidak ada perubahan server/main/Java atau permintaan ulang bahan yang sudah tersedia.

**Adendum event ModelEngine R4.0.6:** [listener/source-only test boundary](../bridge/r406-geyser/README.md) kini mencakup observer host-registerable untuk `AddModelEvent`/`RemoveModelEvent` dari JAR pemilik. Bytecode aktual menempatkan kedua event sebelum commit, sehingga ini lifecycle request observation saja—bukan renderer factory hook atau state-final signal. **12 tes Python Geyser lulus / 28,947 detik**, dua build offline identik; event self-test memakai classes R4.0.6 aktual (**6 JVM cases / 44 checks**) melalui proxy Bukkit/PluginManager. Server dispatch, installed Geyser, client dan listener bootstrap tetap belum diuji; status tetap non-deployable, belum ada pack/carrier/registrasi aktif. [Catalog manifest](bedrock-r406-geyser-registration.json).

## Milestone sebelumnya: file ModelEngine R4.0.6 dari `main` diperiksa langsung

**Permintaan JAR ModelEngine terpenuhi.** File **2.333.728 byte** dari `main` commit **`3b49fff`** memiliki metadata R4.0.6 dan SHA256 `5ace59c01bde6344feb8d5e244c3e73b0525c951a1a31b96c019df4eabd27ca0`. Tidak di-merge/dijalankan/disalin sebagai file tracked pada branch kerja.

**18 public API types / 361 methods / 91 generic method signatures** diperiksa. File memakai nested `DisplayRenderer.Bone` dan satu `ItemStack` tracker per bone; `getStep()` **Boolean**, bukan durasi integer. `RenderParsers` **ada** dengan argumen instance `ModelRendererParser`, bukan `Supplier` R4.1.0. Maka kandidat bentuk lama tidak boleh diartikan seluruh API sama dengan R4.0.4. Tracking viewer bertipe `Player`, bukan UUID yang ditebak.

[Temuan/rincian reproduksi](../bridge/display/MODELENGINE-R406.md) · [Pin source/API aktual](../profiles/bedrock-geyser-full/modelengine-r406-binary-reference.json) · [Audit](bedrock-modelengine.r406-binary-audit.json) · [Receipt](bedrock-modelengine-r406-verification.json).

**92 tes terpilih lulus / 5,590 detik / 0 skip/error/failure**: 25 baru + 35 probe + 32 qualifier, termasuk tiga tes yang membaca JAR pemilik. Audit independen 0,737 detik memverifikasi classfile/Signature/Git blob serta **4.361 file non-Markdown lama byte-identik**, tanpa mengimpor tool proyek. Tidak ada rerun seluruh suite atau tes visual.

API terpilih dari salinan binary kini diketahui; autentikasi vendor, instalasi aktual, semantics parser/thread/timing, producer/transport dan native acceptance belum terbukti. **Jangan meminta ulang file/versi/blueprint yang sudah ada.** Main upload ini belum menyertakan Geyser JAR, tetapi source b1318/dad26db tetap dapat dipakai offline. Semua receipt sebelumnya tetap historis, tidak ditulis ulang. **Tidak ada `.mcpack`/registrasi baru atau perubahan server/main/asset Java.**

## Milestone sebelumnya: qualifier R4.0.6 / b1318 tanpa menebak ABI

[Observasi yang dinormalisasi](../profiles/bedrock-geyser-full/runtime-observation.json) · [Laporan offline](bedrock-owner.runtime-qualification.json) · [Panduan](../bridge/display/RUNTIME-QUALIFICATION.md) · [Referensi](../profiles/bedrock-geyser-full/runtime-compatibility-references.json) · [Receipt tes](bedrock-runtime-qualification-verification.json).

Pemeriksa baru memilih kandidat **berdasarkan classfile yang benar-benar diberikan**, bukan nomor mayor/minor: dokumentasi R4.0.4 memakai `DisplayRenderer.Bone`/satu item tracker; R4.1.0 memakai `DisplayBone`/beberapa `BoneData`, dengan parser/full-update API berbeda. Tidak ada yang otomatis dianggap ABI R4.0.6. **Pada milestone e846704 ini** hash/ABI JAR pemilik belum diperiksa; tindak lanjut upload aktual ada di atas. Tidak ada plugin dijalankan atau registry/queue server disentuh.

Untuk Geyser, qualifier memeriksa API dan lima `BuildData` constants termasuk build **1318** dan commit penuh; label SNAPSHOT saja tidak cukup. Exit 0 hanya jika **dua** file cocok sebagai kandidat review, bukan full-port PASS. Tanpa file hanya observasi/source alignment, exit 2. Receipt terdahulu dan `target.json` tetap historis/pinned agar rekonstruksi deterministik tidak berubah. **Tidak ada coverage baru, registrasi aktif atau `.mcpack`.**

**125 tes terpilih lulus / 248,069 detik / 0 skip/error/failure**: 32 qualifier baru, 35 probe historis, 37 target/geometri, dan 21 display. Dua tes qualifier membaca classfile hasil kompilasi template Geyser asli; fixture lain hanya header, bukan plugin. Regresi display mencakup rekonstruksi eksplisit/offline byte-identik. Seluruh suite repository tidak dijalankan ulang pada langkah ini.

## Milestone display: sampel transformasi dua quaternion

Probe JAR pada milestone historis berikut memakai **referensi R4.1.0**, bukan kontrak universal ModelEngine 4.x. [Qualifier terbaru](../tools/qualify_bedrock_runtime.py) di atas memperhitungkan target R4.0.6 yang kini dilaporkan.

[Implementasi/batasan/reproduksi](../bridge/display/README.md) · [Laporan](bedrock-display-stage.json) · [Indeks](bedrock-display-index.json.gz) · [Receipt 56 tes](bedrock-display-verification.json) · [Evidence](bedrock-display-evidence.json.gz).

- **1.075 actor / 1.185 part / 14.923 face** kini mempunyai hierarchy terpisah untuk `T * L * S * R`, ditambah child basis item-display Java **Y 180°**. Tidak menggabungkan dua quaternion menjadi satu rotasi di luar signed/nonuniform scale.
- **16 properti**, identifier baru `ia_port:me4_<context>`; ABI 13 properti lama tetap utuh. **1.770 artifact lama byte-identik**, termasuk 1.124 model sumber, 359 PNG, 42 metadata, 558 frame dan graph 1.135 entri. **49 whole holds tetap ditahan**, bukan dihapus atau di-clamp.
- **56 tes baru lulus, 0 skip/error/failure, 120,563 detik**. Source API asli dan JOML compile-only digunakan untuk **11 skenario JVM / 661.505 checks / 20.042 sampel / 160.336 titik**. Maximum error pose pada titik uji **0,00028363651540530554 pixel**; bukan batas GPU/universal. Input eksplisit dan rekonstruksi offline byte-identik.
- Audit raw-source terpisah **2,667 detik** memeriksa **4.999 hash artifact**, hierarchy dan geometry/UV/PNG/frame/class. Error geometry statis **0.0** terhadap TEST5 float32, bukan nol error pose/rendering.

**Sampel affine bukan producer/timing adapter.** Outer world/pivot/billboard, semua display entries/viewers, interpolasi/slerp Java, carrier/transport/bootstrap serta modifier dan native acceptance masih harus dihubungkan. Source Geyser tetap tidak memiliki translator Java item-display. NONE/FIXED adalah dua item-context identity yang diperiksa; konteks lain tidak dinyatakan didukung. Envelope effective scale ±16 menolak overflow, tidak merata-ratakan sumbu.

**Full conversion belum selesai; tidak ada `.mcpack`, mapping/plugin siap pasang, registrasi aktif atau perubahan server.** Coverage **938 / 1.270 pending / 23 special** tidak berubah. Receipt suite penuh 927 dan actor 48 di bawah adalah milestone terpisah, bukan diklaim sebagai satu suite gabungan terbaru.

## Milestone actor: native actor dari repaired TEST5 + selector graph terkompilasi

[Implementasi/reproduksi](../bridge/actors/README.md) · [Laporan](bedrock-actor-stage.json) · [Indeks](bedrock-actor-index.json.gz) · [Receipt terbaru](bedrock-actor-verification.json) · [Evidence durable](bedrock-actor-evidence.json.gz).

| Cakupan baru, bukan registrasi live | Hasil |
|---|---:|
| Item-piece TEST5 diproses langsung | **1.124** |
| Native client entity definitions / material parts | **1.075 / 1.185** |
| Face sumber terikat / face pada actor ditahan seluruhnya | **14.923 / 2.752** |
| Whole actor holds: signed-size / overscan-UV | **47 / 2** |
| Original PNG / metadata dipertahankan byte-identik | **359 / 42** |
| Jadwal texture aktif / slot frame lossless | **41 / 558** |
| Seluruh graph CMD dalam katalog / boundary vectors di JVM | **1.135 / 6.823** |
| Skenario JVM katalog-pose / pemeriksaan | **13 / 228.477** |
| Tes Python baru, termasuk compiler dan full-source reconstruction | **48 lulus, 0 skip/error/failure; 179,126 detik** |

Blueprint tidak dipakai untuk mengganti geometry/UV/PNG TEST5: renderer actor baru memakai source item-piece yang telah diperbaiki secara langsung. Rig/782 deklarasi klip pada tahap sebelumnya masih terpisah dan belum diklaim aktif. Katalog memakai carrier/effective item-definition/CMD float32 index 0; threshold vanilla dan MagicCosmetics tetap ada. Dye datang dari komponen aktual, atau default graph `0xA06540` bila absent—bukan warna putih substitusi.

Native data memakai pose lokal tiga sumbu terpisah + RGB penuh + visibility, normal lighting/material intent dan pembagian per-face alpha. **Single TRS belum mengadaptasi shear/right quaternion**; global clock texture, alpha/mip/OIT/tint/lighting/culling/GPU/performance juga belum diterima di client. Envelope posisi ±128 pixel/skala ±16 adalah kontrak build internal yang ditolak bila dilewati, bukan maksimum ModelEngine live yang diketahui.

**Kendala konkret integrasi:** pada source Geyser acuan, Java `item_display`, `block_display`, `marker` belum punya translator; tipe tanpa definition keluar dari translator sebelum `ServerSpawnEntityEvent`. Menambah custom Bedrock definition saja tidak mengatasi ini. Katalog menolak carrier tanpa registered default definition, tetapi **producer, kompatibilitas build ModelEngine/Geyser terpasang dan lifecycle/bootstrap tetap belum tersedia**. Pin sumber/fakta ada di [actor-references.json](../profiles/bedrock-geyser-full/actor-references.json).

Audit raw-source independen **3,025 detik**, tanpa mengimpor converter/builder, mencocokkan **4.997 hash artifact**, seluruh 1.124 source model, 359 PNG, 558 frame, 14.923 face/UV/material dan 15 class Java-21. Error numeric terhadap TEST5 float32 **0.0**, bukan error renderer. Build final identik dengan build pemeriksaan sebelumnya; explicit-input/offline archive/index/report juga identik.

**Tidak ada `.mcpack`, plugin installable atau instalasi server.** **938 kandidat item / 1.270 regular pending / 23 special / 0 registrasi aktif tetap tidak berubah.** Suite penuh 927 sebelumnya tetap receipt terpisah; tidak diklaim sebagai satu suite 975 yang dijalankan ulang pada langkah actor ini.

## Milestone sebelumnya: konversi native rig/clip dan kompilasi public-API pose library

[Implementasi/reproduksi](../bridge/modelengine/README.md) · [Laporan native](bedrock-modelengine-stage.json) · [Indeks](bedrock-modelengine-index.json.gz) · [Laporan library](bedrock-runtime-bridge-stage.json) · [Receipt 927 tes](bedrock-modelengine-verification.json).

| Tindak lanjut aktual | Hasil |
|---|---:|
| Proyek / bone UUID dengan geometri native | **312 / 1.737** |
| Per-texture geometry parts / part cuboid | **430 / 4.306** |
| Deklarasi face sumber dengan numeric witness | **24.231** |
| Klip lengkap native / track / keyframe | **782 / 7.350 / 27.764** |
| Klip ditahan seluruhnya / keyframe asli tetap tersedia | **36 / 1.886** |
| Entri PNG asli tetap byte-identik / body PNG unik | **632 / 397** |
| Library hasil kompilasi / class Java-21 | **1 internal / 11** |
| Definisi item lama ikut dikompilasi, bukan diregistrasi | **15** |
| Skenario JVM public-API test doubles | **19 lulus** |
| Seluruh suite repository yang benar-benar dijalankan | **927 lulus, 0 skip/error/failure; 1.602,497 detik** |
| Item/actor baru diregistrasi, server berubah, native client diuji | **0 / tidak / belum** |

Sumber entity memakai hierarchy UUID/pivot, logical UV per texture, signed extents/UV dan rotasi native—bukan flatten atau offset-center item Java. Artefak ini masih berisi deklarasi source/editor/helper; mana yang benar-benar dirender oleh ModelEngine/TEST5 harus diikat eksplisit. Menyimpan hierarchy bukan alasan merender hitbox/helper atau memilih texture blueprint yang berbeda.

Klip yang belum aman ditahan **seluruhnya**, bukan menghapus orphan bone atau timestamp duplikat supaya file terlihat lolos. Alasan pertama per klip: **23 orphan UUID, 5 melampaui panjang deklarasi, 4 effect animator, 2 global/quaternion, 1 Bezier, 1 step→Catmull**. Hitungan alasan pertama tidak menggantikan seluruh diagnostic ledger sumber, termasuk 49 waktu-channel duplikat. Semua original dan marker timeline tetap disimpan tanpa eksekusi.

Library baru mempertahankan 9 float transform dan 3 kanal RGB 0–255 plus visibility per actor independen; tidak memakai average scale, warna dominan atau quantization hundredths/6-bit. Definisi dipilih hanya untuk route viewer/Java-ID/UUID/tipe yang diumumkan secara eksplisit, initial state memakai `preSpawnConsumer`, dan update tertunda memeriksa revision/lifetime. **Pada milestone ini baru ada sink, belum producer ModelEngine atau renderer actor TEST5.** Renderer/katalog data sekarang tersedia pada tindak lanjut di atas, tetapi belum ada producer yang menghubungkannya ke runtime, bootstrap atau pemasangan server.

Compiler/reference siap direproduksi: [pins](../profiles/bedrock-geyser-full/runtime-bridge-references.json), [802 file source asli + license](../profiles/bedrock-geyser-full/runtime-api-sources.json.gz). API compile-only dibangun menjadi 399 class di scratch; tidak di-shade ke library. Kompilasi source API acuan **bukan verifikasi binary SNAPSHOT terpasang**.

Audit independen **2,545 detik** membaca source TAR/ZIP dan output TAR/JAR tanpa mengimpor tool baru: 1.309 hash artifact, hierarchy/UV, 27.764 nilai keyframe dan 11 class library cocok. Maximum numeric round-trip **7,105427357601002e-15** bukan error GPU. Internal archive/library identik dengan build pemeriksaan sebelumnya. **Coverage item tetap 938 kandidat / 1.270 regular pending / 23 special; belum ada `.mcpack` full atau jaminan tidak ungu-hitam di client.**

## Sumber ModelEngine dari `main` kini tersedia — riwayat intake

Pada pemeriksaan `main` commit **`ed882010d282cd22a3f3dd505cc82b151c2c5f6a`**, ditemukan **[`archive-2026-12-05T101828Z.tar.gz`](../archive-2026-12-05T101828Z.tar.gz)**. Arsip 15.548.358 byte diambil melalui Git, diverifikasi Git blob/SHA256, dan dipertahankan byte-identik pada branch kerja. Ini berbeda dari tautan MediaFire sebelumnya yang tidak berhasil diunduh; bukan klaim isi kedua arsip sama.

| Sumber baru yang diperiksa | Jumlah |
|---|---:|
| Proyek `.bbmodel` / kelompok ModelEngine TEST5 bernama sama | **312 / 312** |
| Konteks generated item-piece Java yang terkait | **1.124**, bukan 1.124 entity utuh |
| Bone / cuboid sumber | **1.737 / 4.379** |
| Klip animasi / keyframe | **818 / 29.650** |
| Entri PNG embedded, tidak harus unik | **632** |
| Kandidat native atau registrasi baru dari pemeriksaan ini | **0** |

**Permintaan sumber blueprint sudah teratasi. Jangan meminta ulang archive ini, kedua arsip ItemsAdder atau ZIP client lama.** Arsip dibaca tanpa ekstraksi; path/link/duplikasi dibatasi. Nested folder Unicode dan struktur group Blockbench 5 ditangani. Semua data asli tetap dalam arsip, bukan diubah menjadi rig tebakan.

**TEST5 tetap baseline visual.** Dibanding seluruh PNG pack, 7 entri byte-identik, 602 sama hasil decode RGBA8 saja, 23 tidak sama dengan full image mana pun. Pembatasan ke kelompok Java yang sama menghasilkan **563 match / 69 belum match**, termasuk **22 entri yang dirujuk face blueprint**. Ini bukan 69 PNG hilang; ada entry editor/companion yang tidak dipakai face. Tidak ada overwrite atau pemilihan texture hanya berdasarkan nama/pixel di kelompok lain. Metadata warna/UV/material tetap perlu pemeriksaan.

**59 animator UUID tidak ada pada outliner, 49 pasangan channel/waktu duplikat dan 4 marker timeline** dicatat sebagai kebutuhan review semantics, bukan otomatis error yang dibuang. Duplikat terdiri dari 39 data-points identik dan 10 berbeda. Interpolasi asli (linear/catmullrom/step/bezier) tetap utuh; tidak ada retarget berdasarkan nama, deduplikasi, pengubahan kurva atau eksekusi script.

Bukti: [pin sumber](../profiles/bedrock-geyser-full/blueprint-source.json) · [audit rinci](bedrock-modelengine.blueprint-audit.json.gz) · [receipt 38 tes intake](bedrock-blueprint-source-verification.json) · [temuan runtime/sumber terkini](bedrock-runtime-source-audit.json) · [reproduksi](../profiles/bedrock-geyser-full/README.md#sumber-modelengine-baru-dari-main-permintaan-blueprint-sudah-terpenuhi). **38 tes / 161,056 detik** lulus, termasuk input eksplisit/offline identik dengan jaringan diblokir. Pemeriksaan TAR/ZIP terpisah **36,945 detik** mencocokkan payload serta 1.124 item-piece/leaf graph tanpa mengimpor tool intake. **828 tes pada bagian equipment tetap hasil historis**, tidak dijalankan ulang pada langkah intake ini.

Source availability bukan exporter, runtime entity bridge, mapping/JAR atau penerimaan renderer. **938 kandidat / 1.270 konteks regular pending / 23 special tetap tidak berubah.** Tidak ada perubahan Java, `main`, plugin live, panel atau otomasi.

## Verifikasi versi, tanpa mengklaim telah memeriksa JAR live

Source acuan Geyser commit `dad26db885a0a5ef53f244a4e1b635b5f275d7a2`:

- Berlabel **2.12.1-SNAPSHOT** pada `gradle.properties`.
- Secara eksplisit mendaftarkan **26.66** pada `GameProtocol.java`, kelas codec `Bedrock_v2225`.
- Kedua body dipin dan diverifikasi berdasarkan Git blob/SHA256. [Provenance dan referensi lain](../profiles/bedrock-geyser-full/references.json).

Ini membuktikan kecocokan **source acuan**, bukan bahwa JAR pemilik identik. Label SNAPSHOT sendiri bisa dipakai banyak build; **laporan terbaru pemilik kini menyebut b1318 / git-master-dad26db**, yang cocok dengan prefix pin. Hash/ABI JAR aktual belum diperiksa. Tidak ada login Bedrock, pemuatan mapping atau pengujian protokol ke server pemilik. Detail perangkat/grafis belum ada, tetapi tidak dijadikan alasan menghentikan build offline. `target.json` dan receipt lama tetap input historis; observasi/qualifier terbaru di atas menggantikan unknown-build untuk intake sekarang.

## Source Java tetap sama

**`ItemsAdder-CLIENT-TEST5-26.3.zip`**, 20.467.595 byte, SHA256:

`0465dd190079ea6d9547f7edd697ed06a5d7fa8c85cbc8e8416c8f66e9f68d81`

[Release Java yang sudah dipublikasikan](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/fb49c79f91d0add9c9bccdecb4810cc41201448e/deliverables/ItemsAdder-CLIENT-TEST5-26.3.zip). Source bisa direkonstruksi offline dan tetap memuat armor, perbaikan senjata, tujuh portal Envy, world/atlas serta TEST2. Format Java **97.1** tidak digunakan sebagai format engine Bedrock.

Semua **5.678 payload sumber tetap byte-identik**. Tahap baru juga menyalin **2.656 PNG** ke path target dan memeriksa setiap crop frame animasi terhadap pixel sumber, tanpa resize/downscale. **21 PNG HUD 16-bit** tetap disalin sebagai file asli, bukan di-reencode menjadi 8-bit. Preservasi file/pixel dan frame turunan model CPU bukan bukti renderer Bedrock sudah bekerja.

## Hasil tahap geometri

| Pemeriksaan | Hasil aktual |
|---|---:|
| Graph item sumber / rentang CMD | 30 / 2.316 |
| Model pack yang terjangkau, termasuk parent | 2.174 |
| Definisi geometri authored yang berhasil dikonversi | **2.118** |
| Part geometri per sprite/tint/material/shade | **2.832** |
| Face yang dikonversi dan diperiksa numeric round-trip | **66.682** |
| Rotasi UV nonzero yang dipertahankan pada face tersebut | **18.420** |
| Face bertint yang dicatat dalam rencana binding | **18.814** |
| Deklarasi face degenerate yang tidak dirender bake Java | **13.190**, tetap tercatat sebagai witness, tidak diaktifkan ulang |
| Model gagal dikonversi dalam tahap yang ditinjau | **0** |
| Model generated-layer pending pada tahap geometri awal | **41**; tahap equipment di bawah menangani 15 custom, menyisakan 26 vanilla |
| Model kosong/special-base yang masih membutuhkan konteks | **15** |
| Error numerik maksimum round-trip CPU | **0,0** pada source yang ditinjau |
| Uji renderer/GPU/client Bedrock | **Belum dilakukan** |

**2.118 bukan jumlah item Geyser yang terdaftar** dan bukan persentase full port yang sudah selesai. Hitungan ini mencakup definisi pendukung/parent pada tahap geometri authored. Angka 41 generated + 15 model kosong/special-base adalah catatan tahap awal; **15 generated custom baru ditangani pada tahap equipment**, berbeda dari 15 model kosong tersebut. Tidak ada pending yang ditutup memakai pengganti vanilla atau mesh palsu. Model lain di luar graph aktif dan vanilla reference models tidak dianggap sudah dikonversi atau boleh dibuang.

### Yang dipertahankan pada tahap ini

- Native geometry JSON `format_version: 1.21.0`, dengan koordinat/pivot/rotasi dan per-face UV rotation yang eksplisit.
- Source logical UV tetap berbasis 0–16; tidak ada resize atau texture atlas downscaling.
- Sprite/material/tint/shade dipisahkan menjadi part. **Tahap texture menyediakan frame/alias; linker baru menyediakan material/controller/attachable bagi 923 konteks kandidat**. Konteks lainnya masih pending; tidak diklaim semua material sudah diterapkan atau teruji di Bedrock.
- Ukuran bertanda pada **51 model** tetap ada; perlu uji native, bukan diubah menjadi absolut untuk menyembunyikan perubahan bentuk.
- UV luar sprite pada **4 model** tetap ditandai:
  - `druid:druid_model/druid_staff`
  - `magiccosmetics:item/topeng/ajul`
  - `modelengine:fx_shadow_slash_3/body`
  - `modelengine:shark_muter_muter/head`
- Intent `force_translucent` TEST2 tetap terkait dengan **10 face**, bukan sekadar membuang flag. Belum ada pembuktian hasil blending/sampling native.
- Ketujuh portal Envy tetap memiliki **42 face visible**, dengan 84 deklarasi sisi degenerate tetap dicatat. Sisi zero-area yang hilang slot texture pada Java tidak dihidupkan ulang sehingga menjadi calon error baru.
- Doombringer Ultimate dan Avarice Evolution masuk tahap konversi geometri. **Evo2 tetap diamond hoe CMD 3–<4** sesuai keputusan sebelumnya; tidak dialias ke Evo1.

Tes inverse convention hanya membandingkan angka geometri/UV/binding intent. Ia tidak membuktikan culling, lighting, framebuffer, alpha sampling, perspektif tangan, animasi atau performa Bedrock. Source yang memiliki UV overscan tidak dijamin aman hanya karena pemeriksaan numeriknya lolos.

## Hasil tahap texture/frame/controller

| Pemeriksaan | Hasil aktual |
|---|---:|
| PNG sumber disalin byte-identik | **2.656** / 14.871.158 byte / 209.524.744 pixel sheet |
| PNG HUD 16-bit tetap asli | **21**, tanpa re-encode |
| PNG sepenuhnya transparan tetap asli | **17**, tidak ditambahi pixel tebakan |
| Metadata PNG dipertahankan | **183**, termasuk satu metadata glint unbound |
| Sprite geometri / dependensi PNG pack | **1.405 / 1.405**, semuanya terdaftar |
| PNG hilang pada binding geometri ini | **0**, bukan klaim semua sistem pack sudah terikat |
| Metadata animasi / animasi efektif | **182 / 180**; dua metadata mempunyai satu frame sehingga Java tidak mengaktifkan animasi |
| Slot frame asli / entri jadwal | **1.375 / 1.370** |
| Tick deklarasi / tick animasi aktif per putaran | **3.141 / 3.129** |
| Metadata `interpolate:true` | **12**; empat berdurasi satu tick tidak memiliki tick antara frame |
| Frame interpolasi RGBA turunan model CPU | **148**, pada resolusi frame asli |
| PNG animasi yang dipakai geometri / berinterpolasi | **125 / 8**; bukan seluruh angka pack-wide di atas |
| Model dengan fragmen binding / JSON render-controller | **2.118 / 2.832** |
| Alias texture yang diperiksa | **7.031** pada seluruh fragmen model |
| Material eksternal pada output tahap texture saja | **2.832**; tahap linker di bawah baru mengikat subset konteks secara eksplisit |

Kode: [`bedrock_textures.py`](../tools/bedrock_textures.py). [Referensi/policy](../profiles/bedrock-geyser-full/texture-references.json) dipin; tes memakai aturan **12 atlas Java 26.3** untuk sprite ownership, bukan 15 atlas versi Java lama. Crop row-major mempertahankan semua slot, termasuk yang tidak dijadwalkan; frame tidak dibalik/di-resize. Jadwal, durasi per entri, indeks berulang dan wraparound dibandingkan dengan state-machine CPU terpisah.

Ada perbedaan penting pada **Java 26.3**: shader interpolasi mencampur **RGBA**, termasuk transparansi, memakai bobot float32 yang dikuantisasi ke 1/1000. Converter membuat intermediate mip-0 berdasarkan aturan itu; bukan algoritma RGB-only versi lama. **Rounding GPU, mipmap Java per level, filtering, blend/sorting, alpha cutoff dan kesamaan visual native belum teruji.** View RGBA 8-bit untuk PNG sumber 16-bit hanya diagnostik; file asli dan semua bit-nya tetap dipertahankan.

JSON controller mengikat alias geometry dan array texture yang benar. Fragmen description menyediakan clock per source/cycle dengan `query.delta_time * 20`, sekali per PNG dalam satu model. **Clock itu belum clock resource global Java**: fase antar-instance/spawn/pause/reload dan Molang native masih perlu integrasi. Output tahap texture sendiri belum memiliki attachable; **tahap linker berikutnya membuat kandidat yang memanggil controller baru dengan material/display**. Dokumen valid secara struktur pemeriksa lokal tidak sama dengan rendering yang sudah diterima client.

Metadata lama `assets/minecraft/textures/misc/enchanted_item_glint.png.mcmeta` tidak mempunyai PNG pasangan dalam pack maupun index vanilla 26.3. File itu tetap disalin dan ditandai **unbound**, bukan dipasangkan ke path glint yang namanya mirip. Tidak memengaruhi hitungan 0 PNG hilang pada 1.405 binding geometri yang ditinjau.

## Hasil tahap material/display/attachable — milestone dasar

| Pemeriksaan | Hasil aktual |
|---|---:|
| Occurrence leaf regular / konteks model+tint unik | **2.527 / 2.208** |
| Occurrence special tetap tercatat pending | **23** |
| Authored model / face dipartisi tanpa kehilangan | **2.118 / 66.682** |
| Part lama / refined material parts | **2.832 / 2.946** |
| Face alpha sumber opaque / cutout / translucent | **36.678 / 19.460 / 10.544** |
| Scan UV-region / full-sprite / opaque / forced | **62.708 / 2.494 / 1.470 / 10** |
| Kandidat attachable dengan seluruh dependensi terhubung | **923**, belum diregistrasi atau diuji native |
| Part controller / animasi pose kandidat | **1.514 / 4.615** |
| Face dalam kandidat yang dibandingkan ke geometri sebelumnya | **46.255**; sisa konteks tidak dikeluarkan parsial |
| Konteks regular yang masih pending | **1.285** |
| Error evaluator CPU konvensi pose lokal | **0**, bukan error renderer Bedrock |
| PNG/frame asli dan frame interpolasi | Sama dengan tahap texture, tidak di-resize/repaint |

Kode: [`bedrock_attachables.py`](../tools/bedrock_attachables.py). [18 fingerprint/fakta sumber](../profiles/bedrock-geyser-full/binding-references.json) dipin; tidak ada body upstream baru yang divendor. Klasifikasi mengikuti alpha **per UV face**, bukan menebak dari nama/seluruh sheet saja. Opaque dan cutout memakai **jalur item cutout Java yang sama**, sehingga tidak memisahkan draw yang tidak perlu atau memakai native opaque material untuk opaque-source item. Routing terkoreksi ini menghasilkan 2.946 part; angka 3.294 dari build awal bukan hasil final.

Kandidat mengikat built-in `entity_alphatest`/`entity_alphablend`, glint variant dan inherited custom `ia_port_blend_glint`. **Alpha cutoff Java 0,1, OIT, lighting/culling/mips/glint dan dukungan custom material pada client belum dibuktikan.** Engine glint PNG merupakan dependency native yang dipin; tidak mengganti/mengarang pasangan untuk metadata Java unbound.

Tint dievaluasi per leaf graph. Provider absent/out-of-range memang mengembalikan white ARGB −1 pada source; berbeda dari mengabaikan dye/potion. **1.131 konteks dye + 8 potion** membutuhkan warna runtime—default tidak dipanggang menjadi warna tetap. Geyser menerjemahkan `customColor`, tetapi aksesnya di held-item Molang belum terbukti. Alasan lain (saling overlap): **50 shade=false, 51 signed-size, 4 UV luar sprite, 41 generated dan 49 vanilla-reference contexts**. Shade=false tidak diubah menjadi fullbright; seluruh konteks berisiko ditahan, bukan hanya part yang gagal dibuang.

Java display left→right fallback diselesaikan **pada tiap ancestor sebelum parent**, dengan clamp translation/scale, tanda kiri, serta hierarchy single-axis sesuai komposisi source. Lima pose kandidat: first-/third-person right/left + head. `gui`, `ground`, `fixed`, `on_shelf` tetap tercatat, tidak dipaksakan menjadi attachable slot. **Owner-bone/camera offset, main/off-hand versus physical handedness, native transform order dan worn rig belum diterima melalui uji client.**

Tujuh portal Envy (42 face visible), Doombringer Ultimate dan Avarice Evolution ada dalam kandidat yang terhubung. Itu **bukan bukti cast/plugin/carrier di server akan memakai kandidat tersebut**. Model+graph Java asli tetap utuh dan Evo2 tidak dialias.

## Milestone equipment: ikon generated, armor pemain dan bounded API source

| Pemeriksaan | Hasil aktual |
|---|---:|
| Kandidat generated baru / kandidat regular gabungan | **15 / 938** |
| Ikon asli terhubung | **15**, termasuk 8 Null/Darkness; PNG 16×16 / 32×32 tidak diubah |
| Layer generated / controller / pose baru | **23 / 23 / 75** |
| Face permukaan / pixel-edge / total baru | **46 / 1.212 / 1.258** |
| Face authored + generated dalam ledger | **67.940**; tidak termasuk worn rig |
| Draw dinonaktifkan setelah bukti seluruh sheet alpha nol | **8**; geometri, PNG dan intent tint sumber tetap ada |
| Crop atlas worn / rig adult-player / rute set-slot | **8 / 4 / 16**, crop lossless 128×64 |
| Definisi Geyser berbatas bawah dan atas | **15 source-only**, 0 extension dikompilasi/dipasang |
| Konteks regular / special yang masih pending | **1.270 / 23**, termasuk 26 generated vanilla |
| Warna GUI native untuk definisi dyeable | **8 belum tervalidasi**, bukan diasumsikan tetap untinted |

Kode: [`bedrock_generated.py`](../tools/bedrock_generated.py), [`bedrock_equipment.py`](../tools/bedrock_equipment.py); [32 fingerprint/fakta referensi](../profiles/bedrock-geyser-full/equipment-references.json). Tidak ada body upstream baru yang dibundel. Seluruh 8.055 artifact linker lama tetap byte-identik; delta equipment tidak mengubah milestone sebelumnya.

Ekstrusi mengikuti generator **Java 26.3**, bukan algoritma merged-span lama: satu face per transisi pixel/direction, UV inset 0,1 texel float32, layer berhenti pada gap, dan union frame aktif. Normalisasi reversed-Y LEFT/RIGHT mempertahankan setiap vertex/UV dan normal; authored signed-size tidak digeneralisasi menjadi absolut. Model 3D authored **tidak diratakan menjadi ikon**. PNG asli dipakai langsung hanya untuk generated GUI statis, single-visible-layer dan transform identity; animasi/tint/transform yang belum ditangani tidak dibekukan atau diabaikan.

Worn router memakai empat **reserved dye RGB**, tidak CMD. Ordinary leather dengan warna tersebut juga memilih set custom, sesuai bridge Java. Delapan crop hanya untuk worn; ikon Dracula/Starlight yang hilang tidak dikarang dari crop itu. Rig memakai inflate/ukuran sumber, logical UV 64×32 dengan PNG 128×64 tanpa resampling, serta branch leather biasa/trim. **Native rig parenting, slim pose, material/dye/trim, hand↔worn switching dan wearer selain pemain belum diterima melalui client.**

Source registrasi memakai lower predicate **AND negated upper predicate** melalui API Geyser, bukan JSON range dengan field `expected:false` yang tidak didukung reader. Carrier/item-definition mengikuti graph; interval tidak dibuat lower-bound-only dan tidak membocor ke reset vanilla. **Hanya 15 generated-icon definitions** yang tercakup; kandidat senjata sebelumnya bukan otomatis diregistrasi. Pada milestone tersebut belum ada compiler Java. Tindak lanjut library sekarang mengompilasi 15 definisi yang sama, tetapi **belum ada event bootstrap/plugin installable, pemuatan extension atau verifikasi komponen snapshot live**.

Ada gate khusus warna ikon: delapan definisi leather membutuhkan dyeable untuk armor; API memakai default icon jika dyed icon tidak diberikan. **Byte PNG yang tetap asli bukan bukti GUI native tidak ikut diwarnai.** Tidak dibuat ikon grayscale/repainted sebagai tebakan. Custom dyeable attachable memakai format **1.21.30**, mengikuti minimum tertulis dokumentasi, bukan contoh lengkap di halaman itu yang masih bernomor lama.

## Yang masih menghalangi pack penuh

1. **Generated items dan GUI:** 26 vanilla generated tersisa, authored GUI dan special-renderer contexts. 15 custom generated tidak berarti semua GUI sudah ditangani.
2. **Texture/animasi:** frame/jadwal/controller kini terhubung pada subset kandidat; pemakaian native, clock global/phase, mip/filtering/material dan kesamaan interpolasi GPU belum selesai.
3. **Display dan armor:** kalibrasi slot/hand/camera, GUI/ground/fixed, penerimaan worn rig pemain, warna ikon dyeable, wearer lain, runtime tint/shade dan material-equivalent. Menyalin GLSL/OptiFine bukan port renderer. 938 kandidat bukan full coverage.
4. **Geyser mapping dan runtime:** seluruh ID, batas rentang/fallback dan state harus sesuai. Subset 15 definisi item dikompilasi; sink pose, 1.075 actor renderer-data dan selector 1.135 entri graph kini tersedia. Producer/carrier-translation ModelEngine yang kompatibel, whole actor holds, mapping item lengkap, bootstrap extension dan uji pemuatan belum selesai. Reader JSON yang ditinjau tidak dengan sendirinya menerapkan seluruh state machine visual Java.
5. **Font/UI, sound dan skill:** named-font/spacing/overlay dan trigger/plugin/entity-carrier integration belum diimplementasikan. Pack source tidak mengungkap seluruh perilaku plugin live.
6. **Uji client:** import/content log, registration log, inventory, held/worn/dropped/entity, skill/animasi, UI, audio dan world. Belum ada pack penuh untuk menjalankan tes tersebut sekarang.

Delapan ikon Dracula/Starlight yang source-nya memang hilang dan Evo2 adalah batas source yang sudah diumumkan, bukan kehilangan baru akibat konversi. Fallback yang diterima tetap dipertahankan; tidak ada artwork lain yang dipinjam/dibuat tanpa izin.

## Reproduksi dan bukti milestone equipment — historis

Bukti full-suite **927 tes** ada pada [receipt native/runtime](bedrock-modelengine-verification.json), [panduan](../bridge/modelengine/README.md), [tes exporter](../tests/test_bedrock_modelengine.py) dan [tes runtime builder](../tests/test_bedrock_runtime_bridge.py). Tindak lanjut actor terbaru memiliki [receipt 48 tes tersendiri](bedrock-actor-verification.json). Angka-angka berikut tetap catatan milestone equipment sebelum kedua tindak lanjut tersebut.

**828 tes repository lulus (1.237,245 detik)**: 639 regresi sebelumnya + **37 target/geometri + 57 texture/frame/binding + 44 linker + 51 equipment**. Fokus equipment: **51 tes / 190,521 detik**. Ini memeriksa converter/source dan regresi Java lama, bukan uji visual/Molang/GPU Bedrock atau compiler Java/Geyser. Input eksplisit dan rekonstruksi offline menghasilkan bundle/arsip/report/index identik.

- Kode empat tahap: [`bedrock_geometry.py`](../tools/bedrock_geometry.py), [`bedrock_textures.py`](../tools/bedrock_textures.py), [`bedrock_attachables.py`](../tools/bedrock_attachables.py), [`bedrock_equipment.py`](../tools/bedrock_equipment.py), helper [`bedrock_generated.py`](../tools/bedrock_generated.py) dan [`bedrock_target.py`](../tools/bedrock_target.py).
- Tes: [`test_bedrock_geometry.py`](../tests/test_bedrock_geometry.py), [`test_bedrock_textures.py`](../tests/test_bedrock_textures.py), [`test_bedrock_attachables.py`](../tests/test_bedrock_attachables.py), [`test_bedrock_equipment.py`](../tests/test_bedrock_equipment.py).
- Socket diblokir dalam tes kedua jalur input/offline. Hash artifact, source preservation, alias/frame, face alpha/partition, tint, inheritance/clamp/handedness/pose, pixel-edge extrusion/UV/winding, source-sized worn rigs, CMD float32 bounds, fresh-only publication, rollback dan concurrent owner-file protection diperiksa.
- Audit equipment terpisah **5,210 detik**: hash **8.140 artifact / 5.678 payload source**; seluruh **8.055 artifact lama** dibandingkan byte-identik dengan arsip linker yang sudah dipublikasikan. Diperiksa ulang 2.656 PNG asli/21 PNG 16-bit, 1.375 crop animasi, hash 148 intermediate, 1.258 face generated, 15 ikon, 8 crop worn, 32 body reference dan **17.770 evaluasi batas graph** tanpa memanggil converter baru. Bukan eksekusi Bedrock.
- Receipt milestone equipment: [bedrock-equipment-verification.json](bedrock-equipment-verification.json). [Receipt 777 tes linker](bedrock-attachable-verification.json), [733 tes texture](bedrock-texture-verification.json) dan [676 tes geometri](bedrock-geometry-verification.json) tetap bukti historis yang tidak diubah. Audit 66.682 alpha witness ada pada milestone linker; bukan diklaim baru dihitung ulang oleh auditor equipment.
- Scratch equipment: `build/bedrock-conversion/final/icons-armor.equipment-stage.tar.gz`, **23.008.204 byte**, SHA256 `2ac7a9ce9e812219ef8ae9478fa66a86fa77a3bdd98ca93c47ae796b84567b33`. Bukan file instalasi/rilis dan tidak divendor; [panduan offline](../profiles/bedrock-geyser-full/README.md) mereproduksinya.
- Indeks delta equipment durable **15.113 byte**, SHA256 `fc331812b5cc2479dcfd675765c66903306e3f8da9efa9ec987c461f307c0f56`; harus dibaca bersama indeks linker dasar **754.116 byte**, SHA256 `ae112c73465a9fe1022e4898da5eecbbdc130b3f32dd795e81b532a31bea01b2`. Delta bukan daftar baru semua konteks. Di dalam arsip, `stage.json` tetap ledger linker; `equipment-stage.json` adalah ledger gabungan.
- **Exit 2** adalah “tahap selesai, full port masih blocked”; bukan PASS full pack. `.mcpack`/`.zip` ditolak. Semua arsip stage tanpa manifest atau mapping/JAR siap pakai; source registrasi subset tidak berarti extension sudah dibuat/dipasang. Suffix khusus stage mencegah penamaan menyesatkan.

### Catatan kontinuitas workspace

Pada awal tahap geometri sebelumnya, checkout lokal ternyata berada pada base lama, dengan salinan file historis, bukan state terakhir yang sudah dipush. Checkout dipulihkan pada **branch yang sama** ke `46e534ae7ac6fc7f7d111c12cc18d19a8e4cdb22`. Enam file yang berbeda dibuktikan byte-identik dengan ancestor; tidak ada perubahan pengguna yang tidak dikenal ditimpa. [Receipt pemulihan](bedrock-workspace-recovery.json).

File preflight yang belum dipush pada langkah sebelumnya tidak ada pada snapshot yang diterima. Karena itu **angka 45/684 tes dari percakapan sebelumnya tidak dipakai sebagai bukti pengujian kode sekarang**. Laporan ini dan receipt saat ini mencerminkan file/test yang benar-benar ada serta dijalankan pada langkah sekarang; status lama “nomor client belum diketahui” sudah diperbarui.

Tidak ada perubahan source/ZIP Java, panel/API/Secrets/workflow, hosting, plugin live, world atau inventory. Tidak ada `iazip`, install/reload/restart. Otomasi tetap nonaktif. **Belum ada janji kualitas 1:1 atau bebas ungu-hitam/invisible sebelum tahap target lengkap dan diuji.**
