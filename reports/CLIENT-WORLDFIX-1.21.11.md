# Perbaikan blok dunia ungu-hitam — client 1.21.11

> **Versi terbaru: [CLIENT-OPTIMIZED v2](CLIENT-OPTIMIZED-V2-1.21.11.md)**, sudah mencakup semua perbaikan WORLDFIX di bawah. Setelah laporan loading lama/freeze dan [audit performa](CLIENT-PERFORMANCE-1.21.11.md), pemilik menyetujui pengurangan pendaftaran atlas ganda tanpa mengurangi PNG/model/animasi. WORLDFIX v1 ini tetap diarsipkan pada commit lama, beserta receipt/checksum byte-identik di `reports/worldfix-v1/`. Angka tes dan petunjuk di bawah adalah catatan historis/rollback, bukan instruksi memilih pack lama untuk uji terbaru. **V1 melewatkan konflik pemilik atlas yang dibuktikan oleh log client berikutnya; v2 memperbaiki routing tanpa mengubah aset.**

## Arsip WORLDFIX v1 untuk rollback

**[Unduh `ItemsAdder-CLIENT-WORLDFIX-1.21.11.zip` dari commit `c05ad9152`](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/c05ad9152babea4582bd416c82b5cfb88adebebe/deliverables/ItemsAdder-CLIENT-WORLDFIX-1.21.11.zip)**

**Ini ZIP lengkap**, sudah berisi recovery shader/model, fallback item yang dipilih, dan perbaikan blockstate. **Ganti pack FALLBACK lama dengan file ini; jangan aktifkan keduanya bersamaan.** Tidak perlu menumpuk patch atau menjalankan Python untuk memakainya.

- Client target: **Minecraft Java 1.21.11**, resource format **75.0**.
- Ukuran: **20.429.458 byte**, **5.661 entri**.
- Label dalam game: **VANILLA FALLBACK + WORLD FIX**.
- Tidak mengubah world/chunk, storage, plugin/server, ID item, atau hosting live.
- Target migrasi server + client 26.3 tetap terpisah; file ini bukan pack 26.3.

## Yang dilaporkan dan yang terbukti

Pemilik melaporkan pack sebelumnya berhasil dimuat, tetapi screenshot berikutnya menunjukkan objek dunia berpola ungu-hitam. Itu menunjukkan masalah rendering resource, **bukan bukti world/chunk rusak**. Identitas blok pada screenshot belum dikonfirmasi dengan F3/log client, jadi screenshot tidak dipakai untuk menebak nama blok secara pasti.

Pemeriksaan ZIP menemukan masalah konkret yang sebelumnya belum tercakup: audit terdahulu memeriksa **graph item CMD**, bukan **cakupan state blok dunia**. File `/blockstates/` lama mengganti definisi vanilla tetapi tidak memberikan model untuk seluruh kombinasi state. Minecraft tidak otomatis mengisi kombinasi yang hilang dari file vanilla di bawahnya.

| Keluarga blok yang dioverride pack | Semua kombinasi 1.21.11 | Tidak terpetakan sebelumnya | Setelah perbaikan |
|---|---:|---:|---:|
| Brown mushroom block | 64 | 2 | 0 |
| Red mushroom block | 64 | 2 | 0 |
| Mushroom stem | 64 | 2 | 0 |
| Chorus plant | 64 | 63 | 0 |
| Note block | 1.150 | 1.100 | 0 |
| Fire — kontrol, tidak diubah | 512 | 0 | 0 |
| **Total** | **1.918** | **1.169** | **0** |

Contoh lubang yang terbukti: semua sisi jamur `false`, jamur dengan hanya sisi `west=true`, chorus yang tidak terhubung ke keenam sisi sekaligus, dan note block dengan instrumen selain harp.

## Perbaikan yang diterapkan

Hanya **lima file blockstate** diganti dengan definisi vanilla **1.21.11** yang dipin, plus deskripsi pack agar versi baru mudah dikenali:

```text
assets/minecraft/blockstates/brown_mushroom_block.json
assets/minecraft/blockstates/red_mushroom_block.json
assets/minecraft/blockstates/mushroom_stem.json
assets/minecraft/blockstates/chorus_plant.json
assets/minecraft/blockstates/note_block.json
pack.mcmeta — description saja
```

File lama yang ditinjau hanya menunjuk ke model `block/original/...`, bukan binding artwork custom. Konverter memeriksa hash file input sebelum menggantinya; **berhenti** jika menemukan mapping yang berbeda atau kemungkinan binding custom. Jadi ini bukan penghapusan seluruh folder blockstates.

- Bentuk/sisi luar dan sisi dalam jamur kembali mengikuti vanilla, bukan satu kubus dengan texture sama di semua sisi.
- Koneksi chorus dan semua instrumen/note/powered state note block terpetakan.
- **Fire tidak diubah** karena pemeriksaan membuktikan 512 state-nya sudah tercakup.
- Seluruh **2.644 PNG**, model, font, sound, atlas, metadata animasi dan **2.316 rentang CMD** identik dengan fallback v1.
- **161 substitusi item sebelumnya tetap berlaku**. Model COAL yang memang tidak tersedia masih tampil vanilla; perbaikan ini tidak mengembalikan artwork yang hilang.

## Verifikasi yang sudah dijalankan

