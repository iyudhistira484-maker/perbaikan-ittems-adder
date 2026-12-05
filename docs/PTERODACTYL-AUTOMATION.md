# Otomasi Pterodactyl: ambil pack dan hotfix, tanpa deploy live

## Status dan batas akses

> **Otomasi panel dibatalkan oleh pemilik.** Jangan membuat request aktif baru atau menggunakan kredensial panel untuk melanjutkan pemasangan. Workflow ini tetap read-only dan request tetap disabled; tidak ada executor install yang dibuat/dijalankan. Target 26.3 dilanjutkan lewat [persiapan manual](../reports/CLIENT-26.3-READINESS.md). Catatan setup di bawah hanya historis.

> **Catatan sebelumnya — panel pengganti sudah dipilih; Secrets-nya belum siap.** Untuk pemasangan v2, gunakan [panduan environment terpisah `pterodactyl-deploy`](PTERODACTYL-NEW-PANEL-INSTALL.md). Jangan menambahkan izin tulis ke kredensial read-only lama atau menyalakan request recovery di bawah sebagai cara deploy. Executor write/reload belum tersedia pada workflow ini.

> **Pembaruan pemasangan:** pemilik menyatakan **panel Pterodactyl lama down**. Jangan memicu request atau memakai ulang endpoint/key/server ID lama tanpa konfirmasi target yang aktif. Pemilik sudah mengizinkan pemasangan v2 setelah review folder; [review upload `main` terbaru dan rencana URL-only](../reports/ITEMSADDER-INSTALL-PREFLIGHT.md) selesai, **belum ada koneksi panel atau deploy**. Workflow di bawah tetap read-only/disabled: izin pemasangan tidak otomatis membuatnya mampu menulis config atau mengirim `iareload`. Jalur tulis dan kredensial panel pengganti harus ditinjau tersendiri.

Workflow [`pterodactyl-pack.yml`](../.github/workflows/pterodactyl-pack.yml) disiapkan untuk **GitHub-hosted runner**, bukan koneksi SSH langsung dari Arena. Request tetap **disabled**. Pemilik sudah menyatakan Secrets siap, tetapi akses API panel/transfer artifact belum diuji langsung. Pemilik kemudian mengunggah ZIP hasil `iazip` ke `main`; **[recovery ZIP aktual](../reports/CLIENT-RECOVERY-1.21.11.md)** dikerjakan langsung dari repo tanpa membaca Secrets atau menghubungi panel. Workflow ini masih menjalankan hotfix **shader-only**, bukan converter model/atlas penuh 1.21.11.

**Bootstrap sudah terverifikasi di GitHub:** [run 47166361464](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/actions/runs/47166361464) pada commit `5a7f5f0e827e223264ef8f49b2882bd3cadfe2c4` berhasil; job `validate` lulus, job `recover` dilewati sesuai request disabled, tanpa annotation. Actions dipin ke versi Node 24. Ini bukti workflow bisa berjalan di branch sesi, **bukan bukti koneksi panel atau pengambilan artifact berhasil**. [Receipt verifikasi](../reports/pterodactyl-automation-verification.json).

Alurnya setelah setup:

```text
Permintaan eksplisit di branch Arena
  → validasi + tes tanpa Secrets
  → environment pterodactyl-readonly
  → Client API: list / download link / list
  → Wings: unduh generated.zip tanpa mengirim API key panel
  → hotfix shader pada salinan baru + pemeriksaan
  → bundle hasil terenkripsi sebagai artifact GitHub Actions
```

**Tidak ada API untuk console, power, tulis/hapus file, restart, atau deployment dalam alat ini.** Workflow tidak menjalankan `iazip`, tidak mengganti file live, dan tidak memperbarui hosting eksternal. Jalankan `iazip` di Console panel terlebih dahulu dan tunggu selesai. Hasil hotfix bukan sertifikasi seluruh pack untuk 1.21.11; [batasan shader/texture](../reports/CLIENT-RELOAD-1.21.11.md) tetap berlaku.

