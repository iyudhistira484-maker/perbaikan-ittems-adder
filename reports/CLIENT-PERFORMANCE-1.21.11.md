# Audit loading berat / freeze — WORLDFIX 1.21.11

> **Catatan historis sebelum optimasi. Versi yang direkomendasikan sekarang: [OPTIMIZED v2](CLIENT-OPTIMIZED-V2-1.21.11.md)**, setelah log client membuktikan konflik atlas world pada v1. Angka di bawah adalah bukti statis historis, bukan sertifikasi rendering. Pemilik kemudian menyetujui **[CLIENT-OPTIMIZED](CLIENT-OPTIMIZED-1.21.11.md)**, yang mengurangi registrasi atlas ganda tanpa mengubah PNG/model/animasi. Angka di dokumen/JSON/CSV ini tetap menggambarkan WORLDFIX v1; tidak ditulis ulang sebagai hasil pack baru. WORLDFIX tetap tersedia pada commit lama dan dapat dibangun ulang offline dari recovery.

## Kesimpulan untuk pemilik

**Kandidat utama adalah beban atlas tekstur yang besar dan pendaftaran tekstur yang sama ke dua atlas, disusul ukuran sheet animasi.** Ini temuan konkret dari ZIP, **belum pengukuran penyebab freeze pada komputer pemilik**. Log client, GPU/VRAM, RAM dan tahap terjadinya freeze belum tersedia saat laporan historis ini disusun. Log yang kemudian diterima mendasari perbaikan atlas v2, bukan benchmark penyebab freeze.

**Sesuai permintaan, hanya diperiksa: tidak ada ZIP baru, penghapusan komponen, penurunan resolusi, pengurangan frame, perubahan kecepatan animasi, pemotongan model atau perubahan particle.** Seluruh isi WORLDFIX tetap identik. Ini bukan versi “lite”.

Input historis: [`ItemsAdder-CLIENT-WORLDFIX-1.21.11.zip`](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/c05ad9152babea4582bd416c82b5cfb88adebebe/deliverables/ItemsAdder-CLIENT-WORLDFIX-1.21.11.zip), **20.429.458 byte / 5.661 entri**, client **Java 1.21.11 / format 75.0**.

```text
SHA-256 sebelum dan sesudah audit:
5306baf8fdbf0c83650f695883de6f8e0d1f5a2bc2ded11d8fa9b9ef6570c6b4
```

Bukti yang bisa diperiksa ulang:
- [Hasil terstruktur dan perbandingan arsip](client-performance-1.21.11.json).
- [Inventaris 2.644 PNG, ukuran frame, animasi dan keanggotaan atlas](client-performance-1.21.11.textures.csv).
- [Inventaris 2.252 model, elemen, faces dan jangkauan graph item](client-performance-1.21.11.models.csv).
- [Verifikasi tes, checksum dan reproduksi laporan](client-performance-verification-1.21.11.json).
- [Alat audit read-only](../tools/audit_pack_performance_1_21_11.py) dan [34 tes baru](../tests/test_pack_performance.py).

## 1. Prioritas tertinggi: atlas besar + tekstur didaftarkan dua kali

Atlas adalah bidang gambar gabungan untuk renderer. Ukuran ZIP kecil **tidak** berarti ukuran gambar yang harus didekode, disusun dan disimpan di memori juga kecil.

| Data dari registrasi atlas final | Atlas blok | Atlas item |
|---|---:|---:|
| Sprite yang PNG-nya berasal dari pack | 1.547 | 1.467 |
| Luas seluruh **frame**, bukan seluruh sheet animasi | 100.516.686 piksel | 85.544.158 piksel |
| RGBA8 dari luas frame saja | 383,44 MiB | 326,33 MiB |
| Total sheet RGBA8 per registrasi, **bukan peak RAM terukur** | 562,67 MiB | 506,55 MiB |
| Sprite dengan lebih dari satu frame terjadwal | 125 | 134 |

