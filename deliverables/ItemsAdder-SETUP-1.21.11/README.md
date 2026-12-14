# ItemsAdder SETUP — Java 1.21.11 (pack final ARMORFIX)

Paket server siap pakai: folder `plugins/ItemsAdder/` lengkap (config, `contents/`, `ia_gui.yml`, `lang/`)
**plus resource pack FINAL yang sudah 100% jadi** — disimpan sebagai folder `plugins/ItemsAdder/resource_pack/`
dan ZIP `plugins/ItemsAdder/output/generated.zip`. Server dapat langsung menyajikan pack final
**tanpa regenerasi / tanpa `/iazip`**.

> **PENTING — jangan pernah menjalankan `/iazip` setelah menyalin paket ini.**
> Pack final adalah hasil perbaikan berantai (recovery 1.21.11 → fallback → WORLDFIX → OPTIMIZED v1 →
> **OPTIMIZED v2 / ATLAS OWNERSHIP FIX** → ENVYFIX → WEAPONFIX → **ARMORFIX**). `/iazip` akan
> meregenerasi pack mentah dari `contents/` dan **menghilangkan seluruh perbaikan berantai itu**.
> Paket ini tidak perlu dan tidak boleh di-`/iazip`.

---

## 1. Identitas pack final

| Item | Nilai |
|---|---|
| Sumber | `deliverables/ItemsAdder-CLIENT-ARMORFIX-1.21.11.zip` (rilis ARMORFIX 1.21.11, commit immutable `fb49c79f91d0add9c9bccdecb4810cc41201448e`, git blob `20336274516d50f895374c9e2694c20e8f75d150`) |
| Byte | **20.459.823** |
| SHA-256 | `f02b09676569f6f2819e4da335ad6b07ac505d3ab230d8b2b261cb487faa9a1f` |
| SHA-1 | `a8a1a22898928b6d8d8af19e99b1b7a5b317adfd` |
| Target client | **Java 1.21.11**, resource format **75.0** (bukan 26.3) |
| Label `pack.mcmeta` | `ItemsAdder \| ARMOR FIX \| Java 1.21.11` + `Four worn armor sets; weapon/Envy/world fixes retained. Missing icons remain.` |
| Isi | 5.670 entri ZIP: 2.648 PNG, 2.252 model JSON, 182 metadata animasi, 296 OGG, font, shader; 30 graph item / 2.316 rentang CMD |

ZIP ditanam **byte-identik** di `plugins/ItemsAdder/output/generated.zip` (SHA-256 sama dengan di atas).
Folder `plugins/ItemsAdder/resource_pack/` berisi **ekstraksi byte-identik** 5.670 entri ZIP yang sama
(`pack.mcmeta`, `pack.png`, `assets/`), sesuai konvensi folder ItemsAdder yang juga dipakai `.gitignore`
repo (`ItemsAdder/resource_pack/`, `ItemsAdder/output/`).

Kedua salinan (ZIP di `output/generated.zip` dan folder `resource_pack/`) berasal dari **satu ZIP final yang sama**;
jangan dicampur dengan hasil `/iazip` atau pack lama.

---

## 2. Daftar isi paket

```text
ItemsAdder-SETUP-1.21.11/
├── README.md                         panduan ini
├── MANIFEST.sha256                   hash SHA-256 semua file (kecuali MANIFEST.sha256 sendiri)
└── plugins/
    └── ItemsAdder/
        ├── config.yml                byte-identik dengan ItemsAdder/config.yml di repo (7.735 byte)
        ├── ia_gui.yml                byte-identik dengan repo (3.269 byte)
        ├── lang/en.yml               byte-identik dengan repo (6.514 byte)
        ├── contents/                 49 folder konten, 3.893 file (27.629.740 byte) — byte-identik dengan repo
        ├── output/
        │   └── generated.zip         PACK FINAL ARMORFIX 1.21.11 (20.459.823 byte)
        └── resource_pack/            ekstraksi byte-identik ZIP final: 5.670 file (30.824.776 byte)
            ├── pack.mcmeta
            ├── pack.png
            └── assets/               (76 namespace)
```

| Ringkasan | Jumlah |
|---|---:|
| File di `plugins/ItemsAdder/` | 9.567 (3.896 file sumber repo + 5.670 file `resource_pack/` + 1 ZIP) |
| Folder `contents/` | 49 (sama persis dengan `ItemsAdder/contents/` di repo) |
| File sumber repo yang dipertahankan byte-identik | 3.896 / 3.896 |
| Entri ZIP final | 5.670 |

Tidak disertakan dengan sengaja: `storage/` (data pemain/cache milik server — **pertahankan `storage/` server Anda**),
JAR ItemsAdder/Paper, world, dan sumber `ModelEngine/resource pack` (biarkan yang asli di server).

---

## 3. Cara pakai (instalasi ke server)

