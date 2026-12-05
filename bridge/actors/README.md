# Renderer actor dari TEST5 + katalog CMD terkompilasi

> **Lanjutan R4.0.6:** [producer target/factory terkompilasi](../r406/README.md) sekarang membaca JAR pemilik, mempertahankan parser Java dan menambah FIFO/lifetime viewer. Dokumen ini tetap menjelaskan katalog actor historis; transport/bootstrap Geyser dan full pack belum selesai.

**Kode/data integrasi internal, belum `.mcpack`, plugin atau bridge ModelEngine siap dipasang.** Tidak ada pemasangan, listener aktif, world/entity/inventory edit, panel, reload atau restart. Asset dan rilis Java tidak berubah.

**Tindak lanjut terpisah:** [ModelEngine 4 / adaptor sampel dua quaternion](../display/README.md) sekarang menyediakan hierarchy `T*L*S*R` dan child basis item-display Y 180° dengan **16 properti / identifier baru**. Library/ABI 13 properti pada halaman ini tetap historis dan tidak diubah. Tindak lanjut itu juga belum menyediakan producer, timing Java, carrier/transport atau native acceptance.

[Status keseluruhan](../../reports/BEDROCK-FULL-PREFLIGHT.md) · [Laporan](../../reports/bedrock-actor-stage.json) · [Indeks actor/graph](../../reports/bedrock-actor-index.json.gz) · [Receipt](../../reports/bedrock-actor-verification.json) · [Log/script audit durable](../../reports/bedrock-actor-evidence.json.gz) · [Pin format/API dan policy](../../profiles/bedrock-geyser-full/actor-references.json).

## Yang sekarang benar-benar dihasilkan

Renderer ini menggunakan **model item dan PNG TEST5 langsung**, bukan memilih ulang artwork dari blueprint. Maka perbedaan antara texture blueprint dan TEST5 tidak dijadikan alasan untuk menimpa UV/artwork repair. Rig/klip asli pada [milestone sebelumnya](../modelengine/README.md) tetap tersimpan terpisah; tidak diklaim sudah dipasang ke actor ini.

| Cakupan data | Hasil |
|---|---:|
| Seluruh model item-piece ModelEngine dalam graph TEST5 | **1.124** |
| Native client entity dengan geometri/material/texture/property terhubung | **1.075** |
| Material parts / face TEST5 yang terikat ke renderer actor | **1.185 / 14.923** |
| Actor ditahan seluruhnya / face sumber tetap tersedia | **49 / 2.752** |
| PNG TEST5 byte-identik / metadata PNG asli | **359 / 42** |
| Jadwal animasi texture aktif / slot frame asli dipertahankan | **41 / 558** |
| Entri seluruh graph CMD, termasuk fallback dan plugin lain | **1.135** |
| Batas/rentang float32 yang diuji terhadap graph asli di JVM | **6.823** |
| Skenario JVM katalog/pose / pemeriksaan | **13 / 228.477** |

**1.075 actor-data bukan 1.075 entity live atau tambahan item terdaftar.** Coverage item sebelumnya tetap **938 kandidat, 1.270 regular pending, 23 special**; registrasi aktif masih **0**.

49 actor ditahan dengan alasan **47 signed cuboid sizes** dan **2 UV melampaui sprite**. Tidak ada `abs(size)`, clamp UV, pemilihan mesh sebagian atau fallback putih agar terlihat lengkap. Semua 1.124 model sumber asli tetap disalin. 902 face-declaration berdimensi nol tidak dirender sesuai aturan bake Java yang telah dipin; bukan face baru yang hilang. Tiga part yang seluruh PNG aslinya transparan dinonaktifkan draw-nya, tanpa mengganti gambar atau menghapus data.

## Kontrak renderer

