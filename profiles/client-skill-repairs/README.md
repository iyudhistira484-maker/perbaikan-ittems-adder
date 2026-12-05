# Perbaikan skill dan senjata — client 1.21.11 dan 26.3

**Pack terkini:** [ARMORFIX 1.21.11 / TEST5 26.3](../../reports/CLIENT-ARMOR-FIX.md), dengan [builder armor terpisah](../client-armor-repair/README.md). Mempertahankan seluruh perbaikan senjata/portal di bawah; builder historis tidak diubah.

## Baseline senjata: dua model tersedia diperbaiki, Evo2 tetap menunggu sumber asli

**[Unduh WEAPONFIX 1.21.11 / TEST4 26.3, bukti dan cara tes](../../reports/CLIENT-WEAPON-FIX.md)** · [Manifest model/bukti dan pilihan pemilik](axe-hoe.json) · [Receipt verifikasi](../../reports/client-weapon-verification.json).

`tools/restore_axe_hoe_models.py` memperbaiki **24 binding face Doombringer Ultimate**, serta **2 binding + 2 UV cap Avarice Evolution**, lalu mengembalikan masing-masing CMD 2 ke model custom. Axe memakai UV/material pembanding dengan piksel RGBA identik; cap scythe mengikuti segmen kongruen pada model yang sama. Geometry dan seluruh PNG tetap, bukan fallback tekstur arbitrer atau penghapusan face.

**Pemilik memilih `repair_available_only`. DIAMOND_HOE CMD 3 / Avarice Evolution 2 sengaja tetap hoe vanilla.** Modelnya tidak tersedia pada pack dan arsip yang diperiksa. Builder menolak alias ke Evo1 atau model tambahan yang belum direview.

```sh
.venv/bin/python tools/restore_axe_hoe_models.py build --version 1.21.11 \
  --output build/weapon-rebuilt/ItemsAdder-CLIENT-WEAPONFIX-1.21.11.zip
.venv/bin/python tools/restore_axe_hoe_models.py build --version 26.3 \
  --output build/weapon-rebuilt/ItemsAdder-CLIENT-TEST4-26.3.zip
.venv/bin/python tools/restore_axe_hoe_models.py audit --version 1.21.11 \
  build/weapon-rebuilt/ItemsAdder-CLIENT-WEAPONFIX-1.21.11.zip
.venv/bin/python tools/restore_axe_hoe_models.py audit --version 26.3 \
  build/weapon-rebuilt/ItemsAdder-CLIENT-TEST4-26.3.zip
.venv/bin/python -m unittest discover -s tests -p 'test_restore_axe_hoe_models.py' -v
```

Tanpa `--input`, builder merekonstruksi **ENVYFIX (1.21.11) / TEST3 (26.3)** dari v2 dan referensi yang tetap ada di checkout, mengecek hash baseline, kemudian membuat salinan baru. Setelah dependensi `requirements-dev.txt` terpasang, build tidak memerlukan jaringan, Git history, cache `build/`, panel atau server. `--input` opsional hanya menerima baseline ENVYFIX/TEST3 persis, bukan v2 langsung, source ZIP atau SERVER-FILES. ZIP/sidecar yang sudah ada dan symlink input ditolak.

Audit memeriksa dua model/leaf, keputusan Evo2 yang ditahan, **7 portal Envy**, lalu atlas/world/bounds-bake versi target. Baseline ENVYFIX/TEST3 memperoleh exit 1 pada audit senjata karena dua mapping masih vanilla dan modelnya rusak; hasil baru memperoleh status **dua model diperbaiki dengan satu fallback model hilang tetap dinyatakan**. Bukan sertifikasi seluruh artwork.

**5 payload berubah:** 2 model JSON, 2 graph item dan deskripsi pack. Tidak ada file ditambah/dihapus. Semua semantik model selain 26 binding dan 2 UV cap diuji sama; semua asset lain byte-identik. **34 tes baru / 584 tes total lulus**, termasuk exact reconstruction offline dengan socket dilarang. Tidak ada uji Minecraft/GPU setelah patch; port shader armor/emote tetap belum selesai.

