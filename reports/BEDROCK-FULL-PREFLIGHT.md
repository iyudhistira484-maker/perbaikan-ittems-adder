# Full port Bedrock — target 26.66 / Geyser-Spigot 2.12.1-SNAPSHOT

## Status terbaru

**Nomor versi sudah diterima.** Pemilik melaporkan output `version geyser-spigot`: **Geyser-Spigot 2.12.1-SNAPSHOT**, serta client **Bedrock 26.66**. Target bukan lagi sekadar “26.x belum diketahui”. Tidak ada permintaan akses panel, token, install atau upgrade server.

**Full conversion belum selesai. Belum ada `.mcpack` atau mapping Geyser siap pakai.** Namun pekerjaan sekarang sudah melampaui inventaris: ada converter untuk cuboid/model geometri sumber menjadi dokumen geometri Bedrock. Bundle tahap ini adalah bahan internal, bukan pack yang dapat dipasang.

[Target/profile](../profiles/bedrock-geyser-full/target.json) · [Verifikasi kompatibilitas source](bedrock-target-verification.json) · [Laporan tahap geometri](bedrock-geometry-stage.json) · [Indeks model](bedrock-geometry-model-index.json.gz) · [Receipt tes](bedrock-geometry-verification.json) · [Build ulang offline](../profiles/bedrock-geyser-full/README.md).

## Verifikasi versi, tanpa mengklaim telah memeriksa JAR live

Source acuan Geyser commit `dad26db885a0a5ef53f244a4e1b635b5f275d7a2`:

- Berlabel **2.12.1-SNAPSHOT** pada `gradle.properties`.
- Secara eksplisit mendaftarkan **26.66** pada `GameProtocol.java`, kelas codec `Bedrock_v2225`.
- Kedua body dipin dan diverifikasi berdasarkan Git blob/SHA256. [Provenance dan referensi lain](../profiles/bedrock-geyser-full/references.json).

Ini membuktikan kecocokan **source acuan**, bukan bahwa JAR pemilik identik. Label SNAPSHOT bisa dipakai banyak build; commit/build/hash JAR terpasang belum diketahui. Tidak ada login Bedrock, pemuatan mapping atau pengujian protokol ke server pemilik. Detail perangkat/grafis belum ada, tetapi tidak dijadikan alasan menghentikan tahap geometri offline ini.

## Source Java tetap sama

**`ItemsAdder-CLIENT-TEST5-26.3.zip`**, 20.467.595 byte, SHA256:

`0465dd190079ea6d9547f7edd697ed06a5d7fa8c85cbc8e8416c8f66e9f68d81`

[Release Java yang sudah dipublikasikan](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/fb49c79f91d0add9c9bccdecb4810cc41201448e/deliverables/ItemsAdder-CLIENT-TEST5-26.3.zip). Source bisa direkonstruksi offline dan tetap memuat armor, perbaikan senjata, tujuh portal Envy, world/atlas serta TEST2. Format Java **97.1** tidak digunakan sebagai format engine Bedrock.

Semua 5.678 payload, termasuk 2.656 PNG, dipertahankan byte-for-byte dalam source. **Belum ada target PNG yang dikonversi/dibandingkan**; hash source yang tetap sama bukan bukti renderer Bedrock sudah bekerja.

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
| Model generated-layer yang masih pending | **41** |
| Model kosong/special-base yang masih membutuhkan konteks | **15** |
| Error numerik maksimum round-trip CPU | **0,0** pada source yang ditinjau |
| Uji renderer/GPU/client Bedrock | **Belum dilakukan** |

**2.118 bukan jumlah item Geyser yang terdaftar** dan bukan persentase full port yang sudah selesai. Hitungan ini mencakup definisi pendukung/parent dan hanya mencakup tahap geometri. 41 + 15 model pending tidak ditutup dengan pengganti vanilla atau mesh palsu. Model lain di luar graph aktif dan vanilla reference models tidak dianggap sudah dikonversi atau boleh dibuang.

### Yang dipertahankan pada tahap ini

- Native geometry JSON `format_version: 1.21.0`, dengan koordinat/pivot/rotasi dan per-face UV rotation yang eksplisit.
- Source logical UV tetap berbasis 0–16; tidak ada resize atau texture atlas downscaling.
- Sprite/material/tint/shade dipisahkan menjadi part. **Part belum mempunyai render controller/material/texture binding yang bekerja.** Tidak diklaim semua material sudah diterapkan di Bedrock.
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

