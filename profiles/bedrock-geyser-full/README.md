# Full Java → Bedrock port — geometri, texture dan linker attachable

**Target pemilik:** Bedrock **26.66**, melalui **Geyser-Spigot 2.12.1-SNAPSHOT**. Pilihan native-vs-Geyser/nomor client tidak perlu diulang. Perangkat/mode grafis serta commit/build JAR Geyser belum diberikan; itu tidak menghalangi build offline.

**Belum ada `.mcpack` atau mapping Geyser siap pakai.** Tersedia converter geometri, generator PNG/frame/controller dan linker material/display untuk **923 kandidat attachable**. Ada **1.285 konteks regular + 23 occurrence special** yang masih pending, tanpa substitusi putih/fullbright/vanilla atau mesh sebagian. Runtime tint, native slot/camera, GUI/worn armor, registration/state dan integrasi sistem lainnya belum lengkap. Output tahap ini tidak boleh dipasang sebagai pack, diberi label full port, atau diganti ekstensi menjadi `.mcpack`.

- [Status keseluruhan dan batas pembuktian](../../reports/BEDROCK-FULL-PREFLIGHT.md)
- [Target pemilik](target.json) · [Verifikasi source Geyser](../../reports/bedrock-target-verification.json)
- [Laporan geometri](../../reports/bedrock-geometry-stage.json) · [Indeks model](../../reports/bedrock-geometry-model-index.json.gz) · [Receipt tahap geometri](../../reports/bedrock-geometry-verification.json)
- [Laporan texture/frame/controller](../../reports/bedrock-texture-stage.json) · [Indeks texture/binding](../../reports/bedrock-texture-index.json.gz) · [Receipt tahap texture: 733 tes](../../reports/bedrock-texture-verification.json)
- [Laporan linker attachable](../../reports/bedrock-attachable-stage.json) · [Indeks konteks/link/pending](../../reports/bedrock-attachable-index.json.gz) · [Receipt terkini: 777 tes](../../reports/bedrock-attachable-verification.json)
- [Provenance format/protokol](references.json) · [Body Geyser MIT + LICENSE](target-references.json.gz) · [Provenance animasi/controller](texture-references.json) · [Provenance material/display](binding-references.json)

## Acuan versi

`tools/bedrock_target.py` memeriksa body source yang dipin berdasarkan commit/Git blob/SHA256, secara offline:

- `gradle.properties` acuan berlabel `2.12.1-SNAPSHOT`.
- `GameProtocol.java` secara eksplisit mendaftarkan **26.66**, memakai `Bedrock_v2225`.
- Label SNAPSHOT tidak mengidentifikasi commit JAR terpasang. Tidak ada koneksi/login client.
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

## Pengujian dan status keluaran

```sh
.venv/bin/python -m unittest discover -s tests -p 'test_bedrock_attachables.py' -v
.venv/bin/python -m unittest discover -s tests -v
```

**777 tes lulus (1.055,684 detik)**: 639 regresi sebelumnya + 37 target/geometri + 57 texture/frame/binding + **44 linker**. Fokus linker: 44 tes / 185,902 detik. Audit arsip terpisah juga memeriksa **8.055 artifact**, hash 5.678 payload source, semua 66.682 alpha witness, preservasi PNG/crop dan 923 kandidat tanpa meregenerasi dokumennya. Ini bukan eksekusi client/Molang/GPU Bedrock atau login Geyser.

Ketiga CLI memakai exit **2** untuk “tahap selesai, full port masih blocked”; exit **1** berarti ditolak/gagal. Tidak ada `--force`, tidak menimpa file/symlink, `.mcpack`/`.zip` ditolak. Suffix `.texture-stage.tar.gz` dan `.attachable-stage.tar.gz` mencegah arsip internal disamarkan sebagai pack.

Output besar tetap scratch `build/`, tidak diduplikasi ke Git. Kode, referensi/fakta, indeks ringkas dan receipt tersimpan; build dapat direproduksi jika scratch hilang.

## Yang masih menghalangi full pack

41 generated-layer model, 15 model kosong/special-base, vanilla reference contexts, ikon GUI, kalibrasi display/slot/handedness, rig worn armor, runtime dye/potion dan shade=false, native material/GPU parity, clock global/mip/sampling, seluruh routing/state/fallback Geyser, font/UI, audio/plugin-effect integration, dan pengujian client. Adanya 923 kandidat bukan 923 registrasi item yang selesai.

**51 model signed-size / 4 model UV luar sprite** tetap perlu review/uji native; tidak di-clamp. Linker mencatat seluruh face/material tetapi tidak mengeluarkan attachable parsial untuk konteks tersebut. Intent TEST2 force-translucent tetap ada untuk 10 face dalam tiga part, bukan material target yang sudah terbukti.

Delapan ikon yang memang tidak ada tetap memakai fallback yang diterima; Avarice Evo2 CMD 3–<4 tetap hoe, tidak dialias ke Evo1. Tidak ada artwork baru/efek pengganti. Tidak ada pemasangan, panel/API/Secrets/workflow perubahan, `iazip`, reload, restart, world atau inventory. Otomasi tetap nonaktif.
