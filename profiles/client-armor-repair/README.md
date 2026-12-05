# Armor client 1.21.11 / 26.3 — penghubung warna legacy yang dibatasi

**[Unduh ARMORFIX 1.21.11 / TEST5 26.3, diagnosis dan cara uji](../../reports/CLIENT-ARMOR-FIX.md)** · [Receipt utama](../../reports/client-armor-verification.json) · [Compiler GLSL](../../reports/client-armor-glsl-verification.json.gz).

**Empat set di badan direkonstruksi jalur render-nya dari aset yang tersedia. Delapan ikon inventory Dracula/Starlight tetap belum tersedia.** Ikon Null/Darkness yang sehat tidak diubah. Pemilik memilih kedua area, dengan hanya artwork asli yang tersedia—bukan pembuatan ikon/skin baru.

## Build lengkap offline

Python 3.11+ dan dependensi `requirements-dev.txt` diperlukan. Setelah dependency terpasang, build memakai ZIP v2 dan referensi di checkout, **tanpa jaringan, Git history, panel/server, cache `build/`, atau compiler shader**:

```sh
.venv/bin/python tools/repair_client_armor.py build --version 1.21.11 \
  --output build/armor-rebuilt/ItemsAdder-CLIENT-ARMORFIX-1.21.11.zip
.venv/bin/python tools/repair_client_armor.py build --version 26.3 \
  --output build/armor-rebuilt/ItemsAdder-CLIENT-TEST5-26.3.zip
```

Tanpa `--input`, builder merekonstruksi **WEAPONFIX 1.21.11 / TEST4 26.3** secara sementara melalui builder historis, mengecek identitas, kemudian membuat salinan baru. `--input` opsional hanya menerima dua baseline tepat tersebut. v2 langsung, pack yang diedit, SERVER-FILES dan symlink input ditolak. Output ZIP dan semua sidecar harus belum ada.

Keluaran: ZIP lengkap, `.report.json`, `.audit.json.gz`, `.sha1`, `.sha256`. Input dan output lama tidak ditimpa. Kompresi/metadata member asli dipertahankan; member tambahan mempunyai timestamp tetap. SHA pada lingkungan Python 3.11.2 / Pillow 13.0.0 / zlib 1.2.13:

| Client | Byte | SHA-256 |
|---|---:|---|
| ARMORFIX 1.21.11 | 20.459.823 | `f02b09676569f6f2819e4da335ad6b07ac505d3ab230d8b2b261cb487faa9a1f` |
| TEST5 26.3 | 20.467.595 | `0465dd190079ea6d9547f7edd697ed06a5d7fa8c85cbc8e8416c8f66e9f68d81` |

ZIP didistribusikan melalui commit immutable. Descriptor/checksum/semua input offline dipertahankan di checkout terbaru, tidak menambah duplikasi dua binary 20 MB. Jangan menjalankan builder fallback lama langsung pada hasil armor; gunakan tahapan yang dipin.

## Audit aktual dan tes regresi

```sh
.venv/bin/python tools/repair_client_armor.py audit --version 1.21.11 \
  build/armor-rebuilt/ItemsAdder-CLIENT-ARMORFIX-1.21.11.zip
.venv/bin/python tools/repair_client_armor.py audit --version 26.3 \
  build/armor-rebuilt/ItemsAdder-CLIENT-TEST5-26.3.zip
.venv/bin/python -m unittest discover -s tests -p 'test_*armor*.py' -v
```

- Baseline WEAPONFIX/TEST4 memperoleh **exit 1** pada audit armor karena penghubung belum tersedia, meskipun audit model/world-nya lulus. Hasil baru menyatakan **empat set routed, delapan ikon tetap hilang**, bukan sertifikasi lengkap.
- Seluruh payload lama selain label harus cocok digest baseline; sembilan resource tambahan harus cocok konstruksi reviewed. Tidak ada penerimaan shader lain/placeholder/icon yang ditambahkan sembarangan.
- Audit model, Envy, world/atlas dan bake tetap dijalankan. Auditor lama dipertahankan tanpa perubahan; hanya empat shader tambahan yang sudah diverifikasi persis dikeluarkan dari **proyeksi khusus audit model**. Semua model/texture/equipment tetap masuk. Shader aktual diperiksa terpisah, bukan diloloskan hanya dengan audit atlas.
- **55 tes baru / 639 total lulus.** Tes pack aktual merekonstruksi kedua versi dengan `socket.socket` dilarang dan mencocokkan input eksplisit. Tes compiler membuktikan parsers/guards dan identitas receipt nyata; compiler tidak dijalankan ulang otomatis oleh unittest.
- Full suite juga memerlukan dependensi tes automation historis dari `requirements-automation.txt`; menginstal dependency tidak mengaktifkan otomasi/panel.

