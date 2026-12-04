# Perbaikan ZIP aktual — client Minecraft Java 1.21.11

> **Update:** setelah memilih **[fallback item sementara](CLIENT-FALLBACK-1.21.11.md)** dan mendapat **[WORLDFIX](CLIENT-WORLDFIX-1.21.11.md)**, pemilik menyetujui optimasi loading. File terbaru **[CLIENT-OPTIMIZED v2](CLIENT-OPTIMIZED-V2-1.21.11.md)** sudah mencakup kedua tahap itu, dengan pendaftaran atlas ganda dikurangi tanpa pengurangan PNG/model/animasi. File recovery, hash, dan audit historis di bawah **tidak diubah**; ini tetap jalur pemulihan tanpa substitusi tampilan vanilla. **V1 melewatkan konflik pemilik atlas yang dibuktikan oleh log client berikutnya; v2 memperbaiki routing tanpa mengubah aset.**

## File recovery sebelum substitusi fallback

**[`ItemsAdder-CLIENT-RECOVERY-1.21.11.zip`](../deliverables/ItemsAdder-CLIENT-RECOVERY-1.21.11.zip)** — 20.461.265 byte, 5.661 entri.

Ini **resource pack client**, dengan `pack.mcmeta` dan `assets/` langsung di root. **Bukan** ZIP `SERVER-FILES`, bukan folder plugin, dan bukan pengganti JAR/server. Jangan ekstrak ke `plugins/ItemsAdder/contents/`.

> **Perbaikan file sudah dibuat; penerimaan akhir belum selesai.** Penyebab shader yang ditunjukkan log telah dihilangkan dari salinan, tetapi audit masih menemukan aset yang tidak disertakan dalam input. Belum ada uji Minecraft/GPU, unduhan dari hosting live, atau pemasangan ke server. Tidak ada klaim semua model sudah tampil benar.
>
> Target file ini **hanya client 1.21.11 / resource format 75.0**, untuk menangani log kegagalan yang dikirim. Keputusan upgrade **server + client 26.3** tetap terpisah; lihat [profil 26.3](../profiles/java-26.3/README.md). Jangan memakai file 75.0 ini sebagai hasil migrasi 26.3.

## Masukan dan batas akses

- Masukan: `generated (1).zip` yang pemilik unggah ke `main` pada commit `b45b22f842af273a1cfc1f1c075b1c988f3aa573`.
- Git blob: `e0f46c3f3ed9d63862f5dfb79edf78e55e1b2679`.
- SHA-256 input: `7b1b6749ce0d457b61a1888a2912a2a26ebf148fc7c249fee32384ef8a6b18e6`.
- Input tetap utuh: 20.476.488 byte / 5.632 entri. Tidak mengganti atau menghapus upload di `main`.
- Karena ZIP aktual sudah tersedia di repo, **tidak perlu mengambil ulang lewat panel**. Secrets tidak dibaca, request otomasi tetap disabled, tidak ada restart, console command, tulis file server, atau perubahan hosting. ZIP input telah dipublikasikan sendiri oleh pemilik; hasil perbaikannya disimpan di branch kerja, bukan melalui artifact panel privat.
- Bundle sumber server 1.20.1 dan 26.3 tetap identik dengan SHA-256 sebelumnya.

## Perubahan yang benar-benar diterapkan

