# Laporan verifikasi — ItemsAdder-SETUP-1.21.11

Paket setup server siap pakai dengan resource pack FINAL Java 1.21.11 (ARMORFIX / jalur ATLAS OWNERSHIP
FIX v2) tertanam tanpa regenerasi.

- Folder: `deliverables/ItemsAdder-SETUP-1.21.11/`
- ZIP unduhan: `deliverables/ItemsAdder-SETUP-1.21.11.zip` (57.767.533 byte,
  SHA-256 `9127d3f95bd5ead6eacb1e8d74c7c1f825f55c74e2a7095e37e6122ad7e52c72`)
- Panduan pemakaian: `deliverables/ItemsAdder-SETUP-1.21.11/README.md`
- SHA-256 seluruh file folder: `deliverables/ItemsAdder-SETUP-1.21.11/MANIFEST.sha256` (9.568 entri)

## 1. Penentuan pack final (dari README + reports, bukan ditebak)

`README.md` bagian "Rilis Java terbaru" (`ARMORFIX Java 1.21.11`, commit immutable
`fb49c79f91d0add9c9bccdecb4810cc41201448e`) dan `reports/CLIENT-ARMOR-FIX.md` menetapkan
**`deliverables/ItemsAdder-CLIENT-ARMORFIX-1.21.11.zip`** sebagai pack pengganti lengkap terbaru untuk
client Java 1.21.11 / resource format 75.0. Ia mencakup seluruh rantai perbaikan sebelumnya
(FALLBACK → WORLDFIX → OPTIMIZED v2 / ATLAS OWNERSHIP FIX → ENVYFIX → WEAPONFIX → ARMORFIX);
OPTIMIZED v2 tetap input historis untuk reproduksi.

Catatan penting: binary `ItemsAdder-CLIENT-ARMORFIX-1.21.11.zip` **sengaja tidak ada di checkout terbaru**
(lihat `deliverables/ItemsAdder-CLIENT-ARMORFIX-1.21.11.zip.download.json`: `"checkout_storage": "Full ZIP
intentionally absent from latest checkout..."`). ZIP diambil dari rilis immutable GitHub:
commit `fb49c79f91d0add9c9bccdecb4810cc41201448e`, git blob
`20336274516d50f895374c9e2694c20e8f75d150` (terverifikasi: `git hash-object` file unduhan menghasilkan blob
yang sama). Alternatif lain tidak dipakai: `deliverables/ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip` yang ada
di checkout adalah tahap historis sebelum ARMORFIX.

## 2. Hash pack tertanam == hash ZIP deliverable sumber

| Pemeriksaan | Nilai |
|---|---|
| ZIP sumber (ARMORFIX 1.21.11 dari commit `fb49c79`) — byte | 20.459.823 |
| ZIP sumber — SHA-256 | `f02b09676569f6f2819e4da335ad6b07ac505d3ab230d8b2b261cb487faa9a1f` |
| ZIP sumber — SHA-1 | `a8a1a22898928b6d8d8af19e99b1b7a5b317adfd` |
| Sidecar repo `.sha256` / `.sha1` cocok | ya (`f02b0967…a9a1f` / `a8a1a228…adfd`) |
| `deliverables/ItemsAdder-CLIENT-ARMORFIX-1.21.11.zip.report.json` → `output` | byte 20.459.823, SHA-256 & SHA-1 sama |
| **Tertanam** `plugins/ItemsAdder/output/generated.zip` — SHA-256 | **`f02b09676569f6f2819e4da335ad6b07ac505d3ab230d8b2b261cb487faa9a1f`** |
| Tertanam — SHA-1 | `a8a1a22898928b6d8d8af19e99b1b7a5b317adfd` |
| Tertanam — byte | 20.459.823 |
| Perbandingan byte-per-byte sumber vs tertanam | **identik** |
| ZIP `deliverables/ItemsAdder-SETUP-1.21.11.zip` → member `plugins/ItemsAdder/output/generated.zip` | SHA-256 sama (`f02b0967…a9a1f`) |
| CRC ZIP sumber (`testzip`) | None / valid |
| `repair_client_armor.py audit --version 1.21.11` atas ZIP sumber | hasil `STATIC_WORN_ARMOR_BRIDGE_WITH_MISSING_ICONS_RUNTIME_PENDING`, exit 0: 4 set routed / 16 slot, 8 ikon asli dipertahankan, 8 fallback ikon hilang |
| Sembilan resource tambahan ARMORFIX pada ZIP | cocok dengan `added_resource_identities` di report (byte + SHA-256) |
| `pack.mcmeta` | `pack_format` 75, `min_format`/`max_format` `[75, 0]`, deskripsi `ItemsAdder \| ARMOR FIX \| Java 1.21.11…` |

**Kesimpulan: SHA-256 resource_pack tertanam == SHA-256 ZIP deliverable sumber
(`f02b09676569f6f2819e4da335ad6b07ac505d3ab230d8b2b261cb487faa9a1f`).** Tidak ada regenerasi, tidak ada `/iazip`.

## 3. Struktur folder sesuai `ItemsAdder/` asli

`plugins/ItemsAdder/` di paket:

| Entri | Sumber | Status |
|---|---|---|
| `config.yml` | `ItemsAdder/config.yml` | byte-identik (7.735 byte) |
| `ia_gui.yml` | `ItemsAdder/ia_gui.yml` | byte-identik (3.269 byte) |
| `lang/` | `ItemsAdder/lang/` (`en.yml`) | byte-identik (6.514 byte) |
| `contents/` | `ItemsAdder/contents/` (49 folder) | byte-identik: 3.893 file / 27.629.740 byte |
| `output/generated.zip` | ZIP ARMORFIX final | tambahan konvensi ItemsAdder (`.gitignore` repo: `ItemsAdder/output/`) |
| `resource_pack/` | ekstraksi ZIP ARMORFIX final | tambahan konvensi ItemsAdder (`.gitignore` repo: `ItemsAdder/resource_pack/`) |