## Yang masih menghalangi pack penuh

1. **Generated items dan GUI:** ekstrusi layer/icon renderer dan special-renderer contexts.
2. **Texture/animasi:** path binding yang benar, seluruh frame/jadwal/interpolasi, render controllers dan phase/timing native. 182 metadata animasi, termasuk 12 interpolasi, tidak boleh dibekukan menjadi frame pertama.
3. **Display dan armor:** transform tangan/ground/GUI, attachables, worn armor, shader-equivalent material/tint serta pembuktian pada client. Menyalin GLSL/OptiFine bukan port renderer.
4. **Geyser mapping:** semua ID, batas rentang/fallback dan state harus sesuai. Mapping belum dibuat, dimuat, atau diuji. Reader JSON yang ditinjau tidak dengan sendirinya menerapkan seluruh state machine visual Java.
5. **Font/UI, sound dan skill:** named-font/spacing/overlay dan trigger/plugin/entity-carrier integration belum diimplementasikan. Pack source tidak mengungkap seluruh perilaku plugin live.
6. **Uji client:** import/content log, registration log, inventory, held/worn/dropped/entity, skill/animasi, UI, audio dan world. Belum ada pack penuh untuk menjalankan tes tersebut sekarang.

Delapan ikon Dracula/Starlight yang source-nya memang hilang dan Evo2 adalah batas source yang sudah diumumkan, bukan kehilangan baru akibat konversi. Fallback yang diterima tetap dipertahankan; tidak ada artwork lain yang dipinjam/dibuat tanpa izin.

## Reproduksi dan bukti saat ini

**676 tes repository lulus (712,647 detik)**, termasuk **37 tes target/geometri baru**. Angka ini memeriksa converter/source dan regresi Java lama, bukan uji visual Bedrock. Input eksplisit dan rekonstruksi offline menghasilkan bundle/report/index identik.

- Kode: [`bedrock_geometry.py`](../tools/bedrock_geometry.py), [`bedrock_target.py`](../tools/bedrock_target.py).
- Tes: [`test_bedrock_geometry.py`](../tests/test_bedrock_geometry.py).
- Input eksplisit dan rekonstruksi source offline dibandingkan untuk hasil bundle/report/index yang identik. Socket diblokir dalam tes jalur offline.
- Receipt pengujian saat ini tersedia di [bedrock-geometry-verification.json](bedrock-geometry-verification.json); hasil historis Java bukan sertifikasi Bedrock.
- Bundle internal besar berada di `build/bedrock-conversion/final/geometry-stage.json.gz` selama scratch tersedia. Ia sengaja tidak divendor/dirilis; CLI dalam [panduan](../profiles/bedrock-geyser-full/README.md) mereproduksinya dari source yang dipin. Indeks dan kode disimpan, bukan ribuan output sementara.
- **Exit 2** adalah “tahap selesai, full port masih blocked”; bukan PASS full pack. Output `.mcpack`/`.zip` ditolak oleh tool tahap ini.

### Catatan kontinuitas workspace

Pada awal langkah ini, checkout lokal ternyata berada pada base lama, dengan salinan file historis, bukan state terakhir yang sudah dipush. Checkout dipulihkan pada **branch yang sama** ke `46e534ae7ac6fc7f7d111c12cc18d19a8e4cdb22`. Enam file yang berbeda dibuktikan byte-identik dengan ancestor; tidak ada perubahan pengguna yang tidak dikenal ditimpa. [Receipt pemulihan](bedrock-workspace-recovery.json).

File preflight yang belum dipush pada langkah sebelumnya tidak ada pada snapshot yang diterima. Karena itu **angka 45/684 tes dari percakapan sebelumnya tidak dipakai sebagai bukti pengujian kode sekarang**. Laporan ini dan receipt saat ini mencerminkan file/test yang benar-benar ada serta dijalankan pada langkah sekarang; status lama “nomor client belum diketahui” sudah diperbarui.

Tidak ada perubahan source/ZIP Java, panel/API/Secrets/workflow, hosting, plugin live, world atau inventory. Tidak ada `iazip`, install/reload/restart. Otomasi tetap nonaktif. **Belum ada janji kualitas 1:1 atau bebas ungu-hitam/invisible sebelum tahap target lengkap dan diuji.**