| Client | Byte | SHA-256 |
|---|---:|---|
| WEAPONFIX 1.21.11 | 20.430.119 | `697296e626bb2a11e966d49a2d99f12b456f3c36a5e154f37c990be9dc415c03` |
| TEST4 26.3 | 20.437.148 | `57c624dbec0838f36b4976bd1d34f32178736261ba98103af7f7d4b6acc36736` |

ZIP dipublikasikan pada commit immutable; descriptor/sidecar dan semua input rekonstruksi offline tetap di checkout, tanpa duplikasi dua binary 20 MB. Nomor hash/delivery ada di guide/receipt. Full suite juga memerlukan dependensi tes automation lama; menginstalnya tidak mengaktifkan panel.

## Baseline: pemulihan portal Envy Evolution

[Unduh kedua ZIP, diagnosis dan cara tes](../../reports/CLIENT-ENVY-PORTAL-FIX.md) · [Manifest identitas asli](envy-evolution.json) · [Receipt verifikasi](../../reports/client-envy-portal-verification.json).

`tools/restore_envy_portals.py` mengembalikan **tujuh leaf PAPER CMD 61011–61071 (langkah 10)** yang salah diarahkan ke kertas vanilla oleh fallback lama. Model dan PNG asli sudah lengkap; `#missing` hanya berada pada face nol-luas yang dilewati renderer. Tidak ada pengeditan sumber ItemsAdder/server, model, PNG atau metadata animasi.

## Build lengkap tanpa jaringan

Python 3.11+ dan dependensi `requirements-dev.txt` diperlukan. Setelah dependensi terpasang, kedua build tidak memakai jaringan, Git history, panel, server atau cache `build/` dari sesi sebelumnya:

```sh
.venv/bin/python tools/restore_envy_portals.py build --version 1.21.11 \
  --output build/envy-rebuilt/ItemsAdder-CLIENT-ENVYFIX-1.21.11.zip
.venv/bin/python tools/restore_envy_portals.py build --version 26.3 \
  --output build/envy-rebuilt/ItemsAdder-CLIENT-TEST3-26.3.zip
```

- **1.21.11:** memakai ZIP OPTIMIZED v2 yang tetap disimpan di `deliverables/`.
- **26.3:** merekonstruksi TEST1 lalu TEST2 secara sementara dari v2 dengan builder historis, mengecek checksum tepat TEST2, kemudian memulihkan tujuh portal.
- Jika baseline tersedia, `--input` boleh digunakan: hanya **v2 persis untuk 1.21.11** atau **TEST2 persis untuk 26.3** diterima. Bukan source ZIP, SERVER-FILES, TEST1 langsung, pack yang diedit, atau hasil yang sudah dipulihkan.
- Input, output, dan sidecar tidak ditimpa; pakai direktori/nama output baru. Symlink input ditolak.
- Keluaran mencakup ZIP lengkap, `.report.json`, `.audit.json.gz`, `.sha1` dan `.sha256`.

Hanya `assets/minecraft/items/paper.json` dan label `pack.mcmeta` berubah. Verifier membandingkan seluruh payload, seluruh graph PAPER sesudah membalik tepat tujuh leaf, metadata selain label, dan semua komponen asli. Perlindungan world/atlas v2 serta material workaround TEST2 tetap sama.

## Audit pemilihan model + rendering statis

```sh
.venv/bin/python tools/restore_envy_portals.py audit --version 1.21.11 \
  build/envy-rebuilt/ItemsAdder-CLIENT-ENVYFIX-1.21.11.zip
.venv/bin/python tools/restore_envy_portals.py audit --version 26.3 \
  build/envy-rebuilt/ItemsAdder-CLIENT-TEST3-26.3.zip
.venv/bin/python -m unittest discover -s tests -p 'test_restore_envy_portals.py' -v
```