## Setup satu kali oleh pemilik panel/repo

### 1. Buat akun panel khusus, bukan admin

1. Buat akun biasa khusus otomasi di panel Pterodactyl. Jangan gunakan akun admin panel atau akun pemilik semua server.
2. Tambahkan akun itu sebagai **subuser hanya pada server Minecraft ini**.
3. Beri **Files → Read** (`file.read`) dan **Files → Read Content** (`file.read-content`) saja. Jangan beri izin console, power, create/update/delete, SFTP, startup, users, atau settings.
4. Login sebagai akun bot tersebut, buka **Account → API Credentials**, buat **Client API key** (`ptlc_…`). Bukan Application API key (`ptla_…`).

**Penting:** permission file Pterodactyl berlaku untuk seluruh file pada server tersebut, **bukan hanya satu folder**. Alat kita membatasi path ke `generated.zip` di bawah `/plugins/ItemsAdder/`, tetapi itu pembatasan kode, bukan folder ACL yang ditegakkan panel. Akun bot, pembatasan server, dan kontrol siapa yang dapat mengubah workflow tetap penting. Hapus key atau akses subuser untuk mencabut koneksi.

**Jangan kirim password, key, screenshot key, atau link unduhan bertoken ke chat, issue, commit, atau file repo.** Masukkan kredensial hanya melalui GitHub Secrets.

### 2. Siapkan environment GitHub

Di repo **iyudhistira484-maker/perbaikan-ittems-adder**:

**Settings → Environments → New environment → `pterodactyl-readonly`**

- Batasi deployment branch ke **`arena/e44025bc-perbaikan-ittems-adder`**. Workflow juga memeriksa nama repo dan branch ini di dalam YAML.
- Disarankan memakai required reviewer untuk percobaan pertama. Jika diaktifkan, job akan menunggu persetujuan di halaman Actions; tidak berjalan tanpa konfirmasi. Tanpa reviewer, permintaan dari branch yang diizinkan berjalan otomatis—pastikan hanya pihak tepercaya dapat menulis branch/workflow tersebut.
- Jangan pasang self-hosted runner berprivilege pada repo publik ini. Workflow memakai runner sekali pakai `ubuntu-24.04`, token repo read-only, dan checkout tanpa kredensial Git yang tersimpan.

Tambahkan **empat Environment Secrets** berikut:

| Nama persis | Isi yang dimasukkan di GitHub, bukan chat |
|---|---|
| `PTERODACTYL_PANEL_URL` | Origin HTTPS panel, misalnya `https://panel.example.com`; tanpa `/server/...`, query, atau user/password. |
| `PTERODACTYL_CLIENT_API_KEY` | Client API key dari akun bot khusus tadi. |
| `PTERODACTYL_SERVER_ID` | Identifier pendek 8 karakter dari URL halaman server, atau UUID lengkap server. Jangan isi URL utuh. |
| `PTERODACTYL_NODE_ORIGINS` | JSON array origin HTTPS Wings yang diizinkan, misalnya `["https://node.example.com:8080"]`. Ini bisa berbeda dari domain/port panel. |

Secret opsional `PTERODACTYL_PACK_PATH` hanya jika path output berbeda. Default:

```text
/plugins/ItemsAdder/output/generated.zip
```

Path alternatif tetap harus di bawah `/plugins/ItemsAdder/` dan berakhir `/generated.zip`. Tidak mendukung pembacaan `.env`, world, config plugin lain, ataupun path sewenang-wenang dari file request.

**Menemukan origin Wings:** sebagai admin panel lihat konfigurasi Node (FQDN, SSL, daemon port), atau perhatikan **hanya origin** saat mendownload file lewat File Manager. Jangan menyalin query `?token=…` ke Secret origin maupun chat. Jika reverse proxy dipakai, masukkan origin publik yang benar-benar ada pada link download. Maksimal empat origin eksplisit; tidak ada wildcard.