1. **Menghapus enam override text/leash**: `rendertype_text.{vsh,fsh,json}` dan `rendertype_leash.{vsh,fsh,json}`. Client dapat menggunakan shader vanilla versinya sendiri; efek custom text dan penyembunyian leash dari shader lama tidak dipertahankan. Tidak mengganti shared shader imports.
2. **Membuat 30 definisi material modern**, mencakup 2.316 rentang CMD. Angka CustomModelData milik item tidak diremap. Pemilihan **override terakhir yang cocok** tetap berlaku, termasuk CMD duplikat dan rentang di antara ID. State bow/pulling, shield/blocking, dan fishing/cast dikonversi; fallback vanilla mempertahankan trim, dye, tint potion, dan special renderer kepala/shield.
3. **Memperbaiki dua batas reset vanilla yang bertabrakan akibat float32**. ID item tetap sama; hanya batas reset sintetis di graph client yang digeser ke float berikutnya:

   | Material | ID item asli, tidak berubah | Reset lama yang bertabrakan | Reset baru |
   |---|---:|---:|---:|
   | `netherite_axe` | 20332323 | 20332324 | 20332326 |
   | `paper` | 222957767 | 222957768 | 222957776 |

   Kedua ID pertama dibulatkan saat dibaca sebagai float32. Tanpa perbaikan batas, reset vanilla menimpa item terakhir. Ini **bukan** perubahan ID pada server/storage. Bentrok antara dua ID item nyata tetap ditolak, tidak diselesaikan dengan menebak ID baru.
4. **Memperbaiki model ModelEngine CMD 1017** pada `leather_horse_armor`: `fx_compassion_circle_blue/.json` → `fx_compassion_circle_blue/root.json`, beserta referensinya. Payload model identik. Pack aktual berisi **1.124 model ModelEngine**; model-model ini tidak dianggap hilang hanya karena tidak ada di arsip sumber awal.
5. **Menyesuaikan 16 base model `builtin/entity`** untuk special renderer modern. Transformasi yang tersedia dipertahankan; ini tidak mengembalikan shader emote/player-body lama atau membuktikan animasinya benar.
6. **Menambahkan atlas item 1.21.11**, dengan 1.493 sumber sprite eksplisit. Texture inherited dari vanilla dan palette trim diperiksa dengan data vanilla **1.21.11**, bukan 26.3. Tidak sekadar mengganti angka `pack_format`.
7. **Memulihkan empat jalur PNG Flamos yang salah folder** dengan menyalin bytes gambar yang memang sudah ada di `models/armor/` ke jalur texture yang diminta model dan atlas. Tidak membuat artwork baru.
8. Metadata output dibatasi ke **75.0**. Seluruh **2.640 PNG asli** (termasuk ikon pack), font, sound, dan metadata animasi asli tetap identik. Dengan empat alias PNG, output berisi 2.644 PNG.

Array override legacy tetap disimpan untuk jejak asal; graph modern di `assets/minecraft/items/` yang dipakai client target. Satu tabel namespaced Flamos yang tidak dirujuk dicatat sebagai tidak aktif, bukan ditebak sebagai override vanilla.

**Rincian setiap perubahan dan hash:** [receipt ZIP](../deliverables/ItemsAdder-CLIENT-RECOVERY-1.21.11.zip.report.json).

## Hasil verifikasi dan hal yang belum bisa dinyatakan selesai

- **228 tes otomatis lulus**, termasuk 32 tes recovery baru dan 18 tes audit client baru. Tes membandingkan **7.059 kombinasi batas CMD/state** dari 30 tabel input aktual, termasuk tetangga float32, duplikat, reset, tint, dan branch interaktif.
- Compile Python lulus; CRC dan seluruh member ZIP diperiksa. Build ulang independen menghasilkan **ZIP identik byte-for-byte**.
- Semua 2.644 PNG output dapat didekode; tidak ada PNG/metadata animasi rusak menurut pemeriksa. 57 body model vanilla yang diperlukan telah dibaca, bukan hanya dianggap ada berdasarkan nama file.
- **Tidak ada sprite item yang memiliki PNG tetapi terlewat dari atlas dalam audit ini**; tidak ada sumber atlas yang hilang setelah alias Flamos diperbaiki.
- **Audit dependensi tetap FAIL: 172 temuan.** Sebanyak 161 temuan menjangkau 161 rentang CMD; 11 lainnya ada pada model/slot yang tidak terjangkau graph item. Rentang CMD **bukan** jumlah item terdaftar ItemsAdder: termasuk bagian ModelEngine dan reset vanilla.

