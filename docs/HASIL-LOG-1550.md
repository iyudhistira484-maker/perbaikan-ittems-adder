# Log 15:50 — `/iazip` berhasil, tapi 4 file itu MASIH ADA

---

## ✅ Yang berhasil

### 1. Pack baru jadi

```
[15:50:12] ItemsAdder » [Pack] Started generation
[15:50:21] ItemsAdder » [Pack] Generated resourcepack assets.
[15:50:21] ItemsAdder » [Pack] Compressing resource_pack ...
[15:50:31] ItemsAdder » [Pack] Compressed in 9729ms
[15:50:31] ItemsAdder » [OK] Protected from unzip.
```

Ini build **baru**, bukan ZIP lama. Waktunya 9,7 detik —
masuk akal untuk 2.249 PNG.

### 2. URL tetap benar

```
[15:50:31] ItemsAdder »  - Download: http://cp1.cipismp.my.id:25567/resourcepack
[15:50:31] ItemsAdder »  - Size: 17 MB/250 MB (6%)
```

### 3. Resep tetap 87

```
[15:50:11] ItemsAdder » Registering 87 recipes...
[15:50:11] ItemsAdder » Registered 87 recipes.
```

Tidak ada `Ingredient not found 'iasurvival:...'` sama sekali.

### 4. ForcePack tidak berubah

```
[15:50:12] hash: 581A73667DF7A044AFBB4A4DE9079CAC79980A72
```

Hash yang sama sejak 15:16. Stabil.

---

## ❌ KOREKSI SAYA: 4 file itu masih ada

Saya bilang *"Tidak perlu kamu kerjakan manual — sudah hilang di ZIP
v3"*. **Itu salah.** Saya minta maaf.

```
[15:50:21] ERROR » Invalid character in folders/name of file:
                  resourcepack/assets/surthar/textures/DIGNITY PACK
[15:50:21] ERROR » Invalid character in folders/name of file:
                  resourcepack/assets/furnituresplusfree/textures/item/cyansummer - Copie.png
```

### Kenapa saya salah

**Unarchive itu menimpa, bukan menghapus.** File di ZIP v3 diekstrak
menimpa yang lama. Tapi 4 file bermasalah itu **tidak ada di v3**, jadi
tidak ada yang menimpanya — mereka tetap duduk di disk.

Yang berubah karena v3 cuma file yang **ada** di v3: config resep.
Itu sebabnya resep jadi 87 sementara 4 file itu masih ada.

Jadi: **v3 berhasil** untuk resep, **gagal** untuk pembersihan.

### Yang harus kamu hapus manual

Ini **tidak bisa** lewat unarchive. Lewat File Manager, buka satu per
satu path ini, lalu **Delete**:

```
plugins/ItemsAdder/contents/surthar/DIGNITY PACK
plugins/ItemsAdder/contents/surthar/resourcepack/assets/DIGNITY PACK
plugins/ItemsAdder/contents/surthar/resourcepack/assets/surthar/textures/DIGNITY PACK
plugins/ItemsAdder/contents/furnituresplusfree/resourcepack/assets/furnituresplusfree/textures/item/cyansummer - Copie.png
```

Tiga yang pertama isinya **0 byte** (bukan gambar, bukan folder).
Yang keempat duplikat 192 byte. Semuanya tidak dirujuk config.

Setelah dihapus, `/iazip` sekali lagi, dan baris `Invalid character`
harus hilang total.

---

## Penting: apakah sekarang Java sudah bisa?

**Kemungkinan besar ya.** Alurnya:

```
URL  http://cp1.cipismp.my.id:25567/resourcepack   ✅ benar
Pack 17 MB, build baru 15:50:31                    ✅ ada
File ditolak 2                                      ⚠️  tapi pack tetap jadi
```

ItemsAdder **menolak** file itu masuk ZIP, lalu lanjut. Yang tidak masuk
cuma 2 file sampah — `cyansummer.png` yang asli tetap ada, jadi
keempat furniture summer tetap normal.

**Artinya pack yang sekarang bisa dipakai.** Kamu boleh langsung tes
join Java sekarang, sebelum membereskan 4 file itu.

---

## ⚠️ Bedrock: butuh restart