1. **Backup** world, `plugins/ItemsAdder/` (termasuk `storage/`), dan `config.yml` live sebelum mengubah apa pun.
2. **Stop server.**
3. Salin isi folder `plugins/` dari paket ini ke folder server sehingga menjadi `plugins/ItemsAdder/...`
   (gabungkan `contents/`, `config.yml`, `ia_gui.yml`, `lang/`, `output/generated.zip`, `resource_pack/`).
   - **Jangan hapus `plugins/ItemsAdder/storage/`** milik server (data pemain, `items_ids_cache.yml`, cache blok).
     Paket ini sengaja tidak membawanya; jangan mengganti seluruh folder plugin dengan folder tanpa `storage/`.
   - Jika `config.yml`/`ia_gui.yml`/`lang/` live sudah dimodifikasi (terutama URL hosting), **gabungkan**
     perubahan Anda; jangan menimpa buta. `config.yml` di paket ini byte-identik dengan sumber repo
     (masih memakai URL Dropbox lama di bagian `resource-pack.hosting.external-host.url` — lihat bagian 4).
   - Jangan menyalin `ItemsAdder/` ini ke `.minecraft/resourcepacks`; ini paket **server**. Pack client yang
     dikirim ke pemain adalah `plugins/ItemsAdder/output/generated.zip`.
4. **Nyalakan server.** Jangan jalankan `/iazip`. ItemsAdder akan memakai `output/generated.zip` yang sudah ada
   (dan folder `resource_pack/` sesuai konvensi plugin).
5. Kirim pack ke pemain dengan salah satu metode hosting di bagian 4 (`apply-on-join: true` sudah aktif di
   `config.yml`, jadi pack dikirim otomatis saat pemain join; pemain tidak ditendang jika menolak/gagal).

Catatan: `config.yml` di repo/paket ini memiliki `zip.merge_other_plugins_resourcepacks_folders: [ModelEngine/resource pack]`.
Sumber ModelEngine asli di server tidak disertakan di paket ini — biarkan yang asli di server. Juga
`zip.protect-file-from-unzip` `protection_1`/`protection_2` sudah `false`.

---

## 4. Menyajikan pack final ke pemain (self-host / URL + hash)

Isi bagian `resource-pack` di `plugins/ItemsAdder/config.yml` paket ini **apa adanya** (byte-identik repo):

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
      url: https://dl.dropboxusercontent.com/scl/fi/i75537r1428mmnqccq33h/generated.zip?rlkey=mu2bzqv8l4hv0at08rlox1l96&dl=1
      skip-url-file-type-check___DONT_ASK_HELP_IF_SET_TRUE: false
    auto-external-host:
      enabled: false
  apply-on-join: true
  kick-player-on-decline: false
  kick-player-on-fail: false
  delay-ticks: 1
```

Artinya: satu-satunya metode aktif adalah **`external-host`** dengan URL Dropbox lama; `self-host` nonaktif
(`127.0.0.1:8163`), `no-host`/`lobfile`/`auto-external-host` nonaktif, `apply-on-join: true`,
`kick-player-on-decline: false`, `kick-player-on-fail: false`. `skip-url-file-type-check...: false` berarti
URL harus mengembalikan file ZIP langsung (bukan halaman preview/HTML). Hanya **satu** metode hosting boleh aktif.

> **URL Dropbox di `config.yml` ini adalah URL lama.** Agar pemain menerima pack final, ganti URL/upload ulang
> file di URL tersebut dengan bytes `output/generated.zip` yang baru (SHA-256 `f02b0967…a9a1f`), lalu
> `/iareload`. Jangan meninggalkan URL lama yang mengunduh pack lama.

### Opsi A — `external-host` (sesuai config saat ini)

1. Unggah **`plugins/ItemsAdder/output/generated.zip`** (bytes persis, jangan di-zip ulang/diekstrak) ke hosting
   file Anda, atau timpa file lama di URL Dropbox tersebut dengan bytes yang sama.
2. Di `plugins/ItemsAdder/config.yml`, set `resource-pack.hosting.external-host.url` ke URL unduhan langsung
   file tersebut (untuk Dropbox pakai `...&dl=1`; pastikan respons GET adalah bytes ZIP, bukan HTML preview).
   Biarkan `external-host.enabled: true` dan metode hosting lain `false`.
3. Jalankan `/iareload`, lalu `/iatexture <nama_pemain>` atau minta pemain reconnect.
4. **Verifikasi unduhan**: `curl -L '<URL>' -o unduhan.zip` lalu cocokkan hash dengan identitas pack final:
   - SHA-256: `f02b09676569f6f2819e4da335ad6b07ac505d3ab230d8b2b261cb487faa9a1f`
   - SHA-1: `a8a1a22898928b6d8d8af19e99b1b7a5b317adfd`
   - Byte: `20459823`

   Opsional di repo (Python 3.11+): `python tools/check_itemsadder.py url '<URL>' --download build/hosted.zip --expected <path-ke-output/generated.zip> --report reports/hosted-pack.json`.
5. **Hash**: bagian `resource-pack` di `config.yml` paket ini **tidak memiliki field hash** (tidak ada key
   `hash`/`sha1`/`sha256` di dalamnya; yang ada hanya pilihan hosting, `apply-on-join`, `kick-player-on-*`,
   `delay-ticks`, `title`, proteksi pemain, font, dan opsi `zip`). ItemsAdder menentukan hash pack yang dikirim
   ke client dari file pack yang disajikan/diunduh oleh URL hosting. Karena itu yang wajib dijaga adalah
   **bytes yang dilayani URL = bytes pack final di atas**; catat identitas file final untuk verifikasi:
   - SHA-256 `f02b09676569f6f2819e4da335ad6b07ac505d3ab230d8b2b261cb487faa9a1f`
   - SHA-1 `a8a1a22898928b6d8d8af19e99b1b7a5b317adfd`
   - Byte `20459823`

   Jika plugin/log menampilkan hash pack (mis. setelah tanda `#` pada URL/`generated.zip`), pastikan nilai itu
   konsisten dengan file final ini dan bukan pack lama. Ganti nama file/URL (mis. `generated.zip` → nama
   berversi) jika perlu memaksa client mengunduh ulang pack baru.

