# Arsip panduan setup Secrets panel baru — otomasi dibatalkan

> **Status terbaru: pemilik membatalkan pemasangan otomatis (“udh gausah otomatis”).** Jangan meneruskan setup atau mengaktifkan akses dari panduan historis ini. Tidak ada executor pemasangan yang dibuat/dijalankan. Request recovery lama tetap disabled; nilai Secrets tidak dibaca dan panel tidak dihubungi. Target 26.3 kini mengikuti [alur migrasi manual](../reports/CLIENT-26.3-READINESS.md).

## Status historis saat panduan dibuat

Pemilik memilih **panel pengganti**, bukan mencoba panel lama yang down, dan mengonfirmasi **Secrets panel baru belum disiapkan**. Izin pemasangan otomatis setelah review folder sudah diberikan. [Review folder terbaru](../reports/ITEMSADDER-INSTALL-PREFLIGHT.md) selesai, tetapi **belum ada koneksi ke panel baru atau perubahan server**.

Environment baru yang disiapkan melalui panduan ini adalah **`pterodactyl-deploy`**. Ini dipisahkan dari **`pterodactyl-readonly`** lama. **Jangan mengganti key read-only lama dengan key berizin tulis, dan jangan mengaktifkan request recovery lama untuk melakukan pemasangan.**

**Mengisi Secrets saja tidak menjalankan deploy.** Repo saat ini hanya mempunyai workflow recovery read-only. Executor pemasangan URL-only perlu disiapkan/ditinjau dan diaktifkan melalui permintaan tersendiri setelah setup siap. Tidak ada script yang otomatis menulis server karena panduan ini di-commit.

## 1. Siapkan akun panel khusus untuk server Minecraft ini

Disarankan memakai akun bot/subuser khusus, **bukan akun admin panel atau pemilik semua server**:

1. Pada panel baru, buka server Minecraft yang akan dipasang → **Users / Subusers** → tambah akun khusus tersebut.
2. Beri akses **hanya pada server Minecraft yang dituju**.
3. Siapkan izin file untuk membaca config, membuat backup dan memperbarui config:
   - **Read / List Files** (`file.read`)
   - **Read Content** (`file.read-content`)
   - **Create** (`file.create`) untuk backup baru
   - **Update / Write** (`file.update`) untuk perubahan config
4. Untuk reload otomatis, siapkan **Console / Send Commands** (`control.console`). Jangan beri izin power/start/stop/restart, delete file, SFTP, users, startup, settings, backup restore atau admin.
5. Login sebagai akun khusus itu, buka **Account → API Credentials**, lalu buat **Client API key**. Pterodactyl standar memakai awalan `ptlc_`; jangan memakai Application API key admin (`ptla_`). Simpan hanya ke Secret sesuai bagian berikut.

**Batas izin panel:** izin file berlaku ke server, bukan hanya folder ItemsAdder, dan `control.console` tidak dibatasi oleh Pterodactyl menjadi hanya satu command. Pembatasan `/plugins/ItemsAdder/config.yml`, backup config, dan command `iareload` harus ditegakkan lagi oleh executor yang ditinjau. Jangan menganggap nama akun “bot” saja membatasi dampaknya. Cabut akses/key setelah pekerjaan selesai jika tidak lagi diperlukan.

Jika tidak ingin memberi izin console, jangan centang izin itu. Beri tahu bahwa reload akan dilakukan sendiri melalui panel; perubahan URL masih dapat disiapkan terpisah, tetapi jangan diklaim sebagai pemasangan+reload yang sepenuhnya otomatis.

## 2. Buat environment terpisah di repo

Buka **[Settings → Environments](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/settings/environments)** → **New environment** → isi nama persis:

```text
pterodactyl-deploy
```

Batasi deployment branches/tags ke branch sesi ini saja:

```text
arena/e44025bc-perbaikan-ittems-adder
```

Tidak perlu mengubah `main`, memindahkan branch sesi, atau memberi kredensial panel kepada koneksi Git sesi Arena. Jika memakai required reviewer, job nanti akan menunggu persetujuan di halaman Actions; itu pilihan keamanan pemilik, bukan kegagalan API.

## 3. Tambahkan tiga Environment Secrets

Di environment **`pterodactyl-deploy`**, pilih **Add environment secret**. Isi tiga nama berikut **persis**, menggunakan data dari **panel baru**:

| Nama Secret | Nilai yang dimasukkan melalui UI Secrets, bukan chat |
|---|---|
| `PTERODACTYL_PANEL_URL` | Origin **HTTPS panel baru**, tanpa `/server/...`, query, fragment, username atau password. Sertifikat harus valid. |
| `PTERODACTYL_CLIENT_API_KEY` | **Client API key akun khusus** dari panel baru. Bukan key panel lama atau Application API key admin. |
| `PTERODACTYL_SERVER_ID` | Identifier server Minecraft baru: ID pendek **8 karakter heksadesimal** dari URL halaman server, atau UUID lengkap server. Bukan seluruh URL, port Minecraft, nama server atau UUID pemain. |

**Jangan kirim nilai key, screenshot key, password, atau isi Secrets di chat/issue/commit.** Koneksi agent tidak perlu melihat nilai Secrets; nilainya nanti hanya diberikan ke job yang berhak pada runner.

`PTERODACTYL_NODE_ORIGINS` dan `PTERODACTYL_PACK_PATH` dari workflow lama **tidak diperlukan untuk rancangan URL-only ini**: config dibaca/ditulis melalui Client API panel, dan ZIP v2 sudah tersedia sebagai artefak publik yang dipin. Panduan ini bukan setup untuk mengunduh `generated.zip` via link Wings.

Jangan memakai endpoint HTTP, menonaktifkan verifikasi TLS, atau membuka semua rule Cloudflare/firewall. Bila panel memakai challenge interaktif/login tambahan, akses API non-browser perlu ditinjau secara khusus; belum ada bukti bahwa itu masalah pada panel baru.

## 4. Beri tahu setelah setup siap

Cukup balas:

> **Secrets panel baru siap.**

Tidak perlu menyalin nilai Secrets. Jika versi server/ItemsAdder berubah saat pindah panel, beri tahu **versinya**, bukan key. Target ZIP ini tetap **client Java 1.21.11 / format 75.0**, bukan pack 26.3; migrasi server+client 26.3 tidak otomatis selesai karena pindah panel.

Setelah itu pekerjaan dilanjutkan dengan:

1. Menyiapkan/menguji executor berizin terbatas, tidak memakai workflow read-only lama untuk menulis.
2. Memeriksa akses dan target server tanpa perubahan terlebih dahulu; berhenti jika API/izin/path tidak sesuai.
3. Membaca config live dan membandingkan dengan [rencana yang ditinjau](../profiles/client-1.21.11/deployment/install-plan-82034e9.json). Jika config berbeda dari upload, audit ulang sebelum menulis.
4. Memverifikasi URL publik ZIP v2 dengan GET normal tanpa login serta checksum, lalu backup config, ubah **hanya URL pack**, dan verifikasi readback.
5. Mengirim **`iareload` saja** setelah write/readback berhasil, lalu menguji delivery client. Respons API yang menerima command tidak otomatis membuktikan reload/plugin/client berhasil.

**Tidak menjalankan `iazip`, restart, mengganti seluruh folder ItemsAdder, mengubah CMD, atau menghapus world/storage.** Jika suatu prasyarat gagal, berhenti dan laporkan—jangan mencoba key/endpoints lama atau memperluas izin secara otomatis.
