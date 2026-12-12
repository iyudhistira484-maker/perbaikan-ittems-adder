# Sudah diubah — sekarang urutannya ini

Config `server_address` sudah kamu isi `cp1.cipismp.my.id:25567`. Jangan
langsung `/iareload`. Ada alasan teknisnya, dan ada 2 hal lain yang harus
masuk juga sebelum tes.

---

## Kenapa RESTART, bukan `/iareload`

Saya bongkar bytecode `ItemsAdder-4.0.18.jar`:

```
/iareload  ->  yp.b(...)  ->  Main.rY()  ->  ae.an()   (menyusun ulang URL)
onEnable() ->  Main.rY()  ->  ae.an()                  (metode yang sama)
```

Jadi `/iareload` **memang** menyusun ulang URL-nya. Bagus.

**Tapi**: class config (`bbf`) punya method `reload()`, dan `/iareload`
**tidak** memanggilnya. Yang memanggil `bbf.reload()` cuma jalur
privacy-policy `/iazip`, bukan `/iareload`.

Artinya ada risiko nyata `ae.an()` membaca **nilai config lama yang masih
di memori**. Kalau itu terjadi, `/iainfo` tetap menampilkan URL tanpa
port, dan kita buang waktu.

**Restart penuh tidak punya risiko itu.** Pakai Restart.

---

## Urutan (ikuti persis)

### 1. Deploy ZIP v3 dulu — sebelum restart

Kalau ini dilewati, 7 error resep `iasurvival` masih muncul dan furniture
tidak berubah.

Panel Pterodactyl → **File Manager** → buka `plugins/ItemsAdder` →
**Upload** → pilih file ini:

```
PLUGINS-ItemsAdder-contents-v3.zip
https://drive.google.com/uc?export=download&id=1Iid2DZvQz8bkY0yIl_DSvqf7mg2VKG0x
```

Setelah ter-upload, **klik kanan** file itu → **Unarchive** (atau
**Extract**). ZIP-nya sudah berakar `ItemsAdder/`, jadi menimpa
`plugins/ItemsAdder/contents` dengan benar.

Kalau panel tanya "overwrite?", pilih **Yes / Overwrite all**.

Setelah selesai, hapus file `.zip`-nya dari File Manager (tidak
mengganggu, tapi bikin panel berantakan).

### 2. Restart server

Tombol **Restart** di panel. Bukan `/reload`, bukan `/iareload`.

### 3. Tunggu sampai benar-benar selesai

Di console, tunggu baris ini muncul:

```
[xx:xx:xx] [Server thread/INFO]: Done (73.860s)! For help, type "help"
```

**Jangan join sebelum baris `Done` muncul.** Join kemarin (`CellCrist`
15:27:17) terjadi sebelum `Done` 15:27:20 — itu sebabnya hasilnya tidak
sah.

### 4. Cek URL-nya

```
/iainfo
```

Cari baris `Download:`. Yang harus muncul:

```
Download: http://cp1.cipismp.my.id:25567/resourcepack
```

| yang muncul | artinya | langkah |
|---|---|---|
| ada `:25567` | ✅ berhasil | lanjut ke 5 |
| `cp1.cipismp.my.id/resourcepack` (tanpa port) | config belum terbaca | kirim isi blok `simple_self_host`-mu |
| `0.0.0.0:25567` | masih pakai `auto` | nilai `server_address` belum tersimpan |

### 5. Build ulang pack

```
/iazip
```

Tunggu. Ini makan waktu — di log terakhir 73 detik, dan ada watchdog
10 detik. **Watchdog itu normal**, bukan crash. Jangan restart di tengah
`/iazip`.

Yang harus kamu lihat di log setelahnya:

```
»  - Size: 17 MB/250 MB (6%)        <- atau lebih besar
```

Dan yang **harus hilang**:

```
ERROR » 'lava_lamp'. Ingredient not found 'iasurvival:iron_plate'
ERROR » 'monitor'. Ingredient not found 'iasurvival:plastic_plate'
ERROR » 'white_chandeliers'. Ingredient not found 'iasurvival:plastic'
(7 total)
```

Kalau 7 baris itu masih ada → ZIP v3 belum masuk, ulangi langkah 1.

Juga pastikan **tidak muncul lagi**:

```
ERROR » Invalid character in folders/name of file
```

### 6. Tes Java

Tutup Minecraft sepenuhnya, buka lagi, join.

Yang seharusnya terjadi: layar resource pack muncul, lalu **persentase
naik** (bukan langsung "Failed to download").

### 7. Tes Bedrock

Setelah masuk, di chat:

```
/iagive NamaKamu iadeco:simple_chair 1
```

Ganti `NamaKamu`. Kalau bisa ditaruh dan teksturnya benar → selesai.

---

## Kalau langkah 4 masih tanpa `:25567`

Kirim ke saya **isi persis** blok ini dari `plugins/ItemsAdder/config.yml`:

```yaml
resource-pack:
  hosting:
    simple_self_host:
      enabled: ...
      server_address: ...
```

Dan 10 baris di atasnya. Sering kejadian config-nya jadi seperti ini:

```yaml
resource-pack:
  hosting:
    simple_self_host:
      enabled: true
    server_address: 'cp1.cipismp.my.id:25567'   # <-- indentasi salah
```

`server_address` harus **6 spasi** di dalam `simple_self_host`, bukan
4 spasi sejajar `hosting`.

---

## Yang tidak perlu dilakukan lagi

| hal | status |
|---|---|
| Edit blok `server:` top-level | ✅ sudah, warning hilang di 15:26 |
| Hapus hosting ganda | ✅ sudah |
| Ganti ForcePack | ❌ jangan, pack itu stabil |
| Pindah ke `self-host` 8163 | ❌ batal, tak ada allocation |
| Ganti `cyansummer.png` | ❌ file asli tidak tersentuh |
| Rename furniture | ❌ 91 furniture bukan sumber warning |

---

## Ringkasan satu baris

**Deploy ZIP v3 → Restart → tunggu `Done` → `/iainfo` cek `:25567` →
`/iazip` → join Java → `/iagive` untuk Bedrock.**
