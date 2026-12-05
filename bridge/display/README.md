# ModelEngine 4: pemeriksaan binary dan adaptor sampel dua rotasi

> **Lanjutan R4.0.6:** [producer target/factory terkompilasi](../r406/README.md) sekarang membaca JAR pemilik, mempertahankan parser Java dan menambah FIFO/lifetime viewer. Dokumen ini tetap menjelaskan display ABI 16 properti; transport/bootstrap Geyser dan full pack belum selesai.

**Tahap integrasi internal, bukan `.mcpack` atau plugin siap dipasang.** Pemilik kini sudah melaporkan **ModelEngine R4.0.6** dan **Geyser-Spigot 2.12.1-b1318 (`git-master-dad26db`)**. Awalan commit Geyser sesuai source pin. **[JAR ModelEngine dari `main` kini telah diperiksa](MODELENGINE-R406.md)**: 18 type API / 361 method / 91 generic signatures, tanpa memuat plugin. Binary Geyser dan runtime tetap belum diterima. Tidak perlu meminta ulang JAR ModelEngine, versi atau blueprint. [Qualifier dua-kandidat sebelumnya](RUNTIME-QUALIFICATION.md) tetap historis; probe R4.1.0 pada milestone di bawah bukan kontrak universal 4.x.

[Status full port](../../reports/BEDROCK-FULL-PREFLIGHT.md) · [Laporan build](../../reports/bedrock-display-stage.json) · [Indeks](../../reports/bedrock-display-index.json.gz) · [Receipt](../../reports/bedrock-display-verification.json) · [Evidence](../../reports/bedrock-display-evidence.json.gz) · [Pin/kontrak](../../profiles/bedrock-geyser-full/display-references.json) · [Third-party notices](THIRD-PARTY.md).

## Perubahan yang benar-benar dibuat

1. **Pemeriksa JAR read-only.** [`audit_bedrock_runtime_jars.py`](../../tools/audit_bedrock_runtime_jars.py) membaca metadata dan classfile signatures; tidak menjalankan Java/plugin, memuat class, mengekstrak file, menghubungi server atau mengubah instalasi. Pemeriksaan membedakan class/interface, return/argument descriptor, static/instance dan public access. Batas ukuran, ZIP duplikat/path/link, CRC, multi-release API, YAML alias/tag/duplikat serta perubahan input diperiksa. Hanya metadata identitas yang dilaporkan, bukan seluruh konfigurasi JAR.
2. **Adaptor sampel `T * L * S * R`.** [`DisplayPose.java`](src/main/java/org/itemsadder/port/display/DisplayPose.java) mempertahankan left quaternion, tiga signed scale dan right quaternion. Tidak menggunakan `L*R*S`, average scale, satu rotasi pengganti, maupun quantization hundredths. Faktor norm kuadrat quaternion pada jalur `Matrix4f.rotate` acuan ikut dibawa ke scale, bukan dinormalisasi diam-diam. Input nonfinite, overflow, underflow dan di luar envelope ditolak.
3. **Hierarchy native terpisah.** Setiap material part memakai `position → left X → left Y → left Z → scale → right X → right Y → right Z → item basis`. Sumbu rotasi dipisah agar tidak menebak urutan Euler multi-axis Bedrock. Child terakhir mempertahankan tambahan **Java item-display Y=180°**, sesudah right quaternion; bukan diputar pada sisi luar seluruh model.
4. **ABI baru 16 properti.** [`DisplayProperties.java`](src/main/java/org/itemsadder/port/display/DisplayProperties.java): 12 float transform + RGB penuh 0–255 + visibility. Identifier baru `ia_port:me4_<context>` tidak menimpa ABI historis 13 properti `ia_port:me_<context>`. Initial visibility false; seluruh sampel divalidasi sebelum satu property pun diubah. Ini binding API, bukan registration/listener aktif.

### Sumber ModelEngine/API

[Konfirmasi pemilik](../../profiles/bedrock-geyser-full/modelengine-runtime-target.json) dipisahkan dari [kontrak dokumentasi/API](../../profiles/bedrock-geyser-full/modelengine4-api-contract.json). Dokumentasi resmi Ticxo dipin ke **`dd996319c38f73032469db2bcc86b2e26fac7eec`**, berlabel **api R4.1.0 API**. Label dokumentasi maupun dependency proyek pihak ketiga **bukan** bukti pemilik memakai R4.1.0 atau semua 4.x memiliki ABI sama.

