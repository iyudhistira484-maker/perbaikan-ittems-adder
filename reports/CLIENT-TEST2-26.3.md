# CLIENT TEST 2 — perbaikan kegagalan bake item Java 26.3

**Pembaruan setelah tes pemilik:** log TEST2 reload 08:52:32 tidak lagi memuat exception bounds/item-bake TEST1, tetapi skill Envious Whisper Evolution masih dilaporkan seperti kertas. Tujuh mapping portal yang salah kemudian dipulihkan di **[TEST3 (dan ENVYFIX 1.21.11)](CLIENT-ENVY-PORTAL-FIX.md)**. Gunakan TEST3 untuk uji terbaru; angka/receipt TEST2 di bawah tetap historis.

**Pada rilis ini TEST2 menggantikan TEST1.** Log client pemilik membuktikan TEST 1 gagal membangun dua definisi item. Ini perbaikan terarah terhadap error tersebut, **bukan klaim semua komponen sudah sempurna**.

**[Unduh ItemsAdder-CLIENT-TEST2-26.3.zip](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/31bda461d76e74ccb095feae4b5279fb6e806fee/deliverables/ItemsAdder-CLIENT-TEST2-26.3.zip)** — pack client lengkap, **20.433.791 byte / 5.669 file**, resource format **97.1**, khusus **Minecraft Java 26.3**. Bukan ZIP `SERVER-FILES`, bukan patch tambahan yang ditumpuk di atas TEST 1.

## Yang dibuktikan oleh log

Reload **07:44:03** menyebut `vanilla, vanilla, file/ItemsAdder-CLIENT-TEST1-26.3.zip`. Pada **07:44:11**, sebelum koneksi server pertama, muncul:

```text
Unable to bake item model: 'minecraft:stone_sword'
Cannot compute translucency out of bounds: [74, 0, 129, 27] in 128x128 image

Unable to bake item model: 'minecraft:leather_horse_armor'
Cannot compute translucency out of bounds: [0, -32, 128, 128] in 128x128 image
```

Jadi masalah ini **tidak membutuhkan asumsi bahwa pack server menimpa pack lokal**. File PNG pemicunya ada dan bisa didekode. Error terjadi saat client memeriksa transparansi pada area UV di luar gambar.

Rantai `FaceBakery → SpriteContents → NativeImage` menghitung persegi panjang piksel dari UV dengan aritmetika float32. Satu exception pada cabang CMD lolos keluar ke `ModelBakery`, sehingga **seluruh definisi material item** dapat gagal, bukan hanya satu item custom. Itu menjelaskan mengapa beberapa model rusak dapat berdampak pada banyak item.

[Fixture log teknis](../tests/fixtures/client-bake-runtime-26.3.json) tidak menyimpan username, UUID, alamat server atau chat pribadi. Nama pack pada log adalah bukti file yang dipilih, bukan autentikasi checksum di komputer pemilik.

## Pemicu yang ditemukan

| Model asli | Material / CMD | Sisi yang gagal | Area piksel / ukuran PNG |
|---|---|---:|---|
| `druid:druid_model/druid_staff` | `stone_sword` / 2027 | 8 | `[74, 0, 129, 27]` / 128×128 |
| `modelengine:fx_shadow_slash_3/body` | `leather_horse_armor` / 219 | 1 | `[0, -32, 128, 128]` / 128×128 |
| `modelengine:shark_muter_muter/head` | `leather_horse_armor` / 705 | 1 | `[64, 160, 76, 172]` / 64×64 |

Dua area pertama cocok **persis** dengan log pemilik. Model hiu ditemukan oleh pemeriksaan semua cabang, bukan dari exception pertama; jika hanya Shadow Slash diperbaiki, pemicu kedua dalam material yang sama masih tersisa.

Auditor TEST 1 sebelumnya hanya memeriksa referensi/atlas, quad dan state, **tidak area pembacaan transparansi**. Hasil 467 tes sebelumnya tidak cukup untuk menerima rendering; batas ini kini menjadi regresi eksplisit. Tool lama tetap tersedia untuk rekonstruksi historis, tetapi bukan gerbang penerimaan TEST 2.

## Patch — tanpa memotong artwork atau UV

26.3 mendukung material `{ "sprite": "namespace:path", "force_translucent": true }`. Pada jalur source target yang diperiksa, flag ini mengembalikan klasifikasi translucent **sebelum** pembacaan area transparansi yang melempar exception.

