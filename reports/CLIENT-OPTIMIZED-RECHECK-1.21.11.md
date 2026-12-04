# Arsip verifikasi ulang ZIP OPTIMIZED v1 1.21.11

> **KOREKSI SETELAH LOG CLIENT DITERIMA:** rekomendasi “tetap gunakan ZIP yang sama” di laporan historis ini **tidak berlaku lagi**. Integritas bytes/build/PNG yang diperiksa tetap benar, tetapi kedua checker melewatkan konflik ID sprite antar-atlas dan aturan quad runtime 1.21.11. Log membuktikan world v1 masih gagal; **[unduh dan gunakan OPTIMIZED v2](CLIENT-OPTIMIZED-V2-1.21.11.md)**. Receipt asli tidak diubah atau disembunyikan.

**Hasil historis saat pemeriksaan itu:** tidak ditemukan regresi statis baru dalam cakupan terbatas yang diperiksa; ZIP tidak berubah pada tahap tersebut. **Kesimpulan ini tidak memvalidasi rendering dan telah digantikan oleh diagnosis/perbaikan v2.**

Target pemeriksaan adalah file yang dibagikan pada commit **`85951aea414608e906246fc6d4d38f79c0c5131c`**, bukan sekadar salinan hasil build yang mungkin berbeda:

**[ItemsAdder-CLIENT-OPTIMIZED-1.21.11.zip](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/85951aea414608e906246fc6d4d38f79c0c5131c/deliverables/ItemsAdder-CLIENT-OPTIMIZED-1.21.11.zip)**

```text
Ukuran: 20.428.650 byte
SHA-256: f9f95aa3781f747352e5ce9dec478b53af4108e8d41497317ab64167a49c2744
SHA-1:   4b8ec692c3baa9423f04b0932f864ca0e3f93613
Git blob: fea55567990472edda99aeb3afa2c43a36876110
```

## Pemeriksaan yang benar-benar diulang

| Pemeriksaan baru | Hasil |
|---|---|
| Mengunduh kembali body file dari GitHub Git blob API berdasarkan metadata pada commit yang dibagikan | **20.428.650 byte; identik dengan ZIP lokal**, Git blob/SHA-256/SHA-1 cocok |
| CRC seluruh arsip, nama member, duplikasi/path tidak aman dan metadata ZIP | **Lulus, 5.661 entri** |
| Decode penuh PNG dari ZIP yang baru diunduh, bukan hanya membaca dimensinya | **2.644 PNG berhasil didekode** |
| Perbandingan dengan WORLDFIX yang dibangun ulang | **5.659 payload identik; hanya atlas blok dan deskripsi pack berubah** |
| Model dan animasi | **2.252 model dan 182 metadata animasi tetap sama**, tanpa pengurangan baru pada UV/resolusi/frame/timing |
| Suite tes dijalankan ulang | **360 tes lulus, 134,967 detik** |
| Build baru recovery → fallback → WORLDFIX → OPTIMIZED, di direktori baru | **Semua hash tahap cocok; output terakhir identik byte-for-byte dengan file yang dibagikan** |
| Body referensi vanilla dibandingkan dengan tree upstream yang diambil ulang | **6.465 JSON cocok dengan Git blob yang dipin ke 1.21.11** |

Waktu 134,967 detik adalah waktu **suite tes Python**, bukan waktu loading Minecraft dan bukan bukti pack lebih cepat/lambat dari sebelumnya.

## Pendaftaran atlas diperiksa lagi dengan implementasi terpisah

Pemeriksaan tambahan tidak menggunakan fungsi pemilihan penghapusan atau traversal konsumen milik optimizer. Registry dibaca ulang dengan resolver terpisah, lalu parent model ditelusuri secara iteratif:

