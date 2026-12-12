# "Failed to download" saat join Java — sebab dan perbaikan

**Gejala.** Join pakai Java, muncul tulisan *failed to download*.

Saat join Java, server mengirim **dua** resource pack sekaligus:

| # | dikirim oleh | isi | host |
|---|---|---|---|
| 1 | ItemsAdder (`apply-on-join: true`) | `generated.zip` — packmu | Dropbox (`rlkey=mu2b…`) |
| 2 | ForcePack (`version all`) | `PremiumSetupTexturepack-1.21.4.zip` | Dropbox (`rlkey=…&st=…`) |

Keduanya lewat Dropbox. Kalau salah satu gagal, client menulis
*"Failed to download resource pack"*.

---

## Kenapa gagal — 3 sebab nyata, urut dari paling mungkin

### A. Dropbox `st=` itu tanda tangan SEMENTARA

URL ForcePack di log:

```
PremiumSetupTexturepack-1.21.4.zip?rlkey=x6cbksk4blgoa565qoq0v&st=xxxxxxxx&dl=1#581a…
                                     ^^^^^^ kunci        ^^^ token berbatas waktu
```

`st=` adalah token bertanda tangan yang **kedaluwarsa**. Begitu lewat masa
berlakunya, Dropbox membalas 403 dan Minecraft melaporkan
*failed to download*. Ini paling cocok dengan gejala "tadi bisa, sekarang
tidak".

URL ItemsAdder (`rlkey=mu2b…` tanpa `st=`) belum tentu kena — tapi lihat B.

### B. Hash tidak cocok

ForcePack mengirim SHA-1 `581A7366…` bersama URL. Client mengunduh, menghitung
hash, lalu **membuang file dan melapor gagal** kalau tidak sama. Hash ini
basi setiap kali file di Dropbox diganti. ForcePack sendiri menyarankan
`generate-hash: true` supaya tidak pernah basi.

### C. Pack ItemsAdder di Dropbox itu STALE

Ini yang paling penting: setelah 88 furniture ditambahkan, ItemsAdder
membuat `generated.zip` **baru** (1 MB, di `plugins/ItemsAdder/output/`).
ItemsAdder **tidak bisa** mengunggah sendiri ke Dropbox — kamu harus upload
manual. Kalau belum, yang ada di Dropbox masih pack lama:

> tekstur furniture di Java **tidak akan muncul** walau tidak ada tulisan
> failed to download.

Jadi masalah host ini harus diselesaikan, bukan cuma diakali.

---

## Perbaikan: berhenti pakai Dropbox, pakai self-host ItemsAdder

ItemsAdder bisa menyalakan web server sendiri dan menyajikan pack-nya
**otomatis, selalu versi terbaru**, tanpa upload ulang, tanpa token kedaluwarsa.

### 1. Buka port di Pterodactyl (wajib, sekali saja)

Panel → server → **Network** → **Allocate Port** → isi **8163**.

Lalu **Restart** container dari panel supaya port-nya terbuka.
(Harus TCP. Port ini **tidak** bentrok dengan 25567/25568/25569.)

### 2. Ubah `plugins/ItemsAdder/config.yml`

Cari blok ini:

```yaml
resource-pack:
  hosting:
    no-host:
      enabled: false
    lobfile:
      enabled: false
    self-host:
      enabled: false
      server-ip: 127.0.0.1
      pack-port: 8163
    external-host:
      enabled: true
      url: https://dl.dropboxusercontent.com/scl/fi/i755…
```

Ubah jadi:

```yaml
    self-host:
      enabled: true          # <- false jadi true
      server-ip: 140.245.99.8   # IP server kamu
      pack-port: 8163
    external-host:
      enabled: false         # <- true jadi false
```

Itu saja. Empat baris.

### 3. Pastikan `server.properties` tidak ikut mengirim pack

```properties
resource-pack=
resource-pack-sha1=
require-resource-pack=false
```

Kalau `resource-pack=` terisi, server vanilla **juga** mengirim pack →
client dapat dua prompt dan salah satunya gagal. Kosongkan.

### 4. Terapkan

```
/iazip
```

ItemsAdder sekarang menyajikan pack-nya sendiri dari
`http://140.245.99.8:8163/`. Cukup `/iazip` tiap kali furniture berubah —
**tidak ada upload manual lagi**.

### 5. Verifikasi sebelum tes join

Buka di browser HP/PC (bukan dari dalam server):

```
http://140.245.99.8:8163/
```

- Muncul unduhan / daftar file → **port terbuka, beres**
- `ERR_CONNECTION_REFUSED` / timeout → port 8163 belum teralokasi atau
  firewall VPS menutupnya. Perbaiki itu dulu.

Di dalam game, `/iainfo` menampilkan URL pack yang sedang dipakai —
pastikan isinya `http://140.245.99.8:8163/...`.

---

## ForcePack: uji dulu, jangan diubah buta

Kamu sudah pernah kena bug ForcePack + Geyser (`Packet ID 67`). Sekarang
kecurigaan kedua: pack Dropbox-nya basi/kedaluwarsa.

**Uji yang menentukan (2 menit):**

```
1. Stop server
2. Pindahkan plugins/ForcePack.jar  ->  keluar dari plugins/
3. Start server
4. Join pakai Java
```

- **Masuk normal, tidak ada tulisan failed** → benar, ForcePack penyebabnya.
  Lanjut ke bagian "sesudah terbukti".
- **Masih muncul tulisan failed** → penyebabnya ItemsAdder/Dropbox. Selesaikan
  self-host di atas, ulangi. ForcePack kembalikan.

### Sesudah terbukti ForcePack yang gagal

ForcePack punya web server sendiri, dan bisa menyajikan file lokal tanpa
Dropbox:

```yaml
web-server:
  enabled: true
  server-ip: 140.245.99.8
  port: 8080
```

Lalu di bagian pack:

```yaml
packs:
  all:
    urls: ["forcepack://PremiumSetupTexturepack.zip"]
    generate-hash: true      # <- biar hash tidak pernah basi
```

Taruh `PremiumSetupTexturepack-1.21.4.zip` langsung di `plugins/ForcePack/`.
Butuh satu port lagi (8080) di panel, sama caranya dengan 8163.

> **Catatan jujur:** saya tidak bisa menguji dropdown/URL Dropbox dari sini
> (domain Dropbox diblokir di lingkungan kerja saya). Yang bisa saya
> pastikan: konfigurasi Dropbox dengan `st=` memang berbatas waktu, dan
> ItemsAdder menyimpan pack baru di `output/` yang tidak pernah terunggah
> otomatis. Dua fakta itu cukup menjelaskan gejalanya.

---

## Kalau mau cepat dan cuma mau lihat furniture

Matikan dulu sumber gagalnya, jangan dua-duanya sekaligus:

```
plugins/ForcePack.jar  ->  pindahkan sementara
/iazip
join Java
```

Furniture tetap tampil karena ItemsAdder mengirim pack-nya sendiri
(`apply-on-join: true`).

---

## Ringkasan tindakan

| # | tindakan | wajib? |
|---|---|---|
| 1 | alokasi port 8163 di panel + restart container | ✅ |
| 2 | `self-host.enabled: true`, `server-ip: 140.245.99.8`, `external-host.enabled: false` | ✅ |
| 3 | `resource-pack=` kosong di `server.properties` | ✅ |
| 4 | `/iazip` | ✅ |
| 5 | cek `http://140.245.99.8:8163/` di browser | ✅ |
| 6 | uji join Java tanpa ForcePack | untuk memastikan |
| 7 | pindahkan premium pack ForcePack ke web-server lokal 8080 | opsional |
