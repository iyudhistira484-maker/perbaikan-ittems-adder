# Log 15:16 — Bedrock BERHASIL ✅, resource pack masih salah alamat

---

## ✅ Bedrock: SELESAI

```
15:16:22 [Geyser-Spigot] [bedrockbundler] Loaded BedrockBundler bundle a8cfc48dd734: 1204 items, 0 blocks
15:17:15 [Geyser-Spigot] [bedrockbundler] Registered 1204 custom items
15:17:16 [Geyser-Spigot] [bedrockbundler] Registered resource pack BedrockBundler.mcpack
15:17:16 [Geyser-Spigot] Done (5.158s)!
```

**Ini yang kita tunggu sejak log 14:28.** Bundle `a8cfc48dd734` memuat
**1.204 item** — bukan 58 lagi. Restart kedua berhasil.

Perbandingan:

| log | bundle | item |
|---|---|---|
| 14:28 | `2039c1d88d62` | **58** (stale) |
| 15:16 | `a8cfc48dd734` | **1.204** ✅ |

Geyser juga mendaftarkan **1.205 custom items** total.

```
15:17:35 [BedrockBundler-Converter] Content is unchanged; Bedrock bundle is up to date.
```

Konverter tidak mengulang kerja — bundle lama masih valid. Normal.

**Yang perlu kamu lakukan:** masuk Bedrock, `/iagive <nama> iadeco:simple_chair 1`,
klik kanan ke lantai. Kalau kursi muncul — **tuntas**, dan itu bukti akhir
yang selama ini kita tunggu.

---

## ❌ Resource pack Java: masih gagal, dan sekarang kuncinya jelas

```
15:16:38 ERROR: ItemsAdder » Error: Please check your config.yml and see if you have enabled multiple host types.
                    You must enable one of them not all or none.
15:16:38 ERROR: ItemsAdder » You have multiple hosting methods enabled at the same time, please select only one.
                    Defaulting to simple_self_host.
15:16:38 WARN:  ItemsAdder » Using default server address: 0.0.0.0. Consider setting it in the `config.yml`
15:16:38 WARN:  ItemsAdder » Using default server port: 25567. Consider setting it in the `config.yml`
```

Dua hal dari baris itu:

**1. Masih ada lebih dari satu hosting `enabled: true`.**
ItemsAdder sendiri yang bilang. Selama ini terjadi, dia **selalu** memaksa
`simple_self_host` dan mengabaikan pilihanmu.

**2. Kunci yang salah bukan yang saya sebut sebelumnya.**

Saya sebelumnya menyuruh `simple_self_host.server_address`. Log ini
menyebut kunci lain: **`server.address`** — yang ada di **paling atas**
`config.yml`, bukan di dalam blok hosting.

Dari `config.yml` bawaan ItemsAdder 4.0.18 (saya baca dari jar-nya):

```yaml
 1| metrics: true
 2| update-checker: true
 3| server:
 4|   address: auto       # <- INI
 5|   port: auto          # <- dan ini
 6| resource-pack:
 7|   uuid: "d69238f2-b7ce-30b0-8262-17cd9490f29d"
...
14|   hosting:
15|     no-host:
16|       enabled: false
17|     simple_self_host:
18|       enabled: true
19|       server_address: 'auto'
20|       optimization:
21|         block_non_game_requests: true
22|         max_downloads_per_ip: 5
23|         max_speed_in_megabyte_ps: 30
24|     lobfile:
25|       enabled: false
26|     external-host:
27|       enabled: false
30|     self-host:
31|       enabled: false
```

`address: auto` + `port: auto` → ItemsAdder jatuh ke `getServer().getIp()`
dan `getPort()`, yang menghasilkan `0.0.0.0:25567`.

---

## Perbaikan — 2 blok di `config.yml`

### Blok A — paling atas file

```yaml
server:
  address: cp1.cipismp.my.id     # auto -> domain kamu
  port: 25567                    # auto -> port game
```

### Blok B — di dalam `resource-pack.hosting`

```yaml
    no-host:
      enabled: false
    simple_self_host:
      enabled: true                # satu-satunya yang true
      server_address: 'cp1.cipismp.my.id'
      optimization:
        block_non_game_requests: false   # <- penting, lihat catatan di bawah
        max_downloads_per_ip: 5
        max_speed_in_megabyte_ps: 30
    lobfile:
      enabled: false
    external-host:
      enabled: false               # WAJIB false
    self-host:
      enabled: false               # WAJIB false
```

