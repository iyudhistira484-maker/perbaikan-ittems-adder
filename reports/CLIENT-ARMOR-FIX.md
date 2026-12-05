# Armor di badan + pemeriksaan ikon — ARMORFIX 1.21.11 / TEST5 26.3

## Pack pengganti lengkap

| Client | ZIP pengganti | Mencakup |
|---|---|---|
| **Java 1.21.11 / resource 75.0** | [ItemsAdder-CLIENT-ARMORFIX-1.21.11.zip](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/fb49c79f91d0add9c9bccdecb4810cc41201448e/deliverables/ItemsAdder-CLIENT-ARMORFIX-1.21.11.zip) | WEAPONFIX + portal Envy + world/atlas v2 |
| **Java 26.3 / resource 97.1** | [ItemsAdder-CLIENT-TEST5-26.3.zip](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/fb49c79f91d0add9c9bccdecb4810cc41201448e/deliverables/ItemsAdder-CLIENT-TEST5-26.3.zip) | TEST4 + portal Envy + workaround bake TEST2 |

Kedua ZIP dipublikasikan pada commit immutable `fb49c79f91d0add9c9bccdecb4810cc41201448e`. [Descriptor ARMORFIX](../deliverables/ItemsAdder-CLIENT-ARMORFIX-1.21.11.zip.download.json) dan [descriptor TEST5](../deliverables/ItemsAdder-CLIENT-TEST5-26.3.zip.download.json) mencatat checksum/rekonstruksi. Unduhan GitHub terautentikasi telah dibandingkan byte-per-byte, CRC dan identitas shader hasil compile. Hosting anonim/delivery Minecraft belum diuji. Binary tidak diduplikasi di checkout terkini; semua input build offline tetap ada.

**Perbaikan tampilan saat dipakai untuk empat set tersedia dibuat di kedua pack. Ikon yang tidak mempunyai PNG asli belum dipulihkan.** Ini kandidat uji client; belum ada Minecraft/GPU atau hasil visual pemilik setelah patch.

| Set | Tampilan di badan | Ikon inventory |
|---|---|---|
| **Null** | Jalur baru untuk helmet/chestplate/leggings/boots, kode warna `#94007b` | Empat ikon asli yang tersedia tetap dipakai |
| **Darkness** | Jalur baru untuk empat slot, `#08080c` | Empat ikon asli yang tersedia tetap dipakai |
| **Dracula** | Jalur baru untuk empat slot, `#4e1946` | **Empat PNG ikon hilang; masih vanilla** |
| **Starlight** | Jalur baru untuk empat slot, `#532424` | **Empat PNG ikon hilang; masih vanilla** |

Pemilik memilih **“Keduanya”**: periksa badan dan ikon **yang aset aslinya tersedia**. Tidak ada gambar ikon baru, peminjaman dari set lain, perubahan skin atau klaim semua ikon sudah pulih.

## Penyebab dan perbaikan yang dibuat

### 1. Armor saat dipakai tidak mengikuti graph ikon

Model/CMD item inventory berbeda dari equipment yang dirender pada karakter. Pack lama masih mempunyai atlas armor dan shader `rendertype_armor_cutout_no_cull`, tetapi pipeline target **1.21.11 dan 26.3 memakai `core/entity`**, bukan nama shader lama itu. Texture equipment modern juga berada di `textures/entity/equipment`, bukan hanya `textures/models/armor` lama.

Memulihkan CMD, menyalin PNG saja, atau mengganti nama shader lama secara buta tidak cukup. Shader target kedua versi mempunyai interface berbeda: import, lokasi varying, layout uniform, lightmap, dan pada 26.3 tambahan jalur glint/OIT. Semua referensi dipin berdasarkan commit/Git blob/hash dalam [referensi](../profiles/client-armor-repair/references.json); ini inspeksi mirror sumber, bukan menjalankan client Mojang.

Patch memakai **penghubung kompatibilitas berbasis warna dye** yang sudah dideklarasikan konfigurasi asli. Equipment `minecraft:leather` untuk layer **`humanoid` dan `humanoid_leggings`** diarahkan ke texture penghubung. Shader memakai empat warna yang sama untuk memilih bagian atlas asli. Tidak perlu mengganti statistik, material, data item atau server.