- **1.369 jalur PNG yang sama terdaftar pada kedua atlas.** Dari 3.014 registrasi pack di dua atlas, hanya **1.645 jalur PNG unik**.
- Total luas frame yang didaftarkan setara sekitar **709,77 MiB RGBA8**, sebelum piksel vanilla, ruang kosong hasil packing, mipmap dan overhead driver.
- Masing-masing atlas **sudah melampaui luas 8192 × 8192** hanya dari tekstur pack. Jika memakai atlas bersisi pangkat dua dan RGBA8, batas bawah luas masing-masing adalah 134.217.728 piksel, setara **512 MiB level 0**. Dua atlas berarti **setidaknya 1 GiB pada skenario tersebut**, bukan pengukuran VRAM komputer pengguna.
- Batas itu **bukan prediksi atlas 16384 × 16384**. Luas 16384 × 8192 adalah batas bawah area; apakah layout benar-benar muat, ukurannya, serta mip level aktual harus dilihat pada log. Pada skenario pangkat dua, setidaknya satu sisi perlu mencapai 16384 atau lebih.
- Skenario ideal mip level 0–4 menambah sekitar sepertiga dari level 0, tetapi **mip aktual belum diketahui**. Ada 5 frame di atlas blok dan 6 di atlas item yang dimensinya tidak habis dibagi 16, misalnya `wrath:wrath_texture/wings` **645 × 800**. Jangan langsung menganggap level 4 aktif atau menjanjikan bahwa mengubah mipmap ke 0 akan menyelesaikan freeze.

`assets/minecraft/atlases/blocks.json` mempunyai **1.423 source**, termasuk source `directory` untuk **seluruh `textures/entity/` pada semua namespace**. Ini ikut mendaftarkan banyak tekstur ModelEngine dan varian `_e`, bukan hanya tekstur blok biasa. `items.json` mempunyai **1.493 source single**. Jumlah source bukan jumlah sprite pack final: ada sumber vanilla, file di bawah directory, dan registrasi yang digabung menurut ID.

### Dari mana beban ganda ini berasal?

Perbandingan byte dengan arsip asli pemilik memastikan:

1. `generated (1).zip` asli hanya membawa **atlas blok**; file atlas blok tersebut tetap identik pada WORLDFIX.
2. Tahap **recovery 1.21.11 menambahkan atlas item** agar model item modern dapat menemukan sprite-nya, tetapi mempertahankan atlas blok lama yang luas.
3. **Fallback dan WORLDFIX tidak mengubah kedua atlas, PNG atau metadata animasi tersebut.** WORLDFIX hanya mengubah lima blockstate dan deskripsi dari fallback v1.

Jadi ada sumber beban tambahan dalam jalur recovery: **atlas item baru berjalan bersama registrasi blok lama**, bukan semata-mata masalah PC pengguna. Audit terdahulu memastikan dependensi/pemetaan, **belum anggaran memori atau waktu reload**. Jangan menghapus atlas item begitu saja untuk mengurangi beban; tindakan itu dapat mengembalikan masalah missing texture pada item.

## 2. Kanvas besar yang sebagian besar transparan tetap mahal

Audit mendekode alpha **28 PNG terbesar yang masuk atlas** (gabungan 20 sheet terbesar dan 20 frame terbesar), tanpa menulis ulang gambar. Piksel transparan tetap menempati ukuran sprite; ZIP bisa sangat kecil karena area kosong mudah dikompresi.

| Tekstur, path di bawah `assets/` | Ukuran PNG | Piksel alpha > 0 | Atlas |
|---|---:|---:|---|
| `wrath/textures/wrath_texture/redspike.png` | 2048 × 2048 | sekitar **0,054%** | blok + item |
| `wrath/textures/wrath_texture/stuff.png` | 2048 × 2048 | sekitar **0,214%** | blok + item |
| `wrath/textures/wrath_texture/spike1.png` | 2048 × 2048 | sekitar **0,362%** | blok + item |
| `modelengine/textures/entity/pasted.png` | 2048 × 2048 | sekitar **1,845%** | blok saja |
| `modelengine/textures/entity/ps_ec_soul_demonic_vfx_1.png` | 2496 × 2496 | sekitar **7,723%** | blok + item |
| `modelengine/textures/entity/ps_ec_soul_demonic_vfx_1_e.png` | 2496 × 2496 | sekitar **7,723%** | blok saja |

