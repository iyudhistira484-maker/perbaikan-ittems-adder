# LANGKAH SEKARANG

**Update:** join Java muncul *failed to download*. Itu resource pack,
bukan furniture. Penjelasan penuh: `docs/FIX-FAILED-DOWNLOAD-JAVA.md`.

---

## Kenapa "failed to download"

Waktu join Java, server kirim **dua** pack sekaligus. Dua-duanya dari Dropbox:

| dikirim | isi |
|---|---|
| ItemsAdder | pack kamu (`generated.zip`) |
| ForcePack | `PremiumSetupTexturepack-1.21.4.zip` |

Kalau satu gagal → client tulis *failed to download*.

Tiga sebab yang nyata:

1. **URL ForcePack punya `st=`** = token berbatas waktu. Lewat waktu → Dropbox
   tolak 403 → gagal.
2. **Hash `581A7366…` basi.** Client hitung hash, beda, buang file, lapor gagal.
3. **Pack ItemsAdder di Dropbox masih yang lama.** ItemsAdder bikin
   `generated.zip` baru di `output/` tiap `/iazip` — dan **tidak** mengunggah
   sendiri ke Dropbox. Kalau belum upload, tekstur furniture di Java tidak
   muncul walau tidak ada tulisan gagal.

---

## Perbaikan: pakai self-host ItemsAdder

Berhenti pakai Dropbox. ItemsAdder bisa jadi file server sendiri — otomatis,
selalu versi terbaru, tanpa upload ulang.

### 1. Panel Pterodactyl → Network → Allocate Port → **8163**

Lalu **Restart** container dari panel. (TCP. Tidak bentrok dengan
25567/25568/25569.)

### 2. `plugins/ItemsAdder/config.yml`

```yaml
    self-host:
      enabled: true
      server-ip: 140.245.99.8
      pack-port: 8163
    external-host:
      enabled: false
```

### 3. `server.properties`

```properties
resource-pack=
resource-pack-sha1=
require-resource-pack=false
```

Kalau `resource-pack=` terisi, player dapat **dua** prompt dan satu gagal.

### 4. `/iazip`

Selesai. Mulai sekarang tiap furniture berubah cukup `/iazip`, tidak ada
upload manual.

### 5. Cek dari browser (bukan dari server)

```
http://140.245.99.8:8163/
```

Muncul unduhan = **berhasil**. Connection refused = port 8163 belum
teralokasi / firewall VPS nutup. Perbaiki itu dulu.

---

## ForcePack = pack UTAMA — diagnosis dari config asli

**Koreksi:** dua klaim saya sebelumnya salah. `hashes: ["118AFFFC…"]` tidak
dipakai (`generate-hash: true` sudah hitung sendiri), dan `st=` itu security
token, **bukan** token kedaluwarsa. Jangan kejar dua hal itu.

**Yang benar-benar terjadi:**

1. **`FAILED_DOWNLOAD.kick: true`** -> apa pun yang bikin pack gagal, kamu
   langsung ditendang. Itu sebab tulisan "failed to download" kelihatan keras.
2. **`hashes` diisi contoh dari dokumentasi** -> kalau generate-hash sekali
   gagal, ForcePack pakai `118AFFFC…` (hash `BlankPack.zip`) -> mismatch ->
   buang file -> kick. Ranjau.
3. **`await-items-adder-host: true`** tapi ItemsAdder tidak hosting apa pun
   (dia external-host ke Dropbox basi).
4. **ItemsAdder `apply-on-join: true`** -> dua ACCEPTED di detik yang sama.
   Dokumentasi ForcePack menyebut inkompatibilitas ItemsAdder eksplisit.
5. **`debug: false`** -> konsol tidak memberi tahu pack mana yang gagal.

### Tes 30 detik (paling menentukan)

Buka di browser HP/PC:

https://www.dropbox.com/scl/fi/x6cbksk4blgoa565qoq0v/PremiumSetupTexturepack-1.21.4.zip?rlkey=9seu20hr30xip2ovxkkm9crs0&st=lloqfei6&dl=1

- ZIP 20 MB terunduh -> Dropbox sehat, sebabnya di client/hash/dua-pack
- "Link temporarily disabled" -> kuota bandwidth Dropbox habis (20 GB/hari)
- "expired" / minta login / 404 -> masalah link

### Perbaikan permanen

```
1. Unduh zip-nya dari Dropbox lewat browser
2. Upload ke plugins/ForcePack/PremiumSetupTexturepack-1.21.4.zip
3. Panel -> Network -> Allocate Port -> 8080 -> Restart container
4. plugins/ForcePack/config.yml:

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

   debug: true
   load-last: true

   Actions:
     FAILED_DOWNLOAD:
       kick: false

5. STOP -> START
6. Cek: http://140.245.99.8:8080/PremiumSetupTexturepack-1.21.4.zip
```

Isi pack **tidak berubah sama sekali**. Cuma host-nya.

Detail + cara gabung jadi satu pack: `docs/FIX-FAILED-DOWNLOAD-JAVA.md`

## Masih menunggu: restart KEDUA

Furniture Bedrock belum terbukti sampai:

```
STOP server -> START server     (bukan /reload)
```

Cari di log:

```
[bedrockbundler] Loaded BedrockBundler bundle ...: 1204 items, 0 blocks
```

`1204` = Bedrock dapat furniture. `58` = ulangi stop/start.

Lalu `/iagive <nama> iadeco:simple_chair 1`, klik kanan ke lantai.

---

## Status jujur

| klaim | status |
|---|---|
| 88 furniture masuk server | ✅ terbukti dari log |
| konversi Bedrock selesai (1204) | ✅ terbukti dari log |
| Geyser memuat 1.204 item | ⬜ butuh restart kedua |
| kursi tampil di Bedrock | ⬜ **belum terbukti** |
| join Java tanpa failed download | ⬜ **belum — sedang kamu alami** |
