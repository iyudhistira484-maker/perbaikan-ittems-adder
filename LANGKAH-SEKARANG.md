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

## SELESAI DIAGNOSA: `simple_self_host` pakai `0.0.0.0`

`/iainfo` menyegelnya:

```
Download: http://0.0.0.0:25567/resourcepack
Host type: simple-self-host
```

`0.0.0.0` itu alamat untuk **bind**, bukan untuk **dihubungi**. Client
connect ke sana -> `Connection refused`.

### Kenapa mode-nya berubah sendiri

Di bytecode ItemsAdder ada pesan:

> "You have multiple hosting methods enabled at the same time, please select
> only one. **Defaulting to simple_self_host.**"

Jadi kalau lebih dari satu metode `enabled: true`, IA diam-diam pilih
`simple_self_host` — mengabaikan pilihanmu.

### Perbaikan tercepat (tanpa port baru)

```yaml
resource-pack:
  hosting:
    no-host:
      enabled: false
    lobfile:
      enabled: false
    simple_self_host:
      enabled: true
      server_address: 'cp1.cipismp.my.id'   # BUKAN auto
    self-host:
      enabled: false                        # wajib false
    external-host:
      enabled: false                        # wajib false
```

```
/iazip
/iainfo      -> Download harus http://cp1.cipismp.my.id:25567/resourcepack
```

Tes di **browser**: buka URL itu. Harus langsung unduh ZIP.
Kalau browser bisa, client Minecraft pasti bisa.

### Sekalian

```
grep server-ip server.properties     -> kosongkan kalau 0.0.0.0
```
```yaml
# plugins/ForcePack/config.yml
await-items-adder-host: false    # biar pack utama tidak menunggu IA
```

Config ForcePack selebihnya **sudah benar**, jangan diubah.

### Soal `Size: 1 MB`

Sudah saya ukur dari repo: seluruh PNG di 51 pack = 10,2 MB suara asli
(kompresi PNG), furniture sendiri cuma 0,13 MB. Jadi 1 MB **wajar** untuk
furniture. Bukan penyebab furniture hilang.

Detail: `docs/FIX-FAILED-DOWNLOAD-JAVA.md`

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
