# Producer target ModelEngine R4.0.6 — implementasi, bukan audit versi lagi

**Adapter kini benar-benar dikompilasi terhadap JAR R4.0.6 yang diunggah pemilik dan SDK Bukkit/Spigot 1.20.1**, tanpa stub API. Implementasi membaca target bone, mempertahankan parser Java, membuat snapshot immutable, mengelola antrean/lifetime viewer, dan menghubungkan selector TEST5 ke ABI **16 properti**. Ini **library integrasi lewat renderer factory**, belum plugin yang otomatis menangkap model server yang sudah ada, transport Geyser, evaluator waktu client atau full `.mcpack`.

[Pin input/dependensi/fakta parser](../../profiles/bedrock-geyser-full/r406-producer-references.json) · [Builder](../../tools/bedrock_r406_producer.py) · [Laporan build](../../reports/bedrock-r406-producer-stage.json) · [Receipt pengujian/preservasi](../../reports/bedrock-r406-producer-verification.json) · [Evidence](../../reports/bedrock-r406-producer-evidence.json.gz) · [Status full port](../../reports/BEDROCK-FULL-PREFLIGHT.md).

The Geyser bridge now also compiles an **optional host-registerable R4.0.6 `AddModelEvent`/`RemoveModelEvent` observer** against the exact owner JAR. The events are cancellable pre-commit requests, not proof of committed state, and do not intercept a renderer factory or its parser callback. The adapter is exercised using the actual event classes (**6 JVM cases / 44 checks**) without starting Bukkit/ModelEngine/Geyser; it remains unbootstrapped and non-deployable. [Event contract and test boundary](../r406-geyser/README.md).

## Jalur yang sekarang diimplementasikan

```text
Renderer factory milik integrasi
  -> R406ObservedRenderer (membungkus DisplayRenderer asli)
  -> lookup parser pada sendToClient(RenderParsers), di thread callback aslinya
  -> R406SnapshotReader: salin target sebelum parser Java mengonsumsi dirty state
  -> parser Java asli tetap dipanggil
  -> R406FrameQueue: FIFO immutable, berbatas, tidak menggabungkan target animasi
  -> ViewerLifecycle: token connection/world dan lease per incarnation
  -> R406Java1201Targets: konvensi target packet v1_20_R1
  -> R406DisplayCatalog: graph TEST5 lengkap + target pose dual-quaternion
  -> BELUM: native carrier/transport/timing/registrasi/acceptance Geyser
```

### Snapshot dan callback

- [Reader](src/main/java/org/itemsadder/port/r406/R406SnapshotReader.java) menyalin **position, left quaternion, signed/nonuniform scale, right quaternion, item selector, display context, render, step, visibility, glowing, glow color, brightness dan dirty flags**. Vector/quaternion/ItemStack/Player/collection mutable tidak keluar ke consumer.
- World UUID dan posisi pivot world-space disalin, bukan menambahkan eye-height/body-yaw lagi. Rendered, spawning, destroying, tracking/cull, starting dan stopping dicatat **terpisah**. Behavior renderer lain ditandai; hitbox/shadow/behavior bukan dianggap sudah mempunyai renderer native dari snapshot bone ini.
- [Observer](src/main/java/org/itemsadder/port/r406/R406ObservedRenderer.java) membaca **di callback parser**, bukan men-scan map ModelEngine dari task Bukkit/Geyser yang tidak memiliki state itu. Tidak memanggil `readModelData`, `pollFirstSpawn`, `pollFullUpdate`, `ifDirty`, setter atau `clearDirty` untuk melakukan capture.
- Parser Java asli dan behavior-parser lookup tetap berjalan. Capture/sink/diagnostic failure menghentikan **observasi** dan menghasilkan terminal/diagnostic, tidak menggantikan exception parser Java atau menghancurkan model Java. VM-fatal errors tidak diklaim dapat dipulihkan.
- Wrapper mengimplementasikan `DisplayRenderer`, bukan mengubah registry global. Integrasi harus membungkus renderer **saat membuat ActiveModel melalui factory API publik**. Memuat JAR library ini saja **tidak** mengintersep model yang dibuat otomatis oleh plugin lain. Tidak ada penulisan private/final field, penggantian model live, atau registrasi predicate yang bergantung urutan `HashMap`.

