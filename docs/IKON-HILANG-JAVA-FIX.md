# Ikon Scoreboard & NPC Hilang di JAVA — Penyebab & Perbaikan

Tanggal: 2026-12-13
Bukti: screenshot client Java 1.21.11 (bukan Bedrock).

---

## Yang terlihat di screenshot

Di scoreboard ada kotak **abu-abu tua** tepat **sebelum** label:

```
[▓] Money:   $12,100
[▓] Coins:   9,300
[▓] Level:   (25XP)
[▓] Claim:   10.06k
[▓] Players: 1
[▓] World:   Spawn
```

Kotak itu **bukan** ikon yang hilang tanpa jejak. Itu **missing glyph**:
Minecraft menemukan karakter yang tidak punya definisi di font mana pun,
lalu menggambarnya sebagai kotak kosong.

Artinya: **karakter ikonnya masih ada di teks, tapi paket fontnya tidak
terkirim.**

Bukti pembanding: di `image-16.png` (sebelum), ikon-ikon itu **tampil** —
trofi, koin, uang. Jadi dulu font-nya aktif.

---

## Penyebab

Ikon-ikon itu didefinisikan di **font default ItemsAdder**:

```
ItemsAdder-CLIENT-.../assets/minecraft/font/default.json
    84 provider bitmap
    codepoint U+C303 .. U+F846
```

File ini harus dikirim ke pemain. Ada tiga cara IA mengirimnya:

1. Sebagai resource pack sendiri
2. Dititipkan ke pack server lain (mis. pack premium 3,5 MB)
3. Di-zip keranjang client

Kalau **tidak satu pun** jalan, client tidak punya definisi glyph →
kotak abu-abu.

Skenario yang paling mungkin: pack IA dulu dikirim lewat pack premium
(`PremiumSetup-Bedrock-*.mcpack`, yang isinya juga aset Java). Sekarang
CraftEngine mengirim pack-nya sendiri sebagai pack **wajib**, dan pack
yang terpasang sebelumnya terlepas. Font IA jadi yatim.

---

## ⚠️ JANGAN LAKUKAN INI

**Jangan menyalin `assets/minecraft/font/default.json` milik ItemsAdder ke
`plugins/CraftEngine/resources/`.**

Alasannya:

`.mcmeta` ItemsAdder mendefinisikan shader `rendertype_leash.fsh` yang
**rusak untuk 1.21.11** (`FogColor` dideklarasikan dua kali). Ini yang
dulu membuat Minecraft menolak **seluruh** pack:

```
SHADER_COMPILATION_FAILED
'FogColor' : redefinition
Failed to reload resource packs
```

Kalau kamu menyalin `default.json` + `uniform.json` IA ke pack CE, kamu
memasukkan ulang jalur kegagalan yang pernah membuat pack ditolak total.
Nanti yang hilang bukan hanya ikon, tapi **seluruh tekstur**.

---

## Langkah 1 — Cek apakah font IA masih ada di pack yang dikirim

```bash
cd plugins/CraftEngine
unzip -l cache/hosted/default/resource_pack.zip | grep "/font/"
```

Yang dicari: `assets/minecraft/font/default.json` dengan isi **84 provider**.

```bash
unzip -p cache/hosted/default/resource_pack.zip \
  assets/minecraft/font/default.json | grep -c '"type"'
```

- Hasil **0** → font IA tidak terkirim. Inilah masalahnya.
- Hasil **84** → font terkirim, masalahnya di client. Lihat Langkah 3.

---

## Langkah 2 — Pastikan ItemsAdder masih mengirim pack-nya

```bash
/iainfo
```

Yang harus terlihat: `Path`, `Download`, `Size` — dan **Download bukan**
`0.0.0.0`. Konfigurasi yang benar:

```yaml
# paling atas config.yml ItemsAdder
server:
  address: <IP-publik-atau-domain>
  port: 25567
```

Lalu pastikan pemain **menerima** pack ItemsAdder. Kalau server memakai
pack wajib dari CraftEngine, paket IA harus tetap dikirim sebagai pack
tambahan, bukan digantikan.

Cara cepat memastikan: minta satu pemain Java menekan `F3+T` (reload pack),
lalu lihat apakah ikon kembali. Kalau kembali, berarti paketnya ada tapi
belum terpasang di client.

---

## Langkah 3 — Cek urutan pack di client Java

Di client, buka **Options → Resource Packs**.

| Cek | Yang benar |
|---|---|
| Pack server ada di daftar | ya |
| Posisinya di atas pack lain | ya |
| Tidak ada tanda seru | ya |

Kalau ada tanda seru, client memakai pack lama. Keluar-masuk server.

---

## Kenapa bukan furniture & bukan Bedrock

- `craftengine-furniture.zip`: **0** file font. Secara struktural tidak
  bisa menghapus ikon.
- Screenshot jelas dari **Java** (title bar Windows, hotbar & chat Java).
  Jalur Bedrock tidak terlibat.
- Panel shop tidak pernah dipasang.

---

## Kesimpulan yang masih harus dibuktikan

Saya belum bisa memastikan 100% di mana font IA berhenti terkirim tanpa
output Langkah 1. Yang sudah pasti:

1. Gejalanya adalah **missing glyph**, bukan ikon dihapus
2. Font-nya milik **ItemsAdder**, bukan furniture
3. Menyalin font IA ke CE **berbahaya** karena shader rusak
4. Dua jalur aman: biarkan IA mengirim pack sendiri, atau ekstrak
   **hanya file PNG glyph** (bukan `default.json`, bukan `shaders/`) ke
   pack CE
