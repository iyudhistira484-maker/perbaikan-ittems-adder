# Target nyata: ModelEngine R4.0.6 / Geyser b1318

**Nomor versi sudah diterima; tidak perlu mengulang perintah versi atau mengunggah blueprint lagi.** Ini tindak lanjut pemeriksaan compatibility, **bukan `.mcpack`, plugin siap pasang, atau bukti penerimaan runtime**.

**Pembaruan setelah milestone ini:** pemilik mengunggah **`ModelEngine-4.0.6.jar` ke `main` commit `3b49fff`**. [Audit binary aktual](MODELENGINE-R406.md) kini memverifikasi hash dan 18 type API terpilih, termasuk generic tracker dan parser yang berbeda. **Jangan meminta ulang JAR tersebut.** Halaman/receipt di bawah merekam tahap sebelum upload; Geyser JAR masih belum ada dalam upload yang diperiksa.

## Yang diketahui dari pemilik

| Komponen | Bukti yang diberikan |
|---|---|
| ModelEngine | **R4.0.6**, author **Ticxo** |
| Geyser-Spigot | **2.12.1-b1318**, **git-master-dad26db** |
| Label protokol Geyser | Java **26.3**, Bedrock **26.40–26.66** |
| Client yang diminta | Bedrock **26.66** |
| Update checker | `No updates available.` |

Lihat [observasi pemilik yang dinormalisasi](../../profiles/bedrock-geyser-full/runtime-observation.json), [target ModelEngine](../../profiles/bedrock-geyser-full/modelengine-runtime-target.json), dan [hasil pemeriksaan offline](../../reports/bedrock-owner.runtime-qualification.json).

Awalan `dad26db` cocok dengan source acuan yang **sudah** dipin: `dad26db885a0a5ef53f244a4e1b635b5f275d7a2`. Console pemilik tidak mencetak seluruh 40 karakter itu. Ini kecocokan **laporan versi dengan source**, bukan autentikasi hash JAR terpasang. `Java: 26.3` pada `/geyser version` adalah versi protokol yang didukung; **bukan** bukti Paper atau JVM server sudah di-upgrade. `No updates available` juga bukan tes pack.

`target.json` dan receipt geometri/display terdahulu sengaja **tidak ditulis ulang**. Mereka dipin oleh builder deterministik dan merekam bukti yang tersedia pada saat milestone itu dibuat. Label source `2.12.1-SNAPSHOT` tetap benar walaupun versi distribusi dilaporkan sebagai `2.12.1-b1318`. **Untuk identitas console gunakan `runtime-observation.json` dan qualifier ini**, bukan field unknown-build pada receipt historis. Untuk salinan ModelEngine yang kemudian diunggah, gunakan [referensi binary R4.0.6 aktual](../../profiles/bedrock-geyser-full/modelengine-r406-binary-reference.json).

## Mengapa kontrak R4.1.0 tidak boleh langsung dipakai

Riwayat repository Javadoc resmi yang diperiksa mempunyai 11 commit, satu branch `main`, tanpa tag. Snapshot yang berlabel **R4.0.4** dan **R4.1.0** berbeda secara material:

| API | R4.0.4 yang didokumentasikan | R4.1.0 yang didokumentasikan |
|---|---|---|
| Bone render | `DisplayRenderer.Bone` nested | `DisplayBone` terpisah |
| Model item | satu `DataTracker<ItemStack>` per bone | map beberapa `BoneData`, setiap entry punya entity/item |
| Full update | argumen `Player` | argumen `UUID` |
| Parser renderer | `NMSHandler.getModelRendererParser(...)` | registry `RenderParsers` |

**Tidak satu pun otomatis merupakan ABI R4.0.6.** Tidak ditemukan label R4.0.6 pada riwayat yang diperiksa; itu tidak menyatakan dokumentasinya mustahil tersedia di tempat lain. Body dokumentasi atau implementasi plugin komersial tidak disalin ke repository. [Manifest referensi](../../profiles/bedrock-geyser-full/runtime-compatibility-references.json) menyimpan 12 fingerprint Javadoc lama, kontrak dua kandidat, riwayat yang ditinjau, dan pin kontrak R4.1.0 sebelumnya.

Pemeriksa lama [`audit_bedrock_runtime_jars.py`](../../tools/audit_bedrock_runtime_jars.py) tetap ada untuk mereproduksi pemeriksaan **referensi R4.1.0**. Ia bukan pemeriksa universal semua versi 4.x. Untuk target pemilik sekarang, gunakan [`qualify_bedrock_runtime.py`](../../tools/qualify_bedrock_runtime.py).

## Pemeriksa baru: hanya membaca file

