# Ikon Scoreboard / NPC Hilang — Cara Cek yang Pasti

Dokumen ini **bukan** diagnosis. Isinya langkah untuk membuktikan
penyebabnya, karena tebakan tidak berguna di kasus ini.

## Yang sudah dipastikan SALAH

Teori lama: "provider font di paket panel shop menunjuk file hilang,
sehingga seluruh font default dibuang."

**Tidak berlaku di kasusmu**, karena:

1. Paket panel shop **tidak kamu pasang** — jadi tidak bisa jadi sebab.
2. CraftEngine membaca font lewat `JavaFontResolver.resolveDefinition()`.
   Kalau satu provider gagal, dia menangkap exception-nya dan cuma
   `TranslationManager.warn(...)` — **satu provider gagal, provider lain
   tetap jalan**. Bukan font-fatal.

Jadi font tidak "mati total" gara-gara satu provider rusak di CraftEngine.

## Fakta yang menyempitkan penyebab

Ikon scoreboard dan NPC itu **karakter font** (harusnya font custom,
bukan `minecraft:default`) dari resource pack plugin lain.

Kalau kamu cuma menambah furniture CE lalu ikon hilang, kemungkinan
besar **pack yang memuat font itu tidak sampai ke client** — bukan fontnya
yang rusak.

CraftEngine menyusun pack sendiri: pack CE + `merge-external-folders` +
`merge-external-zip-files`, lalu di-`zip`, `upload`, `send_pack`.

Kalau salah satu sumber gagal dimuat saat reload, pack yang dikirim tetap
"berhasil" tapi **isi font-nya kurang**. Tidak ada error di chat.

## Langkah 1 — Tentukan Java atau Bedrock

Ini yang paling menentukan, dan belum terjawab.

- Kalau **Java** yang hilang → pack / urutan pack
- Kalau **Bedrock** yang hilang → ekstensi Geyser / `.cedata`

Di Bedrock, ikon dari plugin Java **tidak otomatis ikut**. CraftEngine
mengonversi font Java ke Bedrock lewat `BedrockFontGenerator`, tapi font
dari plugin lain hanya ikut kalau memang terbaca dari pack gabungan.

## Langkah 2 — Buktikan pack CE benar-benar memuat font itu

Jalankan di server:

```bash
cd plugins/CraftEngine
ls -lh cache/hosted/default/resource_pack.zip
```

Lalu periksa isinya — cari file font:

```bash
unzip -l cache/hosted/default/resource_pack.zip | grep "/font/"
```

Yang harus terlihat: file `font/*.json` dari plugin ikon kamu (bukan hanya
punya `minecraft`). Kalau **tidak ada**, berarti sumbernya tidak ikut
tergabung → di situlah masalahnya.

Kalau ada, lanjut cek bahwa PNG yang dirujuk benar-benar ada di zip itu.

## Langkah 3 — Cek log saat reload

```bash
grep -iE "font|merge|external|invalid|failed" logs/latest.log | tail -40
```

Yang dicari: peringatan soal folder/zip yang gagal digabung, atau
`is not a valid font json file`.

## Langkah 4 — Cek daftar pack di client (Java)

Di client, buka **Options → Resource Packs**. Pack server harus ada di
paling atas dan **aktif**. Kalau ada tanda seru / tidak aktif, client
memakai pack lama — dan ikon hilang.

Cara cepat: keluar-masuk server, terima ulang pack-nya.

## Yang TIDAK perlu dilakukan

- Jangan hapus folder `furniture/` — pack itu tidak memuat font.
  `deliverables/craftengine-furniture.zip` tidak punya satu pun file
  `assets/minecraft/font/`.
- Jangan ubah `bedrock.font.exclude` — nilainya masih `[]`.
- Jangan matikan `bedrock.enable` dulu. Kalau ternyata yang rusak cuma
  Bedrock, itu jadi bukti yang berguna.

## Kalau mau cepat

Matikan sementara:

```yaml
bedrock:
  enable: false
```

`/ce reload all`, lalu cek ikon di **Java**.

- Ikon kembali → penyebabnya jalur Bedrock
- Ikon tetap hilang → penyebabnya pack, bukan Bedrock

Ini satu-satunya tes yang memisahkan dua kemungkinan itu dengan pasti.