- Koordinat lokal actor berasal dari item Java **`(8-x, y-8, z-8)`**, bukan pivot blueprint, offset armor stand atau tebakan berdasarkan nama bone. Satu bone `ia_pose` menerima pose native final; semua cuboid/pivot/UV tetap 3D.
- Semua source face dibagi berdasarkan sprite, tint, alpha/material dan shade. Part yang memakai dye index 0 membaca **RGB 0–255 penuh**, sedangkan part untinted tetap untinted. Tidak memakai satu warna mayoritas untuk seluruh model.
- Dua material turunan `entity_alphatest`/`entity_alphablend` menggunakan `COLOR_BASED` untuk intent perkalian warna. Tidak memakai alpha-mask leather, `ignore_lighting`, emissive/fullbright atau mengecat ulang PNG. **Dukungan native, alpha cutoff, OIT, mip/filtering dan shading 1:1 masih perlu diuji di client.**
- ABI sama dengan [pose support](../modelengine/src/main/java/org/itemsadder/port/runtime/PoseProperties.java): **9 float transform + 3 int RGB + visibility = 13 properti**. Visibility awal false; tidak ada flash putih sebelum pose lengkap.
- Frame dan urutan texture menggunakan hasil tahap texture yang byte-identik; **clock delta-time masih per actor**, belum kesetaraan clock resource global Java saat spawn/pause/reload. Tidak ada klaim animasi skeletal otomatis sudah berjalan dari data ini.
- Culling box dihitung konservatif untuk **seluruh pose di envelope build**: posisi per-sumbu ±128 pixel, rotasi ±32.768°, skala per-sumbu ±16. Ini **batas test/build eksplisit, bukan batas runtime ModelEngine yang diketahui**. Katalog menolak pose di luar batas, tidak meng-clamp. Producer harus memvalidasi kebutuhannya atau build memakai envelope yang ditinjau; culling dan biaya GPU belum diuji.
- **TRS tunggal bukan semua affine transform.** Right quaternion pada item-display dan shear dari parent nonuniform scale tidak boleh dibuang atau dirata-ratakan. Adapter transform tersebut masih diperlukan untuk kasus yang memakainya.
- Kontrak 13 properti belum membawa **glint, brightness override, glow/hurt overlay atau modifier display lain**. Producer wajib mengadaptasi atau menolak state tersebut secara eksplisit, bukan mengabaikannya. Binding geometri/texture ini bukan klaim seluruh state runtime item/entity sudah dicakup.

## Katalog Java yang benar-benar dikompilasi

[`ActorCatalog.java`](src/main/java/org/itemsadder/port/actors/ActorCatalog.java) dan `GeneratedActorCatalog.java` yang dihasilkan builder:

1. Membandingkan carrier **dan effective Java item-definition** secara tepat. `modelengine:group/bone` adalah ID mesh sumber, **bukan** nama server `item_model` yang diinventarisasi/diterka.
2. Mempertahankan **semua 1.135 threshold**, tidak hanya 1.124 leaf ModelEngine. Celah vanilla/MagicCosmetics tetap memilih leaf semula, bukan bocor ke model sebelumnya.
3. Memakai CMD float index 0; nilai hilang = 0, fractional tetap fractional, NaN = fallback, infinities mengikuti urutan Java. Batas atas dipatuhi tanpa casting ke integer.
4. Menggunakan `minecraft:dyed_color` aktual bila tersedia; bila tidak, **default graph asli `0xA06540`**, bukan putih pilihan converter. Semua 8 bit per kanal dipertahankan.
5. Membuat `PoseBridge.ActorType` hanya untuk piece yang tidak ditahan dan **tipe Java yang sudah punya registered default definition**. Memproduksi `PoseFrame` dengan tint yang dipilih dan validasi envelope yang sama.

API/reference asli 399 class dikompilasi di scratch. JAR hasil berisi **15 class milik proyek**, tidak menyertakan API/dependency/test doubles. JAR ini **tidak** berisi 1.135 registration aktif, tidak menyertakan bootstrap `plugin.yml`/`extension.yml`, dan tidak menggantikan library lama yang mengompilasi 15 definisi item equipment.

### Batas Geyser yang memengaruhi producer

Source Geyser acuan **`dad26db885a0a5ef53f244a4e1b635b5f275d7a2` / 2.12.1-SNAPSHOT** belum menyediakan Java translator `item_display`, `block_display` dan `marker`. `JavaAddEntityTranslator` mengembalikan lebih awal bila definition tidak tersedia—**sebelum** `ServerSpawnEntityEvent`. Daftar unsupported pada gametest juga menyatakan ini. Pin file dan hash ada pada [manifest referensi](../../profiles/bedrock-geyser-full/actor-references.json).