**Hitung ulang:** hanya `simple_self_host.enabled` yang `true`. Kalau ada
satu saja yang ikut `true`, ItemsAdder mengulang error yang sama.

> **Kenapa `block_non_game_requests: false`?** Opsi itu membatasi request
> non-Minecraft. Kalau `true`, kamu tidak bisa menguji URL-nya dari browser —
> dan justru tes browser itu yang paling menentukan. Nyalakan lagi setelah
> berhasil.

### Lalu

```
/iazip
/iainfo
```

Baris yang harus berubah:

```
ItemsAdder »  - Download: http://cp1.cipismp.my.id:25567/resourcepack
```

Dari `0.0.0.0` menjadi domain. Kalau sudah begitu, buka di browser:

```
http://cp1.cipismp.my.id:25567/resourcepack
```

Harus langsung mengunduh ZIP.

---

## ⚠️ ForcePack: 2 MB — cek dulu

```
15:17:28 [ForcePack] Hooked into Items Adder data load
15:17:30 [ForcePack] Size of resource pack: 2 MB
15:17:30 [ForcePack] Auto-generated resource pack hash: 581A73667DF7A044AFBB4A4DE9079CAC79980A72
15:17:30 [ForcePack] Hash verification complete.
15:17:30 [ForcePack] Generated resource pack (…dropbox…PremiumSetupTexturepack-1.21.4.zip…#581a7366…)
```

Kabar bagus: **`generate-hash` bekerja.** Hash dihitung ulang, verifikasi lolos.
Jadi kekhawatiran saya soal `hashes: ["118AFFFC…"]` tidak jadi masalah di
runtime — ForcePack berhasil menghitung sendiri.

Yang perlu kamu cek: **`Size of resource pack: 2 MB`**.

Kalau file `PremiumSetupTexturepack-1.21.4.zip` di PC-mu memang sekitar 2 MB,
aman. Tapi kalau aslinya jauh lebih besar, berarti **Dropbox mengirim file
terpotong** (atau halaman error) — dan pack yang diterima pemain tidak lengkap.

Cek cepat: buka URL Dropbox-nya di browser, lihat ukuran unduhan. Cocokkan
dengan 2 MB itu.

---

## ⚠️ 8 warning path texture — bukan furniture

```
[Geyser-Spigot] The resource pack BedrockBundler.mcpack has a file in it that meets or
exceeds 80 characters in its path (textures/bedrockbundler/items/arctic_knight_frigid_lance_darkice_arctic_knight.png, 82 characters long)
```

8 file: `arctic_knight_*` dan `doombringer_axe_*` — **senjata class RPG**,
bukan furniture.

Saya cek dari repo, 5 namespace furniture, nama tekstur terpanjang:

| total path | file |
|---|---|
| 78 char | `furnituresplusfree_chiseled_quartz_block_top.png` |
| 74 char | `furnituresplusfree_chiseled_quartz_block.png` |
| 73 char | `furnituresplusfree_dark_oak_barrel_side.png` |

**Semua di bawah 80.** Jadi furniture aman. Warning ini bukan urusan kita,
dan tidak perlu diubah.

---

## Masih ada: 7 resep error

```
15:17:28 [Recipes] 'lava_lamp'. Ingredient not found 'iasurvival:iron_plate'
… (7 total)
```

Perbaikannya **sudah ada di repo** (`7625cba`), tapi belum terpasang di server.
Butuh upload ulang `contents/iadeco/configs/recipes/recipes.yml` atau
ZIP v2:

```
https://drive.google.com/uc?export=download&id=16WZr2Y-z9PbcLUf6PLjjwi27DUR0gl3r
```

Tidak memblokir apa pun — furniture tetap bisa dipakai lewat `/iagive`.

---

## Status

| klaim | status |
|---|---|
| 1.204 item termuat Geyser | ✅ **TERBUKTI** di log 15:16 |
| Bedrock bundle tidak stale lagi | ✅ `a8cfc48dd734` |
| Furniture tampil di Bedrock | ⬜ **belum** — tes `/iagive` |
| ForcePack hash | ✅ auto-generate + verify lolos |
| Resource pack Java | ❌ masih `0.0.0.0` — belum difix |
| 7 resep `iasurvival` | ❌ masih error di server (fix ada di repo) |