Dokumentasi mengungkap `DisplayBone.getModel()` berisi beberapa `BoneData`, dengan Java entity-ID/UUID dan item tracker masing-masing. `getModelHash()` bukan CMD. Kedua quaternion, queue spawn/rendered/destroy dan modifier harus dibaca sesuai lifecycle build sebenarnya. `RegisterParserEvent` adalah registrasi parser file-model, bukan hook transport renderer. Tidak ada polling/clear queue/dirty flags atau pemilihan entry pertama oleh pekerjaan ini. Body dokumentasi/plugin komersial tidak divendor.

Pemeriksa historis membaca **9 class/interface ModelEngine + 5 Geyser**, bukan seluruh ABI plugin. Deskriptor Geyser juga diuji terhadap **399 class reference yang benar-benar dikompilasi dari source asli**, termasuk boxed default `Float`/`Integer`. **Pada milestone display ini** JAR ModelEngine belum tersedia; [audit R4.0.6 setelah upload main](MODELENGINE-R406.md) sekarang telah membaca 18 API types aktual beserta generic signatures. Hash JAR dan `plugin.yml` tetap identitas file yang diberikan, bukan bukti file terpasang atau tanda tangan resmi.

## Cakupan data dan bukti

| Hasil | Jumlah |
|---|---:|
| Item-piece TEST5, termasuk semua hold | **1.124** |
| Definisi actor memakai hierarchy baru | **1.075** |
| Material parts / face sumber tetap utuh | **1.185 / 14.923** |
| Actor tetap ditahan seluruhnya: signed-size / overscan | **47 / 2** |
| Artifact tahap sebelumnya disalin byte-identik | **1.770** |
| PNG asli / metadata / frame lossless | **359 / 42 / 558** |
| Jadwal animasi texture / entri CMD lengkap | **41 / 1.135** |
| Properti per actor / bone per material part | **16 / 9** |
| Tes baru: JAR probe + display layer | **35 + 21 = 56 lulus; 0 skip/error/failure** |

Suite baru selesai dalam **120,563 detik**. Jalur input actor eksplisit dan rekonstruksi TEST5/actor offline menghasilkan archive/index/report byte-identik. Run pertama terhenti oleh timeout 180 detik ketika membangun ulang baseline kedua kalinya; itu **bukan** suite lulus. Setup kemudian memakai cache parent yang diverifikasi untuk jalur pertama, sementara jalur kedua tetap direkonstruksi offline. Receipt sukses di atas adalah run lengkap berikutnya.

**11 skenario JVM / 661.505 pemeriksaan**, mencakup **20.042 sampel / 160.336 titik**, nonuniform/negative/zero scale, dua quaternion nontrivial, nonunit norms, gimbal poles, representasi `q/-q`, batas envelope, warna penuh dan API property collision. Acuan numerik adalah source **JOML 1.10.8 asli** yang dikompilasi: 116 class JOML + 2 annotation, hanya untuk tes. Bukan emulator ModelEngine atau renderer Bedrock.

- Maximum error pada titik uji: **0,00028363651540530554 pixel**.
- Maximum error koefisien linear: **0,0000017888592935833003**.
- Angka tersebut mengukur CPU/JOML versus evaluator konvensi single-axis dengan property float32, **bukan error GPU atau batas universal semua pose**. Sampling server per tick belum sama dengan interpolasi client Java.
- Library baru **6 class Java-21 / 16.043 byte**, tanpa JOML/ModelEngine/Geyser dependencies, test doubles atau descriptor plugin. ABI/library actor lama disalin utuh dan tetap berlabel lama, bukan otomatis diubah menjadi bridge baru.

Audit independen **2,667 detik**, tanpa mengimpor converter/builder, memeriksa **4.999 hash artifact** (5.000 file termasuk ledger), 1.185 hierarchy, raw TEST5 geometry/UV untuk 14.923 face, seluruh model/PNG/frame dan 6 class baru. Maximum error geometri statis terhadap TEST5 float32 **0.0**. Ini terpisah dari error pose di atas dan bukan uji native.