- **1.168 definisi blok**, seluruh **2.136 root model**, rantai parent **2.307 model**, dan **17 base special renderer** diperiksa lagi.
- Semua **1.369 registrasi yang dilepas** masih mempunyai **ID sprite dan PNG fisik identik di atlas item**, dan tidak muncul dalam himpunan dependensi blok/special-base yang dilindungi.
- Semua binding vanilla bawaan, vanilla-only dan block-only tetap ada. **Atlas item sendiri identik byte-for-byte dan registry-nya identik.**
- Seluruh **1.645 jalur PNG pack yang sebelumnya masuk salah satu atlas tetap masuk atlas sesudah optimasi**. Bukan hanya menyimpan file yang kemudian tidak lagi didaftarkan di mana pun.
- Satu tambahan adalah `minecraft:item/empty`, memakai PNG lama untuk dependensi particle spawner; tidak mengganti model atau membuat gambar baru.
- Hasil hitung independen tetap **186.060.844 → 101.233.374 piksel frame terdaftar**, turun **45,59%**. Ini pengurangan area terdaftar, **bukan persentase kenaikan FPS atau penurunan waktu loading yang diukur**.

Audit yang sudah ada juga dijalankan kembali terhadap body ZIP yang diunduh:

- **2.316 rentang CMD aktif: 0 masalah dependensi**.
- Enam keluarga blok WORLDFIX: **1.918 kombinasi state, 0 tanpa pemetaan / ambigu / masalah dependensi** dalam cakupannya.
- **44 temuan inventaris model lama tetap dilaporkan FAIL**, tidak disembunyikan menjadi klaim semua aset sempurna.
- Checker generik semua root tetap mencatat **20 temuan baseline vanilla**, dibanding 21 sebelum optimasi. Hanya dependensi particle spawner yang diperbaiki; tidak muncul temuan baru. Kasus builtin/special dalam checker generik bukan sertifikasi renderer Minecraft.

## Yang belum bisa disimpulkan

**Belum ada uji Minecraft/GPU, log client baru untuk freeze, atau bukti bahwa freeze di komputer pemilik sudah hilang.** Decode Pillow dan tes dependensi tidak menguji driver, atlas allocation nyata, shader aktif, FPS, waktu reload, atau fungsi skill di server.

Unduhan GitHub di atas dilakukan melalui **API blob** untuk membuktikan bytes file yang diterbitkan. Ini **bukan** uji redirect browser atau hosting resource pack runtime yang dipakai server Minecraft.

Tidak ada perubahan ZIP, kode builder, pengaturan RAM, world, storage, panel, server atau hosting pada verifikasi ulang ini. Recovery dan kedua ZIP server juga masih cocok dengan checksum semula. Batasan fallback COAL/artwork yang tidak tersedia serta armor/emote lama tetap sama seperti sebelumnya.

## Langkah pemakaian historis — dibatalkan, gunakan v2

Pada tahap ini sebelum log tersedia, rekomendasi yang diberikan adalah menggunakan **CLIENT-OPTIMIZED yang sama** (sekarang **diganti v2**), aktifkan sendiri pada **vanilla Java 1.21.11** dan nonaktifkan WORLDFIX/FALLBACK/RECOVERY lama. Tunggu satu proses reload selesai, jangan menekan F3+T berulang kali.

Jika masih freeze, bukti berikutnya yang diperlukan adalah `logs/latest.log` **client** dari sesi tersebut, GPU/VRAM, RAM total/alokasi Minecraft, serta kapan dan berapa lama freeze terjadi. Tidak perlu menghapus world atau menjalankan `iazip`.

- [Bukti verifikasi ulang terstruktur](client-optimized-recheck-1.21.11.json)
- [Panduan optimasi, batasan, checksum dan rollback](CLIENT-OPTIMIZED-1.21.11.md)
- [Verifikasi build awal — catatan historis, tidak ditimpa](client-optimized-verification-1.21.11.json)

Untuk mengulang tes dan build, gunakan rangkaian offline pada panduan optimasi; selalu gunakan direktori output baru agar artefak lama tidak tertimpa.