- **285 tes lulus**, termasuk 27 tes blockstate baru.
- Semua **1.918 kombinasi** dari enam keluarga yang dioverride diperiksa, bukan hanya state default.
- Semua alternatif model berbobot dan multipart diperiksa; parent model serta texture harus masuk **atlas block**, bukan sekadar ada dalam atlas item.
- **29 body model vanilla** dibaca untuk menuntaskan rantai dependensi blok.
- **0 state tidak terpetakan, 0 state ambigu, 0 state dengan dependensi model/texture/atlas bermasalah** dalam cakupan enam keluarga ini.
- Audit item tetap **0 rentang CMD bermasalah**. Inventaris aset lainnya tetap melaporkan 44 temuan yang tidak ditautkan ke graph item yang diaudit; tidak disembunyikan sebagai klaim semua artwork pulih.
- CRC semua entri dan bytes yang dipertahankan diperiksa; build ulang independen menghasilkan ZIP **identik byte-for-byte**.

**Ini hasil pemeriksaan statis.** Pemilik sudah melaporkan reload **versi sebelumnya** berhasil, tetapi hasil visual **WORLDFIX baru belum dikonfirmasi di Minecraft**. Agent tidak menjalankan client/GPU, menguji unduhan hosting live, atau membuka server. Beban atlas dan batasan armor/emote lama tidak berubah.

Bukti:
- [Receipt, audit blockstate sebelum/sesudah](worldfix-v1/ItemsAdder-CLIENT-WORLDFIX-1.21.11.zip.report.json)
- [Audit item output yang tetap terpisah dari audit dunia](worldfix-v1/ItemsAdder-CLIENT-WORLDFIX-1.21.11.zip.items-audit.json)
- [Verifikasi tes, preservasi, dan build ulang](client-worldfix-verification-1.21.11.json)
- [Referensi versi dan fixture blockstate](../profiles/client-1.21.11/world-reference/sources.json)

## Langkah yang perlu dilakukan sekarang

1. Download ZIP **CLIENT-WORLDFIX** di atas, jangan diekstrak.
2. Buka **Options → Resource Packs → Open Pack Folder**, masukkan ZIP baru.
3. Nonaktifkan pack **CLIENT-FALLBACK / CLIENT-RECOVERY** lama dan pack tambahan lain saat pengujian. Aktifkan hanya yang berlabel **VANILLA FALLBACK + WORLD FIX**.
4. Tekan **F3 + T**, lalu cek **lokasi yang sama** seperti screenshot. Tidak perlu menghapus world, membuat chunk ulang, atau merusak blok untuk menguji texture.
5. Jika masih ungu-hitam, arahkan crosshair ke satu blok bermasalah dan tekan **F3**. Kirim bagian **Targeted Block** beserta properties-nya, versi client, daftar pack aktif, dan `latest.log` client setelah reload. Jika Targeted Block tidak menunjuk objek itu, objeknya mungkin entity/model display; sebutkan juga apakah ini singleplayer atau server. Jangan menganggap semua kasus ungu memiliki penyebab sama.

**Bila pack server sedang aktif**, pack lama dari server bisa menimpa tes lokal. Uji lokal di singleplayer, atau pada server yang tidak mewajibkan pack dengan *Server Resource Packs: Disabled* sementara. Jika server mewajibkan pack, gunakan lingkungan pengujian/maintenance; jangan mematikan aturan server ramai hanya untuk memaksa tes.

Setelah lokasi yang sama sudah normal, barulah unggah **ZIP WORLDFIX yang sama** ke hosting dan ganti URL/hash runtime sesuai versi plugin. Nonaktifkan pack lokal, set *Server Resource Packs: Enabled*, lalu reconnect untuk menguji unduhan server. **Jangan jalankan `iazip` setelah patch dan mengunggah hasil yang belum dipatch.** Agent belum menjalankan langkah hosting ini.

### Hash output baru

```text
SHA-256: 5306baf8fdbf0c83650f695883de6f8e0d1f5a2bc2ded11d8fa9b9ef6570c6b4
SHA-1:   75263701f19b69f218c7d89bdf2e90a4d67dc3c6
```

## Reproduksi dan rollback

Dari checkout, dengan dependencies tes sudah terpasang, gunakan nama output baru:

```bash
# Fallback v1 tetap bisa dibuat offline dari recovery yang tidak berubah.
.venv/bin/python tools/fallback_client_1_21_11.py \
  deliverables/ItemsAdder-CLIENT-RECOVERY-1.21.11.zip \
  --output build/repro-world/fallback-v1.zip \
  --accept-vanilla-fallback

.venv/bin/python tools/fix_world_blocks_1_21_11.py \
  build/repro-world/fallback-v1.zip \
  --output build/repro-world/ItemsAdder-CLIENT-WORLDFIX-1.21.11.zip

.venv/bin/python -m unittest discover -s tests -v
```

ZIP fallback v1 **diarsipkan pada commit lama**, bukan ditumpuk sebagai duplikat 20 MB di tree terbaru:
[unduh fallback v1 dari commit `e580acea`](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/blob/e580acea2512495361270f687179c23897440fb8/deliverables/ItemsAdder-CLIENT-FALLBACK-1.21.11.zip).
Hash v1 tetap `a4771db56b6a613cad3de706feb43bebba5bf890c922319e7abce554d58d1f53`; laporan/CSV/checksum historisnya disimpan di [`reports/fallback-v1/`](fallback-v1/). Sumber recovery, dua ZIP server, dan `main` tidak diubah.

Rollback cukup memilih pack/URL lama yang dicadangkan. **Tidak perlu menghapus storage, world, atau data pemain.**
