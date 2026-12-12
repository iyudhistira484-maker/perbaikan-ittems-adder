# Log 15:27 — hosting BERES, masalahnya tinggal 1

---

## ✅ Yang sudah berhasil

### 1. Konfigurasi hosting — SELESAI

```
[15:26:37] INFO [ItemsAdder] Enabling ItemsAdder v4.0.18
[15:26:37] INFO » InteractiveChat detected, disabling `cache_font_images_and_replacements`.
```

**Nol ERROR, nol WARN** soal hosting. Empat baris yang muncul di log 15:16
semuanya hilang:

| baris yang tadinya ada | 15:16 | 15:27 |
|---|---|---|
| `Please check your config.yml… multiple host types` | ✗ ada | ✅ hilang |
| `Defaulting to simple_self_host` | ✗ ada | ✅ hilang |
| `Using default server address: 0.0.0.0` | ✗ ada | ✅ hilang |
| `default server port: 25567` | ✗ ada | ✅ hilang |

Blok `server:` + satu `hosting:` yang kamu pasang **dibaca dan diterima**.
Ini tidak perlu diutak-atik lagi.

### 2. Domain sudah masuk

```
15:16 → Download: http://0.0.0.0:25567/resourcepack
15:27 → Download: http://cp1.cipismp.my.id/resourcepack
```

### 3. Pack akhirnya benar-benar dibangun

```
[15:27:59] »  - Size: 17 MB/250 MB (6%)
```

Sebelumnya `1 MB (0%)`. Sekarang **17 MB (6%)** — 2.249 PNG masuk ke pack.

### 4. Bedrock stabil

```
[15:26:20] bundle a8cfc48dd734: 1204 items
[15:27:12] Registered 1204 custom items
[15:27:58] Converted 1204 items and 1 blocks in 8284 ms
```

Tidak ada masalah di sisi Bedrock.

---

## ❌ SATU-SATUNYA masalah yang tersisa: URL kehilangan `:25567`

Ini yang bikin Java **Failed to download**.

| `server_address` | URL yang dikirim ke player |
|---|---|
| `auto` (15:16) | `http://0.0.0.0:25567/resourcepack` ← **ada port** |
| `'cp1.cipismp.my.id'` (15:27) | `http://cp1.cipismp.my.id/resourcepack` ← **tanpa port** |

Tanpa port, client otomatis pakai **port 80 (HTTP)**. Server Minecraft-mu
ada di **25567**. Di port 80 tidak ada yang mendengarkan. Jadi client
minta `GET /resourcepack` ke port 80 → **tidak ada jawaban** → *Failed to
download*.

Ini cocok 100% dengan log client Fabric-mu yang menyebut
`http://0.0.0.0:25567/resourcepack` — di sana URL-nya memang **ada**
portnya, tapi host-nya `0.0.0.0` yang bukan alamat valid (bug lama
ItemsAdder). Sekarang host-nya sudah benar, **portnya yang hilang**.

### Tes 1 menit — tentukan sekarang

Buka di browser:

```
A.  http://cp1.cipismp.my.id/resourcepack
B.  http://cp1.cipismp.my.id:25567/resourcepack
```

| hasil | artinya | tindakan |
|---|---|---|
| **B mengunduh ZIP, A gagal** | port hilang dari URL | pakai `self-host` di bawah |
| **A mengunduh ZIP** | kamu pakai proxy/Cloudflare di 443 | tidak perlu apa-apa, langsung tes join |
| **dua-duanya gagal** | ada yang salah di luar config | kabari saya isi error browsernya |

### Kalau ternyata B yang jalan — ini gantinya

`simple_self_host` tidak punya opsi menambahkan port ke URL secara
eksplisit. Jadi pindah ke `self-host` yang punya `port` sendiri:

```yaml
hosting:
  self-host:
    enabled: true
    server-ip: 'cp1.cipismp.my.id'
    port: 8163
```

Lalu di panel Pterodactyl → **Network** → tambah **Allocation** port
**8163**.

