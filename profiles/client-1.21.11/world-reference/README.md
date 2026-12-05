# Referensi audit blok dunia 1.21.11

Profil terpisah ini digunakan oleh `tools/fix_world_blocks_1_21_11.py`, bukan dimasukkan ke glob model/atlas item milik converter recovery sebelumnya. Dengan demikian hash recovery/fallback v1 tetap bisa direproduksi.

- Assets vanilla dipin ke `c5b876288e0df01b5cd5798434b066ab97eff88c`.
- Domain properti blok berasal dari summary `c976eb3b2cfcb9f205171527dec46b266afa3ac9`, `blocks/data.json`.
- `sources.json` mencatat hash SHA-256 setiap referensi lokal dan Git blob/URL upstream untuk body vanilla. `block-properties.json` adalah subset persis enam entri dari summary; digest file upstream lengkap juga dicatat.
- Ada enam definisi blockstate vanilla, 29 model vanilla beserta rantai parent yang dibutuhkan, satu subset properti, dan enam fixture blockstate input legacy: **42 file yang diverifikasi manifest**. Tidak ada PNG vanilla yang didistribusikan.
- `legacy-input/` diambil dari fallback v1 (`a4771db56b6a613cad3de706feb43bebba5bf890c922319e7abce554d58d1f53`), yang mewarisi keenam file itu tanpa perubahan dari ZIP pemilik. Ini **bukan** data vanilla upstream.

Lima definisi legacy mempunyai lubang cakupan: brown/red mushroom dan mushroom stem masing-masing 2, chorus 63, note block 1.100. Total 1.169 dari 1.918 kombinasi tidak terpetakan. Fire sudah mencakup seluruh 512 state dan **tidak diganti**.

Fix hanya diizinkan jika lima hash blockstate input tepat cocok dengan fixture yang sudah ditinjau. Mapping yang berbeda/already-fixed/custom ditolak, bukan ditimpa berdasarkan filename. Semua kombinasi dari enam keluarga yang dioverride, setiap model berbobot/multipart, parent, texture dan atlas block diperiksa. Ini bukan auditor seluruh block/entity Minecraft atau tes GPU.

Hasil lengkap dan langkah uji: [CLIENT-WORLDFIX](../../../reports/CLIENT-WORLDFIX-1.21.11.md).
