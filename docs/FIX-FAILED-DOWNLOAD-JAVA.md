# ForcePack "failed to download" — diagnosis dari config asli

Saya baca config-mu. **Dua klaim saya sebelumnya salah, saya tarik:**

| yang saya bilang | kenyataan |
|---|---|
| ❌ "hash `118AFFFC…` basi" | Hash itu **tidak dipakai**. `generate-hash: true` sudah aktif, jadi ForcePack menghitung sendiri dari file asli. Angka itu cuma cadangan. |
| ❌ "`st=` token kedaluwarsa" | **Salah.** `st=` itu *security token*, bukan token berbatas waktu. Link Dropbox tidak kedaluwarsa karena `st`. |

Jadi jangan buang waktu mengejar dua hal itu. Yang benar ada di bawah.

---

## Temuan 1 — kamu di-KICK, itu sebab tulisan itu muncul

```yaml
  Actions:
    FAILED_DOWNLOAD:
      kick: true          # <- ini
    DECLINED:
      kick: true
    FAILED_RELOAD:
      kick: true
    DISCARDED:
      kick: true
```

Empat status, semuanya `kick: true`. Jadi **apa pun** yang bikin pack gagal —
download lambat, klik "No", reload gagal — pemain langsung ditendang dengan
tulisan *failed to download*. Ini bukan penyebabnya, tapi ini yang membuat
gejalanya kelihatan keras.

Dan karena `use-new-force-pack-screen: true`, di 1.17+ client **menendang
dirinya sendiri** — pesan custom tidak bisa muncul. Yang kamu lihat itu layar
vanilla, bukan pesan buatan server.

---

## Temuan 2 — `hashes` itu contoh dari dokumentasi

```yaml
      generate-hash: true
      hashes: ["118AFFFC54CDCD308702F81BA24E03223F15FE5F"]
```

`118AFFFC…` adalah hash contoh dari dokumentasi ForcePack (file `BlankPack.zip`),
bukan punya pack-mu. Selama `generate-hash` berhasil, ini diabaikan — dan dari
log startup-mu memang berhasil (muncul `#581a7366…` di URL).

**Tapi ini ranjau.** Kalau sekali saja generate-hash gagal saat startup
(Dropbox lambat, timeout), ForcePack diam-diam pakai `118AFFFC…`. Client
mengunduh pack-mu, menghitung hash, beda → **buang file → `FAILED_DOWNLOAD`
→ kamu ditendang.** Untuk semua pemain sekaligus.

Perbaikan: ganti dengan hash asli.

```yaml
      hashes: ["581A7366..."]   # ambil dari log startup, bagian #581a…
```
atau cukup hapus barisnya setelah `generate-hash` terbukti jalan. Jangan
tinggalkan angka contoh dari dokumentasi.

---

## Temuan 3 — ForcePack menunggu ItemsAdder yang tidak jadi host

```yaml
await-items-adder-host: true
```

Ini fitur ForcePack: *tunggu ItemsAdder selesai hosting pack-nya*. Masalahnya
ItemsAdder-mu **tidak hosting apa pun** — dia set `external-host` ke Dropbox:

```yaml
    external-host:
      enabled: true
      url: https://dl.dropboxusercontent.com/scl/fi/i755…/generated.zip?rlkey=…&dl=1
```

Jadi ForcePack menunggu "host" yang sebenarnya cuma link Dropbox basi. Ini
kombinasi yang tidak dirancang untuk jalan bersama.

Dan dokumentasi ForcePack menyebut **inkompatibilitas ItemsAdder secara
eksplisit:**

> *"There have been reports of ItemsAdder cancelling the screen even when its
> sending functionality has been disabled."*

Sekarang ItemsAdder-mu `apply-on-join: true` — dia **juga** mengirim pack di
detik yang sama. Dua ACCEPTED berturut-turut. Dokumentasi ForcePack:

> *"If you see … two ACCEPTED statuses, you have a plugin sending another
> resource pack."*

---

## Tes 30 detik — sebelum ubah apa pun

**Buka URL Dropbox-nya di browser HP/PC:**

```
https://www.dropbox.com/scl/fi/x6cbksk4blgoa565qoq0v/PremiumSetupTexturepack-1.21.4.zip?rlkey=9seu20hr30xip2ovxkkm9crs0&st=lloqfei6&dl=1
```