> **Kenapa 8163, bukan 25567?** Port self-host tidak boleh sama dengan
> port game (issue ItemsAdder #3867). Kalau sama, plugin tidak bisa
> bind ke port itu dan pack tetap gagal.

Kalau 8163 tidak bisa dialokasikan, coba 8080.

Setelah itu:
```
/iazip
/iainfo
```
Lihat `Download:` — harus muncul `http://cp1.cipismp.my.id:8163/resourcepack`.

---

## 🧹 Sudah saya bersihkan (bukan penyebab gagal download)

Ada 4 file bermasalah di `contents/`, dan saya **sudah hapus di repo**:

| file | ukuran | isi |
|---|---|---|
| `contents/surthar/DIGNITY PACK` | 0 byte | kosong |
| `contents/surthar/resourcepack/assets/DIGNITY PACK` | 0 byte | kosong |
| `contents/surthar/resourcepack/assets/surthar/textures/DIGNITY PACK` | 0 byte | kosong |
| `contents/furnituresplusfree/.../textures/item/cyansummer - Copie.png` | 192 B | duplikat |

**Jangan salah paham soal ini.** Saya sebelumnya hampir bilang ini
penyebab pack gagal diterapkan — itu **tidak benar**. Yang sebenarnya
terjadi: ItemsAdder menolak memasukkan file itu ke ZIP dan menulis
`Invalid character` sebagai ERROR di log, lalu **lanjut**. Pack-nya
tetap jadi. Tekstur `cyansummer.png` yang asli **tidak tersentuh**, jadi
keempat furniture summer **masih normal**.

Jadi ini cuma kerapian: 3 file kosong + 1 duplikat, semuanya tidak
dirujuk config mana pun. Dibersihkan supaya log bersih dan tidak
menutupi error yang benar-benar penting nanti.

**Tidak perlu kamu kerjakan manual** — sudah hilang di ZIP v3.

---

## Yang TIDAK perlu dikhawatirkan

### 128 missing model — bukan furniture

```
[Pack] diagnostics: 128 warning groups (128 missing models)
```

Semua dari **class RPG**: archer, archmage, arctic_knight, assassin,
barbarian, cleric, dragon_warrior, druid, gale_glaive, illusionist, mage,
martial_artist, monk, paladin, reaper, summoner, warrior, artificer.

**Tidak ada satu pun dari `iadeco` atau `furnituresplusfree`.** Furniture
91 item aman.

### 1.448 duplicate warning — normal

Pack RPG-mu memakai file yang sama berulang (`optifine/emissive.properties`,
`null_texture/*`, `sounds/samus/null/*`). ItemsAdder pakai yang pertama,
sisanya diabaikan. Tidak merusak apa pun.

### SHADER_COMPILATION_FAILED — kosmetik

```
contents/ᴄᴏsᴍᴇᴛɪᴄs/.../rendertype_leash.fsh:7:14  'FogColor': redefinition
```

Shader dari pack cosmetics. Satu efek leash tidak jalan. **Tidak**
menggagalkan pack, tidak mempengaruhi furniture.

### Watchdog 10 detik — karena `/iazip` berat

```
[15:27:48] The server has not responded for 10 seconds! Creating thread dump
           Stack: fastjson2.JSONReaderUTF16.readString
```

ItemsAdder mem-parse 2.249 file JSON di main thread. Normal untuk pack
17 MB. Bukan crash — server lanjut sendiri. Jangan hapus plugin.

### 7 resep `iasurvival` — fix sudah siap di repo

```
[15:27:26] ERROR » 'lava_lamp'. Ingredient not found 'iasurvival:iron_plate'
[15:27:38] ERROR » (7 error yang sama persis)
```

Ini **7 error yang sama muncul dua kali** (dua fase load). Fix-nya ada
di repo sejak commit `7625cba`, **belum terpasang di server**. Masuk ke
ZIP v3.

### Join 4 detik — bukan bukti apa-apa

```
[15:27:17] CellCrist joined the game
[15:27:20] Done (73.860s)!
[15:27:21] CellCrist lost connection
```

Player join **sebelum** server selesai start. Disconnect 1 detik setelah
`Done`. Jadi tes join sebelumnya belum sah — harus join **setelah** baris
`Done`.

---

## Urutan kerja

```
1. Tes URL A dan B di browser          <- 1 menit, ini yang menentukan
2. Deploy ZIP v3 (kalau belum)         <- link di bawah
3. /iazip
4. Cek log: Size harus 17 MB, resep 7 error harus HILANG
5. /iainfo -> catat baris Download:
6. Tunggu "Done (xxs)!" BARU join Java
7. /iagive <nama> iadeco:simple_chair 1   (tes Bedrock)
```

Langkah 1 paling penting. Selama URL masih tanpa port, Java akan
**selalu** gagal download — sebersih apa pun log server-nya.

---

## ZIP bersih

```
PLUGINS-ItemsAdder-contents-v3.zip
17.986.784 byte   MD5 d19b51b68ffb94f78c534c932cf28805
https://drive.google.com/uc?export=download&id=1Iid2DZvQz8bkY0yIl_DSvqf7mg2VKG0x
```

Bedanya dengan v2: **hanya** 4 file ber-spasi di atas yang dihapus.
Furniture tetap 91, Bedrock tetap 1.204 item.