Panel **dan** endpoint download Wings harus memakai HTTPS dengan sertifikat valid dan dapat diakses runner GitHub. Endpoint internal/localhost, HTTP biasa, redirect, atau sertifikat tidak valid akan ditolak. Jangan menonaktifkan verifikasi TLS atau membuka seluruh firewall hanya agar tes lolos. Jika ada pembatasan IP, sesuaikan akses runner secara sadar atau bahas rancangan jaringan lain terlebih dahulu.

Koneksi GitHub sesi Arena dapat mengubah repo, tetapi pembacaan pengaturan izin Actions mengembalikan **HTTP 403 `Resource not accessible by integration`**. Karena itu pengaturan environment/Secrets dilakukan pemilik melalui UI. Ini tidak berarti Secrets telah diisi atau izin Actions sudah diverifikasi.

### 3. Bangun pack dan beri tahu setup selesai

1. Console Pterodactyl → jalankan `iazip` → tunggu selesai.
2. Setelah Secrets diisi, cukup beri tahu **“Secrets sudah siap, iazip selesai”**. Jangan lampirkan nilai Secrets.
3. Agen menyiapkan public-key request baru, commit/push **hanya ke branch sesi yang sama**, lalu memantau workflow. `main` tidak perlu diubah atau digabungkan untuk bootstrap ini.

## Mengapa tidak sekadar tombol Run workflow?

Workflow baru ini berada di branch non-default, sedangkan default repo masih `main`. `workflow_dispatch` tidak dapat diandalkan sebelum definisi workflow tersedia di default branch. Karena itu trigger utama adalah **push perubahan khusus** pada:

```text
.github/requests/pterodactyl-pack.json
```

Tidak ada trigger pull request, jadwal, atau semua perubahan source. Permintaan awal disabled hanya menguji workflow, tanpa membuka environment atau menyentuh panel. Jangan mengubah `enabled` saja menjadi true: permintaan aktif wajib membawa UUID4, waktu, dan public key penerima yang valid, berlaku 24 jam.

## Privasi hasil pada repo publik

Artifact repo publik tidak boleh dianggap penyimpanan privat. Karena itu **hanya `build/pterodactyl-result.enc` yang diunggah**, dengan retensi satu hari. ZIP asli, ZIP hotfix, dan laporan tidak diunggah dalam plaintext atau di-commit ke repo.

- Setiap permintaan memakai RSA public key baru; private key hanya dibuat di `.private-pack-keys/` dalam workspace peminta, permission `0600`, diabaikan Git.
- Bundle dienkripsi streaming AES-256-GCM dengan key acak; key AES dibungkus RSA-OAEP/SHA-256. Header, request ID dan payload diautentikasi. Tidak ada shared password yang perlu dikirim ke chat atau Secrets.
- Public key dalam request bukan rahasia. Private key **tidak dikirim ke GitHub/runner**. Jangan commit atau unggah `.private-pack-keys/`.
- Private key lokal harus disimpan sampai dekripsi selesai, termasuk bila transfer artifact dilanjutkan pada giliran berikutnya. Karena itu default tidak memakai folder sementara `build/` atau `.local/`. Jika key/workspace hilang, buat permintaan baru; tidak ada pack asli yang dihapus.
- Unduh artifact **hanya dari run/commit repo yang benar**. Enkripsi melindungi kerahasiaan/integritas bundle, bukan pengganti pemeriksaan asal workflow.

Artifact yang didekripsi berisi `generated.zip`, ZIP hasil hotfix jika berhasil, dan laporan. Jika hotfix ditolak karena shared include/filter/aset ambigu, ZIP asli tetap tersedia di dalam bundle untuk pemeriksaan manual. Job tersebut berstatus gagal, **bukan dianggap selesai**, walaupun artifact diagnostik tersedia.