`audit` mengembalikan exit **1** pada v2/TEST2 asli karena **7 mapping portal masih kertas**, meskipun dependensi model kertas sendiri valid. Hasil baru lulus pemilihan tujuh model asli, kemudian aturan renderer target:

- **1.21.11:** audit kepemilikan/quad atlas dan enumerasi world-state sebelumnya.
- **26.3:** audit berlapis atlas/world dan bounds transparansi TEST2, bukan atlas-only TEST1.
- Portal diperiksa terhadap model/PNG yang dipin, override legacy, 42 face berluas dan 84 face nol-luas; PNG didekode dan bounds face portal diuji.

Ini pemeriksaan konservatif untuk **kedua input yang sudah direview**, bukan renderer atau pemulih semua `#missing`. Jangan memakainya untuk menutupi missing texture pada face yang benar-benar dirender. Auditor fallback historis sengaja tidak diubah agar rilis lama tetap bisa direkonstruksi; jangan menerapkannya ulang pada pack hasil pemulihan ini.

## Referensi

`envy-evolution.json` mengunci hash paper graph lama, tujuh model, tujuh PNG, mapping legacy, fixture observasi pemilik dan source geometri.

- `geometry-1.21.11.java.gz` menyimpan 1 source body `SimpleUnbakedGeometry` terverifikasi Git blob/SHA-256 dari mirror `rrrRex1024/minecraft-1-21-11-source`, commit `fb136698ca0ae1f6e6e5a1b0c964740fb2f6dd18`.
- Untuk 26.3, source `UnbakedCuboidGeometry` dibaca ulang dari bundle 27 body **yang sudah ada**, `profiles/client-26.3/reference/runtime-sources.json.gz`, commit `74720c2890f22942b72d7d84958eff1b3f72b95b`. Tidak mengganti atau menduplikasi referensi lama.
- Kedua body melewati sisi sejajar dimensi yang runtuh sebelum `resolveSlot`. **Mirror source pihak ketiga, bukan bukti eksekusi client resmi.**
- Fixture baru hanya memuat observasi teknis dari log TEST2 dan keluhan pemilik; tidak menyimpan username, UUID, alamat server, chat atau tautan autentikasi. Fixture bake TEST1 yang lama tidak diubah.

**35 tes baru** meliputi diagnosis fallback lama, preservasi, bukti face nol-luas, seleksi float32/rentang/tetangga/no-CMD, rekonstruksi offline dengan socket dilarang, checksum persis, dan keselamatan input/output. Seluruh tes membutuhkan juga dependensi automation lama bila menjalankan `unittest discover -s tests`; memasang dependensi itu tidak mengaktifkan panel/workflow.

## Identitas hasil

| Client | Byte | SHA-256 |
|---|---:|---|
| ENVYFIX 1.21.11 | 20.426.810 | `be54ae2a4ae6d18c338b4465e31e08d40e295d961143dd2f7fa5422f9ae1cd56` |
| TEST3 26.3 | 20.433.836 | `5a8e1a16946174e42c60b11d0a23ccff7df150f151f6b282d3addcf9e3760ee2` |

ZIP dipublikasikan pada commit immutable; descriptor unduhan dan sidecar disimpan di checkout, tanpa menduplikasi dua binary 20 MB lagi. Seluruh input/referensi untuk rekonstruksi offline tetap ada di tree. Exact compression diuji pada Python 3.11 / zlib yang tercatat di receipt.

**Batasan:** uji cast/visual Minecraft setelah pemulihan belum ada; field CMD efek server tidak tampak di log pemilik. 154 rentang fallback lain, shader armor/emote legacy, warning particle/sound serta risiko UV/sorting workaround TEST2 tidak diselesaikan. Tidak ada live server, panel, hosting, inventori atau world yang diubah.