### Koreksi penting dari parser file aktual

Tracker left R4.0.6 **bukan langsung quaternion metadata Java**. Pada parser **`v1_20_R1`**, left dipost-multiply dengan rotasi Y sebesar **float32 π**, sebelum signed scale. Ini **berbeda** dari rotasi Y π milik item renderer Java yang berada **sesudah right quaternion** dan sudah menjadi child statis geometri `me4`.

Urutan target lokal yang diuji:

```text
T * (rawLeft * parserYπ) * signedScale * rawRight * itemRendererYπ
```

[R406Java1201Targets](src/main/java/org/itemsadder/port/r406/R406Java1201Targets.java) menggunakan JOML **1.10.5 aktual dari SDK**, tidak membulatkan π menjadi quaternion half-turn ideal, meratakan scale, menormalisasi tanpa kompensasi, menghapus right rotation atau menukar kedua koreksi Y. `rawTransform()` tetap menyimpan tracker asli. Pemanggilan katalog bernama **`targetV1_20_R1`** supaya backend lain tidak diam-diam memakai asumsi 1.20.1.

Pada parser yang sama, **step=true → target duration 0 tick; false → 1 tick**. Boolean step tetap disimpan sebagai Boolean. Pengetahuan target duration ini **bukan** implementasi receive/start time, delayed interpolation, slerp, force-update atau freeze/re-entry per viewer. Jangan menginterpolasi Euler target antar-tick lalu mengklaim sama dengan renderer Java.

### Antrean dan lifetime

- [FIFO](src/main/java/org/itemsadder/port/r406/R406FrameQueue.java) memeriksa sequence/incarnation dan tidak membuang target antara atau destroy untuk mengurangi beban. Overflow/gap/budget/close membuat queue **retired** dengan `retireAll()`; consumer wajib membatalkan seluruh route queue tersebut. Tidak ada resume diam-diam setelah kehilangan frame.
- [ViewerLifecycle](src/main/java/org/itemsadder/port/r406/ViewerLifecycle.java) memakai token connection+world dan objek lease baru setelah stop/re-entry/reconnect/dimension change. Callback disconnect lama tidak bisa menutup koneksi pemain yang lebih baru. Destroy incarnation lama tidak menghapus model pengganti dengan Java ID yang sama.
- Consumer harus memeriksa kembali token di event loop koneksi dan mengikat instance native berdasarkan **identity lease**, bukan Java ID atau UUID pemain saja. Removal menargetkan lease lama secara eksplisit. Tidak ada fake entity ID dialokasikan oleh library ini.
- `MOVEMENT_ONLY`, `CULLED` dan starting-only tetap raw; tidak diubah menjadi NO_CULL atau dianggap punya animasi/per-viewer semantics yang sudah diterima.

### Selector dan kualitas sumber

Seluruh **1.135 threshold**, termasuk fallback dan leaf plugin lain, dipakai. **1.124 piece → 1.075 target native + 49 whole holds** tetap utuh. Identitas `ia_port:me4_<context>` menolak ABI `me_` lama. **6.823 boundary vectors** diuji terhadap oracle linear dari graph sumber, bukan binary search yang sama.

Reader item sengaja untuk **backend Bukkit 1.20.1**: CMD integer dan `LeatherArmorMeta` RGB penuh. Integer diubah ke float32 selector client; model hash tidak dianggap CMD. Backend modern `item_model`/CMD components memerlukan reader tersendiri. Dye absent mengikuti graph **`0xA06540`**, bukan putih; foreign carrier/definition dan terminal CMD 10011 tetap non-ModelEngine.

Konteks selain NONE/FIXED, glowing outline, brightness override, enchantment glint dan transform di luar envelope menghasilkan **hold dengan alasan**, bukan pose parsial atau clamp. Resolusi target yang lolos ini tidak membuktikan lighting/alpha/mips/clock/GPU native. Semua material/geometry holds lama tetap ada; rilis dan artwork Java TEST5 tidak diubah.

## Kompilasi dan tes yang dapat direproduksi

