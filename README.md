# Perbaikan dan migrasi ItemsAdder

## Permintaan terbaru: full port Bedrock 26.66 / Geyser-Spigot 2.12.1-b1318

**[Status port dan batas pembuktian](reports/BEDROCK-FULL-PREFLIGHT.md)** · [Build offline data/runtime](profiles/bedrock-geyser-full/README.md) · [Verifikasi target](reports/bedrock-target-verification.json) · [Hasil geometri](reports/bedrock-geometry-stage.json) · [Hasil texture/frame](reports/bedrock-texture-stage.json) · [Hasil linker attachable](reports/bedrock-attachable-stage.json) · [Hasil ikon/armor/API source](reports/bedrock-equipment-stage.json) · [Receipt equipment: 828 tes](reports/bedrock-equipment-verification.json) · [Sumber ModelEngine baru: 312 blueprint](profiles/bedrock-geyser-full/README.md#sumber-modelengine-baru-dari-main-permintaan-blueprint-sudah-terpenuhi).

Nomor tepat sudah diterima: **ModelEngine R4.0.6 / Geyser 2.12.1-b1318 (`git-master-dad26db`)**. Prefix Geyser cocok dengan source pin yang mendaftarkan **Bedrock 26.66**; source Gradle tetap berlabel `2.12.1-SNAPSHOT`. **JAR ModelEngine yang diunggah ke `main` kini sudah diperiksa:** [18 type API aktual dan hash file](bridge/display/MODELENGINE-R406.md). Binary Geyser dan instalasi/runtime tetap belum diverifikasi. [Observasi/qualifier terdahulu](bridge/display/RUNTIME-QUALIFICATION.md) tetap bukti historis, bukan alasan meminta ulang ModelEngine. Label Java 26.3 pada Geyser bukan bukti upgrade Paper/JVM. Geometri: **2.118 definisi authored / 2.832 part / 66.682 face** diperiksa numeric round-trip, tanpa meratakan model multi-texture atau membuang rotasi UV/tint intent.

Tahap texture menyelesaikan binding **1.405 sprite geometri** ke PNG sumber yang terdaftar. **2.656 PNG asli disalin byte-identik**, termasuk 21 HUD 16-bit; **1.375 slot frame animasi** dipertahankan, dengan **148 frame interpolasi RGBA turunan** menurut model mip-0 CPU Java 26.3, tanpa resize/repaint.

**Linker material/display/attachable kini tersedia:** semua **66.682 face** dipartisi lossless menjadi **2.946 material parts**, mengikuti alpha region dan pipeline item Java. **923 kandidat attachable** memiliki geometri/texture/material, **1.514 part controller** dan **4.615 animasi pose lokal** yang saling terhubung. Tujuh portal, Doombringer Ultimate dan Avarice Evolution termasuk kandidat; belum diuji tampilannya di Bedrock.

**Tahap ikon/armor kini menambah 15 kandidat**, termasuk delapan ikon asli Null/Darkness, tanpa menggambar ulang atau mengambil ikon dari sheet armor. Ekstrusi mengikuti pixel tepi Java 26.3: **1.258 face baru**, total **938 kandidat regular**. Delapan crop worn **128×64** mempertahankan pixel atlas sumber; empat rig pemain mengarahkan 16 kombinasi set-slot. **15 definisi API Geyser berbatas bawah dan atas** kini ikut dikompilasi pada library pendukung di bawah; belum ada bootstrap extension, registrasi aktif atau mapping lengkap.

**Belum ada `.mcpack` atau mapping Geyser siap pakai.** **1.270 konteks regular + 23 occurrence special** masih pending, termasuk 26 generated vanilla yang belum mendapat adapter. Dye/potion runtime, shade=false dan signed/overscan geometry tidak diganti putih/fullbright atau dipotong sebagian. Warna ikon dyeable, slot/camera dan worn rig, state/fallback Geyser, font/UI/efek, clock global serta material/alpha cutoff/glint/mip/GPU parity tetap perlu integrasi dan uji native. Arsip internal bukan full pack dan tidak diserahkan sebagai hasil siap pakai.

**Pada milestone equipment, 828 tes repository lulus**: 639 regresi lama + 37 target/geometri + 57 texture + 44 linker + **51 ikon/armor/API source**. Audit terpisah memeriksa **8.140 file**, membandingkan seluruh 8.055 artifact lama byte-identik, serta mengecek ekstrusi dan **17.770 evaluasi batas registrasi**—bukan uji visual/GPU Bedrock. Pack Java di bawah tetap utuh; Evo2 tidak dialias dan otomasi tetap nonaktif.

### Terbaru: producer target R4.0.6 sudah diimplementasikan dan dikompilasi

[Implementasi/cara build](bridge/r406/README.md) · [Laporan build](reports/bedrock-r406-producer-stage.json) · [Receipt tes/preservasi](reports/bedrock-r406-producer-verification.json). Adapter sekarang membaca bone di callback parser asli, menyalin snapshot immutable, mempertahankan parser Java, serta mengelola FIFO dan lifetime connection/world/viewer. Selector lengkap **1.135 threshold → 1.075 target native + 49 whole holds**, ABI **16 properti**, dikompilasi bersama adapter terhadap **JAR R4.0.6 pemilik + SDK Bukkit/Spigot 1.20.1**, tanpa stub.

Temuan penting ditangani dalam kode: parser **v1_20_R1** menambah **Y-π pada left quaternion sebelum scale**, terpisah dari Y-π item renderer setelah right quaternion. Dua quaternion/skala bertanda/RGB penuh tidak diratakan. **26 tes Python baru**, dua build offline identik, dan **41 skenario JVM / 28.620 checks per build** lulus, termasuk data-holder asli JAR pemilik dan 8.000 titik matriks target packet. Pengujian ini tidak menjalankan plugin/server/client atau membuktikan visual native.

Regresi terpilih terbaru: **139 lulus / 141,888 detik / 0 skip/error/failure**, bukan full-suite run. Audit independen **0,541 detik** memeriksa 43 class milik proyek dan menjaga **4.368 file non-Markdown lama byte-identik**. Angka 26 tes baru dan 41 skenario JVM di atas adalah cakupan di dalam run/build tersebut, bukan jumlah yang ditambahkan ke 139.

**Belum full `.mcpack`.** Wrapper bekerja melalui renderer factory API publik; belum mengintersep seluruh factory model server yang ada. Carrier/transport Geyser, client-time interpolation, modifier/behavior lain, full registration dan native acceptance tetap terbuka. Data SDK Geyser dari CI commit yang tepat ditemukan, tetapi unduhannya gagal pada redirect blob-storage di luar akses sandbox; tidak diganti API core palsu. Tidak ada server/main/asset Java berubah, atau permintaan ulang versi/blueprint/JAR ModelEngine.

### Milestone sebelumnya: JAR ModelEngine dari `main` sudah diperiksa

**`ModelEngine-4.0.6.jar` ditemukan pada `main` commit `3b49fff`**, 2.333.728 byte; metadata cocok dengan **R4.0.6**. Pemeriksaan read-only kini mencakup **18 type API / 361 method publik / 91 generic method signatures**. Tidak ada class plugin dimuat/dijalankan atau JAR disalin ulang ke branch kerja.

Kontrak aktual memakai `DisplayRenderer.Bone` dan satu `ItemStack` tracker per bone. **`getStep()` adalah Boolean, bukan durasi integer.** `RenderParsers` sudah ada, tetapi menerima **instance parser**, bukan `Supplier` seperti R4.1.0. Jadi tidak cukup mengganti asumsi R4.1.0 dengan seluruh dokumentasi R4.0.4. [Temuan, batasan dan cara audit](bridge/display/MODELENGINE-R406.md) · [Pin API aktual](profiles/bedrock-geyser-full/modelengine-r406-binary-reference.json) · [Laporan](reports/bedrock-modelengine.r406-binary-audit.json) · [Receipt](reports/bedrock-modelengine-r406-verification.json).

**92 tes terpilih lulus / 5,590 detik / 0 skip/error/failure** (25 baru + 67 regresi probe/qualifier); tiga tes baru benar-benar membaca JAR pemilik. Audit independen mencocokkan seluruh surface terpilih dan **4.361 file non-Markdown lama tetap byte-identik**. Bukan full-suite atau native rendering test.

Permintaan binary ModelEngine terpenuhi; **jangan meminta file/versi/blueprint yang sama lagi**. Yang ada pada upload main ini baru ModelEngine, bukan Geyser-Spigot. Source Geyser b1318/dad26db tetap acuan offline. Ini pemeriksaan file/API, **bukan producer/transport, `.mcpack` atau acceptance runtime baru**; coverage dan rilis Java tetap sama.

### Milestone sebelumnya: qualifier ModelEngine R4.0.6 / Geyser b1318

Pemeriksa baru membandingkan **dua** bentuk API dokumentasi (nested bone lama versus `DisplayBone/BoneData` baru), mewajibkan versi metadata ModelEngine **R4.0.6**, dan memeriksa **lima konstanta core Geyser** untuk build/commit yang dilaporkan. Dua bentuk API sama-sama cocok atau tidak cocok tidak dipilih otomatis. JAR tidak dieksekusi/dimuat, server tidak diubah. **Pada milestone e846704 ini binary aktual belum diperiksa**; tindak lanjut setelah upload main ada di atas. Dokumentasi R4.0.4/R4.1.0 sendiri tetap bukan bukti ABI R4.0.6.

**125 tes terpilih lulus / 248,069 detik / 0 skip/error/failure**: 32 qualifier baru dan 93 regresi probe/target/geometri/display. Bukan rerun full suite. [Detail/cara pemeriksaan privat](bridge/display/RUNTIME-QUALIFICATION.md) · [Laporan versi/source terbaru](reports/bedrock-owner.runtime-qualification.json) · [Receipt tes/preservasi](reports/bedrock-runtime-qualification-verification.json). Tidak ada perubahan coverage atau `.mcpack` pada langkah ini; hasil internal tidak diserahkan sebagai full pack.

### Milestone display: adaptor dua rotasi

Pemeriksa historis pada milestone ini memakai dokumentasi resmi **R4.1.0**, bukan semua ModelEngine 4.x. Versi pemilik kini sudah diketahui R4.0.6; gunakan qualifier terbaru di atas untuk pemeriksaan binary.

**Adaptor sampel dua quaternion kini dibangun untuk 1.075 actor / 1.185 material parts**, mempertahankan urutan **translation → left rotation → signed scale → right rotation → item-display Y 180°**. Geometri/UV TEST5 tidak diganti; **1.770 artifact sebelumnya byte-identik**, termasuk 359 PNG, 558 frame dan graph 1.135 entri. ABI baru 16 properti memakai identifier terpisah, tanpa menimpa ABI lama atau membuat registrasi aktif.

**56 tes baru lulus / 120,563 detik, tanpa skip/error/failure**. Acuan JOML asli menguji **20.042 sampel / 160.336 titik**; maximum error pose pada titik uji **0,000284 pixel** (dibulatkan), bukan error native/GPU. Audit terpisah memeriksa 4.999 hash artifact, 14.923 face/UV dan 6 class library baru; source geometry tetap numeric-identik. Input eksplisit dan rekonstruksi offline identik.

**Belum full pack.** Adaptor ini belum menghubungkan ModelEngine ke carrier/spawn Geyser, belum meniru timing/slerp Java atau menguji renderer native. Semua 49 geometry holds dan gate item/armor/UI/clock/material tetap terbuka; **938 kandidat / 1.270 regular pending / 23 special / 0 registrasi aktif tidak berubah**. Tidak ada `.mcpack`, install/reload/restart atau perubahan rilis Java. Suite 927 dan 48 sebelumnya tetap receipt historis terpisah.

[Implementasi, batasan dan reproduksi](bridge/display/README.md) · [Laporan](reports/bedrock-display-stage.json) · [Indeks](reports/bedrock-display-index.json.gz) · [Receipt 56 tes](reports/bedrock-display-verification.json).

### Milestone actor: renderer langsung dari TEST5 dan selector CMD terkompilasi

Sekarang **1.075 native actor definitions / 1.185 material parts / 14.923 face** terikat langsung ke model dan texture **TEST5**, termasuk UV scythe yang sudah diperbaiki. **359 PNG asli dan 558 slot frame dari 41 animasi texture** dipertahankan; tidak mengganti artwork dengan texture blueprint yang berbeda. **49 actor / 2.752 face** masih ditahan seluruhnya karena 47 signed-size dan 2 overscan-UV, bukan dihilangkan atau di-clamp.

Katalog Java mempertahankan **seluruh 1.135 entri graph carrier**, termasuk fallback dan leaf plugin lain. **6.823 boundary/range vectors dan 13 skenario JVM / 228.477 pemeriksaan** lulus; dye memakai RGB penuh dan default graph asli, bukan warna putih paksa. **48 tes baru lulus / 179,126 detik, tanpa skip/error/failure**; suite penuh 927 sebelumnya tetap receipt terpisah. Audit raw-source independen mencocokkan 4.997 hash artifact, geometry/UV/material dan 15 class Java-21.

**Belum `.mcpack` atau plugin siap pasang.** Source Geyser acuan belum mempunyai translator Java `item_display`; mendaftarkan custom Bedrock entity saja tidak membuatnya bekerja. Producer/transport/lifecycle yang sesuai build ModelEngine/Geyser, adapter lain dan native acceptance masih diperlukan. **938 kandidat item / 1.270 regular pending / 23 special / 0 registrasi aktif tetap tidak berubah.**

[Detail renderer, kontrak dan reproduksi](bridge/actors/README.md) · [Laporan](reports/bedrock-actor-stage.json) · [Indeks actor/graph](reports/bedrock-actor-index.json.gz) · [Receipt terbaru](reports/bedrock-actor-verification.json).

### Milestone sebelumnya: exporter rig/animasi dan library pose terkompilasi

Kini ada **converter native**, bukan hanya audit input: **312 rig / 1.737 bone UUID**, **430 geometry parts / 24.231 deklarasi face**, serta **782 klip lengkap / 27.764 keyframe**. **36 klip / 1.886 keyframe** ditahan seluruhnya jika semantics belum terpetakan; semua blueprint dan **632 entri PNG asli** tetap byte-identik. Tidak ada retarget berdasarkan nama, penghapusan waktu duplikat, baking Bezier atau penggantian texture TEST5.

**Library pose Java juga sudah dikompilasi** terhadap source API Geyser yang dipin: 13 properti per actor independen, tiga skala terpisah, RGB penuh 0–255, initial pre-spawn state, revision guard dan pemisahan viewer/UUID. **19 skenario JVM dengan API test doubles lulus.** Pada milestone ini baru ada sink data, **belum producer ModelEngine atau plugin siap pasang**; catalog/renderer actor merupakan tindak lanjut terpisah di atas. 15 definisi item lama ikut dikompilasi, bukan diregistrasi. Tidak ada `plugin.yml`/`extension.yml` atau `.mcpack` palsu.

**Seluruh 927 tes repository dijalankan dan lulus, 0 skip/error/failure, 1.602,497 detik.** Audit raw-source/archive/JAR terpisah memeriksa 1.309 hash artifact, hierarchy/UV/keyframe serta 11 class Java-21. Ini bukti file/CPU/kompilasi, **bukan penerimaan renderer Bedrock atau JAR Geyser terpasang**. **938 kandidat / 1.270 regular pending / 23 special tetap tidak berubah.**

[Detail dan reproduksi](bridge/modelengine/README.md) · [Laporan native](reports/bedrock-modelengine-stage.json) · [Indeks](reports/bedrock-modelengine-index.json.gz) · [Laporan library](reports/bedrock-runtime-bridge-stage.json) · [Receipt milestone 927 tes](reports/bedrock-modelengine-verification.json).

### Sumber ModelEngine baru sudah ditemukan dan diperiksa — riwayat intake

`main` commit **`ed882010`** menambahkan **[`archive-2026-12-05T101828Z.tar.gz`](archive-2026-12-05T101828Z.tar.gz)**: **312 `.bbmodel`, 1.737 bone, 818 klip animasi, 29.650 keyframe, 632 entri PNG tertanam**. Seluruh 312 kelompok ModelEngine TEST5 memiliki blueprint bernama sama; sumber disimpan byte-identik pada branch kerja. **Permintaan upload blueprint sudah terpenuhi**, tidak perlu meminta arsip yang sama lagi.

[Temuan sumber/runtime diperbarui](reports/bedrock-runtime-source-audit.json) · [Audit sumber rinci](reports/bedrock-modelengine.blueprint-audit.json.gz) · [Receipt intake: 38 tes](reports/bedrock-blueprint-source-verification.json). **Pada langkah intake, 38 tes baru lulus**, termasuk rekonstruksi offline identik; suite 828 equipment saat itu tetap bukti historis. Audit TAR/ZIP terpisah mencocokkan 1.124 item-piece/leaf graph. **Intake tersebut belum melakukan konversi**: perbedaan tekstur, animator UUID dan waktu keyframe dicatat tanpa overwrite, retarget atau penghapusan. Exporter/library dan suite 927 terbaru dijelaskan di atas. Jumlah kandidat/pending di atas tidak berubah. Tidak ada perubahan `main`, pack Java, atau server.

## Rilis Java terbaru: armor di badan dan pemeriksaan ikon — kedua versi

**[ARMORFIX Java 1.21.11](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/fb49c79f91d0add9c9bccdecb4810cc41201448e/deliverables/ItemsAdder-CLIENT-ARMORFIX-1.21.11.zip)** · **[TEST5 Java 26.3](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/fb49c79f91d0add9c9bccdecb4810cc41201448e/deliverables/ItemsAdder-CLIENT-TEST5-26.3.zip)** · **[Diagnosis, batasan dan cara tes](reports/CLIENT-ARMOR-FIX.md)** · [Build ulang offline](profiles/client-armor-repair/README.md).

Pemilik memilih perbaikan **badan dan ikon yang artwork aslinya tersedia**. Penghubung renderer untuk **Null, Darkness, Dracula dan Starlight** dibuat di kedua pack, memakai atlas/kode warna dye yang sudah ada. Bukan sekadar mengembalikan ikon CMD atau rename shader lama secara buta.

- **Di badan:** 4 set / 16 slot diarahkan ke texture asli. Shader memakai interface vanilla masing-masing versi, menjaga jalur leather biasa, trim, fog, lightmap dan glint target. Equipment harus tetap `minecraft:leather` dengan dye asli; pack tidak mengubah data item server.
- **Inventory:** 8 ikon Null/Darkness yang lengkap tetap utuh. **8 PNG ikon Dracula/Starlight tidak ditemukan** pada pack, `generated (1).zip` dan kedua arsip sumber; ikon tersebut **tetap vanilla**, tidak digambar ulang/diganti set lain.
- **Seluruh payload lama selain label pack byte-identik.** 9 resource tambahan: equipment, shader/helper dan 4 carrier PNG yang menyalin seluruh piksel sumber tanpa resampling. Geometri, UV model, PNG asli, animasi, slash, particle, suara, dan shader legacy tidak diubah.
- **639 tes lulus**, termasuk **55 regresi baru**. Compiler terpisah meluluskan **132 compile/link shader termasuk kontrol vanilla**, bukan eksekusi Minecraft/GPU. [Receipt](reports/client-armor-verification.json).

**Ganti pack lama, jangan ditumpuk.** Perbaikan senjata, portal Envy, world/atlas dan TEST2 bake sudah termasuk. Tampilan/cast setelah patch tetap perlu tes pemilik. Emissive berbasis mod, shader emote, custom glowing-cutout dan ikon yang hilang belum selesai. Tidak ada perubahan server/panel/hosting/world; otomasi tetap dibatalkan.

## Baseline: kapak/hoe vanilla — dua senjata diperbaiki

**[WEAPONFIX Java 1.21.11](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/346e13444b5d22eee6cd51208f931be50f8ccd3f/deliverables/ItemsAdder-CLIENT-WEAPONFIX-1.21.11.zip)** · **[TEST4 Java 26.3](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/346e13444b5d22eee6cd51208f931be50f8ccd3f/deliverables/ItemsAdder-CLIENT-TEST4-26.3.zip)** · **[Diagnosis, batasan dan cara tes](reports/CLIENT-WEAPON-FIX.md)** · [Build ulang offline](profiles/client-skill-repairs/README.md).

**Doombringer Ultimate (DIAMOND_AXE CMD 2)** dan **Avarice Evolution (DIAMOND_HOE CMD 2)** kembali memilih model custom setelah sisi yang kehilangan texture slot diperbaiki. Bukan sekadar membatalkan fallback: berbeda dari portal Envy, 26 face yang bermasalah ini memang dirender.

- **24 binding kapak** mengikuti bagian healthy dengan UV sama dan material berpiksel identik. **2 binding + 2 UV penutup gagang scythe** direkonstruksi dari segmen kongruen dalam model yang sama. Tidak ada PNG atau geometri diubah.
- **5 payload berubah per ZIP**; seluruh PNG, animasi/frame/timing, suara, particle, shader, atlas dan 7 mapping portal Envy tetap. World/atlas fixes v2 serta workaround bake TEST2 tetap dibawa; audit 26.3 masih 0 kegagalan bounds.
- **Avarice Evolution 2 (DIAMOND_HOE CMD 3) tetap hoe vanilla**, sesuai pilihan **“Perbaiki yang tersedia dulu”**. Modelnya tidak tersedia pada pack maupun kedua arsip sumber `main`; tidak disamakan ke Evo1 dan tidak diklaim sudah pulih.
- **584 tes lulus**, termasuk **34 regresi senjata baru**. Rekonstruksi offline kedua ZIP identik; [receipt verifikasi](reports/client-weapon-verification.json).

**Pilih sesuai versi client, ganti pack lama—jangan ditumpuk.** Hasil visual/cast setelah patch belum diuji di Minecraft/GPU; shader legacy dan warning lama masih terbuka. Tidak perlu `iazip` atau mengubah server untuk uji lokal. Otomasi tetap dibatalkan.

## Portal Envious Whisper Evolution — baseline sebelum perbaikan senjata

**[ENVYFIX Java 1.21.11](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/be756e5a8659914b43341f1c8c6bb12366138141/deliverables/ItemsAdder-CLIENT-ENVYFIX-1.21.11.zip)** · **[TEST3 Java 26.3](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/be756e5a8659914b43341f1c8c6bb12366138141/deliverables/ItemsAdder-CLIENT-TEST3-26.3.zip)** · **[Diagnosis dan cara tes](reports/CLIENT-ENVY-PORTAL-FIX.md)** · [Build ulang offline](profiles/client-skill-repairs/README.md).

Ditemukan **7 tahap portal Evolution (PAPER CMD 61011–61071, langkah 10)** masih menunjuk `minecraft:item/paper` dalam **v2 maupun TEST2**. Fallback lama salah menilai slot `#missing` pada sisi nol-luas sebagai artwork hilang; kedua renderer justru melewati sisi itu. Model dan PNG portal asli sudah lengkap, sehingga kini **tujuh mapping asli dipulihkan**, bukan diberi gambar pengganti.

- **Hanya 2 payload per ZIP berubah:** tujuh leaf `paper.json` dan label pack. Seluruh **2.252 model JSON**, PNG, UV, geometri, animasi, particle, suara dan shader tetap byte-identik.
- Semua 30 graph / 2.316 rentang CMD dan batasnya dipertahankan; hanya tujuan tujuh leaf yang salah dikembalikan. Crossbow STICK 9011 dan 61 part ModelEngine Envy Evolution tidak diubah.
- World/atlas fixes v2 tetap lolos pada 1.21.11; TEST3 tetap membawa workaround bake TEST2 dan **0 kegagalan bounds** dalam audit 26.3.
- **550 tes lulus**, termasuk **35 regresi portal baru**; kedua ZIP bisa direkonstruksi offline identik. [Receipt verifikasi](reports/client-envy-portal-verification.json).

**Gunakan sesuai versi, ganti pack lama—jangan ditumpuk.** Log TEST2 terbaru tidak lagi memuat exception bounds TEST1, tetapi pemilik masih melaporkan skill seperti kertas. Log itu tidak mencantumkan CMD efek; **hasil cast/visual setelah pemulihan ini belum diuji**. Shader armor/emote, warning lama dan 154 fallback lain tetap terbuka. Tidak ada perubahan server/panel/hosting/world; otomasi tetap dibatalkan.

## CLIENT TEST 2 — baseline perbaikan bake Java 26.3 (sebelum pemulihan portal)

**[Unduh TEST 2](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/31bda461d76e74ccb095feae4b5279fb6e806fee/deliverables/ItemsAdder-CLIENT-TEST2-26.3.zip)** · **[Diagnosis, batasan dan cara tes](reports/CLIENT-TEST2-26.3.md)** · [Build ulang offline](profiles/client-26.3/README.md).

Log pemilik memastikan TEST 1 gagal membangun seluruh definisi **`stone_sword`** dan **`leather_horse_armor`** karena pembacaan transparansi melewati batas PNG. Ini terjadi sebelum masuk server. Pemeriksa baru mereproduksi kedua persegi panjang error persis dan menemukan satu pemicu tambahan yang tertutup exception pertama.

- **10 sisi / 3 model** (Druid Staff, Shadow Slash, kepala hiu) mendapat alias material `force_translucent` yang khusus melewati scan bermasalah; **bukan** mengubah semua material menjadi translucent.
- **4 file berubah**, termasuk label pack. **5.665 payload lainnya identik**, seluruh PNG, numeric UV, geometri, frame/timing dan 30 graph CMD dipertahankan. Tidak ada fallback baru atau penghapusan efek.
- Audit berlapis kini membuat **TEST 1 FAIL** (10 sisi / 3 model / 2 definisi item), lalu **TEST 2 0 kegagalan batas gambar** dalam simulasi; aturan atlas/world tetap lolos.
- **Batas penting:** klasifikasi material berubah pada 10 sisi. UV luar sprite sengaja dipertahankan; tepi tekstur, blending dan sorting masih perlu tes client. Ini bukan klaim semua artwork/efek sudah benar.

**515 tes otomatis lulus**, termasuk **48 regresi bake baru**; rekonstruksi offline menghasilkan ZIP identik. Verifikasi ZIP terpisah memastikan preservasi, bukan menjalankan renderer.

**Untuk uji terbaru gunakan TEST5 di atas; TEST2 tetap baseline historis.** TEST 2 khusus client Java 26.3 / format 97.1, ZIP lengkap **20.433.791 byte**. Log TEST2 berikutnya tidak memuat exception bounds TEST1, tetapi skill portal masih kertas; pemulihannya ada di TEST3. Belum ada penerimaan runtime seluruh komponen; shader armor/emote dan warning particle/sound lama tetap terbuka. Otomasi tetap dibatalkan, tanpa perubahan plugin/server/hosting/world.

## TEST 1 — kandidat historis yang gagal bake pada uji pemilik

**Klarifikasi pemilik: buat pack seperti v2, tetapi versi 26.3 dulu; bukan upgrade server sekarang.** **[Unduh ZIP client TEST 1](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/5148cf11003244e6e9b93a23f5e02f9e7531f5ba/deliverables/ItemsAdder-CLIENT-TEST1-26.3.zip)** · **[Cara uji, perubahan dan batasan](reports/CLIENT-TEST1-26.3.md)** · [Build ulang offline](profiles/client-26.3/README.md).

Dibangun langsung dari **OPTIMIZED v2 yang sudah bekerja**, bukan dari ZIP sumber server lama. Tidak perlu output generator baru atau runtime Paper/ItemsAdder 26.3 untuk **membuat/mencoba pack client secara lokal**. Pack mempertahankan 30 graph item / 2.316 rentang CMD v2, bukan mapping named `item_model` source bundle yang berbeda.

- Format target **97.1**; 80 dependensi atlas vanilla lama ditangani lewat 72 relokasi byte-identik + 8 PNG lama yang disalin utuh. Bukan sekadar ganti metadata.
- 23 leaf special-renderer kepala/shield memakai transformasi target. Custom regular mesh tidak ikut diputar.
- **2.644 PNG asli, 2.252 model JSON, 182 animasi, 296 OGG dan semua file shader lama tetap identik.** Hanya 5 file asli diubah; tidak ada file asli dihapus, downscale, crop, pemangkasan frame atau perubahan CMD.
- Audit target: **12 atlas, 6.125 root model, 2.118 state blok**; 0 konflik atlas, 0 sumber atlas/dependensi quad hilang. Ini pemeriksaan statis, bukan hasil menjalankan client.

**467 tes otomatis lulus**, termasuk 48 regresi baru untuk port client 26.3. Build ulang offline identik; pemeriksaan arsip terpisah membuktikan preservasi aset.

**Uji pemilik: TEST 1 / Java 26.3 menampilkan beberapa item ungu-hitam** di menu `Item Explorer: Sword` dan hotbar. Log berikutnya menetapkan penyebab bake di luar batas PNG; lihat **[perbaikan TEST 2](reports/CLIENT-TEST2-26.3.md)**. Audit atlas-only dan 467 tes saat TEST 1 dibangun tidak mencakup kegagalan itu. Angka dan receipt historis di bagian ini bukan penerimaan runtime.

**TEST 1 belum diterima secara runtime. Shader armor/emote legacy masih belum di-port/diikat oleh pipeline 26.3; menyimpan bytes bukan bukti efeknya bekerja.** Warning lama tetap dilaporkan. TEST 1 khusus Java 26.3; v2 tetap untuk 1.21.11. Tidak perlu mengubah server produksi untuk diagnosis ini.

**Otomasi panel tetap dibatalkan.** Server yang dilaporkan masih Paper 1.20.1 build 196 + ItemsAdder 3.5.1; tidak ada panel/API, `iazip`, restart, hosting atau world yang diubah. [Readiness server sebelumnya](reports/CLIENT-26.3-READINESS.md) kini merupakan panduan untuk **tahap integrasi server berikutnya**, bukan penghalang pembuatan ZIP client ini.

## OPTIMIZED v2 — baseline perbaikan konflik atlas world Java 1.21.11

**Untuk uji terbaru gunakan ARMORFIX 1.21.11 di atas; sudah mencakup WEAPONFIX/ENVYFIX.** V2 tetap input historis untuk reproduksi; seluruh perbaikannya dipertahankan.

**[Unduh ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip](deliverables/ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip)** · **[Diagnosis, cara uji, checksum dan batasan](reports/CLIENT-OPTIMIZED-V2-1.21.11.md)**

**Ganti OPTIMIZED v1 dengan v2; jangan ditumpuk.** Log client pemilik membuktikan model world pada v1 ditolak karena sprite blok terbaca dari atlas item. Pemeriksaan lama melewatkan aturan **item-first lookup** dan **satu atlas per leaf model**. Hasil 360 tes/verifikasi lama tidak cukup untuk menerima rendering; rekomendasi lama “tidak perlu ZIP pengganti” sudah dibatalkan oleh bukti runtime ini.

- Simulasi baru mereproduksi **35 model blok ditolak / 2 model item campuran**, cocok dengan log. Setelah patch: **0 / 0**; ID sprite dengan atlas ganda **204 → 0** di seluruh 15 atlas.
- Hanya **dua definisi atlas dan deskripsi pack** berubah. **5.658 payload lainnya identik**: seluruh **2.644 PNG, 2.252 model JSON, 182 metadata animasi, 296 OGG**, UV, slash, particle, font, shader dan graph item/CMD tetap utuh.
- Seluruh **5.639 ID sprite dan resource fisiknya tetap tersedia**. Sembilan sprite blok dikeluarkan dari atlas item; 195 registrasi noncanonical dikeluarkan dari atlas blok, bukan file artwork dihapus. Seluruh 1.369 pengurangan registrasi optimasi sebelumnya tetap berlaku.
- Cakupan baru: **1.168 definisi blok / 2.136 root blok**, **1.505 definisi item / 4.014 root item biasa**, 64 base special untuk parent/particle. Cakupan WORLDFIX **1.918 state** tetap lolos.
- **419 tes lulus**, termasuk **59 tes regresi atlas v2**; [receipt verifikasi lengkap](reports/client-atlas-ownership-verification-1.21.11.json) mencatat suite dan build ulang.

**Pemilik sudah melaporkan v2 bekerja pada tes lokal; log v2 baru dan delivery dari server belum diverifikasi.** Peringatan slot `particle` (1.244 root dalam checker), 10 rujukan sound hilang dari log, artwork/fallback lama dan shader armor/emote belum diselesaikan oleh patch atlas. Atlas item tetap besar; tidak ada janji FPS/loading. Error Realms/skin/network dan kick anticheat terpisah, tidak ditangani dengan mengubah server.

Instruksi regresi atlas historis memakai **OPTIMIZED v2 - ATLAS OWNERSHIP FIX**; untuk uji terbaru, pilih **ARMORFIX 1.21.11** dan cek world, armor, senjata serta skill portal. **Jangan hapus world atau jalankan `iazip`.** Tidak ada perubahan server, hosting, otomasi atau kedua ZIP server. Target upgrade server + client 26.3 tetap terpisah.

Arsip forensik: [optimasi v1](reports/CLIENT-OPTIMIZED-1.21.11.md) · [verifikasi ulang v1 yang kemudian dikoreksi](reports/CLIENT-OPTIMIZED-RECHECK-1.21.11.md). Bytes dan checksum historis dipertahankan, bukan dianggap pack v1 sudah benar secara runtime.

## Audit sebelum optimasi: loading vanilla berat / freeze

**[Hasil audit performa WORLDFIX 1.21.11](reports/CLIENT-PERFORMANCE-1.21.11.md)** · **[Data JSON](reports/client-performance-1.21.11.json)** · **[Inventaris tekstur](reports/client-performance-1.21.11.textures.csv)** · **[Inventaris model](reports/client-performance-1.21.11.models.csv)**

Pemilik melaporkan loading lama sampai freeze dan meminta semua slash, model 3D, animasi, particle serta komponen tetap utuh. Audit read-only menemukan **1.369 PNG terdaftar di atlas blok dan item sekaligus**; luas frame pack masing-masing **100,52 juta / 85,54 juta piksel**, belum termasuk vanilla. Ada kanvas 2048² yang lebih dari 99% transparan dan sheet animasi sampai 1024 × 13312. Atlas item ditambahkan saat recovery 1.21.11, sementara atlas blok lama yang luas tetap dipertahankan; ini kandidat utama beban tambahan, **belum penyebab freeze yang terukur pada client**.

**Pada tahap audit read-only tersebut, belum ada asset/ZIP yang diubah.** Pemilik kemudian menyetujui optimasi atlas di bagian terbaru di atas. `latest.log` client dan informasi GPU/RAM tetap diperlukan untuk membuktikan penyebab freeze dan hasil runtime. **319 tes lulus pada tahap audit** (285 sebelumnya + 34 audit performa). Angka 285/319 di laporan historis mencatat verifikasi tahap tersebut, bukan sertifikasi performa Minecraft.

## Perbaikan sebelumnya: blok dunia ungu-hitam

**[Arsip WORLDFIX v1 untuk rollback](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/c05ad9152babea4582bd416c82b5cfb88adebebe/deliverables/ItemsAdder-CLIENT-WORLDFIX-1.21.11.zip)** · **[Diagnosis dan hash historis](reports/CLIENT-WORLDFIX-1.21.11.md)**. Gunakan **OPTIMIZED v2** di atas untuk uji terbaru; seluruh perbaikan WORLDFIX sudah termasuk.

Pemilik melaporkan pack sebelumnya berhasil reload tetapi objek dunia masih ungu-hitam. Ditemukan **1.169 kombinasi blockstate yang tidak terpetakan** pada jamur, chorus, dan note block; ini belum tercakup oleh audit item sebelumnya. Lima definisi vanilla dipulihkan dengan data **1.21.11** yang dipin. Semua **1.918 kombinasi** dari enam keluarga blok yang dioverride kini lolos pemeriksaan cakupan dan dependensi atlas block; fire tidak diubah.

**Ini satu ZIP lengkap untuk menggantikan FALLBACK lama.** Semua graph item, PNG, model, font, sound dan atlas tetap identik dengan fallback v1. **285 tes lulus, build ulang identik; hasil visual WORLDFIX baru masih perlu diuji di lokasi yang sama.** Tidak ada perubahan world, server, atau hosting. Khusus client **1.21.11**, bukan pack 26.3.

## Tahap sebelumnya: fallback sementara yang dipilih pemilik

**[Arsip ZIP fallback v1](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/blob/e580acea2512495361270f687179c23897440fb8/deliverables/ItemsAdder-CLIENT-FALLBACK-1.21.11.zip)** · **[Laporan historis dan konsekuensi](reports/CLIENT-FALLBACK-1.21.11.md)**

Sesuai pilihan **“Buat fallback sementara”**, 161 rentang CMD yang rusak kini memakai graph vanilla material yang sama. **2.155 rentang sehat, seluruh angka CMD, dan 2.644 PNG tetap tidak berubah.** Hanya 10 definisi material dan label deskripsi pack yang diubah pada salinan baru; recovery lama tidak ditimpa.

**Verifikasi tahap v1: 258 tes lulus; build ulang identik. Audit cabang item modern: 0 dependensi model/texture bermasalah.** Ini pengganti tampilan sementara, **bukan pemulihan artwork asli atau audit lengkap dunia**. Inventaris model lain tetap melaporkan 44 temuan di luar graph item tersebut. Pemilik kemudian melaporkan reload berhasil tetapi world masih bermasalah; gunakan OPTIMIZED v2 terbaru di atas yang sudah mencakup WORLDFIX. Server/hosting belum diubah oleh agent. Khusus **client 1.21.11**, bukan migrasi 26.3.

## Recovery sebelumnya: ZIP client dari hasil `/iazip` yang diunggah

**[Unduh ItemsAdder-CLIENT-RECOVERY-1.21.11.zip](deliverables/ItemsAdder-CLIENT-RECOVERY-1.21.11.zip)** · **[Panduan, hash dan batasan](reports/CLIENT-RECOVERY-1.21.11.md)**

Salinan `generated (1).zip` dari `main` sudah diperbaiki untuk menangani kegagalan client **1.21.11**: enam file shader text/leash dihapus, 30 tabel material dikonversi ke graph modern, dua batas reset CMD float32 diperbaiki, path ModelEngine dinormalisasi, atlas item ditambahkan, dan empat jalur PNG Flamos dipulihkan. Seluruh 2.640 PNG asli tetap identik. Ini **pack client**, berbeda dari dua ZIP `SERVER-FILES` di bawah.

**Verifikasi saat recovery dibuat: 228 tes lulus dan build ulang identik. Audit aset recovery sebelum fallback tetap FAIL:** 161 rentang CMD menjangkau dependensi hilang/invalid. Daftar tepatnya tersedia dalam [laporan recovery](reports/CLIENT-RECOVERY-1.21.11.md); rentang CMD bukan jumlah item terdaftar. **Belum diuji di Minecraft/GPU, belum dipasang ke hosting/server.** Tidak ada placeholder untuk menyembunyikan artwork yang tidak tersedia. Recovery 1.21.11 ini **tidak mengganti target upgrade server + client 26.3**.

Input pemilik, `main`, sumber server, dan dua bundle server lama tidak diubah. ZIP diambil langsung dari repo, sehingga Secrets/panel tidak perlu diakses untuk pekerjaan ini.

## Otomasi akses Pterodactyl (read-only)

[Setup Client API dan GitHub Actions](docs/PTERODACTYL-AUTOMATION.md) tersedia untuk mengambil `generated.zip`, menerapkan **hotfix shader-only** pada salinan, dan mengirim **artifact terenkripsi**. Request tetap **disabled**. Pemilik kemudian membatalkan otomasi panel; jangan melanjutkan setup atau mencoba kredensial dari catatan historis tersebut. Otomasi tidak menjalankan `iazip`, restart, tulis file server, atau upload hosting live. Jalur otomatis hanya mempublikasikan ciphertext; berbeda dari ZIP yang kemudian pemilik unggah sendiri ke repo publik dan salinan recovery di atas.

Ada 36 tes automation berbasis mock dalam 639 regresi tahap Java (tetap termasuk dalam suite 828 tes milestone equipment), bukan uji panel atau renderer Minecraft. [Bootstrap GitHub Actions berhasil](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/actions/runs/47166361464): validasi lulus, akses panel dilewati karena request disabled. Workflow belum diubah untuk menjalankan converter penuh 1.21.11; jangan menganggap hotfix shader-only sebagai migrasi format.

## Diagnosis shader client 1.21.11

Log memastikan **`rendertype_text` dan `rendertype_leash` gagal dikompilasi** (`FogColor` didefinisikan ulang, `linear_fog` tidak tersedia), sehingga Minecraft membatalkan resource pack. Pendaftaran 1.055 item di server bukan bukti reload client berhasil.

[Alat/panduan shader-only](reports/CLIENT-RELOAD-1.21.11.md) tetap tersedia sebagai diagnosis terisolasi dan telah dijalankan pada salinan ZIP aktual. Tool itu mengubah hanya enam file shader, bukan model/format. **CLIENT-RECOVERY** adalah hasil konversi input; **CLIENT-OPTIMIZED v2** di bagian paling atas menggabungkan substitusi vanilla yang dipilih pemilik, perbaikan blockstate WORLDFIX, optimasi registrasi atlas, dan perbaikan konflik pemilik atlas tanpa pengurangan aset baru. Efek custom terkait nonaktif; artwork hilang, armor/emote lama, dan penerimaan client tetap belum selesai.

## Pilih target yang sesuai

| Target | File server | Panduan |
|---|---|---|
| **Java 26.3 — server dan client** | [ItemsAdder-SERVER-FILES-26.3.zip](deliverables/ItemsAdder-SERVER-FILES-26.3.zip) | [Panduan migrasi 26.3](profiles/java-26.3/README.md) |
| Java 1.20.1 — baseline yang diperbaiki | [ItemsAdder-SERVER-FILES-1.20.1.zip](deliverables/ItemsAdder-SERVER-FILES-1.20.1.zip) | Bagian di bawah |

> **Audit tekstur sumber server: BELUM LOLOS.** Pada ZIP **SERVER-FILES-26.3** (bukan client TEST 2), **145 dari 1.055 item mempunyai dependensi model/texture rusak atau hilang**. PNG bisa valid tetapi tetap muncul ungu-pink karena rujukannya salah. [Laporan audit dan daftar item terdampak](reports/TEXTURE-AUDIT-26.3.md). **639 tes alat lulus; audit aset paket server 26.3 tetap FAIL.** Tidak ada klaim bahwa pack sudah berhasil dirender client.

**Keduanya adalah file server, bukan `generated.zip` untuk pemain.** Versi 26.3 memakai format resource **97.1**, 1.055 item model bernama, native equipment, dan shader leash yang diport. Perubahan tersedia secara reproduktif melalui `tools/migrate_26_3.py`; hasil sumber migrasi berada di dalam ZIP agar ribuan aset tidak diduplikasi lagi di Git. **639 tes otomatis lulus**: 41 tes baseline 1.20.1, 40 tes migrasi 26.3, 27 tes audit dependensi tekstur, 34 tes hotfix shader sementara, 36 tes automation read-only, 50 tes recovery/audit ZIP client 1.21.11, 30 tes fallback sementara, 27 tes blockstate/world fix, 34 tes audit performa read-only, 41 tes optimasi atlas v1, 59 tes aturan/preservasi atlas v2, 48 regresi client TEST 1 26.3, 48 regresi bake/preservasi TEST 2, 35 regresi pemulihan portal Envy, 34 regresi perbaikan model kapak/hoe, dan 55 regresi penghubung armor/validasi shader di kedua versi.

Untuk 26.3, gunakan build ItemsAdder yang secara eksplisit mendukung 26.3 beserta config/dependency versi tersebut. **Jangan memakai JAR/config 3.5.1.** Tidak ada server atau Minecraft client yang dijalankan di workspace ini; lihat laporan batasan di [`reports/verification-26.3.json`](reports/verification-26.3.json). Artwork yang hilang dari arsip tetap dilaporkan.

---

## Baseline Minecraft Java 1.20.1

Target dari log awal: **Paper 1.20.1, ItemsAdder 3.5.1**. Langkah di bawah **khusus 1.20.1**, bukan runtime 26.3.

## Unduh dan status

**Paket pemasangan:** [`deliverables/ItemsAdder-SERVER-FILES-1.20.1.zip`](deliverables/ItemsAdder-SERVER-FILES-1.20.1.zip)

> **Ini file untuk SERVER, bukan resource pack client. Jangan unggah ZIP ini ke Dropbox sebagai resource pack.**
> Pack yang dikirim ke pemain harus merupakan `generated.zip` hasil `/iazip` di server.

- Sumber yang sudah diperbaiki tersedia di folder [`ItemsAdder/`](ItemsAdder/).
- Arsip masukan `archive-2026-12-03T153809Z.tar.gz` tetap utuh sebagai pembanding/backup.
- Pemeriksaan sumber: **0 error pada aturan validator**, **181 peringatan** yang tetap dilaporkan.
- **41 tes baseline lulus** (639 tes total bersama penghubung armor/validasi shader, perbaikan model kapak/hoe, pemulihan portal Envy, client TEST 1/TEST 2 26.3, profil server 26.3, audit tekstur, hotfix shader, automation, recovery client 1.21.11, fallback sementara, world fix, audit performa, optimasi atlas dan perbaikan kepemilikan atlas v2). Tes baseline mencakup regresi perbaikan, ZIP rusak, respons HTML, redirect unduhan, dan pack host yang tidak cocok dengan hasil build.
- **Belum teruji di Minecraft client.** Arsip masukan tidak berisi `output/generated.zip`, JAR ItemsAdder/server, atau log client. Tes otomatis bukan bukti pack berhasil diterapkan oleh Minecraft.
- Link Dropbox lama dipertahankan, **bukan dianggap sudah berisi hasil perbaikan**. File pada host belum diubah dan unduhan Dropbox belum diverifikasi dari lingkungan ini.

## Yang benar-benar diperbaiki

1. `surthar:hellrider_slash_5`: `resourcr` → `resource`, sehingga `material: PAPER` dan ID `28611` terbaca.
2. `paladin:holy_wings_clean_5`: hapus suffix `#_MzK2MjSzsDC2NDEzswQA` pada **model_path**. File modelnya sudah ada; bukan filename yang perlu dicari/dihapus.
3. **44 bentrok CustomModelData pada material PAPER** dipindah ke ID kosong, dengan tetap menjaga ID pemilik lama di cache arsip:

   | Item yang dipindah | ID lama | ID baru |
   |---|---|---|
   | 7 `illusionist:illusion_impact_*` | 2873–2879 | 31001–31007 |
   | 32 efek `flamos:*` yang bentrok | 1–10, 12–33 | 32001–32010, 32012–32033 |
   | 5 efek `archer:archer_bow_spirit*` yang bentrok | 2223–2227 | 33001–33005 |

   `reaper`, `doombringer_axe`, dan `wrath` tetap memakai ID lamanya. Semua ID eksplisit lain dipertahankan. ID `2007` pada empat armor `null_armor` **tidak** diubah: material helmet/chestplate/leggings/boots berbeda, sehingga bukan bentrok.
4. Metadata sumber `pack.mcmeta`: `pack_format: 34` → **15**, sesuai resource pack Java 1.20/1.20.1. Format salah saja belum terbukti sebagai penyebab kegagalan yang dilaporkan; metadata **hasil `/iazip`** tetap harus diperiksa.
5. Kedua `protect-file-from-unzip` dimatikan agar `/iazip` menghasilkan ZIP standar yang dapat diperiksa. Logging peringatan item dinyalakan.
6. Typo texture `surthar_texture/hellrider_dash1` diarahkan ke file yang tersedia, `hellrider_dash_1.png`.
7. `impact_5 _e.png` → `impact_5_e.png`; folder model `Sacred Slice` → `sacred_slice` agar path resource valid.
8. **34 file texture Dragon Warrior** yang tersarang dua kali dipindah ke lokasi yang dirujuk modelnya. Tidak mengganti artwork.
9. Salinan lama Mage `config/` dan `resourcepacks/` dihapus dari paket perbaikan; versi aktif `configs/` dan `resourcepack/` dipertahankan. Arsip asli tetap menyimpan keduanya.
10. `null_head` memakai penulisan material `PAPER`; empat nilai `animation.frametime` pecahan dinormalisasi ke **2 tick**.

Rincian: [`reports/changes.json`](reports/changes.json) dan [`reports/model-id-migrations.json`](reports/model-id-migrations.json).

**Jika MythicMobs/skill/plugin lain merujuk angka CustomModelData secara langsung**, sesuaikan 44 ID tersebut di plugin terkait. Konfigurasi itu tidak ada di arsip ini. Referensi berdasarkan ID ItemsAdder `namespace:item` tidak berubah. Item lama yang menyimpan angka bentrok dapat perlu diberikan ulang; jangan mengubah semua PAPER ber-ID rendah secara global karena ID lama tetap dimiliki item lain.

## Pasang dengan aman

### 1. Backup, lalu ganti sumber — jangan hapus data pemain

1. **Stop server.** Backup seluruh `plugins/ItemsAdder` sebelum memasang.
2. Ekstrak paket `ItemsAdder-SERVER-FILES-1.20.1.zip` di lokasi sementara.
3. Ganti **hanya** `plugins/ItemsAdder/contents/` dengan `ItemsAdder/contents/` dari paket. Pindahkan folder lama ke lokasi backup **di luar** `plugins/ItemsAdder/`; jangan menyisakan YAML lama di subfolder plugin.
4. Salin `ItemsAdder/config.yml` yang diperbaiki. Jika konfigurasi server sudah berubah sejak arsip dibuat, gabungkan pengaturan baru Anda, khususnya URL hosting, alih-alih menimpanya tanpa memeriksa.
5. `ia_gui.yml` dan `lang/` disertakan tanpa perubahan fungsional. Pertahankan modifikasi lokal yang lebih baru bila ada.
6. **Pertahankan `plugins/ItemsAdder/storage/` milik server.** Paket ini sengaja tidak membawa cache/runtime atau data pemain lama. Jangan menghapus seluruh `storage/`, cache blok, maupun world. Jangan mengganti seluruh folder plugin dengan folder baru yang tidak memiliki data tersebut.
7. Sumber resource pack ModelEngine yang disebut di `config.yml` **tidak ada** dalam arsip ini. Biarkan sumber ModelEngine yang asli di server; jangan menggantinya dengan folder kosong.

### 2. Muat ulang dan bangun pack di server

Nyalakan server, lalu jalankan sebagai admin (tanpa `/` jika lewat console):

```text
/iacleancache items
/iareload
/iazip
```

Tunggu `/iazip` selesai. Ambil **`plugins/ItemsAdder/output/generated.zip`** dari server (ikuti path yang dicetak plugin bila berbeda).

- Pastikan `resourcr`, suffix `holy_wings_clean_5#...`, dan bentrok 44 ID di atas tidak muncul lagi.
- Jangan memakai ZIP hasil build lama.
- Jangan sekadar men-zip folder `ItemsAdder` dan menganggapnya pack client. ItemsAdder harus menghasilkan override item, font, atlas, dan armor sesuai konfigurasi/cache server.
- Jika runtime Java bermasalah, gunakan Java 17 yang sesuai Paper 1.20.1. Mengganti Java saja tidak membuktikan resource pack sudah benar.

### 3. Ganti file yang benar-benar diunduh pemain

Konfigurasi menggunakan `external-host`, **bukan self-host**. Jadi `/iazip` tidak otomatis memperbarui Dropbox.

1. Unggah **`generated.zip` yang baru** ke hosting resource pack Anda.
2. Jika mengganti file yang lama, pastikan URL lama sekarang mengunduh **bytes file baru**. Jika mendapat link baru, ubah `resource-pack.hosting.external-host.url` di `plugins/ItemsAdder/config.yml`.
3. Link harus bisa diakses pemain tanpa login dan memberikan file ZIP, bukan halaman preview/HTML. Cek dengan **GET**, bukan hanya HEAD atau pesan server “URL is valid”.
4. Biarkan hanya **satu** metode hosting aktif. Jangan menyalakan self-host dengan `127.0.0.1` untuk pemain dari internet.
5. Jalankan `/iareload`, lalu kirim ulang pack dengan `/iatexture <nama_pemain>` atau reconnect.
6. Hindari pack lain yang menimpa pack ItemsAdder. Minecraft 1.20.1 hanya memakai satu server resource pack pada satu waktu; periksa juga pengirim pack dari `server.properties`, proxy, atau plugin lain.

## Verifikasi sampai benar-benar keload

### A. Periksa hasil build dan host

Opsional di komputer/server dengan Python 3.11+:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
# Tambahan untuk seluruh suite tes, termasuk enkripsi automation:
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r requirements-automation.txt

.venv/bin/python tools/check_itemsadder.py source ItemsAdder --report reports/source-validation.json

# Ganti path ini dengan generated.zip BARU yang diambil dari server.
.venv/bin/python tools/check_itemsadder.py zip /path/ke/generated.zip --report reports/generated-pack.json

# URL harus diberi tanda kutip agar karakter & tidak diproses shell.
# Pilih nama --download baru; pemeriksa tidak menimpa file yang sudah ada.
.venv/bin/python tools/check_itemsadder.py url 'URL_UNDUHAN_PACK_ANDA' \
  --download build/downloaded-pack.zip \
  --expected /path/ke/generated.zip \
  --report reports/hosted-pack.json
```

Di Windows gunakan `.venv\Scripts\python.exe` sebagai pengganti `.venv/bin/python`.

Validator memeriksa root ZIP, format 15, CRC, JSON, PNG/animasi, path ilegal, ukuran, dan hash. Perbandingan `--expected` mencegah pengujian tanpa sadar terhadap ZIP host yang sudah usang. **Kelulusan pemeriksa tetap bukan uji render Minecraft/GPU.**

### B. Bedakan kegagalan unduh dengan kegagalan menerapkan pack

1. Gunakan **Minecraft Java 1.20.1** sebagai baseline, sementara tanpa OptiFine/Iris/shader/mod/pack tambahan.
2. Uji `generated.zip` yang sama secara lokal: taruh di `.minecraft/resourcepacks/`, pilih pada menu Resource Packs, masuk world, lalu reload dengan `F3+T`. Jangan memakai ZIP file-server.
3. Jika lokal berhasil, aktifkan **Server Resource Packs: Enabled** pada entri server, reconnect, dan pastikan pack baru benar-benar diunduh serta diterapkan. Bandingkan bytes host dengan hasil build; bila perlu bersihkan **hanya cache pack server terkait**, bukan seluruh folder Minecraft.
4. Coba memberi item `surthar:hellrider_slash_5`, `paladin:holy_wings_clean_5`, dan pasangan efek yang sebelumnya bentrok melalui `/iaget`. Pastikan model yang memiliki artwork tampil sesuai item.
5. Kriteria selesai: **unduhan ZIP baru berhasil, resource reload client berhasil, dan model uji tampil**. Pesan server `[Init] Loaded successfully`/`Resourcepack URL is valid` saja tidak cukup.

Jika belum lolos, kirim:

- **`generated.zip` yang benar-benar dikirim ke pemain** (dan hasil build baru bila berbeda).
- **`.minecraft/logs/latest.log` dari CLIENT**, segera setelah percobaan gagal, beserta versi client. Log startup Paper saja tidak menunjukkan error render/atlas/shader client.
- Potongan log `/iareload` dan `/iazip` jika build server masih error.

## Batasan arsip yang masih terbuka

Laporan lengkap: [`reports/source-validation.json`](reports/source-validation.json). Tidak ada placeholder yang disisipkan untuk menyembunyikan aset hilang.

- **119 model item yang dirujuk tidak ada** dalam arsip (sebagian besar icon skill), ditambah **8 texture icon armor** yang tidak ada. Beberapa model juga merujuk texture Druid/aset lain yang tidak disertakan. Ini dapat menghasilkan missing texture walaupun reload pack berhasil. Perlu file artwork asli atau pack lama yang masih lengkap untuk memulihkannya dengan benar.
- Ada **6 lokasi legacy/raw pack** dan **11 peringatan aset dengan target sama**. Folder tersebut dipertahankan, bukan diaktifkan/dipilih salah satunya secara sembarang. Hasil penggabungan `/iazip` perlu diperiksa; inventory validator mencakup file-file ini tetapi tidak mengklaim plugin pasti memuatnya.
- Total batas atas piksel frame texture melebihi atlas 8192×8192. Tidak semua texture pasti masuk atlas blok, tetapi jika client menampilkan `StitcherException`, `Unable to fit`, atau masalah memori, optimasi resolusi/atlas perlu dilakukan berdasarkan log client. Kompresi PNG/ZIP tidak mengurangi ukuran atlas GPU. Artwork belum diturunkan resolusinya secara diam-diam.
- Ada override shader `rendertype_leash`. Struktur JSON-nya bisa dibaca, tetapi kompilasi shader di GPU/client belum diuji. Jika log memuat `Failed to load required shader programs`, gunakan nama shader dari log untuk memperbaikinya, bukan menghapus semua fitur armor/emote tanpa diagnosis.
- Cache/ID di server mungkin sudah berubah setelah arsip dibuat. Periksa log setelah instalasi; jangan menghapus data server secara menyeluruh untuk menghilangkan warning.

## Tes dan membuat ulang paket server

Dari checkout repository (arsip asli diperlukan untuk tes regresi):

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python tools/check_itemsadder.py source ItemsAdder --report reports/source-validation.json
.venv/bin/python tools/package_server_files.py
```

Paket server dibuat deterministik, disertai SHA-256, tanpa `storage/` atau `output/`. Tool packaging **tidak** menggantikan `/iazip`.