### Opsi B — `self-host` (tanpa unggah ke hosting eksternal)

1. Di `plugins/ItemsAdder/config.yml`:
   - `resource-pack.hosting.self-host.enabled: true`
   - `server-ip`: IP/hostname publik server Anda (bukan `127.0.0.1` untuk pemain internet)
   - `pack-port`: port terbuka untuk pack (contoh `8163`; harus berbeda dari port Minecraft dan dibuka di firewall/panel)
   - `resource-pack.hosting.external-host.enabled: false` (dan semua metode lain `false`)
2. Simpan perubahan, lalu restart server atau `/iareload` agar config baru dibaca.
3. ItemsAdder (mode `self-host`) menyajikan file pack di `plugins/ItemsAdder/output/generated.zip` melalui
   webserver internalnya di `http://<server-ip>:<pack-port>/generated.zip`. **Jangan menjalankan `/iazip`**
   untuk memulai/menyegarkan hosting di paket ini — `/iazip` akan meregenerasi pack mentah dan menghapus semua
   perbaikan berantai. Bila build ItemsAdder Anda baru menyalakan webserver self-host setelah `/iazip`, jangan
   dipaksa: pilih Opsi A (`external-host`) dengan mengunggah `output/generated.zip` ke hosting statis.
4. **Verifikasi**: GET `http://<server-ip>:<pack-port>/generated.zip` dari luar server dan cocokkan SHA-256/SHA-1
   dengan identitas di atas. Pastikan tidak ada file pack lama lain di `output/` yang bisa tersaji.

### Setelah hosting benar

Pemain dengan **Minecraft Java 1.21.11** (format resource 75.0) reconnect; `apply-on-join: true` mengirim pack
otomatis. Jangan menumpuk pack lain dengan aset sama di client. Untuk uji lokal tanpa server, salin
`output/generated.zip` ke `.minecraft/resourcepacks/` (jangan diekstrak) dan aktifkan pack tersebut.

### Yang tidak boleh dilakukan

- **Jangan jalankan `/iazip`** (pack akan diregenerasi mentah dan semua perbaikan berantai hilang).
- Jangan menghapus/menimpa `plugins/ItemsAdder/storage/` atau world.
- Jangan memakai ZIP ini untuk client 26.3 (format 75.0 khusus 1.21.11).
- Jangan mengunggah folder `contents/`/`resource_pack/` sebagai ZIP pack; yang diunggah ke hosting adalah
  `output/generated.zip`.

---

## 5. Verifikasi keutuhan paket

Dari dalam folder `ItemsAdder-SETUP-1.21.11/`:

```bash
sha256sum -c MANIFEST.sha256
sha256sum plugins/ItemsAdder/output/generated.zip
# harus: f02b09676569f6f2819e4da335ad6b07ac505d3ab230d8b2b261cb487faa9a1f
```

`MANIFEST.sha256` memuat SHA-256 semua file di folder ini (format `sha256sum`: `<hash>  <path relatif>`),
kecuali `MANIFEST.sha256` sendiri. Struktur `plugins/ItemsAdder/` sama dengan `ItemsAdder/` di repo
(3.896 file sumber identik byte-per-byte + tambahan `output/` dan `resource_pack/`). Laporan verifikasi:
`reports/ItemsAdder-SETUP-1.21.11.md` di repo.

## 6. Batasan yang diwarisi dari pack final

- Ini pack **client Java 1.21.11** (resource format 75.0), bukan pack server 26.3.
- 8 ikon inventory Dracula/Starlight tetap vanilla (PNG aslinya tidak tersedia); 152 fallback historis tetap ada.
- Emissive shader mod/OptiFine, shader emote legacy, dan glowing-cutout per-set belum dipulihkan.
- Uji visual/GPU setelah patch ARMORFIX belum dilakukan di workspace ini; compile/link shader dan statis
  audit sudah lulus di laporan sumber (`reports/CLIENT-ARMOR-FIX.md`).
- Karena `/iazip` dilarang, paket ini tidak menguji runtime ItemsAdder/Paper; `config.yml` dibiarkan
  byte-identik dengan repo.