```sh
# Persiapan eksplisit. Men-download SDK/toolchain yang dipin ke build/ saja.
# JAR pemilik dipulihkan dari objek Git main yang sudah diketahui bila cache hilang.
# Tidak switch/merge branch, meminta upload ulang, atau mengubah server.
.venv/bin/python tools/bedrock_r406_producer.py prepare

# Build/test offline ke path BARU. Exit 2 berarti library internal berhasil,
# BUKAN full-port PASS. Jangan memasangnya di plugins/ atau extensions/.
.venv/bin/python tools/bedrock_r406_producer.py build \
  --output build/bedrock-work/test5-r406.r406-library.jar

.venv/bin/python -m unittest discover -s tests \
  -p test_bedrock_r406_producer.py -v
```

Compiler ECJ memakai **`-source 17 -target 17 -proc:none`**. Runtime build Java 21 lokal tidak mengganti/mengukur JVM server. Dua SDK mirror compile-only dipin dengan Git blob/SHA256; **sembilan type Bukkit** memiliki public descriptors yang sama di keduanya. Itu bukan autentikasi vendor atau bukti binary Paper terpasang. Lihat [notices](THIRD-PARTY.md).

**26 tes Python baru** mencakup dua build offline byte-identik, input/output refusal dan graph integrity. Setiap build menjalankan **41 skenario JVM / 28.620 checks**, termasuk holder `BoneImpl`/`PivotImpl`/tracker **asli dari JAR pemilik**, dengan test doubles yang diberi label untuk renderer, viewer dan item meta. Tidak ada kelas API pengganti didefinisikan. Tes juga membandingkan **1.000 target packet / 8.000 titik affine** terhadap JOML dengan toleransi jarak **0,00002 blok**; ini batas uji CPU, bukan maximum error GPU atau jaminan semua model live.

**Regresi terpilih terbaru: 139 tes lulus / 141,888 detik / 0 skip, error atau failure** (26 producer + 25 audit R4.0.6 + 35 probe + 32 qualifier + 21 display). Bukan rerun full suite. Audit stdlib independen **0,541 detik** memverifikasi dua fingerprint parser, kedua SDK, 43 class Java-17, konstanta semua piece/hold, dan **4.368 file non-Markdown lama tetap byte-identik**. JAR internal 176.765 byte hanya berisi class proyek; tidak ada premium/SDK class atau descriptor installable.

Plugin entrypoint, NMS parser, server dan client tidak dimulai. Build membutuhkan input nyata; tes integrasi secara eksplisit skip bila cache belum dipersiapkan, bukan memakai stub lalu disebut uji binary. [Receipt terbaru](../../reports/bedrock-r406-producer-verification.json) memisahkan pengujian terbaru dari angka historis.

## Yang masih menghalangi hasil full

1. Hook **factory model yang benar-benar dipakai server**, tidak hanya wrapper yang dapat dipanggil lewat API publik.
2. Carrier/spawn/transport Geyser yang benar dan event-loop lifecycle native. Source `dad26db` tidak punya translator Java ITEM_DISPLAY; menambah custom definition bukan perbaikan translator.
3. Client-time interpolation, per-viewer cull/full-update, seluruh modifier/behavior serta clock texture global.
4. Seluruh item/equipment/UI/particle/audio dan geometry holds, kemudian penerimaan visual/performa client Bedrock.

Artefak Geyser-Spigot dari **CI resmi pada commit yang tepat** berhasil ditemukan. Unduhannya berpindah ke blob-storage di luar akses sandbox dan gagal; **tidak ada Geyser SDK JAR baru yang berhasil diambil/dikompilasi**. Tidak dibuat stub core atau carrier allay/armorstand tebakan sebagai jalan pintas. Nomor versi, blueprint dan JAR ModelEngine tidak perlu diminta ulang.

**Belum ada full `.mcpack`, mapping/plugin siap pasang atau registrasi aktif.** Coverage item keseluruhan tetap **938 kandidat / 1.270 regular pending / 23 special**. Tidak ada instalasi, reload, restart, panel, `iazip`, world/inventory edit, perubahan main atau perubahan pack Java.
