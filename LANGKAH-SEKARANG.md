# Log 15:44 — DUA PERBAIKAN BERHASIL

---

## ✅ 1. Port sudah masuk ke URL

```
[15:45:59] ItemsAdder »  - Download: http://cp1.cipismp.my.id:25567/resourcepack
```

Bandingkan riwayatnya:

| log | `Download:` | hasil |
|---|---|---|
| 15:16 | `http://0.0.0.0:25567/resourcepack` | host invalid |
| 15:27 | `http://cp1.cipismp.my.id/resourcepack` | port hilang |
| **15:45** | `http://cp1.cipismp.my.id:25567/resourcepack` | ✅ **benar** |

Prediksi dari bytecode (`ae.an()`) terbukti: `:25567` **tidak dipotong**,
plugins hanya membuang `http://` / `https://` lalu menempel
`/resourcepack`.

## ✅ 2. Tujuh resep sudah beres

```
sebelum (15:27):  Registered 80 recipes   + 7 ERROR iasurvival
sesudah (15:45):  Registering 87 recipes...
                  Registered 87 recipes.
```

**80 + 7 = 87.** Tujuh resep yang tadinya gagal sekarang masuk. Tidak ada
satu pun baris `Ingredient not found 'iasurvival:...'` di log ini.

Ini membuktikan `PLUGINS-ItemsAdder-contents-v3.zip` **sudah masuk** ke
server.

## ✅ 3. Yang tetap sehat

| komponen | status |
|---|---|
| Hosting config | ✅ 0 ERROR, 0 WARN hosting |
| Bedrock bundle | ✅ 1204 items, 1 blocks |
| Geyser | ✅ `Done (4.602s)`, STUN 140.245.99.8:25568 |
| ForcePack | ✅ hash `581A7366...` sama persis |
| Item | ✅ 1153 items, 9 categories |
| Block | ✅ REAL 1/188, Font 59/6608 |
| Server | ✅ `Done (72.750s)` |
| Watchdog | ✅ tidak ada (kali ini tidak dump) |

---

## ⏳ Yang BELUM: pack-nya belum dibangun ulang

```
[15:45:59] ItemsAdder »  - Path: /container/plugins/ItemsAdder/output/generated.zip
[15:45:59] ItemsAdder »  - Size: 17 MB/250 MB (6%)
```

17 MB itu **ZIP lama** dari build 15:27. Isinya masih ada file bermasalah
(`DIGNITY PACK`, `cyansummer - Copie.png`), karena ZIP v3 baru masuk ke
`contents/`, **belum** diproses jadi `generated.zip`.

Sebabnya: `/iazip` memang belum dijalankan.

Akibatnya kalau sekarang kamu join Java:

```
Download: http://cp1.cipismp.my.id:25567/resourcepack   <- URL sudah benar
```

URL-nya benar, tapi isi ZIP-nya masih yang punya `Invalid character`.
Karena itu **jalankan `/iazip` dulu**, baru tes join.

---

## Langkah sekarang

### 1. `/iazip`

Tunggu. Yang harus berubah:

```
Size: 17 MB/250 MB (6%)     <- angka ini bisa sama atau sedikit lebih kecil
```

Sedikit **lebih kecil** itu wajar — 4 file ber-spasi dibuang. Yang penting
**tidak** muncul lagi:

```
ERROR » Invalid character in folders/name of file: .../DIGNITY PACK
ERROR » Invalid character in folders/name of file: .../cyansummer - Copie.png
```

### 2. Tes Java

Tutup Minecraft penuh, buka lagi, join.

| hasil | artinya |
|---|---|
| persentase naik lalu selesai | ✅ SELESAI |
| `Failed to download` | kirim log **client** (bukan server) |
| pack masuk tapi tekstur furniture kotak-kotak | `/iazip` belum selesai |

### 3. Tes Bedrock

```
/iagive NamaKamu iadeco:simple_chair 1
```

---

## Catatan: warning 80 karakter itu di sisi BEDROCK

```
[15:45:46] WARN The resource pack BedrockBundler.mcpack has a file ... 
           (textures/bedrockbundler/items/arctic_knight_frigid_lance_darkice_arctic_knight.png, 82 characters)
```

Ini **bukan** furniture. Isinya:

```
arctic_knight_frigid_lance_darkice_arctic_knight.png   82
doombringer_axe_doombringer_axe_hellfire_slash_1..7    82-83
doombringer_axe_doombringer_axe_inferno_wheel_1..10    81-82
doombringer_axe_doombringer_axe_flame_slash_1..7       80
```

Semua senjata RPG dari paket premium. Muncul **hanya** di pack Bedrock
karena BedrockBundler menaruh semuanya dalam satu folder
`textures/bedrockbundler/`. Bedrock lama (mobile low-end) bisa gagal
memuat tekstur itu.

**Tidak mempengaruhi furniture.** Furniture terpanjang 78 karakter.
Kalau nanti ada senjata yang teksturnya hitam di Bedrock, itu sebabnya —
bukan karena setup furniture.

---

## Sisa yang tidak perlu dikhawatirkan

| baris | kenapa aman |
|---|---|
| `Legacy Material Support ... this is a bug!` | warning internal Paper, semua server ItemsAdder kena |
| `ViaVersion detected` | info, bukan error |
| `DeluxeMenus Could not setup NMS hook` | plugin lain, tidak ada hubungan |
| `O'DailyQuests categories_rewards missing` | plugin lain |
| `SERVER IS RUNNING IN OFFLINE/INSECURE MODE` | memang settingmu (Floodgate butuh ini) |