TEST 2 menambahkan **satu alias material per model** dan mengarahkannya **hanya ke 10 sisi yang terbukti gagal**. Slot tekstur asli, sisi sehat dan model lain tidak diubah.

- **4 file diubah:** tiga model di tabel dan deskripsi `pack.mcmeta`. **5.665 payload lain byte-identik**; tidak ada file ditambah/dihapus dibanding TEST 1.
- **Seluruh 2.652 PNG**, **183 metadata PNG / 182 animasi**, **296 OGG**, font, atlas, blockstate dan **6 shader legacy** tetap identik.
- **2.249 dari 2.252 model JSON tetap byte-identik.** Pada tiga model yang berubah, hanya tiga alias material dan sepuluh rujukan slot sisi berubah. Posisi, rotasi, skala, display, numeric UV, jumlah elemen/sisi dan slot material asli dipertahankan secara semantik.
- **30 graph item / 2.316 rentang CMD tidak berubah satu byte pun.** Tidak ada fallback vanilla baru, penggantian ID, atau penghapusan ModelEngine/skill.
- Tidak ada downscale, crop, padding gambar, pengubahan alpha, pengurangan frame atau timing animasi.

**Ini workaround klasifikasi material yang disengaja, bukan UV clamp.** Sepuluh sisi tersebut memakai jalur translucent, sehingga blending/sorting dan tepi tekstur harus diuji di client. UV luar sprite aslinya tetap ada; patch ini **tidak mengklaim sampling di luar gambar sebagai artwork yang benar**. Jika tepi model kemudian tampak aneh, laporkan modelnya untuk perbaikan visual terarah, bukan mengubah semua UV secara massal.

## Pemeriksaan sebelum/sesudah

| Pemeriksaan baru | TEST 1 | TEST 2 |
|---|---:|---:|
| Root geometri efektif diperiksa | 6.077 | 6.077 |
| Sisi cuboid yang benar-benar melewati aturan degenerate-face diperiksa | 91.045 | 91.045 |
| Sisi yang melempar error batas gambar dalam simulasi | **10** | **0** |
| Model pemicu | **3** | **0** |
| Definisi item yang terdampak exception | **2** | **0** |
| Sisi yang memakai bypass material terarah | 0 | **10** |
| Sisi dengan UV luar sprite yang tetap dipertahankan | 30 | **30** |

**20 sisi lain** berada pada kosmetik `magiccosmetics:item/topeng/ajul`, dengan PNG sepenuhnya opaque. Source target melewati scan area untuk gambar opaque; model itu tidak menyebabkan exception ini dan **tidak dipatch**. Warning UV tersebut tetap dilaporkan, bukan disembunyikan.

Audit atlas/world juga diulang: **0 konflik atlas, 0 dependensi quad/sumber atlas hilang, 2.118 state blok / 0 gagal**, serta **1.244 warning particle lama tetap sama**. Checker baru menangani UV eksplisit/default, float32, urutan koordinat terbalik, parent/alias material, alpha PNG, ukuran frame dan offset frame yang benar-benar digunakan. Ia tidak sekadar menolak semua angka UV di luar 0–16: batas exception berada pada **gambar asli**, bukan selalu batas satu frame animasi.

**515 tes otomatis lulus dalam 281,129 detik**, termasuk **48 regresi baru** yang menguji error log persis, pemicu hiu tersembunyi, patch selektif, preservasi, guard input/output, rekonstruksi offline, serta kasus opaque/animasi/degenerate. Verifikasi ZIP/JSON/Pillow terpisah (tanpa mengimpor implementasi patch/auditor) memastikan 10 perubahan slot, CRC dan seluruh PNG identik. Bukti tersimpan dalam [receipt verifikasi](client-test2-26.3-verification.json). Seluruh tes ini tetap tes alat, **bukan eksekusi Minecraft/GPU setelah patch**.

Sumber tambahan: [manifest aturan bake](../profiles/client-26.3/reference/bake-rules.json), delapan body source dari commit mirror 26.3 yang sama. Bersama log pemilik, sumber ini menjelaskan kegagalan/guard yang diuji. Mirror bukan JAR resmi yang diautentikasi atau dijalankan.

## Cara mencoba