**Penting:** shader equipment tidak menerima CMD item. Item harus tetap menggunakan equipment `minecraft:leather` dan mengirim warna dye aslinya. Leather biasa yang diberi salah satu dari empat warna tepat itu juga memilih set custom—batasan pendekatan warna lama, bukan pemilihan aman berdasarkan namespace/CMD. Data item hidup dari server belum diperiksa dalam sesi ini.

### 2. Gambar asli tidak dipotong, diturunkan resolusinya, atau digambar ulang

Untuk setiap layer tubuh/leggings ditambahkan:

- **Carrier utama 832×64:** seluruh atlas lama **768×64 disalin lengkap**, ditambah texture leather vanilla target **64×32** di ruang terpisah. Tidak ada resize/resampling; metadata dan semua piksel atlas lama ikut disalin.
- **Carrier overlay 65×32:** seluruh overlay vanilla target **64×32** disalin lengkap, ditambah satu kolom penanda di luar gambar asli.
- Penanda hanya berada di ruang baru, bukan mengubah piksel asli. Shader memetakan UV ke gambar logis dan membatasi sampling pada tepinya, agar tidak mengambil penanda atau tile tetangga.

Empat set custom mengambil piksel atlas asli **tanpa tint dye** sesuai `use_color: false`. Untuk warna lain, leather biasa tetap menggunakan **piksel vanilla target**: base diwarnai dye dan overlay tidak diwarnai, dalam dua pass terpisah. Bukan memakai texture leather lama yang berbeda warnanya. Horse armor dan layer baby pada 26.3 tidak diubah.

Semua tile yang direview memiliki metadata **satu frame**, tanpa flag emissive shader vanilla. Metadata/PNG lama tetap utuh; layout animasi lain ditolak builder, bukan diam-diam dibekukan. Sidecar `_e`/OptiFine tetap tersedia tetapi efek emissive berbasis mod tersebut **belum diport/dijamin**.

### 3. Shader baru dibatasi, bukan mengganti seluruh perilaku entity

- `entity.vsh`/`entity.fsh` dibangun dari **vanilla versi target masing-masing** dengan penyisipan yang dapat dibalik persis ke sumber vanilla.
- Kode armor hanya aktif pada kombinasi define armor yang relevan, **ukuran carrier dan penanda piksel tepat**. Texture entity/armor lain mengikuti jalur vanilla. Tidak ada sampler atau uniform block baru yang membutuhkan binding server/client mod.
- Lighting depan/belakang dihitung tanpa membagi dengan warna dye—kanal nol pada Null tidak menghasilkan pembagian nol. Lightmap, alpha cutout, fog, trim dan glint target tetap mengikuti kode vanilla.
- Jalur OIT, emissive, texture matrix dan kombinasi non-armor tidak menjalankan cabang penghubung. Hasil preprocessing **58 pasangan shader non-armor identik secara token** dengan vanilla pada varian unik yang diverifikasi.
- Shader outline juga diberi penanganan terbatas untuk carrier agar tidak membaca seluruh atlas sebagai satu skin. **Mask alpha leather vanilla baseline dipertahankan.** Warna outline/team menggantikan atau tidak menjamin dye item; **silhouette cutout custom per-set untuk efek glowing belum dipulihkan**. Tidak ada klaim seluruh efek outline telah mengikuti skin custom.
- Enam file shader legacy tidak dihapus/diubah. Shader emote legacy masih belum diport. Mod shader lain dapat menimpa core shader ini; tes baseline memakai vanilla tanpa mod/shader/resource pack lain.

## Ikon inventory: delapan tetap menunggu sumber asli

Pencarian mencakup checkout sumber, pack client, `generated (1).zip` terbaru pada `main`, serta dua arsip sumber (masing-masing 4.022 file). `main` yang diperiksa: **`82034e9781889e7fa9c1e5578e27278ceb6ecd2d`**.

File yang dirujuk tetapi tidak tersedia:

```text
assets/draculaset/textures/armor/dracula_helmet_icon.png
assets/draculaset/textures/armor/dracula_chestplate_icon.png
assets/draculaset/textures/armor/dracula_leggings_icon.png
assets/draculaset/textures/armor/dracula_boots_icon.png
assets/starlight/textures/armor/starlight_helmet_icon.png
assets/starlight/textures/armor/starlight_chestplate_icon.png
assets/starlight/textures/armor/starlight_leggings_icon.png
assets/starlight/textures/armor/starlight_boots_icon.png
```

