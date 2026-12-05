# JAR ModelEngine R4.0.6 dari `main`: sudah diperiksa

**Permintaan salinan ModelEngine sudah terpenuhi. Jangan meminta ulang JAR ini, versi atau blueprint.** Pemilik mengunggah `ModelEngine-4.0.6.jar` dan meminta pemeriksaan `main`. File dibaca sebagai ZIP/classfile, **bukan dimuat atau dijalankan sebagai plugin**. Branch kerja tidak diganti/di-merge ke `main`, server tidak disentuh.

[Surface API aktual/pin binary](../../profiles/bedrock-geyser-full/modelengine-r406-binary-reference.json) · [Hasil audit file](../../reports/bedrock-modelengine.r406-binary-audit.json) · [Receipt pemeriksaan](../../reports/bedrock-modelengine-r406-verification.json) · [Inspector](../../tools/audit_modelengine_r406.py).

## Tindak lanjut implementasi

**Kendala compile SDK yang tercatat pada audit historis di bawah sudah teratasi.** [Producer R4.0.6](../r406/README.md) kini dikompilasi dengan JAR ini dan SDK Bukkit/Spigot 1.20.1 yang dipin, tanpa stub. Tes baru memuat data-holder asli (bukan plugin entrypoint/NMS/server), menguji capture sebelum parser Java, FIFO/lifetime viewer, serta koreksi target v1_20_R1. Laporan 92 tes di dokumen ini tetap hasil audit historis; [receipt producer](../../reports/bedrock-r406-producer-verification.json) terpisah. Library factory ini belum global bootstrap, Geyser carrier/transport, timing client atau full `.mcpack`.

## Identitas file yang diberikan

| Field | Hasil |
|---|---|
| Commit `main` sumber | `3b49fff2d72b73db331b1fbe063f55a5c3b571f5` |
| Nama file | `ModelEngine-4.0.6.jar` |
| Ukuran | **2.333.728 byte** |
| Git blob | `b186a8e77a99a02518195530032d0b844254e9bf` |
| Metadata plugin | `ModelEngine`, **R4.0.6**, `com.ticxo.modelengine.core.ModelEngine` |
| SHA256 | `5ace59c01bde6344feb8d5e244c3e73b0525c951a1a31b96c019df4eabd27ca0` |

Hash mengidentifikasi **file yang diberikan**, bukan signature resmi atau pembuktian bahwa file itulah yang sedang dijalankan server. JAR tidak ditambahkan ke branch kerja: hanya salinan input di `build/` yang diabaikan Git, manifest fakta API, dan laporan. Tidak ada body implementasi/bytecode plugin di laporan tersebut. Repo yang diperiksa bersifat publik; penyimpanan privat lebih tepat untuk plugin berlisensi. Tidak ada visibilitas, file atau riwayat `main` yang diubah otomatis.

## Temuan yang mengubah kontrak implementasi

**18 class/interface publik, 361 deklarasi method publik dan 91 generic method signatures** dibaca dari binary aktual. Pemeriksaan descriptor terhapus (*erased descriptor*) saja tidak cukup untuk membedakan `DataTracker<Boolean>` dari `DataTracker<Integer>`; inspector baru juga membaca atribut `Signature` sebagai data.

| Bagian | Bentuk pada JAR R4.0.6 ini |
|---|---|
| Bone | **`DisplayRenderer.Bone`** nested, bukan `DisplayBone/BoneData` |
| Item per bone | **`DataTracker<ItemStack>`**, bukan map beberapa `BoneData` atau CMD integer |
| Transform | `Vector3f` position/scale dan **kedua** `Quaternionf` left/right |
| `getStep()` | **`DataTracker<Boolean>`**, jangan dibaca sebagai integer durasi interpolasi |
| Render/visibility/glowing | Tracker `Boolean` yang berbeda, bukan satu flag pengganti |
| Glow color / brightness | Tracker `Integer`; nilai/default/encoding tidak ditebak dari tipe |
| Item display context | Tracker `ItemDisplay.ItemDisplayTransform` |
| Full update | `pushFullUpdate(Player)` / `pollFullUpdate(Player)`, bukan UUID |
| Registrasi parser | `RenderParsers.registerModelParser(Predicate, ModelRendererParser)` — **instance parser**, bukan `Supplier` R4.1.0 |
| Tracking viewer | `Map<Player, CullType>`; start/stop tracking berupa `Set<Player>` |

**`RenderParsers` ternyata sudah ada di R4.0.6 ini.** Jadi kecocokan kandidat nested-bone R4.0.4 pada qualifier terdahulu **bukan** alasan menganggap seluruh API R4.0.6 identik dengan dokumentasi R4.0.4. `DisplayBone`, `DisplayBone.BoneData` dan helper `api.utils.math.Transform` pada kontrak R4.1.0 tidak ada pada file ini.

Semua 18 type yang ditinjau memakai classfile **Java 17 / major 61**. Ini **bukan** pengukuran JVM server atau versi Minecraft. Package NMS yang ditemukan juga hanya inventaris path, bukan hasil uji kompatibilitas server.

Inspector tidak memanggil getter, `readModelData`, `pollFullUpdate`, `pollFirstSpawn`, parser, tracker setter, `clearDirty` atau queue mana pun. Ia tidak mengeksekusi `Code`/annotation, tidak membuka nested JAR, dan tidak mengeluarkan private fields, method bodies, konfigurasi JAR atau absolute input path ke laporan. Batas ukuran dan aturan ZIP/classfile memakai inspector sebelumnya; atribut `Signature` duplikat, ukuran/index constant-pool yang salah, serta text signature non-ASCII/control/di luar budget ditolak. Ini **bukan verifier grammar generic Java lengkap, bytecode verifier atau analisis semantics lengkap**.