| Temuan | Semua model yang diperiksa | Terjangkau rentang CMD |
|---|---:|---:|
| File model tidak ada | 129 | 128 |
| PNG texture tidak ada | 23 | 22 |
| Slot texture tidak terdefinisi | 20 | 11 |
| **Total** | **172** | **161** |

Contoh yang masih membutuhkan sumber benar: banyak model icon skill, icon armor Starlight/Dracula, beberapa texture Druid, serta slot `#missing` pada beberapa senjata/efek. File model tidak bisa dipulihkan dengan memastikan PNG lain ada. **Tidak ada placeholder, model vanilla pengganti diam-diam, atau artwork rekaan untuk menyembunyikan kegagalan.** Sembilan slot template pack yang tidak terjangkau tidak otomatis berarti ada sembilan item rusak; daftar memisahkan dampaknya.

Laporan yang bisa ditindaklanjuti:

- [Audit JSON](client-recovery-audit-1.21.11.json)
- [Daftar resource hilang/invalid CSV](client-recovery-missing-assets-1.21.11.csv)
- [Daftar material dan rentang CMD terdampak CSV](client-recovery-affected-cmd-1.21.11.csv)
- [Receipt verifikasi, preservasi, dan build ulang](client-recovery-verification-1.21.11.json)

Batasan lain:

- Angka CMD dari server lama harus benar-benar diteruskan oleh protocol bridge sebagai **`custom_model_data.floats[0]`**. ViaVersion tidak mengonversi artwork atau shader.
- Custom armor **saat dipakai**, shader emote/player-body, efek animated/emissive armor, dan mod client belum dipulihkan/divalidasi oleh pekerjaan client-only ini. Enam file shader armor/entity lama tetap ada, tetapi nama-namanya tidak terdapat pada core shader vanilla 1.21.11 yang dipin; file itu tidak diport ke pipeline baru.
- Font asli, termasuk teknik spacing dengan height/ascent negatif, dipertahankan. Nilai negatif tidak otomatis dianggap penyebab fatal shader.
- Texture yang masuk atlas item dari PNG pack saja memerlukan **lebih dari 85 juta piksel frame**, sebelum tambahan vanilla, ruang packing, atlas lain, dan mipmap. Jika seluruh frame ini distitch dalam satu atlas, batas 8192×8192 tidak mencukupi; kapasitas GPU/VRAM dan packing aktual tetap perlu diuji. Tidak ada downscale kualitas gambar secara diam-diam.

## Cara uji dan pasang dengan aman

### 1. Uji file lokal terlebih dahulu

1. Unduh **`ItemsAdder-CLIENT-RECOVERY-1.21.11.zip`**, bukan `SERVER-FILES` atau input `generated (1).zip`.
2. Buka **Minecraft Java 1.21.11 vanilla**, sementara tanpa Iris/Sodium/shader/mod/pack tambahan. Ini pembanding diagnostik, bukan klaim mod tersebut penyebab masalah.
3. Letakkan ZIP tanpa diekstrak di `.minecraft/resourcepacks/`, aktifkan, masuk world pengujian, lalu `F3+T`.
4. Periksa `latest.log`: tidak boleh ada kegagalan required shader/text/leash dari pack ini. Jika masih ada, periksa pack lain/bytes yang dipilih. Catat kegagalan atlas, model, atau font yang masih muncul.
5. Di world creative dengan cheats, contoh uji graph client (belum dijalankan di workspace ini):

   ```text
   /give @s minecraft:bow[minecraft:custom_model_data={floats:[10000.0f]}]
   /give @s minecraft:shield[minecraft:custom_model_data={floats:[10000.0f]}]
   /give @s minecraft:fishing_rod[minecraft:custom_model_data={floats:[10000.0f]}]
   /give @s minecraft:paper[minecraft:custom_model_data={floats:[28611.0f]}]
   /give @s minecraft:bow[minecraft:custom_model_data={floats:[10003.0f]}]
   ```

   Periksa bow Starlight saat ditarik, shield Starlight saat digunakan, fishing Dracula saat dilempar, efek `hellrider_slash_5`, serta bow reset vanilla. Uji juga GUI/font, model pemain, dan armor yang Anda pakai; tidak semuanya termasuk bagian yang dipulihkan.