Hasil perbandingan terprogram:

- 3.896 / 3.896 file `ItemsAdder/` di repo hadir byte-identik di `plugins/ItemsAdder/` (SHA-256 per file).
- 716 / 716 nama folder sumber sama; satu-satunya entri baru di level atas adalah `output` dan `resource_pack`
  (plus `README.md`/`MANIFEST.sha256` di root folder setup).
- 49 nama folder `contents/` sama persis dan berurutan sama.
- `resource_pack/` berisi 5.670 file, nama entri sama persis dengan 5.670 entri ZIP final dan seluruh bytes
  identik dengan `ZipFile.read` member-nya (`pack.mcmeta`, `pack.png`, `assets/` 76 namespace).

`storage/` **tidak** disalin (data pemain/cache milik server; README memperingatkan untuk mempertahankannya).
Tidak ada file repo lama yang diubah atau dihapus: `git status` hanya menunjukkan file baru
(`deliverables/ItemsAdder-SETUP-1.21.11/`, `deliverables/ItemsAdder-SETUP-1.21.11.zip`,
`reports/ItemsAdder-SETUP-1.21.11.md`). Sumber server (world, plugin, `Game/src`) tidak disentuh.

## 4. Isi & integritas paket

| Item | Nilai |
|---|---:|
| File di `deliverables/ItemsAdder-SETUP-1.21.11/` | 9.569 (9.568 di MANIFEST + MANIFEST sendiri) |
| Byte folder setup | 80.542.848 |
| Entri `MANIFEST.sha256` | 9.568 (`sha256sum -c --quiet` → OK) |
| Entri ZIP unduhan `ItemsAdder-SETUP-1.21.11.zip` | 9.569 unik, CRC valid |
| Byte ZIP unduhan | 57.767.533 |
| SHA-256 ZIP unduhan | `9127d3f95bd5ead6eacb1e8d74c7c1f825f55c74e2a7095e37e6122ad7e52c72` |

`MANIFEST.sha256` memakai format `sha256sum` dengan path relatif terhadap folder
`ItemsAdder-SETUP-1.21.11/` (README, MANIFEST tidak mencakup dirinya sendiri, dan seluruh isi
`plugins/ItemsAdder/` termasuk ZIP final).

## 5. Hasil tes repository

Lingkungan: Python 3.11.2, PyYAML 6.0.4, Pillow 13.0.0, cryptography 51.0.0 (dipasang dari
`requirements-dev.txt` + `requirements-automation.txt` di `.venv`, diabaikan Git). Tidak ada `java`/`javac`
di sandbox ini sehingga tes yang mensyaratkan compiler/JVM ter-skip.

Run penuh (folder setup sudah ada saat run; ZIP unduhan dibuat saat run berlangsung — tidak ada tes yang
membaca/menelusuri root repo atau ZIP setup):

```text
.venv/bin/python -m unittest discover -s tests -v
----------------------------------------------------------------------
Ran 1126 tests in 1343.834s

OK (skipped=39)
EXIT_CODE=0
```

Ringkasan: **1.126 tes dijalankan, hasil `OK`, 39 skip** (skip berasal dari `@unittest.skipUnless` yang
mensyaratkan JAR/compiler runtime Bedrock-Java yang tidak tersedia di sandbox), 0 failure/error. Log lengkap
run ada di `build/test-full.log` (scratch, tidak di-commit).

Regresi terpilih yang paling relevan dengan paket ini:

- `python -m unittest discover -s tests -p 'test_repair_client_armor.py' -v` → **36 tes, OK, 107,542 detik,
  0 skip/error/failure** (memverifikasi ARMORFIX 1.21.11 + 26.3: 9 resource tambahan, payload lama
  byte-identik, rekonstruksi offline identik, audit armor/atlas/world).
- `python tools/check_itemsadder.py source ItemsAdder --report …` → **0 error, 181 warning** (sama dengan
  baseline yang dilaporkan README; warning adalah `missing_item_model` 119, `missing_model_dependency` 34,
  `asset_merge_conflict` 11, `missing_item_texture` 8, `legacy_layout` 6, `external_host_not_verified` 1,
  `atlas_memory` 1, `shader_runtime_test` 1) dan `unique_items` 1.055.
- `python tools/repair_client_armor.py audit --version 1.21.11 <ZIP ARMORFIX>` → exit 0, status
  `STATIC_WORN_ARMOR_BRIDGE_WITH_MISSING_ICONS_RUNTIME_PENDING`.

Catatan: angka-angka ini adalah hasil run di sandbox tanpa Minecraft/GPU/server; bukan penerimaan runtime.

## 6. Batasan

- `/iazip` tidak dijalankan dan pack tidak diregenerasi; ZIP ARMORFIX ditanam apa adanya.
- Tidak ada penyajian/unduhan URL, akses panel, server, atau client Minecraft yang dijalankan.
- `config.yml` di paket masih berisi URL Dropbox lama; README menjelaskan cara upload/ganti URL dan
  verifikasi hash (bagian `resource-pack` tidak punya field hash manual).
- Batasan pack ARMORFIX tetap berlaku: 8 ikon Dracula/Starlight belum tersedia, 152 fallback historis,
  emissive/emote/glowing cutout belum dipulihkan, uji GPU belum dilakukan.