```
[15:50:30] [BedrockBundler] Converted 1204 items and 1 blocks for Bedrock in 8137 ms
[15:50:30] [BedrockBundler] Restart Geyser (or the server running it) so Bedrock
                            players get the new content.
```

BedrockBundler sendiri yang minta restart. Geyser sudah jalan sejak
15:45:46 dan memuat pack-nya saat start. Jadi pack Bedrock yang baru
(15:50:30) **belum** sampai ke pemain Bedrock.

Kalau tes Bedrock sekarang hasilnya masih yang lama. **Restart dulu.**

---

## Urutan yang saya sarankan

```
1. Tes Java SEKARANG              <- pack sudah siap, 0 risiko
   Tutup Minecraft penuh, buka lagi, join.
   Kalau layar pack naik persentase -> BERHASIL.

2. Hapus 4 file di atas           <- biar log bersih
   (kalau langkah 1 sudah sukses, ini cuma kebersihan)

3. /iazip                         <- build ulang tanpa file sampah

4. Restart server                 <- supaya Bedrock dapat bundle baru

5. Tes Bedrock
   /iagive NamaKamu iadeco:simple_chair 1
```

Kalau langkah 1 **gagal**, jangan lanjut. Kirim log **client** Java-mu
(`logs/latest.log` di `.minecraft`), bukan log server. Log server tidak
akan pernah menyebut kenapa client menolak.

---

## Yang aman diabaikan

### Watchdog 10 detik

```
[15:50:21] The server has not responded for 10 seconds! Creating thread dump
           itemsadder.m.b.a(SourceFile:195)  <- File.exists()
           itemsadder.m.azr.gb / azr.l       <- enumerasi file pack
```

ItemsAdder memeriksa ribuan file satu per satu (`File.exists()`). Normal
saat `/iazip`. Bukan crash — `/iazip` selesai 10 detik kemudian
(`Compressed in 9729ms`).

### 128 missing model

Masih 128, semua dari **class RPG** (archer, archmage, arctic_knight,
assassin, barbarian, cleric, dragon_warrior, druid, gale_glaive,
illusionist, mage, martial_artist, monk, paladin, reaper, summoner,
warrior, artificer) + 3 aneh: `grape`, `miner_sandwitch`, `weed_leaf`.

**Nol dari `iadeco` atau `furnituresplusfree`.** Furniture 91 aman.

### Texture not found — juga RPG

```
draculaset:armor/dracula_*_icon      (4)
starlight:armor/starlight_*_icon     (4)
druid:druid_texture/crack_1..6       (6)
druid:druid_texture/scratch1..7      (7)
flamos:models/armor/flamos_*         (4)
item/base/blank                      (8 model darkness/null armor)
```

Semua paket premium yang file teksturnya tidak ikut. Bukan dari pekerjaan
kita.

### Duplicate 1.448 — normal

`optifine/emissive.properties`, `null_texture/*`, `sounds/samus/null/*`
ada di 20+ pack. ItemsAdder ambil yang pertama, sisanya diabaikan.

### Shader masih gagal

```
[15:50:26] [ERROR] SHADER_COMPILATION_FAILED
           contents/ᴄᴏsᴍᴇᴛɪᴄs/.../rendertype_leash.fsh:7:14 'FogColor': redefinition
```

Satu efek leash dari pack cosmetics. Tidak menggagalkan pack, tidak
menyentuh furniture.

### Nama jar aneh (kosmetik)

```
ItemsAdder-4.0.18 (1) (1).jar
```

Dua kali `(1)`. Plugin tetap satu yang termuat, jadi tidak bermasalah.
Kalau mau rapi, rename jadi `ItemsAdder-4.0.18.jar` saat server mati.

---

## Status

| komponen | status |
|---|---|
| Config hosting | ✅ 0 error |
| `Download:` + port | ✅ `cp1.cipismp.my.id:25567` |
| Resep | ✅ 87/87, 0 error |
| Pack dibangun ulang | ✅ 15:50:31, 17 MB |
| Bedrock bundle | ✅ 1204 item, tapi belum di-restart |
| 4 file ber-spasi | ❌ **masih ada** — hapus manual |
| Tes Java | ⏳ belum |
| Tes Bedrock | ⏳ butuh restart dulu |