**Mendaftarkan custom Bedrock entity tidak menambahkan translator Java yang hilang.** Karena itu jangan mengarahkan item-display langsung ke `PoseBridge` dan menyebutnya berfungsi. Katalog menolak default definition yang null/tidak terdaftar. Ini diperiksa menggunakan public API doubles, bukan eksekusi Geyser core.

Producer untuk build ModelEngine/Geyser yang benar masih harus menyediakan:

- carrier yang benar-benar didukung atau adapter translator/transport yang kompatibel;
- identitas actor per viewer/UUID, pose/tint/visibility final dan urutan sebelum spawn;
- lifecycle, despawn, disconnect, multi-model, head/manual/blend/phase, dan penggantian item-model. Pergantian mesh bukan hanya update `PoseFrame` pada route lama;
- bootstrap registration dan validasi native. Tidak ada polling nama entity, reflection ke build plugin yang tidak diketahui, pemilihan model pertama atau channel payload fiktif.

**Pemilik kini melaporkan ModelEngine R4.0.6 dan Geyser-Spigot 2.12.1-b1318 (`git-master-dad26db`)**; awalan commit cocok dengan source pin. **[JAR ModelEngine dari main kini telah diperiksa](../display/MODELENGINE-R406.md)**: 18 API type / 361 method / 91 generic signatures sesuai file R4.0.6, termasuk `RenderParsers` yang menerima instance parser (bukan Supplier). Binary Geyser/instalasi/native runtime tetap belum diperiksa. Seluruh blueprint/texture sudah ada; **tidak perlu meminta ulang asset, perintah versi atau JAR ModelEngine**. Kecocokan nested-bone bukan berarti seluruh API identik dengan dokumentasi R4.0.4 maupun R4.1.0.

## Reproduksi offline

```sh
# Sekali saja jika build tools belum disiapkan. Tidak mengubah Java/server pemilik.
.venv/bin/python tools/bedrock_runtime_bridge.py prepare

# Output baru; exit 2 disengaja: tahap internal selesai, full port belum selesai.
.venv/bin/python tools/bedrock_actor_bindings.py \
  --input build/bedrock-conversion/source/ItemsAdder-CLIENT-TEST5-26.3.zip \
  --output build/bedrock-work/test5-native.actor-stage.tar.gz

# Omit --input untuk rekonstruksi TEST5 offline dari v2 yang dipertahankan.
.venv/bin/python -m unittest discover -s tests -p test_bedrock_actor_bindings.py -v
```

Hasil: `.actor-stage.tar.gz`, `.actor-stage.report.json`, `.actor-stage.index.json.gz`. Di dalam arsip terdapat native data, salinan source, selector Java, library internal dan ledger—**bukan resource pack installable**. `.mcpack`/`.zip` dan overwrite ditolak; rollback publikasi memeriksa inode miliknya sebelum menghapus, agar file pengganti milik pengguna tetap aman.

**48 tes baru lulus, 0 skip/error/failure, 179,126 detik**, termasuk compiler/JVM asli serta build input eksplisit vs rekonstruksi offline yang byte-identik (arsip/index/report). Suite penuh **927 tes sebelumnya** adalah receipt terpisah; bukan diklaim dijalankan ulang sebagai satu suite 975 pada langkah ini. Kode baseline yang diuji 927 tidak diubah.

Audit raw-source independen **3,025 detik**, tanpa mengimpor converter/builder baru: **4.997 hash artifact**, 1.124 source-model byte-identik, 359 PNG byte-identik, 558 frame lossless, 14.923 face/UV/material dan 15 class Java-21 cocok. Maximum numeric error terhadap TEST5 float32: **0.0**. Ini **bukan** nol error GPU atau penerimaan renderer.

Archive internal final **7.431.545 byte**, SHA256 `ce6ec070ee397e180bdb9d852a60b121947cd004dfc719ac0b3c0f829fec4817`; library internal **142.904 byte**, SHA256 `fb100809d5ded6fcebd1d9e24a3fa928361bdb9efd78f433c22544883f517e77`. Binaries/cache tetap di `build/` yang tidak disnapshot; tools, source, report, indeks dan evidence terkompresi disimpan di Git. [API/dependency notices](../modelengine/THIRD-PARTY.md).