**Batas unduhan Arena:** artifact Actions dapat memakai host penyimpanan di luar `github.com`/`api.github.com`, yang mungkin diblokir dari workspace ini. Jalur pengambilan artifact ke Arena belum dibuktikan pada run nyata. Jika terblokir, pemilik dapat mengunduh artifact lewat browser lalu mengunggah **file `.enc` saja** ke chat; jangan kirim private key. Ini fallback transfer, bukan koneksi panel yang sudah terbukti sepenuhnya otomatis. Alternatif pengembalian hasil ke staging server memerlukan rancangan dan persetujuan izin tulis terpisah, belum diimplementasikan.

## Perintah operator/agen

Python **3.11+**. Untuk seluruh tes repo, instal dependency dev dan automation dalam **dua perintah terpisah** (automation memakai hash-lock):

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r requirements-automation.txt
.venv/bin/python -m unittest discover -s tests -v
```

Setelah Secrets siap, siapkan permintaan lokal (tidak mengakses panel):

```bash
.venv/bin/python tools/pterodactyl_pack.py request
.venv/bin/python tools/pterodactyl_pack.py check-request
# Periksa hanya public key/nonce yang masuk diff; tidak boleh ada API key/private key.
git diff -- .github/requests/pterodactyl-pack.json
git add .github/requests/pterodactyl-pack.json
git commit -m "Request read-only ItemsAdder pack recovery"
git push origin arena/e44025bc-perbaikan-ittems-adder
```

Pantau run berdasarkan commit tersebut, bukan sembarang run terakhir. `gh run list`, `gh run view`, dan `gh run download` dapat digunakan jika izin koneksi GitHub mendukungnya. Jangan mencoba membaca/mencetak nilai Secrets untuk debug.

Dekripsi artifact yang diunduh menggunakan request ID serta path key yang dicetak saat membuat request:

```text
.venv/bin/python tools/pterodactyl_pack.py decrypt PATH_KE/pterodactyl-result.enc --request-id ID_REQUEST --private-key .private-pack-keys/ID_REQUEST/private-key.pem --output build/hasil-private.zip
```

`decrypt` hanya menulis ZIP bundle baru, tidak mengekstrak path dari ZIP secara otomatis. Output yang sudah ada tidak ditimpa. Sesudah memeriksa hasilnya, publikasi ZIP plaintext atau pemasangan live tetap membutuhkan keputusan pemilik; jangan otomatis menaruh hasil server privat ke repo publik.

## Yang diverifikasi dan yang belum

- 36 tes automation mencakup Client API mock, pembatasan operasi/path/origin, tidak bocornya API key ke Wings/log, perubahan file saat download, enkripsi/dekripsi/tamper, request disabled/kedaluwarsa, dan hotfix yang ditolak. Tidak ada panel sungguhan dihubungi dalam tes.
- 142 tes sebelumnya tetap dipertahankan; total suite saat implementasi ini **178 tes**. Hash dua ZIP server lama tidak berubah.
- Belum ada bukti Client API key valid, Wings dapat dijangkau, download pack aktual berhasil, hosting eksternal diperbarui, atau Minecraft menerima pack.
- Status bootstrap Actions dan penerbitan commit harus dilaporkan terpisah dari uji koneksi live. Tidak ada klaim akses panel berhasil hanya karena file workflow sudah ada.

## Kontrak API yang dijadikan referensi

Referensi resmi Pterodactyl Panel `v1.15.3` (perlu uji nyata terhadap versi panel pengguna):

- [FileController: listing dan signed download](https://github.com/pterodactyl/panel/blob/v1.15.3/app/Http/Controllers/Api/Client/Servers/FileController.php).
- [ListFilesRequest: file.read](https://github.com/pterodactyl/panel/blob/v1.15.3/app/Http/Requests/Api/Client/Servers/Files/ListFilesRequest.php).
- [GetFileContentsRequest: file.read-content](https://github.com/pterodactyl/panel/blob/v1.15.3/app/Http/Requests/Api/Client/Servers/Files/GetFileContentsRequest.php).

Referensi kode bukan sertifikasi bahwa semua fork/versi panel mempunyai perilaku identik. Tidak ada Application API, SSH root, atau perubahan konfigurasi VPS yang dibutuhkan oleh implementasi read-only ini.
