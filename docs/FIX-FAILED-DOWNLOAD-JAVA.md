# `server.address` — kunci yang BENAR (koreksi)

> **Koreksi dari log 15:16.** Dokumen ini sebelumnya menyuruh mengubah
> `simple_self_host.server_address`. Itu kunci yang salah. Log startup
> menyebut kunci lain:
>
> ```
> ItemsAdder » Using default server address: 0.0.0.0. Consider setting it in the `config.yml`
> ItemsAdder » Using default server port: 25567. Consider setting it in the `config.yml`
> ```
>
> Yang dibaca adalah **`server.address`** dan **`server.port`** di **paling
> atas** `config.yml` — di luar blok `resource-pack`. Lihat
> `docs/HASIL-LOG-1516.md` untuk perbaikan terbaru.

Output `/iainfo`-mu menyegel diagnosis ini:

```
ItemsAdder » ResourcePack
ItemsAdder »  - Path: /container/plugins/ItemsAdder/output/generated.zip
ItemsAdder »  - Download: http://0.0.0.0:25567/resourcepack
ItemsAdder »  - Size: 1 MB/250 MB (0%)
      Last update: 2026-12-12 13:15:20
      Host type: simple-self-host
```

Cocok **100%** dengan log client:

```
Failed to download http://0.0.0.0:25567/resourcepack
Connection refused
```

**Selesai. Ini bukan ForcePack, bukan Dropbox, bukan hash.**

---

## Masalahnya cuma satu baris: `0.0.0.0` bukan alamat

`0.0.0.0` artinya "dengarkan di semua interface". Itu **alamat untuk bind**,
bukan alamat untuk **dihubungi**. Client tidak bisa connect ke sana.

ItemsAdder mengambil IP dari `Bukkit.getServer().getIp()`, yang membaca
`server-ip` di `server.properties`. Kalau isinya `0.0.0.0`, IA memakainya
mentah-mentah jadi `http://0.0.0.0:25567/resourcepack`.

### Perbaikan yang benar — 2 tempat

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
        block_non_game_requests: false   # supaya bisa dites dari browser
    lobfile:
      enabled: false
    external-host:
      enabled: false
    self-host:
      enabled: false
```

Hanya **satu** `enabled: true`. Lalu `/iazip` dan `/iainfo`.

---

## Petunjuk baru: kenapa mode-nya `simple-self-host`

Ini bagian yang penting. Di `ItemsAdder-4.0.18.jar`
(`itemsadder/m/ae.class`) ada string ini, berurutan:

```
hosting.simple_self_host.enabled
hosting.no-host.enabled
hosting.lobfile.enabled
hosting.external-host.enabled
hosting.self-host.enabled
"You have multiple hosting methods enabled at the same time,
 please select only one. Defaulting to simple_self_host."
```

**Kalau lebih dari satu metode hosting `enabled: true`, ItemsAdder diam-diam
memilih `simple_self_host`** — mengabaikan pilihanmu.

Itu menjelaskan kenapa config-mu terlihat memakai `external-host` (Dropbox),
tapi `iainfo` bilang `simple-self-host`.

### Cek dulu — tepat satu yang boleh `true`

```bash
grep -A10 "hosting:" plugins/ItemsAdder/config.yml
```

Hitung berapa `enabled: true` di bawah `hosting:`. **Harus tepat satu.**

---

## Perbaikan A — paling cepat, tanpa port baru

`simple_self_host` **tidak butuh port terpisah**. Dia menumpang di port game
lewat handler Netty ItemsAdder. Yang salah cuma alamatnya.

```yaml
resource-pack:
  hosting:
    no-host:
      enabled: false
    lobfile:
      enabled: false
    simple_self_host:
      enabled: true
      server_address: 'cp1.cipismp.my.id'    # domain yang dipakai player
    self-host:
      enabled: false                        # WAJIB false
      server-ip: 140.245.99.8
      pack-port: 8163
    external-host:
      enabled: false                        # WAJIB false
    auto-external-host:
      enabled: false
