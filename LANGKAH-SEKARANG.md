# LANGKAH SEKARANG

## ✅ Bedrock: BERHASIL

Log 15:16 akhirnya menunjukkannya:

```
[bedrockbundler] Loaded BedrockBundler bundle a8cfc48dd734: 1204 items, 0 blocks
[bedrockbundler] Registered 1204 custom items
[bedrockbundler] Registered resource pack BedrockBundler.mcpack
```

**1.204 item**, bukan 58 lagi. Restart kedua berhasil.

| log | bundle | item |
|---|---|---|
| 14:28 | `2039c1d88d62` | 58 (stale) |
| 15:16 | `a8cfc48dd734` | **1.204** ✅ |

**Sekarang tes:** masuk Bedrock ->
```
/iagive <namamu> iadeco:simple_chair 1
```
klik kanan ke lantai. Kursi muncul = **tuntas seluruh proyek**.

---

## ❌ Resource pack Java: masih gagal

```
ERROR: ItemsAdder » You have multiple hosting methods enabled at the same time,
                    please select only one. Defaulting to simple_self_host.
WARN:  ItemsAdder » Using default server address: 0.0.0.0. Consider setting it in the `config.yml`
WARN:  ItemsAdder » Using default server port: 25567. Consider setting it in the `config.yml`
```

**Koreksi dari saya:** kunci yang benar bukan `simple_self_host.server_address`
seperti yang saya tulis sebelumnya. Ini **`server.address`** di **paling atas**
`config.yml`.

### Perbaikan — 2 blok

```yaml
# paling atas config.yml
server:
  address: cp1.cipismp.my.id
  port: 25567
```

```yaml
# di resource-pack.hosting
    no-host:
      enabled: false
    simple_self_host:
      enabled: true
      server_address: 'cp1.cipismp.my.id'
      optimization:
        block_non_game_requests: false
    lobfile:
      enabled: false
    external-host:
      enabled: false
    self-host:
      enabled: false
```

**Hanya satu `enabled: true`.** Kalau ada dua, ItemsAdder mengulang error
yang sama.

```
/iazip
/iainfo      -> Download harus http://cp1.cipismp.my.id:25567/resourcepack
```

Lalu tes browser URL itu. Harus langsung unduh ZIP.

---

## ⚠️ ForcePack: hash OK, ukuran perlu dicek

```
[ForcePack] Auto-generating resource pack hash.
[ForcePack] Size of resource pack: 2 MB
[ForcePack] Auto-generated resource pack hash: 581A73667DF7A044AFBB4A4DE9079CAC79980A72
[ForcePack] Hash verification complete.
```

`generate-hash` **bekerja** — hitung ulang + verifikasi lolos. Kekhawatiran
saya soal `hashes: ["118AFFFC…"]` tidak jadi masalah.

Yang perlu dicek: **2 MB itu benar?** Buka URL Dropbox-nya di browser, lihat
ukuran unduhan. Kalau aslinya jauh lebih besar, Dropbox mengirim file
terpotong.

---

## ⚠️ 8 warning path texture — BUKAN furniture

`arctic_knight_*` dan `doombringer_axe_*` = senjata class RPG.

Saya cek 5 namespace furniture: path terpanjang **78 char** (batas 80).
Furniture aman, warning ini bukan urusan kita.

---

## Masih ada: 7 resep error

Perbaikannya sudah di repo (`7625cba`) tapi belum terpasang di server.
ZIP v2 kalau mau sekalian:

```
https://drive.google.com/uc?export=download&id=16WZr2Y-z9PbcLUf6PLjjwi27DUR0gl3r
```

Tidak memblokir — `/iagive` tetap jalan.

---

## Status

| klaim | status |
|---|---|
| 1.204 item termuat Geyser | ✅ **TERBUKTI** |
| Bundle tidak stale lagi | ✅ `a8cfc48dd734` |
| Furniture tampil di Bedrock | ⬜ **belum** — tes `/iagive` |
| ForcePack hash | ✅ lolos verifikasi |
| ForcePack 2 MB wajar? | ⬜ cek ukuran asli |
| Resource pack Java | ❌ masih `0.0.0.0` |
| 7 resep `iasurvival` | ❌ fix ada di repo, belum di server |