Internal archive **7.392.693 byte**, SHA256 `75413196c8e062894cea357183bcf8b587ae1756c36f3a6c273464c4b84c868b`. Library baru SHA256 `9c63d74faa89b941e2696ac8027ec671e6c1052f5ee0d1fb7f5d3152f74efe5d`. Cache/binary tetap di `build/` yang tidak disnapshot; tools, source berlisensi, indeks dan evidence dipertahankan di Git.

## Yang BELUM diselesaikan

- **Producer ModelEngine, transport/carrier, lifecycle viewer/multi-model/multi-display, bootstrap dan registrasi aktif.** Source Geyser acuan tetap tidak menyediakan Java `item_display` translator. Adaptor matriks/properti tidak menambah translator tersebut.
- **Interpolasi/timing Java.** Adaptor menerima sampel yang sudah dievaluasi. Menginterpolasi Euler output atau mengirim raw target server per tick saja bukan pengganti slerp kedua quaternion, penundaan/durasi display dan frame timing Java.
- **Outer entity/world/pivot/billboard/camera orientation**, display context lain, item/model replacement, brightness/glow/glint/hurt overlays serta modifier per viewer. Hanya identity item-transform **NONE/FIXED** diperiksa terhadap TEST5. Tidak ada producer yang diam-diam mengabaikan field yang belum didukung.
- **Material/alpha/lighting/mip/OIT, culling dan performa di client**, global texture phase, semua 49 geometry holds serta sistem item/armor/GUI/font/audio/particle/registration lainnya. Sembilan bone per part belum diuji beban GPU-nya.
- Envelope posisi ±128 pixel / **effective** scale ±16 adalah kontrak build internal, bukan batas ModelEngine live yang diketahui. Quaternion norm yang menaikkan effective scale melewati batas ditolak, tidak di-clamp.

**Full port belum selesai.** **938 kandidat item / 1.270 regular pending / 23 special / 0 registrasi aktif tidak berubah.** Tidak ada `.mcpack`, instalasi server, perubahan `main`, otomasi/panel, reload/restart, atau perubahan asset/rilis Java. Suite historis **927** dan milestone actor **48** tetap receipt terpisah; tidak dijumlahkan sebagai satu full suite yang dijalankan di sini.

## Reproduksi

```sh
# Sekali jika toolchain belum ada; hanya build tools lokal, bukan upgrade server.
.venv/bin/python tools/bedrock_runtime_bridge.py prepare

# Output baru, exit 2 disengaja: internal stage berhasil, bukan full-pack PASS.
.venv/bin/python tools/bedrock_display_transforms.py \
  --actors build/bedrock-conversion/final/test5-native-actors.actor-stage.tar.gz \
  --output build/bedrock-work/test5-dual-rotation.display-stage.tar.gz
# Omit --actors untuk rekonstruksi TEST5 dan parent actor secara offline.

.venv/bin/python -m unittest discover -s tests -p test_audit_bedrock_runtime_jars.py -v
.venv/bin/python -m unittest discover -s tests -p test_bedrock_display_transforms.py -v
```

Untuk target pemilik **R4.0.6 / b1318**, gunakan qualifier baru, bukan menganggap kontrak R4.1.0 di probe historis sebagai semua 4.x:

```sh
.venv/bin/python tools/qualify_bedrock_runtime.py \
  --modelengine /path/to/ModelEngine.jar \
  --geyser /path/to/Geyser-Spigot.jar \
  --output build/bedrock-review/server.runtime-qualification.json
```

Exit `0` qualifier baru mewajibkan **kedua** file cocok sebagai kandidat review binary, tetapi tetap tidak membuktikan file terpasang, semantics/native runtime atau full port selesai. Exit `2` mencakup observasi tanpa JAR, satu file saja atau metadata/shape/build belum cocok; `1` input ditolak. [Detail pemeriksaan dua layout, konstanta build dan privasi](RUNTIME-QUALIFICATION.md). Probe lama tetap tersedia untuk reproduksi referensi historis; exit `0` tool lama tidak mewajibkan kedua file. **Jangan menaruh JAR plugin berlisensi atau kredensial ke repository publik**; cukup bagikan laporan pemeriksaan lokal. Contoh dengan dua binary belum dijalankan. Qualifier telah membaca JAR ModelEngine yang diunggah ke main (kandidat nested-bone cocok, exit 2 karena Geyser belum diberikan); [audit generic/API aktual](MODELENGINE-R406.md) melengkapi hasil tersebut.
