# Full Java → Bedrock port — target sudah ditentukan, tahap geometri tersedia

**Target pemilik:** Bedrock **26.66**, melalui **Geyser-Spigot 2.12.1-SNAPSHOT**. Tidak perlu mengulang pilihan native-vs-Geyser atau nomor client tersebut. Perangkat/mode grafis dan commit/build JAR Geyser belum diberikan; keduanya tidak menghalangi tahap geometri offline ini.

**Belum ada `.mcpack` atau mapping Geyser siap pakai.** Yang tersedia adalah kode konverter cuboid ke dokumen geometri Bedrock dan pemeriksaan sumber/provenance. Hasilnya tidak boleh disebut full port, dipasang sebagai pack, atau diganti ekstensi menjadi `.mcpack`.

- [Status keseluruhan](../../reports/BEDROCK-FULL-PREFLIGHT.md)
- [Target yang dilaporkan pemilik](target.json)
- [Verifikasi source Geyser](../../reports/bedrock-target-verification.json)
- [Ringkasan konversi geometri](../../reports/bedrock-geometry-stage.json)
- [Indeks model hasil tahap geometri](../../reports/bedrock-geometry-model-index.json.gz)
- [Receipt tes saat ini](../../reports/bedrock-geometry-verification.json)
- [Manifest referensi](references.json) dan [body Geyser MIT + LICENSE](target-references.json.gz)

## Acuan versi

`tools/bedrock_target.py` membaca body source yang dipin berdasarkan commit/Git blob/SHA256, secara offline:

- `gradle.properties` acuan berlabel `2.12.1-SNAPSHOT`.
- `GameProtocol.java` acuan secara eksplisit mendaftarkan **26.66**, memakai kelas codec `Bedrock_v2225`.
- Tidak menyimpulkan bahwa label SNAPSHOT mengidentifikasi commit JAR yang terpasang. Tidak menjalankan koneksi/login client.
- Format geometri acuan **1.21.0** mencakup per-face UV rotation. Manifest contoh Bedrock yang ditinjau memakai `min_engine_version: [1,26,60]`; UI client 26.66 bukan alasan membuat engine version `[26,66,0]`.
- Body dokumentasi Mojang tidak divendor; manifest menyimpan identitas dan fakta format. Referensi konvensi Blockbench ditinjau, bukan implementasi GPL yang disalin ke converter.

```sh
.venv/bin/python tools/bedrock_target.py
```

## Menjalankan tahap geometri

Dependency konversi tetap `requirements-dev.txt` yang sudah ada. Tidak perlu client Minecraft, server, JAR plugin, Java runtime, atau koneksi internet untuk build offline setelah dependency tersedia.

Dengan TEST5 yang tepat:

```sh
.venv/bin/python tools/bedrock_geometry.py \
  --input build/bedrock-conversion/source/ItemsAdder-CLIENT-TEST5-26.3.zip \
  --output build/bedrock-work/geometry.json.gz
```

Tanpa `--input`, source TEST5 direkonstruksi offline melalui builder Java yang sudah dipublikasikan:

```sh
.venv/bin/python tools/bedrock_geometry.py \
  --output build/bedrock-work-offline/geometry.json.gz
```

**Output harus baru:**

1. `geometry.json.gz` — bundle internal berisi dokumen `format_version: 1.21.0`, rencana binding dan witness face; **bukan resource pack**.
2. `geometry.report.json` — status, jumlah, keterbatasan dan hash bundle.
3. `geometry.model-index.json.gz` — indeks ringkas model/part/hash yang cukup kecil untuk disimpan dalam Git.

Bundle besar tetap scratch di `build/`, tidak diduplikasi ke Git. Kode, source baseline offline, referensi, indeks dan receipt tetap disimpan. Tes membandingkan hasil jalur input eksplisit dengan rekonstruksi offline, termasuk byte gzip.

Exit **2** berarti tahap selesai tetapi full port **belum siap**. Exit **1** berarti tahap ditolak/tidak lengkap. Tidak ada `--force`, tidak menimpa file/symlink, dan output `.mcpack`/`.zip` ditolak agar hasil internal tidak tersalah-artikan sebagai pack siap pasang.

## Yang benar-benar dilakukan converter

- Mengikuti 30 graph client / 2.316 rentang CMD hingga parent model, bukan menganggap semua file model adalah item terdaftar. Graph tetap original; belum diterjemahkan menjadi registration Geyser.
- Mengubah cuboid ke koordinat geometri Bedrock, mempertahankan pivot, rotasi, ukuran bertanda, UV dan rotasi UV. Source yang memakai rotasi XYZ tunggal Z=-90 tertangani. Rescale/multi-axis Euler yang belum dibuktikan ditolak, bukan diperkirakan.
- Memisahkan part berdasarkan **sprite, tint index, force-translucent dan shade**, sehingga model multi-texture tidak diam-diam memakai texture pertama untuk semua face.
- Mempertahankan display settings hasil inheritance sebagai rencana integrasi; belum menerapkannya sebagai animasi attachable/GUI/ground.
- Menyimpan deklarasi face degenerate yang memang tidak dipancarkan bake Java. Ini mencegah slot hilang pada sisi nol-area portal diaktifkan kembali. Semua face yang dirender sumber tetap dicatat/dikonversi.
- Menghitung bounds konservatif dari pivot/corner; tidak memakai bounds 2×2 yang di-hardcode untuk semua model.
- Memeriksa numeric round-trip serta korespondensi setiap face, material intent dan identifier. Ini **bukan** menjalankan renderer, schema loader, lighting atau sampler native Bedrock.
- Tidak menyentuh source PNG, frame/timing, shader, sound, font, source model/graph maupun ZIP Java.

## Yang belum selesai

41 generated-layer model, 15 model kosong/special-base yang butuh konteks, vanilla reference geometry, rendering ikon GUI, semua texture/frame/controller bindings, display transforms, attachables, worn armor, material/tint rendering, routing/state/fallback Geyser, font/UI, audio/plugin-effect integration, dan pengujian client.

51 model hasil tahap ini masih memakai signed cube sizes, dan 4 model masih membawa UV di luar sprite seperti pada source Java. Keduanya ditandai untuk uji native/review, **bukan** dinyatakan aman atau diperbaiki dengan clamp tanpa izin. `force_translucent` TEST2 baru dipertahankan sebagai intent, bukan material Bedrock yang sudah terbukti.

Keputusan source tetap: delapan ikon yang memang tidak ada memakai fallback; Avarice Evo2 CMD 3–<4 tetap hoe, tidak dialias ke Evo1. Tidak ada artwork baru atau efek pengganti.

Tidak ada pemasangan, panel/API/secret/workflow perubahan, `iazip`, reload, restart, world, atau inventory. Otomasi tetap nonaktif.