```

Tiga hal yang wajib benar:

1. **Hanya `simple_self_host` yang `enabled: true`.** Sisanya `false`.
2. **`server_address` diisi eksplisit** — jangan `auto`. Kalau `auto`, IA
   kembali membaca `server-ip` dari `server.properties` dan masalahnya balik.
3. Pakai **domain** (`cp1.cipismp.my.id`) kalau player connect lewat domain,
   atau IP `140.245.99.8` kalau lewat IP. Harus sama dengan yang dipakai
   player.

Lalu:

```
/iazip
/iainfo
```

`Download:` harus berubah jadi:

```
http://cp1.cipismp.my.id:25567/resourcepack
```

**Tes di browser dulu** — bukan di Minecraft:

```
http://cp1.cipismp.my.id:25567/resourcepack
```

Harus langsung mengunduh ZIP. Kalau unduh, client pasti bisa.

> Catatan: port game 25567 diproksikan panel sebagai TCP, jadi HTTP lewat
> port itu ikut jalan. Tidak perlu alokasi port tambahan.

---

## Perbaikan B — port terpisah (lebih tahan lama)

Kalau A bermasalah, pakai metode resmi `self-host`:

```
1. Panel -> Network -> Allocate Port -> 8163 -> Restart container
2. config.yml:

   simple_self_host:
     enabled: false
   self-host:
     enabled: true
     server-ip: 140.245.99.8
     pack-port: 8163
   external-host:
     enabled: false

3. /iazip
4. Browser: http://140.245.99.8:8163/generated.zip
```

Bedanya: `self-host` memakai `/generated.zip`, `simple_self_host` memakai
`/resourcepack`.

---

## `server.properties` — jangan biarkan `0.0.0.0`

```bash
grep server-ip server.properties
```

Kalau `server-ip=0.0.0.0`, **kosongkan**:

```properties
server-ip=
```

Ini tidak mengubah cara server menerima koneksi (default tetap semua
interface), tapi mencegah ItemsAdder membangun URL dari alamat tak valid.
Butuh restart untuk berlaku.

---

## Jangan lupa: ForcePack masih menunggu

```yaml
# plugins/ForcePack/config.yml
await-items-adder-host: true
```

Selama ItemsAdder gagal hosting, ForcePack **tidak pernah mengirim pack
utama**. Setelah A atau B berhasil, ForcePack ikut jalan sendiri. Kalau mau
langsung jalan tanpa menunggu:

```yaml
await-items-adder-host: false
```

**Config ForcePack-mu selebihnya sudah benar.** Jangan diubah.

---

## Soal `Size: 1 MB` — bukan masalah furniture

Saya cek isi repo:

| bagian | ukuran |
|---|---|
| seluruh PNG di `contents/` (51 pack) | **10,2 MB** (2249 file) |
| PNG khusus 5 pack furniture | **0,13 MB** (148 file) |
| model JSON furniture | 163 file |

Jadi pack 1 MB itu **wajar** untuk furniture — teksturnya memang kecil
(16x16 sampai 64x64). Yang tidak masuk adalah sebagian tekstur pack class
RPG (mage, wrath, dll). Itu isu terpisah, **bukan** penyebab furniture
hilang di Java.

Kalau setelah download berhasil furniture masih jadi paper, baru cek:

```bash
unzip -l plugins/ItemsAdder/output/generated.zip | grep -c iadeco
```

Harus > 0.

---

## Urutan kerja

```
1. grep -A10 "hosting:" plugins/ItemsAdder/config.yml   <- hitung enabled: true
2. sisakan HANYA simple_self_host.enabled: true
3. server_address: 'cp1.cipismp.my.id'   (bukan auto)
4. /iazip
5. /iainfo                               <- Download harus http://cp1...:25567/resourcepack
6. Browser: buka URL itu                 <- harus unduh
7. Join Java                             <- cek apakah masih failed
8. (kalau perlu) await-items-adder-host: false
```