1. Simpan ZIP utuh ke folder `resourcepacks` pada instance **Java 26.3**. Jangan ekstrak.
2. **Nonaktifkan TEST 1**, v2 1.21.11 dan pack custom lain untuk pembandingan. Aktifkan hanya **ItemsAdder | CLIENT TEST 2 | Java 26.3** di atas vanilla.
3. Tunggu reload selesai; buka lagi menu senjata yang sebelumnya ungu-hitam. Periksa juga model/efek berbasis `leather_horse_armor` dan tepi/transparansi model terkait.
4. Kirim hasilnya. Jika masih bermasalah, sertakan `logs/latest.log` sesi TEST 2 dan tooltip item. Cek bahwa reload menyebut TEST 2 serta apakah dua `Unable to bake item model` / `Cannot compute translucency out of bounds` masih muncul.

Tes tambahan opsional di **world Creative uji** dengan cheats, bukan command yang telah dijalankan agent:

```mcfunction
/give @s minecraft:stone_sword[minecraft:custom_model_data={floats:[2027.0f]}]
/give @s minecraft:leather_horse_armor[minecraft:custom_model_data={floats:[219.0f]}]
/give @s minecraft:leather_horse_armor[minecraft:custom_model_data={floats:[705.0f]}]
```

Ini menampilkan bagian model, **tidak menjalankan seluruh skill/animasi server**. Tidak perlu `iazip`, upgrade plugin, restart, perubahan world, penghapusan cache atau akses panel untuk menguji ZIP client.

## Yang tetap belum selesai

- Pemilik sudah mengirim log **TEST2**: exception bounds TEST1 tidak ada pada log tersebut, tetapi skill portal masih kertas. Ini bukti parsial, bukan penerimaan visual, blending, animasi, seluruh skill, performa atau delivery. Lihat pemulihan TEST3 di atas; agent tetap tidak menjalankan Minecraft/GPU.
- Shader armor/emote legacy tetap unbound/unported. Ini tugas terpisah dari exception bake item yang sekarang teridentifikasi.
- Sepuluh rujukan sound hilang, warning particle, dua unused-frame warning dan artwork/fallback lama tidak diperbaiki oleh patch ini. Tidak ada file/frame yang dihapus untuk membersihkan log.
- Error autentikasi Realms, window minimized dan pesan update plugin bukan akar exception pembacaan tekstur tersebut; tidak ada perubahan akun/launcher/security/plugin untuk mengatasinya.
- Atlas items pada log TEST 1 **16384×8192×0**, blocks **8192×4096×2**. Ukuran yang sama juga muncul pada log TEST2 berikutnya; bukan pengukuran performa. Tidak ada janji FPS/VRAM/loading membaik.
- Otomasi panel tetap dibatalkan; `enabled:false`. Sumber ItemsAdder, hosting, server dan world tidak diubah.

## Identitas / rekonstruksi offline

```text
File:    ItemsAdder-CLIENT-TEST2-26.3.zip
Bytes:   20433791
SHA-256: 03ddda7f5bad975a9baa2e726f9146018d4125a6c2698eaffa7e92bb33fe2779
SHA-1:   88b9cffcef96e1a652f8081381bcb20e803bf747
```

- [Receipt patch/preservasi](../deliverables/ItemsAdder-CLIENT-TEST2-26.3.zip.report.json)
- [Audit berlapis sebelum/sesudah, gzip](../deliverables/ItemsAdder-CLIENT-TEST2-26.3.zip.audit.json.gz)
- [Panduan rekonstruksi](../profiles/client-26.3/README.md)
- [TEST 1 historis dan diagnosis awal](CLIENT-TEST1-26.3.md)

Gunakan output baru; builder tidak menimpa ZIP/sidecar yang sudah ada:

```sh
.venv/bin/python tools/client_bake_fix_26_3.py build \
  --output build/client-test2-rebuilt/ItemsAdder-CLIENT-TEST2-26.3.zip
.venv/bin/python tools/client_bake_fix_26_3.py audit \
  build/client-test2-rebuilt/ItemsAdder-CLIENT-TEST2-26.3.zip
```

Tanpa `--input`, tool merekonstruksi TEST 1 sementara dari v2 dan referensi lokal yang dipin, memverifikasi hash-nya, lalu mempatch salinan. Tidak memerlukan jaringan, Git history, plugin atau generator server. `--input` opsional hanya menerima bytes TEST 1 yang tepat. V2 dan TEST 1 asli tetap tersedia untuk rollback/forensik, tidak ditimpa.