| hasil | artinya |
|---|---|
| ZIP 20 MB terunduh | Dropbox **sehat**. Sebabnya di client/hash/dua-pack. Lanjut Temuan 5. |
| halaman "Link temporarily disabled" | **Kuota bandwidth Dropbox** habis (Basic 20 GB/hari). Tunggu 24 jam. |
| halaman "expired" | Ada tanggal kedaluwarsa di setting link (paid plan). |
| minta login | Link diubah jadi "only people invited". |
| 404 | File-nya sudah diganti/dihapus. |

Ini yang memisahkan "masalah Dropbox" dari "masalah config" — tanpa menebak.

---

## Temuan 4 — `debug: false`

```yaml
  debug: false
```

Dokumentasi ForcePack: *"The first thing you want to do is enable debug mode."*
Tanpa ini, konsol tidak memberi tahu pack mana yang gagal.

**Nyalakan:**
```yaml
  debug: true
```

Lalu join. Yang muncul di konsol akan langsung menyebut sebabnya — termasuk
kalau ada dua plugin mengirim pack.

Dan yang paling menentukan — **log client, bukan log server**:

```
Windows : %appdata%\.minecraft\logs\latest.log
Linux   : ~/.minecraft/logs/latest.log
```

Cari `Failed to download`. Baris itu menyebut **URL persis** yang gagal.
Kalau URL-nya masih `dropbox.com`, config belum kepakai. Kalau ada
`Hash mismatch`, berarti Temuan 2.

---

## Perbaikan yang benar: ForcePack jadi host sendiri

Pack utama tidak pantas bergantung pada Dropbox — itu menambah empat titik
gagal (redirect, kuota harian, link dimatikan, isi file berubah). ForcePack
punya web server sendiri. Isi pack **tetap 100% sama**.

### 1. Ambil file aslinya

Unduh dari Dropbox lewat browser, simpan sebagai
`PremiumSetupTexturepack-1.21.4.zip`.
(Jika langkah "Tes 30 detik" tadi gagal, kamu perlu salinan lokal dari PC-mu.)

### 2. Upload ke `plugins/ForcePack/`

Lewat File Manager. Persis di folder itu, bukan subfolder.

### 3. Alokasi port

Panel → server → **Network** → **Allocate Port** → **8080**
Lalu **Restart container** dari panel.

### 4. `plugins/ForcePack/config.yml`

```yaml
web-server:
  enabled: true
  server-ip: 140.245.99.8
  port: 8080

Server:
  packs:
    all:
      urls: ["forcepack://PremiumSetupTexturepack-1.21.4.zip"]
      generate-hash: true
      hashes: [""]
```

Plus dua koreksi dari temuan di atas:

```yaml
  FAILED_DOWNLOAD:
    kick: false        # biar pemain tidak langsung ditendang saat diagnostik
```

```yaml
load-last: true        # kamu pakai hosting lokal + ItemsAdder
```

### 5. Restart, lalu verifikasi

```
http://140.245.99.8:8080/PremiumSetupTexturepack-1.21.4.zip
```
Harus langsung mengunduh ZIP. Kalau *connection refused* → port 8080 belum
teralokasi atau firewall VPS menutupnya.

---

## ItemsAdder: supaya `await-items-adder-host` masuk akal

ForcePack menunggu ItemsAdder. Beri dia sesuatu untuk ditunggu — host sendiri:

```yaml
# plugins/ItemsAdder/config.yml
    self-host:
      enabled: true
      server-ip: 140.245.99.8
      pack-port: 8163
    external-host:
      enabled: false
```

Alokasi port **8163**, lalu `/iazip`. Cek dengan `/iainfo`.

Alternatif kalau tidak mau dua pack: matikan `apply-on-join` di ItemsAdder dan
masukkan URL ItemsAdder ke `urls` ForcePack (1.20.3+, `urls` dan `hashes`
harus sama panjang, `generate-hash: true`):

```yaml
      urls:
        - "forcepack://PremiumSetupTexturepack-1.21.4.zip"
        - "http://140.245.99.8:8163/generated.zip"
      hashes: ["", ""]
```

---

## Urutan kerja

```
1. Tes 30 detik: buka URL Dropbox di browser          <- paling menentukan
2. debug: true, restart
3. Join Java, baca %appdata%\.minecraft\logs\latest.log
4. ForcePack self-host port 8080                     <- perbaikan permanen
5. ItemsAdder self-host port 8163 + /iazip
6. FAILED_DOWNLOAD.kick: false, kirim log client
```

Tanpa langkah 1 dan 3, semua yang lain cuma tebak-tebakan — dan saya sudah
sekali salah tebak, tidak mau ulang.
