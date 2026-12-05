# Pemeriksaan folder terbaru sebelum pemasangan ItemsAdder

> **Status terbaru: pemasangan otomatis dibatalkan pemilik.** Rencana di bawah adalah catatan preflight, bukan izin aktif untuk mengakses panel atau menulis server. Runtime kemudian terkonfirmasi Paper 1.20.1 + ItemsAdder 3.5.1; target upgrade 26.3 mengikuti [alur manual terpisah](CLIENT-26.3-READINESS.md).

> **Pembaruan akses sebelumnya setelah preflight:** pemilik memilih **panel pengganti**, dengan **Secrets belum disiapkan**. [Panduan setup `pterodactyl-deploy`](../docs/PTERODACTYL-NEW-PANEL-INSTALL.md) tersedia. Tidak ada koneksi panel/deploy; hasil inspeksi dan receipt asli di bawah tetap tidak diubah menjadi bukti pemasangan.

**Hasil:** arsip terbaru di `main` sudah diperiksa. Pack **OPTIMIZED v2 tidak perlu dibuat ulang hanya karena upload ini**. Rencana perubahan hanya pada URL resource pack sudah disiapkan, tetapi **belum dipasang ke server**: pemilik menyatakan **panel Pterodactyl lama down**.

Pemilik sebelumnya melaporkan **“oke work”** untuk tes lokal v2 dan mengizinkan pemasangan otomatis **setelah** folder terbaru diperiksa. Itu diterima sebagai laporan keberhasilan lokal, bukan hasil pengujian agent, bukti semua skill/sound/particle sempurna, atau bukti delivery dari server.

## File yang benar-benar diperiksa

| Identitas | Nilai |
|---|---|
| Commit `main` yang diambil | `82034e9781889e7fa9c1e5578e27278ceb6ecd2d` |
| File baru | `archive-2026-12-04T225644Z.tar.gz` |
| Ukuran | **16.574.012 byte** |
| Git blob | `0bcb9cb54261d4546e425d6c7c5f14ae85b0417c` |
| SHA-256 | `a5bd38c4c046218dac0ca5e5f7521867ea43e841f242343c3f0af630af0173bc` |
| Isi | **4.022 file** di bawah `ItemsAdder/` |

Nama arsip adalah nama upload, bukan penentuan versi Minecraft atau waktu pengujian. `main` hanya dibaca/fetch; pekerjaan tetap di branch `arena/e44025bc-perbaikan-ittems-adder`. Tidak ada merge, checkout ke `main`, atau penimpaan folder sumber yang sudah ada di branch kerja.

Gzip dibaca sampai EOF untuk memeriksa CRC/trailer; path dan tipe member TAR diperiksa. Tidak ada program dari arsip yang dijalankan. Arsip mentah dan preview config disimpan hanya di direktori inspeksi `build/` yang diabaikan Git; tidak diduplikasi ke tree publik terbaru.

## Perbedaannya sangat kecil

Dibanding `archive-2026-12-03T153809Z.tar.gz`:

- **4.021 payload identik**, tidak ada file ditambah atau dihapus.
- Seluruh **4.007 file `contents/`** tetap identik, termasuk artwork, model, animasi, efek dan config item.
- Seluruh **12 file `storage/`** tetap identik. Tidak ada migrasi/reset ID atau data storage.
- Satu file berubah: **`ItemsAdder/config.yml`**.
- Satu-satunya perubahan semantik YAML adalah **`resource-pack.hosting.external-host.url`**: provider sebelumnya Dropbox, sekarang **`download.mc-packs.net`**.
- **`external-host.enabled: true`** dan **`apply-on-join: true`** sudah tetap aktif; bukan masalah perlu mengaktifkan kedua opsi itu lagi.

**Body ZIP pada URL mc-packs belum diunduh/diverifikasi.** Nama URL atau ekstensi `.zip` tidak membuktikan bahwa isinya v2. Laporan ini tidak menyatakan layanan mc-packs rusak atau berisi versi tertentu. URL lama lengkap tidak dipublikasikan ulang dalam rencana.

## Kecocokan ID dan pack v2

Cache `items_ids_cache.yml` mempunyai **1.016 entri pada 29 material**. Seluruh nilainya sama dengan arsip awal, dan **1.016/1.016 mempunyai batas CMD float32 yang tepat pada graph pack v2**. Pergantian URL ini tidak memerlukan pengubahan ID/CMD.

Batas pemeriksaan: keberadaan batas CMD bukan bukti seluruh skill sudah diuji atau semua artwork tersedia. Fallback vanilla yang sebelumnya disetujui, termasuk COAL, tetap berlaku; tidak ada aset hilang yang dibuat ulang dari arsip ini.

File `generated (1).zip` yang masih ada di `main` juga **tidak berubah dari input recovery yang sudah ditinjau** (blob `e0f46c3f3ed9d63862f5dfb79edf78e55e1b2679`). Arsip folder terbaru sendiri **tidak berisi output `generated.zip` baru**. Jangan menganggap ZIP generated lama itu setara dengan v2 yang sudah dipatch.

**Pack yang ditargetkan tetap:**