Texture **layer badan** Dracula/Starlight tersedia dan digunakan untuk perbaikan di badan, tetapi bukan bukti bahwa PNG **ikon inventory** tersedia. Tidak dilakukan crop skin untuk membuat ikon pengganti. Fallback delapan ikon tetap eksplisit sehingga tidak berubah menjadi missing-texture ungu/hitam.

Delapan ikon Null/Darkness sudah mempunyai model, PNG dan mapping yang valid. Layer tint indeks 0-nya transparan; artwork berada di layer 1. Semua file/map tersebut tetap byte-identik, bukan diklaim baru dipulihkan.

[Manifest diagnosis, warna, piksel, keputusan pemilik dan pencarian sumber](../profiles/client-armor-repair/review.json).

## Preservasi dan verifikasi

**Per ZIP: hanya deskripsi `pack.mcmeta` yang berubah di antara file lama; 9 resource baru ditambahkan, 0 file dihapus.**

Sembilan resource baru: satu equipment JSON, empat carrier PNG, dua shader entity, satu shader outline fragment, satu include penghubung.

| Pemeriksaan | ARMORFIX 1.21.11 | TEST5 26.3 |
|---|---:|---:|
| Total payload ZIP | 5.670 | 5.678 |
| Payload lama byte-identik | **5.660** | **5.668** |
| PNG asli byte-identik | **2.644** | **2.652** |
| Total PNG setelah penambahan, diverifikasi/dekode ulang | 2.648 | 2.656 |
| Model JSON asli byte-identik | **2.252** | **2.252** |
| Metadata animasi asli byte-identik | **182** | **182** |
| Graph item / rentang CMD tidak diubah | **30 / 2.316** | **30 / 2.316** |
| File OGG / shader legacy byte-identik | 296 / 6 | 296 / 6 |

Tidak ada perubahan geometri, skala, numeric UV model, alpha PNG asli, animasi/frame/timing, slash, particle, sound, font atau shader legacy. **Dua senjata dan tujuh portal Envy yang sebelumnya diperbaiki tetap**, termasuk semua world/atlas dan workaround bake TEST2. Avarice Evolution 2 tetap hoe sesuai keputusan sebelumnya; 152 fallback historis masih ada.

Validasi yang sudah dijalankan:

- **Seluruh 639 tes lulus dalam 580,146 detik**, termasuk semua tahap baseline historis.
- **55 regresi baru lulus (138,406 detik):** rekonstruksi offline kedua pack dengan socket dilarang, input eksplisit identik, preservasi, warna/overlay/outline, batas UV carrier, ikon hilang, anti-tamper dan output safety. Hasil seluruh suite dicatat dalam [receipt utama](client-armor-verification.json).
- Compiler **Khronos glslang 16.7.0**: **95 konfigurasi pipeline** target, **66 pasangan unik shader/define**, **132 compile/link** termasuk kontrol vanilla; semuanya lulus. Interface uniform/sampler yang aktif sama dengan vanilla. Termasuk glint 26.3, tiga fase OIT, dan dua konvensi depth. [Receipt compiler lengkap](client-armor-glsl-verification.json.gz).
- **106.496 piksel sumber disalin tanpa resampling per ZIP**; 65.536 piksel custom, 8.192 piksel leather vanilla, dan 8.192 piksel mask outline diverifikasi melalui oracle sampling CPU. Ini tidak disebut eksekusi GLSL/GPU.
- Verifikasi ZIP/CRC/JSON/hashlib/Pillow **terpisah tanpa mengimpor builder/auditor/manifest** mengonfirmasi sembilan tambahan, satu label, seluruh payload asli lain identik, seluruh PNG valid dan carrier hanya berisi salinan piksel serta penanda di ruang baru.
- Atlas/world/model tetap diaudit. **Hanya empat file shader baru yang telah diverifikasi persis dikeluarkan dari proyeksi untuk auditor historis** yang memang menolak shader tambahan. Tidak ada model/texture/equipment yang dikeluarkan. Shader aktual menjalani audit dan compile tersendiri; bukan melemahkan guard auditor lama.
- Bake 26.3 tetap **6.086 root / 92.979 face authored**, **0 face gagal bake / 0 definisi item terinvalidasi**. World **1.918 / 2.118 state** tetap lolos. Warning particle lama dan keterbatasan sampling/blending TEST2 tidak diklaim selesai.