## Kompilasi shader terpisah

Sediakan executable **glslang** / **glslangValidator** dari instalasi sendiri. Alat tidak mengunduh/mengeksekusi compiler secara otomatis. Dengan executable compiler tersedia, semua include/sumber sudah offline:

```sh
.venv/bin/python tools/verify_armor_shaders.py \
  build/armor-rebuilt/ItemsAdder-CLIENT-ARMORFIX-1.21.11.zip \
  --version 1.21.11 --compiler /path/to/glslang \
  --report build/armor-rebuilt/glsl-1.21.11.json
.venv/bin/python tools/verify_armor_shaders.py \
  build/armor-rebuilt/ItemsAdder-CLIENT-TEST5-26.3.zip \
  --version 26.3 --compiler /path/to/glslang \
  --report build/armor-rebuilt/glsl-26.3.json
```

Verifikasi yang sudah dilakukan memakai **Khronos glslang 16.7.0**, dibangun dari source bertag dengan konfigurasi/hash yang dicatat dalam receipt. Binary compiler/toolchain hanya scratch, bukan bagian pack atau checkout persisten.

Alat menelusuri inheritance snippet/pipeline dari sumber Java yang dipin, termasuk modifier tiga fase OIT; nilai konfigurasi tak dikenal ditolak. Include namespace diselesaikan secara lokal; `#version 330` pada import 1.21.11 dikonsolidasi untuk input compiler. Kedua pasangan vanilla dan patch dikompilasi/link; active uniform interface dibandingkan. Cabang entity non-armor yang helper-nya tidak aktif juga dibandingkan **token hasil preprocessing**.

Hasil: **17 + 78 konfigurasi pipeline**, **10 + 56 pasangan unik**, **132 compile/link termasuk kontrol vanilla**, **58 pasangan non-armor identik token**, tanpa tambahan sampler/uniform binding. Ini bukan menjalankan preprocessor Minecraft, driver OpenGL/Vulkan atau GPU.

## Artefak bukti dan batas yang disengaja

- [`review.json`](review.json): keputusan pemilik, dua baseline exact, empat set/kode warna, atlas asli, model/icon inventory, pencarian `generated (1).zip` + dua arsip, layout carrier dan batasan.
- [`references.json`](references.json), [`references.json.gz`](references.json.gz): body shader/include/equipment/vanilla PNG dan sumber renderer kedua versi; per-body Git blob/SHA-256/provenance. Referensi dari extracted-assets/mirror pihak ketiga, bukan bukti runtime Mojang.
- [`shaders/armor_bridge.glsl`](shaders/armor_bridge.glsl): helper khusus texture bertanda. Kode vanilla versi target dibaca dari bundle; modifikasi dapat dibalik persis, bukan rename shader legacy.
- [`tools/repair_client_armor.py`](../../tools/repair_client_armor.py): builder/auditor/preservasi dan oracle sampling CPU; [`tools/verify_armor_shaders.py`](../../tools/verify_armor_shaders.py): compiler checker.

Semua PNG/model/UV/animasi lama tetap. Carrier menyalin **seluruh** atlas tanpa resampling; tambahan penanda berada di ruang baru. Piksel leather/overlay vanilla target dipertahankan untuk warna biasa. `minecraft:leather` humanoid/leggings saja yang dialihkan; horse/baby tetap vanilla.

Pemilihan mengikuti **dye**, bukan CMD saat dipakai. Native custom `equippable.asset_id` lain tidak diubah oleh pack ini. Empat kode warna reserved juga berlaku pada leather biasa dengan warna yang sama. Layout sumber memiliki **satu frame per set**; tidak ada klaim mendukung multi-frame/emissive baru. Mask glowing outline tetap baseline vanilla, bukan cutout custom per-set; shader emote dan efek `_e` berbasis mod tetap terbuka.

**Belum ada uji visual/GPU setelah patch.** Jangan menyamakan kelulusan compiler/639 tes dengan pemulihan semua ikon, efek, data item server atau performa. Tidak ada perubahan plugin/panel/hosting/world/inventory, otomasi tetap disabled.