```text
ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip
Java 1.21.11 / resource format 75.0
Bytes:   20426800
SHA-256: bfc13e1843f22e7f48fcdfdc6c021307d806043b3e6fdbfc46781094892951fe
SHA-1:   2392388018eaf10f5b011989e28acac0bcaa8243
```

ZIP lokal kembali cocok dengan hash tersebut dan lolos CRC. Tidak ada perubahan atau build ulang ZIP, model, texture, animasi maupun shader pada pemeriksaan ini.

## Rencana pemasangan — belum dieksekusi

[Rencana terstruktur](../profiles/client-1.21.11/deployment/install-plan-82034e9.json) **bukan script deploy**. Isinya hanya identitas input/output, satu perubahan URL, serta syarat sebelum boleh menulis server.

Target URL yang dipin ke commit, bukan branch yang bisa berubah:

```text
https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/50855af91681a0fc473be97d7c0b28c303817615/deliverables/ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip
```

Perubahan yang disiapkan **hanya scalar `resource-pack.hosting.external-host.url`**. Preview privat mempertahankan semua komentar, teks di luar scalar tersebut, dan seluruh nilai YAML lain. Bukan menimpa config live dengan `ItemsAdder/config.yml` baseline yang ada di branch kerja.

```text
SHA-256 config dari upload terbaru:
b4e540051bf803e4b04936d2c52ebaa58cfe1fbad619cb8417a5e717fefccd24

SHA-256 preview config dengan URL v2 saja:
5dafbc8982fdfcbd58770b3ba393cffefe4ea29713cddaac4211fdb671fa7d38
```

**Jangan salin seluruh folder ItemsAdder dari repo ke server untuk mengganti pack.** Itu tidak diperlukan untuk distribusi v2, dan dapat menimpa konfigurasi/data yang tidak menjadi sasaran perubahan URL ini.

Sebelum pemasangan otomatis boleh berjalan:

1. Pemilik memastikan **panel yang sekarang dipakai dan target servernya**. Jangan menganggap panel/key/server ID lama masih berlaku. Versi server/plugin dan client yang dituju juga perlu dikonfirmasi jika server dipindah atau dibuat ulang; v2 ini **bukan pack 26.3**.
2. Kredensial disimpan melalui **Secrets**, tidak di chat, issue, URL atau commit. Otomasi yang ada saat ini memang **read-only**, masih disabled, dan tidak punya operasi tulis config/console. Jalur tulis perlu ditinjau tersendiri dengan izin minimal; tidak perlu admin VPS/SSH atau izin restart.
3. Baca config live dan cocokkan hash dengan config yang diperiksa. **Berhenti bila berbeda**, bukan menimpa perubahan live yang belum ditinjau. Buat backup config sebelum perubahan, ganti hanya URL dan verifikasi hasil pembacaan ulang.
4. Periksa URL publik v2 menggunakan **GET biasa tanpa login**, termasuk redirect, body ZIP, ukuran, SHA-256 dan SHA-1. Verifikasi body GitHub melalui API pada rilis sebelumnya bukan bukti jalur unduhan Minecraft. Jangan menonaktifkan pemeriksaan TLS atau proteksi Cloudflare secara menyeluruh.
5. Setelah write/readback berhasil, rencana reload hanya **`iareload`**. Dokumentasi ItemsAdder membedakannya dari `iazip`: [`iareload` me-reload config; `iazip` juga menghasilkan pack baru](https://github.com/LoneDev6/Wiki-ItemsAdder/blob/4c214199685f4380ac0f7be0ab9f77415a033921/plugin-usage/plugin-configuration/commands/README.md). Tidak ada command yang dikirim pada tahap ini, dan jangan memaksa reload ke semua pemain.
6. Uji delivery: nonaktifkan pack lokal, aktifkan resource pack server, reconnect dan cocokkan log/hash. Keberhasilan tes lokal sebelumnya tidak menggantikan pengujian ini.

**Tidak menjalankan `iazip`, restart, menghapus world/storage, mengganti source item, mengubah anticheat atau rule Cloudflare.** Tujuan migrasi server + client 26.3 tetap terpisah.

## Status akses dan bukti

- **0 request ke panel lama.** Informasi “down” berasal dari pemilik, bukan hasil mencoba kredensial lama.
- **0 file server ditulis, 0 command console dikirim, hosting belum diperbarui.**
- `.github/requests/pterodactyl-pack.json` tetap **`enabled: false`**; tidak ada workflow akses panel yang dipicu.
- [Receipt pemeriksaan](itemsadder-install-preflight-82034e9.json) mencatat perbandingan bytes, cache, identitas ZIP dan preview URL-only.
- Verifikasi baru adalah pemeriksaan offline arsip/YAML/batas CMD/CRC. **419 tes rilis v2 adalah hasil tahap sebelumnya, bukan suite yang diklaim dijalankan ulang pada pemeriksaan folder ini.**

Keputusan lanjutan pemilik: **gunakan panel pengganti; Secrets belum siap**. Lanjutkan [setup akses terpisah](../docs/PTERODACTYL-NEW-PANEL-INSTALL.md), bukan mencoba API lama. Setelah setup dikonfirmasi, jalur tulis perlu disiapkan/ditinjau dan akses diverifikasi sebelum pemasangan.
