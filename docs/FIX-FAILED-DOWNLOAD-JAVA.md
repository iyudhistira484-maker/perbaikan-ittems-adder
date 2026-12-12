# TERBUKTI: pack gagal karena ItemsAdder `simple_self_host` pakai IP `0.0.0.0`

Diagnosis **definitif** dari log client + bytecode ItemsAdder 4.0.18.
Dua teori saya sebelumnya (**hash ForcePack** dan **Dropbox ForcePack**)
**SALAH**. ForcePack tidak bersalah.

---

## Bukti 1 — log client menyebut alamat yang tidak ada

```
[21:40:32] [Download-4/WARN]: Existing file
  C:\Users\HP PROBOOK\AppData\Roaming\.minecraft\downloads\
  d69238f2-b7ce-30b0-8262-17cd9490f29d\
  4e47a3eca3dd5b482bc8e32cb75f165d2dbb2190 not found or had mismatched hash

[21:40:34] [Download-4/INFO]: Pack 1 failed to download
[21:40:34] [Download-4/ERROR]: Failed to download http://0.0.0.0:25567/resourcepack
Caused by: java.net.ConnectException: Connection refused: connect
```

Tiga fakta dari baris itu:

| fakta | arti |
|---|---|
| `http://0.0.0.0:25567/resourcepack` | server menyuruh client unduh dari **`0.0.0.0`** |
| port **25567** | itu **port game**, bukan port pack terpisah |
| `Connection refused` | client mencoba connect dan **ditolak** — bukan 404, bukan timeout |

`0.0.0.0` bukan alamat. Di protokol IP, `0.0.0.0` artinya "semua interface
lokal" — hanya bisa dipakai untuk **mendengarkan** (bind), **tidak bisa
dijadikan tujuan** (connect). Jadi client mencoba menghubungi alamat yang
secara teknis tidak ada → `Connection refused`.