**Batas penerimaan:** compile/link bukan uji Minecraft, binding driver, GPU, FPS, shader mod, data item yang dikirim server atau semua skill. Main skin armor dipulihkan sebagai kandidat client; ikon hilang, emote shader, emissive mod, dan custom glowing-cutout masih terbuka.

## Cara mencoba tanpa mengubah server

1. Unduh ZIP sesuai versi, taruh utuh di `.minecraft/resourcepacks/`.
2. Nonaktifkan WEAPONFIX/TEST4 dan pack lama dengan aset yang sama. Aktifkan **ARMOR FIX 1.21.11** atau **CLIENT TEST 5 26.3**. **Ganti, jangan ditumpuk.** Semua perbaikan terdahulu sudah termasuk.
3. Untuk uji lokal, pertahankan **Server Resource Packs: Disabled** agar pack server lama tidak menimpa. Uji awal dengan client vanilla tanpa OptiFine/Iris/shader atau pack lain.
4. Pakai empat slot armor dari keempat set. Bandingkan inventory dan tampilan di badan melalui F5/inventory preview. Ikon Dracula/Starlight masih vanilla adalah batas yang diketahui; **badan keduanya seharusnya mengambil skin custom jika komponen dye/equipment benar**.
5. Kontrol: leather biasa dengan warna selain empat kode di atas, armor iron/diamond, armor trim, enchant/glint, horse armor, world, portal Envy dan kedua senjata. Untuk efek glowing, mask masih memakai baseline vanilla; jangan menganggap custom cutout sudah selesai.
6. Jika badan tetap vanilla, salah warna, hilang atau ada error reload: kirim screenshot, nama set, versi client dan `latest.log` bagian resource reload. Jika memungkinkan, sertakan data item `dyed_color`/`equippable.asset_id`; pack tidak dapat memperbaiki komponen item yang tidak dikirim server.

### Tes isolasi di single-player modern dengan cheats

Perintah ini membuat chestplate lokal untuk memisahkan data plugin/server dari pemilihan texture. **Bukan untuk console Paper 1.20.1 lama**, dan tidak menjalankan skill plugin.

```mcfunction
/give @s minecraft:leather_chestplate[minecraft:custom_model_data={floats:[2007.0f]},minecraft:dyed_color=9699451] 1
/give @s minecraft:leather_chestplate[minecraft:custom_model_data={floats:[8001.0f]},minecraft:dyed_color=526348] 1
/give @s minecraft:leather_chestplate[minecraft:custom_model_data={floats:[2008.0f]},minecraft:dyed_color=5118278] 1
/give @s minecraft:leather_chestplate[minecraft:custom_model_data={floats:[10000.0f]},minecraft:dyed_color=5448740] 1
```

Urutan: **Null, Darkness, Dracula, Starlight**. Pakai itemnya untuk mengecek badan. Default equipment leather tetap dipakai; CMD terutama menguji ikon. Untuk kontrol vanilla, gunakan leather chestplate tanpa CMD dan dye hijau biasa, misalnya `minecraft:dyed_color=65280`.

Tidak ada `iazip`, restart, instalasi otomatis, penggantian folder server, perubahan world/inventory, atau pengaktifan panel. Builder offline tersedia [di profil](../profiles/client-armor-repair/README.md).

## Identitas ZIP

**ARMORFIX 1.21.11 — 20.459.823 byte**

```text
SHA-256 f02b09676569f6f2819e4da335ad6b07ac505d3ab230d8b2b261cb487faa9a1f
SHA-1   a8a1a22898928b6d8d8af19e99b1b7a5b317adfd
```

**TEST5 26.3 — 20.467.595 byte**

```text
SHA-256 0465dd190079ea6d9547f7edd697ed06a5d7fa8c85cbc8e8416c8f66e9f68d81
SHA-1   2e4e8850d0d03d1963d47681f3536a3ece23c839
```