Satu sprite **2048 × 2048 membutuhkan 16 MiB RGBA8** untuk level dasarnya sebelum padding/mipmap, meskipun gambarnya hampir seluruhnya transparan. Tiga sprite Wrath di atas berarti 48 MiB area per atlas, atau 96 MiB untuk dua atlas, pada perhitungan area tersebut.

Ini **bukan izin untuk crop otomatis**. Semua UV model, filter tepi, ukuran/urutan frame, texture slot, renderer dan binding efek harus tetap benar. Crop tanpa penyesuaian menyeluruh bisa memotong slash, menggeser gambar atau merusak animasi. **Tidak ada cropping dilakukan.**

## 3. Sheet animasi besar: pekerjaan saat reload dan saat tick

Ada **182 PNG dengan metadata animasi** dalam inventaris. Namun tidak semuanya masuk dua atlas yang diaudit, dan beberapa hanya mempunyai satu frame terjadwal. Yang benar-benar mempunyai lebih dari satu frame terjadwal dan terdaftar adalah **142 PNG unik / 259 registrasi sprite**.

| PNG yang terdaftar | Sheet | Frame | Jadwal | Atlas |
|---|---:|---:|---|---|
| `minecraft:envy_evo_texture/animasi_api` | 1024 × 13312 | 1024 × 1024 | 13 frame, 1 tick/frame | keduanya |
| `wrath:wrath_texture/satanno12` | 1280 × 6400 | 1280 × 1280 | 5 frame, 1 tick/frame | keduanya |
| `minecraft:envy_evo_texture/animasi2` | 512 × 6144 | 512 × 512 | 12 frame, 1 tick/frame | keduanya |
| `modelengine:entity/animasi2` | 512 × 6144 | 512 × 512 | 12 frame, 1 tick/frame | keduanya |
| `diligence:diligence_texture/electric_ring` dan `_e` | masing-masing 1024 × 3072 | 1024 × 1024 | 3 frame, 6 tick/frame | keduanya |
| `sympathy:sympathy_texture/particle` | 512 × 2048 | 512 × 512 | 4 frame, 4 tick/frame, interpolasi | keduanya |

- Sheet `animasi_api` sendiri setara **52 MiB RGBA8** saat didekode; frame atlasnya 4 MiB, **bukan** seluruh 52 MiB. `satanno12` setara 31,25 MiB per sheet dan 6,25 MiB per frame.
- Jadwal 1 tick/frame pada tekstur besar menambah pekerjaan update setelah reload. Misalnya, pada asumsi 20 tick/detik dan upload frame penuh tanpa mip, `satanno12` setara **125 MiB/detik per registrasi atlas**; terdaftar dua kali. Ini aritmetika jadwal, **bukan bandwidth GPU/FPS yang diukur**.
- Jumlah seluruh sheet RGBA8 untuk dua atlas adalah sekitar **1.069,22 MiB per registrasi**. Ini bukan klaim semuanya hidup bersamaan di RAM: lifecycle decode, salinan, cache, native memory dan mip aktual belum diprofilkan.
- Inventaris seluruh PNG mempunyai 209.397.704 piksel (sekitar 798,79 MiB RGBA8), tetapi **tidak benar menyebut semuanya pasti dimuat ke atlas**. Contoh `mage:mage_texture/3` dan `wrath:wrath_texture/satanno12_e` besar di ZIP, namun **tidak terdaftar di dua atlas ini**. Konsumen renderer lain tetap mungkin ada.

**Tidak ada frame, interpolasi, kecepatan atau tekstur animasi yang diubah.**

## 4. Model 3D dan efek: kontributor sekunder, jangan dipotong sembarangan