Ini juga persis jawaban resmi ItemsAdder untuk kasus yang sama
([Issue #3867](https://github.com/PluginBugs/Issues-ItemsAdder/issues/3867)):

> *"0.0.0.0 Is an invalid IP. This is a local IP, not the external IP."*
> — LoneDev6, author ItemsAdder

---

## Bukti 2 — `d69238f2-…` itu UUID pack ItemsAdder

Dari `ItemsAdder-4.0.18.jar`, class `itemsadder/m/ae.class`, urutan string
persis seperti ini:

```
resource-pack.uuid
d69238f2-b7ce-30b0-8262-17cd9490f29d
```

Dan folder tempat client menyimpan unduhannya:

```
.minecraft\downloads\d69238f2-b7ce-30b0-8262-17cd9490f29d\
```

**Sama.** Client mencoba mengunduh pack UUID `d69238f2…` — itu pack
**ItemsAdder**, bukan pack ForcePack.

---

## Bukti 3 — mode hostingnya `simple_self_host`

Masih di class yang sama, urutan string:

```
resource-pack.hosting.simple_self_host.server_address
127.0.0.1  ->  replaceFirst  ->  auto  ->  equals
getIp()  ->  isEmpty  ->  127.0.1.1
http://
/generated.zip        (dipakai self-host)
/resourcepack         (dipakai simple_self_host)
```

Dua mode itu memang beda path:

| mode | URL yang dibuat | port |
|---|---|---|
| `self-host` | `http://<server-ip>:<pack-port>/generated.zip` | port **terpisah** (8163) |
| `simple_self_host` | `http://<ip>:<port-game>/resourcepack` | **port game** |

Log client menunjukkan `/resourcepack` di port **25567** → yang aktif
**`simple_self_host`**, bukan `self-host`.

Cara `simple_self_host` menentukan IP-nya: `Bukkit.getServer().getIp()`.
Kalau `server.properties` berisi

```properties
server-ip=0.0.0.0
```

maka `getIp()` mengembalikan `0.0.0.0` **apa adanya**, lalu ditempel jadi URL.

---

## Kenapa ini bisa terjadi meski sebelumnya "pernah jalan"

Dua kandidat, cek keduanya:

```bash
# 1. server.properties
grep server-ip server.properties

# 2. konfigurasi ItemsAdder
grep -A6 "simple_self_host" plugins/ItemsAdder/config.yml
grep -A6 "self-host" plugins/ItemsAdder/config.yml
```

Kalau nomor 1 berisi `0.0.0.0` atau kosong, itu sumbernya.
Kalau nomor 2 berisi `server_address: 0.0.0.0`, itu sumbernya.

Cek juga di dalam game:

```
/iainfo
```

Perintah itu menampilkan mode hosting dan URL lengkap yang sedang dipakai.
Kalau URL-nya berisi `0.0.0.0` atau `127.0.0.1`, **pasti ini masalahnya.**

---

## Perbaikan

### Opsi A — pindah ke `self-host` dengan port sendiri (rekomendasi)

Ini jalur resmi ItemsAdder dan tidak bergantung pada port game.

**1. Alokasi port di panel**

Panel → server → **Network** → **Allocate Port** → **8163**
Lalu **Restart container** dari panel.

**2. `plugins/ItemsAdder/config.yml`**

```yaml
resource-pack:
  hosting:
    no-host:
      enabled: false
    lobfile:
      enabled: false
    simple_self_host:
      enabled: false          # <- matikan ini (penyebabnya)
      server_address: auto
    self-host:
      enabled: true           # <- nyalakan ini
      server-ip: 140.245.99.8 # IP publik, BUKAN 0.0.0.0
      pack-port: 8163         # port terpisah, bukan 25567
    external-host:
      enabled: false
```

**3. `server.properties`**

```properties
server-ip=
```

Kosongkan. `0.0.0.0` di situ membuat ItemsAdder membangun URL yang salah.
Mengosongkannya **tidak** mengubah cara server menerima koneksi.

**4. Terapkan**

```
/iazip
```

**5. Verifikasi dari browser (bukan dari server)**

```
http://140.245.99.8:8163/generated.zip
```

Harus langsung mengunduh ZIP. Kalau *connection refused* → port 8163 belum
teralokasi atau firewall VPS menutupnya.

Lalu `/iainfo` harus menampilkan URL berawalan `http://140.245.99.8:8163/`.

### Opsi B — tetap `simple_self_host`, betulkan IP-nya

Kalau tidak bisa menambah port:

```yaml
    simple_self_host:
      enabled: true
      server_address: '140.245.99.8'   # BUKAN auto, BUKAN 0.0.0.0
```

Plus `server-ip=` dikosongkan di `server.properties`, lalu `/iazip`.

Ini memakai port game 25567. Lebih rapuh — panel harus meneruskan HTTP ke
port game — tapi bisa jalan.

---

## Efek samping: ForcePack ikut tertahan

Ini menjelaskan kenapa **pack utamamu tidak muncul sama sekali.**

```yaml
await-items-adder-host: true
```

ForcePack **menunggu** ItemsAdder selesai hosting sebelum mengirim pack-nya.
ItemsAdder tidak pernah berhasil hosting (URL-nya `0.0.0.0`), jadi ForcePack
**menunggu selamanya** — pack utama tidak pernah dikirim.

Makanya di log client hanya ada **satu** pack, yaitu punya ItemsAdder:

```
Pack 1 failed to download   <- ItemsAdder
```

Tidak ada pack kedua. Dan tidak ada kick dari ForcePack, karena ForcePack
memang belum sempat mengirim apa pun.

**Dua perbaikan, pilih satu atau dua-duanya:**

```yaml
# supaya ForcePack tidak bergantung pada ItemsAdder
await-items-adder-host: false
```

Atau selesaikan Opsi A di atas — setelah ItemsAdder berhasil hosting,
ForcePack akan jalan sendiri.

**Config ForcePack-mu sendiri sudah benar.** `generate-hash: true` + URL
Dropbox itu sah. Jangan diubah.

---

## Yang TIDAK perlu dilakukan

- ❌ jangan ganti URL Dropbox ForcePack — bukan itu yang gagal
- ❌ jangan ubah `hashes` ForcePack — `generate-hash` sudah benar
- ❌ jangan hapus `ForcePack.jar`
- ❌ jangan bersihkan `server-resource-packs` di client — bukan masalah cache

`Existing file … had mismatched hash` di log itu **normal**: client hanya
membuang cache pack lama sebelum mengunduh yang baru. Bukan error.

---

## Urutan verifikasi

```
1. grep server-ip server.properties        -> kosongkan kalau 0.0.0.0
2. /iainfo                                 -> lihat mode + URL sebenarnya
3. alokasi port 8163 di panel
4. config.yml: simple_self_host false, self-host true, server-ip 140.245.99.8
5. /iazip
6. buka http://140.245.99.8:8163/generated.zip di browser  -> harus unduh
7. await-items-adder-host: false (kalau tidak mau menunggu ItemsAdder)
8. join Java, lihat %appdata%\.minecraft\logs\latest.log
```

Langkah 6 yang menentukan. Kalau browser bisa mengunduh, client Minecraft
pasti bisa juga — keduanya memakai URL dan port yang sama.