### 2. Hosting: gunakan tepat bytes yang diuji

**Tidak ada langkah di bawah yang telah dijalankan pada panel/server.** Setelah uji lokal memadai dan backup tersedia:

1. Unggah **ZIP recovery ini** ke hosting pack yang memang dipakai server. Jangan sekadar mengganti file di panel lalu menganggap Dropbox/external host ikut berubah. Jangan memakai URL halaman GitHub `blob`/preview sebagai URL ZIP.
2. Unduh kembali melalui URL publik yang diterima pemain, dengan GET tanpa login. Bandingkan SHA-256 dengan nilai di bawah. Pesan `Resourcepack URL is valid` tidak membuktikan isinya terbaru.
3. Jika mengganti URL/hash pada konfigurasi runtime, gunakan format setting yang sesuai versi ItemsAdder yang benar-benar terpasang; jangan menyalin config versi lain atau menimpa storage/world.
4. Hanya satu sumber pengirim pack yang digunakan saat uji. Kirim ulang pack/reconnect sesuai runtime, lalu periksa file client yang benar-benar diunduh.
5. **Bangun dahulu, patch terakhir.** `/iazip` berikutnya dapat mengembalikan shader/format lama. Jalankan converter lagi pada output build yang baru, lalu unggah ulang hasilnya. Tool sengaja menolak menimpa output yang sudah ada.

### Hash output

```text
SHA-256: ae84a8282fa656926fdc384f2de50f6250f20b4f8258af71ae5dafac64bcabdd
SHA-1:   dfc4f0d8fd2b96b66cc53e966bf4659dd3b71247
```

Contoh pemeriksaan Windows:

```powershell
Get-FileHash .\ItemsAdder-CLIENT-RECOVERY-1.21.11.zip -Algorithm SHA256
```

SHA-1 disediakan untuk runtime/protokol yang meminta SHA-1 pack; SHA-256 dipakai untuk membandingkan file. Hash ZIP berubah jika di-rezip meskipun gambar sama.

**Kriteria selesai tetap:** file yang benar berhasil diunduh, resource reload berhasil, dan model/texture yang diperlukan tampil benar. Untuk menuntaskan tampilan, diperlukan aset asli pada CSV (atau pack lama lengkap yang memuatnya) serta hasil uji client. Menghapus error shader saja tidak memenuhi seluruh kriteria itu.

## Reproduksi dari repo, tanpa panel

Tetap di branch kerja; tidak perlu checkout atau mengubah `main`:

```bash
git fetch origin main
mkdir -p build/repro-client-1.21.11
git cat-file blob e0f46c3f3ed9d63862f5dfb79edf78e55e1b2679 \
  > build/repro-client-1.21.11/original-generated.zip

# Converter hanya memakai standard library Python 3.10+.
python3 tools/recover_client_1_21_11.py \
  build/repro-client-1.21.11/original-generated.zip \
  --output build/repro-client-1.21.11/recovered.zip

# Audit membutuhkan requirements-dev.txt; seluruh suite juga requirements-automation.txt.
.venv/bin/python tools/audit_client_1_21_11.py \
  build/repro-client-1.21.11/recovered.zip \
  --output-dir build/repro-client-1.21.11/audit
# Exit 1 saat temuan aset masih ada adalah hasil FAIL yang disengaja, bukan klaim lulus.

.venv/bin/python -m unittest discover -s tests -v
```

Profil input/ref/hash disimpan di [`profiles/client-1.21.11/`](../profiles/client-1.21.11/README.md). Alat shader-only lama tetap tersedia untuk diagnosis terisolasi, tetapi **bukan** pengganti konversi model ini dan tidak mengubah format 15 menjadi 75.0.