## Hubungan dengan laporan terdahulu

Qualifier dua-kandidat berhasil mengenali file ini sebagai **legacy nested-bone candidate**, sedangkan bentuk R4.1.0 tidak cocok. Exit **2** qualifier itu bukan kegagalan upload ModelEngine: kontrak exit 0-nya mewajibkan **dua** JAR; pada `main` yang diperiksa hanya ada JAR ModelEngine, belum Geyser-Spigot.

Nomor Geyser tetap **2.12.1-b1318 / git-master-dad26db**, dengan source pin penuh `dad26db885a0a5ef53f244a4e1b635b5f275d7a2`. Versi/protokol tidak perlu ditanyakan ulang. Source tersebut tetap acuan kerja offline, tanpa menganggap binary Geyser sudah diperiksa.

`runtime-observation.json`, `modelengine-runtime-target.json`, qualifier references dan receipt `e846704` dipertahankan sebagai **bukti intake sebelumnya**, agar fingerprint/test historis tidak ditulis ulang. Pernyataan bahwa salinan/API ModelEngine belum diperiksa pada bukti lama **sudah digantikan oleh audit binary ini**, bukan alasan meminta file yang sama lagi. `installed_jar_sha256: null` tetap jujur karena inspeksi file tidak membuktikan instalasi server.

## Reproduksi read-only

Gunakan salinan binary yang sama pada lokasi input lokal/diabaikan Git:

```sh
.venv/bin/python tools/audit_modelengine_r406.py \
  --modelengine build/bedrock-conversion/owner-runtime/3b49fff2d72b73db331b1fbe063f55a5c3b571f5/ModelEngine-4.0.6.jar \
  --output build/bedrock-review/modelengine.r406-binary-audit.json

.venv/bin/python -m unittest discover -s tests -p test_audit_modelengine_r406.py -v
```

Exit **0** berarti **audit satu file dengan SHA yang dipin selesai**, bukan full pack/plugin runtime PASS. File dengan hash berbeda ditolak untuk review baru, walaupun nama/versinya sama. Output wajib baru, tidak boleh `.jar`/`.mcpack` atau menimpa file lama. Jika cache input hilang, pemilik dapat memulihkannya dari blob/commit sumber yang sudah tersedia di Git ke lokasi ignored; tidak perlu upload ulang. Tidak ada network/download tersembunyi pada inspector.

Tes yang membutuhkan binary pemilik memakai cache input di atas. Pada checkout tanpa binary tersebut, tiga tes integrasi secara eksplisit *skip*, bukan diganti fixture lalu diklaim memeriksa JAR asli. Tes generic-parser lain memakai tabel classfile sintetis yang **tidak dikompilasi, dimuat atau dieksekusi sebagai ModelEngine**.

## Verifikasi yang benar-benar dijalankan

**92 tes terpilih lulus / 5,590 detik / 0 skip, error atau failure**: **25 audit R4.0.6 baru + 35 probe JAR lama + 32 qualifier**. Tiga tes integrasi baru benar-benar membaca salinan JAR pemilik, bukan fixture pengganti; input tetap byte-identik dan dua laporan ulang identik. Ini bukan rerun seluruh suite repository atau tes rendering.

CLI audit spesifik selesai **0,164 detik / exit 0**. Qualifier dua-plugin selesai **0,215 detik / exit 2** dengan satu kandidat ModelEngine cocok; Geyser belum diberikan. Audit independen **0,737 detik**, tanpa mengimpor inspector/probe proyek, membaca ulang classfile mentah, memverifikasi Git blob, 18 type/361 method/91 generic signatures, serta **4.361 file non-Markdown sebelumnya byte-identik**. Tidak ada satu pun file non-Markdown lama ditulis ulang.

[Receipt lengkap](../../reports/bedrock-modelengine-r406-verification.json) · [Evidence tes/audit](../../reports/bedrock-modelengine-r406-evidence.json.gz). Semua angka ini mengukur pemeriksaan file/API, bukan kompatibilitas runtime atau full-pack completion.

## Batas acceptance

Kendala **ketiadaan salinan ModelEngine untuk memeriksa API terpilih** sudah teratasi. Ini bukan producer, bootstrap, transport Geyser, rendering test atau hasil konversi baru. Pengujian semantics parser/timing/culling/viewer, snapshot item, lifecycle, native alpha/material/clock/performance dan full item/armor/UI/particle/audio tetap terpisah.

Pada milestone audit ini belum ada adapter R4.0.6 terkompilasi: percobaan type-surface masih kekurangan dependency Bukkit `ItemStack`/`ItemDisplayTransform`. Tidak dibuat stub API palsu atau dihapus generic signature. **Tindak lanjut producer di atas sekarang menyelesaikan dependency/kompilasi tersebut**, tanpa menulis ulang receipt kegagalan historis. Tidak ada bukti bahwa JAR yang diunggah rusak.

**Belum full `.mcpack`: 938 kandidat / 1.270 regular pending / 23 special / 0 registrasi aktif tetap sama.** Semua asset/rilis Java, hasil actor/display sebelumnya, dan otomasi nonaktif dipertahankan. [Status keseluruhan](../../reports/BEDROCK-FULL-PREFLIGHT.md).
