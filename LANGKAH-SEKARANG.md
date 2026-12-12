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

## TERBUKTI: penyebabnya ItemsAdder, BUKAN ForcePack

Log client-mu menyebut ini:

```
[Download-4/ERROR]: Failed to download http://0.0.0.0:25567/resourcepack
Caused by: java.net.ConnectException: Connection refused
```

**`0.0.0.0` bukan alamat tujuan yang sah.** Client mencoba connect ke alamat
yang secara teknis tidak ada -> ditolak.

Dan UUID-nya ketemu di bytecode ItemsAdder 4.0.18 (`itemsadder/m/ae.class`):

```
resource-pack.uuid
d69238f2-b7ce-30b0-8262-17cd9490f29d
```

Persis nama folder cache di log-mu. Jadi yang gagal itu **pack ItemsAdder**,
mode **`simple_self_host`** (path `/resourcepack`, port game 25567).

Penulis ItemsAdder sendiri bilang begitu:
> *"0.0.0.0 Is an invalid IP. This is a local IP, not the external IP."*

Dan ini menjelaskan kenapa pack utamamu tidak muncul: `await-items-adder-host: true`
membuat **ForcePack menunggu** ItemsAdder hosting - yang tidak pernah berhasil.
ForcePack tidak pernah mengirim apa pun. Config ForcePack-mu **sudah benar**,
jangan diubah.

### Perbaikan

```
1. grep server-ip server.properties     -> harus KOSONG (bukan 0.0.0.0)
2. /iainfo                              -> lihat mode + URL sebenarnya
3. Panel -> Network -> Allocate Port -> 8163 -> Restart container
4. plugins/ItemsAdder/config.yml:

   simple_self_host:
     enabled: false
     server_address: auto
   self-host:
     enabled: true
     server-ip: 140.245.99.8
     pack-port: 8163
   external-host:
     enabled: false

5. /iazip
6. Buka browser: http://140.245.99.8:8163/generated.zip   <- harus unduh
7. plugins/ForcePack/config.yml: await-items-adder-host: false
8. Join Java
```

Langkah 6 yang menentukan. Browser bisa = client Minecraft pasti bisa.

Detail lengkap: `docs/FIX-FAILED-DOWNLOAD-JAVA.md`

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