- Mencocokkan metadata ModelEngine **persis R4.0.6**, kemudian memeriksa **kedua** bentuk classfile. Tidak memilih berdasarkan tebakan nomor minor. Tidak ada kecocokan atau kedua bentuk sama-sama cocok → tetap unresolved, bukan pilih pertama.
- Memeriksa public class/interface, descriptor method dan static/instance lewat inspector berbatas ukuran yang sudah ada. **8 class/interface** untuk kandidat lama, **9** untuk kandidat baru; bukan seluruh implementasi plugin. Tidak memanggil getter, `readModelData`, parser, dirty flag atau queue mana pun.
- Mencocokkan API Geyser serta **lima `ConstantValue` String** dari core `BuildData`: `BUILD_NUMBER`, `BRANCH`, `COMMIT`, `GIT_VERSION`, `VERSION`. Commit penuh harus cocok, bukan hanya prefix. `plugin.yml` berlabel SNAPSHOT **atau** versi b1318 yang ditinjau diperbolehkan, tetapi label itu saja tidak meluluskan pemeriksaan build.
- Menolak kandidat yang ambigu karena multi-release class, metadata bentrok, perubahan file saat dibaca, atau input ZIP/classfile yang ditolak inspector. File input tidak diubah, diekstrak, dijalankan atau dimuat oleh JVM.
- Hanya melaporkan identity fields dan konstanta build yang relevan. Tidak mengeluarkan seluruh konfigurasi/resource JAR atau private path pemilik.
- Mempertahankan batas kejujuran: classfile shape dan konstanta yang cocok bisa dipalsukan. **Bukan** verifikasi signature/authenticity, bytecode verifier, bukti file itu terpasang, atau tes perilaku/rendering.

[Bundle source Geyser MIT](../../profiles/bedrock-geyser-full/runtime-qualification-sources.json.gz) memuat **6 file asli** dengan SHA256/Git-blob dan LICENSE: template `BuildData`, command versi, penghubung `GeyserImpl`, dua build scripts, serta lisensi. Script upstream disimpan sebagai **data saja**, tidak dieksekusi. [Notices](THIRD-PARTY.md).

### Reproduksi tanpa JAR

```sh
.venv/bin/python tools/qualify_bedrock_runtime.py \
  --output build/bedrock-review/owner.runtime-qualification.json
```

Exit **2** disengaja: laporan versi/source berhasil dibuat, **belum dua binary diperiksa**. Tidak ada koneksi server maupun instalasi. Output harus baru.

### Jika salinan binary tersedia secara privat

```sh
.venv/bin/python tools/qualify_bedrock_runtime.py \
  --modelengine /path/to/ModelEngine.jar \
  --geyser /path/to/Geyser-Spigot.jar \
  --output build/bedrock-review/server.runtime-qualification.json
```

- Exit **0**: **kedua** file diberikan dan lolos sebagai kandidat review lanjutan; **bukan** runtime/full-pack PASS.
- Exit **2**: hanya observasi, satu file saja, metadata/shape/build berbeda atau ambigu. Baca `reasons` masing-masing file.
- Exit **1**: input/audit ditolak; jangan menganggap laporan sukses tersedia.

Jangan menaruh JAR plugin berlisensi atau kredensial ke repo publik. Bila menjalankan pemeriksaan di mesin sendiri, yang perlu dibagikan adalah laporan JSON-nya, bukan plugin. Bila file disediakan untuk inspeksi privat, simpan hanya di lokasi input/build yang diabaikan Git. Tidak perlu panel, password, token, reload, `iazip` atau restart. Contoh di atas **belum dijalankan terhadap binary pemilik**.

## Pengujian dan batas pekerjaan

**125 tes terpilih lulus / 248,069 detik / 0 skip, error atau failure**: **32 qualifier baru + 35 probe historis + 37 target/geometri + 21 display**. Ini **bukan** rerun seluruh suite repository. Regresi display tetap membangun jalur input eksplisit dan rekonstruksi offline, memastikan outputnya byte-identik.

Tes qualifier meliputi observasi tepat, pemisahan protokol/JVM, kedua bentuk API, konflik/versi palsu, lima konstanta build, multi-release ambiguity, classfile rusak, privasi output, output fresh-only dan kode exit. Dua tes mengompilasi **template BuildData Geyser asli** dengan compiler lokal, lalu membacanya sebagai data; bukan mengompilasi atau menjalankan Geyser/ModelEngine lengkap. Fixture classfile lain sengaja hanya header sintetis, **bukan plugin sungguhan**.

[Receipt tes dan audit preservasi](../../reports/bedrock-runtime-qualification-verification.json) · [Evidence](../../reports/bedrock-runtime-qualification-evidence.json.gz).

**Pada milestone ini** bentuk API R4.0.6 dan hash salinan JAR masih diperlukan. **Permintaan itu kini terpenuhi** oleh upload `main`; [audit langsung](MODELENGINE-R406.md) menyimpan hash dan 18 API surfaces beserta generic signatures. Tidak perlu mengulang upload/perintah versi. Autentikasi vendor, instalasi aktual, binary Geyser serta semantics/runtime tetap belum dibuktikan.

**Yang masih memerlukan implementasi/uji terpisah:** producer/transport Geyser, lifecycle viewer, Java display interpolation, modifier, native materials/clock/rendering/performa, geometry holds dan sistem item/armor/UI/particle/audio lainnya. Source Geyser acuan tetap tidak menyediakan translator Java `item_display`; mencocokkan binary atau mendaftarkan Bedrock custom entity tidak menambahkan translator itu.

Tidak ada registrasi baru, perubahan server/main, perbaikan Java yang ditimpa, ataupun `.mcpack` pada langkah ini. **938 kandidat item / 1.270 regular pending / 23 special / 0 registrasi aktif tetap sama.** [Status full port](../../reports/BEDROCK-FULL-PREFLIGHT.md).