- **2.252 file model JSON**, dengan **15.679 elemen / 83.586 face yang dideklarasikan** di seluruh inventaris.
- **2.165 model pack** dijangkau oleh graph item modern dan parent-nya; file-file ini mendeklarasikan **77.648 face**. Angka tersebut **bukan jumlah draw call, model yang terlihat bersamaan atau quad hasil baking**.
- Model paling kompleks yang dijangkau: `gluttony_evo:gluttony_evo_model/sin_of_gluttony_evo`, **1.089 elemen / 6.534 face**. Model ini layak diprofilkan jika banyak instance terlihat, tetapi belum terbukti sebagai penyebab utama freeze saat reload.
- Ada **30 definisi item modern / 2.618 node**. Graph `leather_horse_armor` mempunyai 1.137 node dan `paper` 841; ini mencakup banyak bagian/efek. **Tidak dihapus atau disederhanakan.**
- **2.340 entri override lama yang masih tersimpan tidak dihitung sebagai cabang modern aktif.** Begitu juga model yang tidak dijangkau graph item tidak otomatis boleh dihapus.
- Ada **218 path model dan 465 path PNG bernama `slash`**; ini hanya petunjuk nama, bukan daftar lengkap efek. ZIP tidak membawa definisi partikel vanilla `assets/<namespace>/particles/*.json`, tetapi itu **bukan berarti tidak ada efek particle**: efek dapat berasal dari model, sprite animasi dan plugin.

Frekuensi spawn skill/particle, jumlah entity/display yang hidup, controller animasi ModelEngine dan TPS server **tidak dapat diukur dari ZIP ini**. Jika freeze terjadi saat reload lokal sebelum tersambung ke server, eksekusi skill/TPS server bukan pekerjaan yang sedang berlangsung; fokus pertama tetap loading resource client.

Font memiliki **171 penggunaan provider bitmap / 38 PNG unik**, seluas 473.441 piksel unik; skala inventarisnya jauh lebih kecil daripada atlas. **296 OGG, enam file shader lama, font, particle dan semua komponen tetap utuh**. Pipeline shader aktif, cache glyph dan decoding audio belum diukur pada client, sehingga tidak dinyatakan pasti bebas masalah.

## 5. Apa yang dapat dibenahi nanti tanpa mengurangi komponen?

**Belum diterapkan dalam audit ini.** Urutan kandidat optimasi yang menjaga fungsi:

1. **Tinjau dan persempit registrasi atlas blok warisan**, bukan hapus PNG/model. Verifikasi semua jalur blok vanilla yang dioverride, entity/special renderer, particle dan item agar sprite tetap berada pada atlas yang benar. Enam keluarga blockstate saja tidak membuktikan semua konsumen renderer tercakup.
2. **Tinjau duplikasi identik dan peran atlas.** Ditemukan 829 kelompok PNG + metadata identik, tetapi ID sprite, varian emissive `_e`, UV dan plugin binding tetap bisa mempunyai arti berbeda. Jangan menggabungkan berdasarkan hash saja.
3. **Tinjau kanvas transparan berlebih** dengan penyesuaian UV/frame yang lengkap apabila memungkinkan. Pertahankan piksel terlihat, seluruh frame, urutan dan timing; tidak otomatis crop/downscale atau menghapus animasi.
4. Setelah perubahan terisolasi dibuat pada salinan baru, bandingkan dependency audit, checksum semua aset yang harus tetap identik, lalu **A/B reload pada client/hardware yang sama**. Jangan mengklaim perbaikan performa hanya karena tes Python lulus.

Menambah `-Xmx`, memasang mod optimasi atau menurunkan particle secara umum **bukan hasil perbaikan pack yang sudah terbukti**. Atlas/native/GPU memory tidak sama dengan heap Java; alokasi RAM berlebihan juga dapat menekan RAM sistem. Tidak ada perubahan JVM, mod, server atau hosting yang dilakukan.

## 6. Bukti client yang masih diperlukan

Kirim **`latest.log` client dari sesi yang loading-nya lambat/freeze**, bukan log Pterodactyl:

- Launcher standar Windows: `%appdata%\.minecraft\logs\latest.log`; untuk launcher lain, buka **game directory instance** yang dipakai → `logs/latest.log`.
- Sertakan **GPU dan VRAM (atau GPU integrated/shared), RAM total, RAM yang dialokasikan ke Minecraft**, serta versi client dan daftar resource pack aktif.
- Jelaskan freeze **saat memilih pack/reload**, saat masuk world, atau setelah skill/efek muncul; sebutkan perkiraan durasinya dan apakah pulih sendiri/crash. Jika crash, sertakan crash report yang terkait.
- Bagian log penting: `Reloading ResourceManager`, baris pembuatan `textures/atlas/blocks.png` dan `textures/atlas/items.png` (dimensi/mip), peringatan mipmap/texture, `OutOfMemoryError`, OpenGL/texture allocation dan shader error. **Tidak adanya error OOM tidak otomatis meniadakan masalah memori.**

Log bisa memuat alamat server/nama pengguna; boleh sensor bagian pribadi, tetapi pertahankan timestamp dan baris atlas/error. Tidak perlu mengirim password, token atau akses panel.

Tidak perlu mengulang reload berkali-kali ketika proses pertama belum selesai. Tidak perlu menghapus world, reset chunk, menghapus `storage`, menjalankan `iazip`, atau memasang pack FALLBACK di atas WORLDFIX. Selama audit ini **tidak ada uji client/GPU, upload hosting, akses panel atau perubahan live**. Target migrasi server + client 26.3 tetap pekerjaan terpisah.

## Verifikasi dan reproduksi

**319 tes lulus dalam 84,349 detik**: 285 tes terdahulu + 34 tes audit performa. Tes mencakup pemisahan sheet/frame, jadwal/interpolasi/repeated frame, ukuran atlas, alias dan duplikasi registrasi, alpha transparan, parent model, reachability modern vs override lama, penolakan scope yang tidak didukung, output eksklusif dan input tidak berubah. Dua eksekusi audit independen menghasilkan ketiga laporan **identik byte-for-byte**. Semua checksum ZIP deliverable tetap diperiksa terpisah; tes bukan pengukuran Minecraft.

Audit minimal terhadap **pack terbaru**, offline setelah dependency development terpasang. Hasil OPTIMIZED v2 akan berbeda dari angka historis WORLDFIX di atas; untuk mengulang angka historis gunakan rangkaian berikutnya.

```bash
.venv/bin/python tools/audit_pack_performance_1_21_11.py \
  deliverables/ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip \
  --report build/performance-local/report.json
```

Output harus memakai nama baru: `report.json`, `report.textures.csv`, dan `report.models.csv`. Tool menolak menimpa file. Tidak ada parameter untuk membuat/mengubah ZIP.

Untuk mengulang ketiga perbandingan historis laporan ini, gunakan **direktori build baru**:

```bash
mkdir -p build/performance-repro
# Blob arsip asli dari main b45b22f; baca saja, tidak checkout/switch branch.
git cat-file blob e0f46c3f3ed9d63862f5dfb79edf78e55e1b2679 \
  > build/performance-repro/original-generated.zip

.venv/bin/python tools/fallback_client_1_21_11.py \
  deliverables/ItemsAdder-CLIENT-RECOVERY-1.21.11.zip \
  --output build/performance-repro/fallback-v1.zip --accept-vanilla-fallback

.venv/bin/python tools/fix_world_blocks_1_21_11.py \
  build/performance-repro/fallback-v1.zip \
  --output build/performance-repro/ItemsAdder-CLIENT-WORLDFIX-1.21.11.zip

.venv/bin/python tools/audit_pack_performance_1_21_11.py \
  build/performance-repro/ItemsAdder-CLIENT-WORLDFIX-1.21.11.zip \
  --compare build/performance-repro/original-generated.zip \
  --compare deliverables/ItemsAdder-CLIENT-RECOVERY-1.21.11.zip \
  --compare build/performance-repro/fallback-v1.zip \
  --report build/performance-repro/report.json

.venv/bin/python -m unittest discover -s tests -v
```

Arsip sumber asli dipin pada SHA-256 `7b1b6749ce0d457b61a1888a2912a2a26ebf148fc7c249fee32384ef8a6b18e6`; fallback v1 pada `a4771db56b6a613cad3de706feb43bebba5bf890c922319e7abce554d58d1f53`. Referensi atlas vanilla tetap commit `c5b876288e0df01b5cd5798434b066ab97eff88c`; tidak mengambil referensi versi lain.
