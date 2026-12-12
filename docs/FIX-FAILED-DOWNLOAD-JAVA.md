# ForcePack = pack utama. Jangan dibuang. Ini cara beresin.

Koreksi saya: di dokumen sebelumnya saya menaruh ForcePack sebagai
"pindahkan dulu". Itu salah. **ForcePack pack utama** — semua tekstur
prison/GUI/RPG/toolskin bergantung padanya. Kalau dia gagal diunduh,
pemain kehilangan **semua** tekstur, bukan cuma furniture. Jadi
"failed to download" ini justru masalah besar.

---

## Dua pack, dua-duanya perlu

```
Join Java
├── ForcePack       -> PremiumSetupTexturepack  (pack UTAMA)
└── ItemsAdder      -> generated.zip            (pack furniture)
```

Minecraft **1.20.3 ke atas** mendukung banyak pack bertumpuk. Jadi dua
pack itu **sah** dan bukan penyebabnya. Yang salah cuma satu: **host-nya**.

---

## Sebab paling mungkin: Dropbox mengubah ZIP-nya

Ini dari dokumentasi ForcePack sendiri:

> *"Dropbox changes something in the file (likely metadata) when it's
> uploaded to Dropbox. You will want to download your resource pack off
> Dropbox if you uploaded it there and use that to check the hash."*

Artinya:

1. Kamu hitung SHA-1 dari file **lokal** → `581A7366…`
2. File diunggah ke Dropbox → Dropbox **mengubah isi ZIP**
3. Client unduh dari Dropbox, hitung hash → **beda**
4. Client **membuang file** dan melapor *failed to download*

Jadi hash-nya tidak "basi" — hash-nya memang **tidak pernah cocok** dengan
file yang dilayani Dropbox. Ini bukan salahmu waktu menghitung; memang
begitu perilaku Dropbox.

Sebab kedua yang menumpuk di atasnya: `&st=` di URL itu token bertanda
tangan yang kedaluwarsa.

**Dua-duanya hilang** kalau pack-nya dilayani sendiri oleh ForcePack.

---

## Perbaikan: ForcePack jadi host sendiri

Tidak ada yang berubah dari sisi *isi* pack. Yang berubah cuma cara
mengantarnya. **Isi PremiumSetupTexturepack tetap 100% sama.**

### 1. Taruh pack di folder ForcePack

```
plugins/ForcePack/PremiumSetupTexturepack-1.21.4.zip
```

Upload lewat File Manager. Jangan di subfolder lain — simpan persis di situ.

### 2. Buka port di panel

Panel → server → **Network** → **Allocate Port** → isi **8080**
Lalu **Restart** container dari panel.

(`forcepack://` butuh web server; web server butuh port.)

### 3. `plugins/ForcePack/config.yml`

Bagian atas:

```yaml
web-server:
  enabled: true
  server-ip: 140.245.99.8
  port: 8080
```

Bagian pack — cari yang sekarang isinya URL Dropbox:

```yaml
packs:
  all:
    urls: ["forcepack://PremiumSetupTexturepack-1.21.4.zip"]
    generate-hash: true
    hashes: [""]
```

**`generate-hash: true` itu kuncinya.** ForcePack menghitung hash dari file
yang benar-benar dikirim, bukan dari angka yang kamu tempel. Jadi tidak
akan pernah mismatch lagi, dan tidak perlu update manual tiap ganti pack.

### 4. Restart server

```
STOP  ->  START
```

---

## Verifikasi sebelum percaya

**a) URL-nya hidup?** dari browser:
```
http://140.245.99.8:8080/PremiumSetupTexturepack-1.21.4.zip
```
Harus langsung mengunduh file ZIP.

**b) ForcePack-nya sehat?** aktifkan debug dulu:
```yaml
debug: true
```
Saat join, konsol menampilkan status pack. Yang harus muncul: `ACCEPTED`
lalu sukses. Kalau muncul `FAILED_DOWNLOAD`, log sekarang menyebut sebabnya.

**c) Log client** (bukan log server) — ini yang paling menentukan:
```
Windows : %appdata%\.minecraft\logs\latest.log
Linux   : ~/.minecraft/logs/latest.log
```
Cari `Failed to download`. Baris itu menyebut **URL persis** yang gagal.
Kalau URL-nya masih `dropbox.com`, berarti config belum kepakai.

---

## Soal ItemsAdder — supaya tidak dua kali kirim

ForcePack sekarang pack utama. ItemsAdder tetap perlu mengirim pack-nya
sendiri untuk furniture. Tapi host Dropbox-nya juga bermasalah (sama
seperti sebelumnya, plus pack-nya belum tentu sudah berisi 88 furniture).

Ringkasnya di `plugins/ItemsAdder/config.yml`:

```yaml
    self-host:
      enabled: true
      server-ip: 140.245.99.8
      pack-port: 8163
    external-host:
      enabled: false
```

Plus alokasi port **8163** dan `/iazip`. Setelah itu ItemsAdder menyajikan
pack terbarunya sendiri — tidak pernah basi.

Lalu cek URL yang benar-benar dipakai dengan:
```
/iainfo
```

---

## Kalau mau satu pack saja (opsional, lebih rapi)

Minecraft 1.20.3+ bisa menerima **beberapa** URL dari ForcePack sekaligus,
dan ukuran `urls` harus sama dengan `hashes`:

```yaml
packs:
  all:
    urls:
      - "forcepack://PremiumSetupTexturepack-1.21.4.zip"
      - "http://140.245.99.8:8163/generated.zip"
    generate-hash: true
    hashes: ["", ""]
```

Supaya tidak dobel, matikan pengiriman pack dari ItemsAdder:

```yaml
  apply-on-join: false
```

> Syarat: pemain **1.20.3+**. Di bawah itu hanya URL pertama yang dipakai.
> Pakai `/iainfo` untuk memastikan path `/generated.zip` benar sebelum
> dimasukkan ke config.

---

## Risiko dua pack yang harus kamu tahu

Dua pack bertumpuk **aman** untuk tekstur item, tapi **bisa bertabrakan**
di file font/glyph — karena keduanya bisa menulis `assets/minecraft/font/default.json`.
Yang terakhir dimuat menang, punya yang lain bisa hilang.

Kalau setelah ini glyph atau teks GUI ada yang jadi kotak, berarti
tabrakan font — bukan bug baru. Itu tanda perlu digabung jadi satu pack
(jalur opsional di atas).

---

## Yang TIDAK perlu dilakukan

- ❌ jangan hapus `ForcePack.jar` — itu pack utama
- ❌ jangan ganti nama `PremiumSetupTexturepack-1.21.4.zip` tanpa ikut
  mengubah `urls`
- ❌ jangan tempel hash manual kalau `generate-hash: true` sudah mati-nya
  `true` — percuma, akan ditimpa

---

## Ringkasan

| # | tindakan | efek |
|---|---|---|
| 1 | upload zip ke `plugins/ForcePack/` | pack lokal, tidak lewat Dropbox |
| 2 | alokasi port 8080 + restart container | web server bisa jalan |
| 3 | `web-server.enabled: true`, `server-ip`, `port: 8080` | URL `forcepack://` aktif |
| 4 | `urls: ["forcepack://…"]`, `generate-hash: true` | hash selalu cocok |
| 5 | restart | berlaku |
| 6 | cek `http://140.245.99.8:8080/…zip` di browser | terbukti hidup |
| 7 | ItemsAdder self-host 8163 + `/iazip` | pack furniture permanen |

Setelah ini **tidak ada lagi** Dropbox, token `st=`, atau hash manual di
jalur Java.
