# Upgrade 26.3 — runtime saat ini belum siap, pemasangan manual

> **Klarifikasi setelah laporan ini: pemilik meminta ZIP pack client 26.3 dulu, bukan upgrade server sekarang.** [CLIENT TEST 1 sudah dibangun dari v2 untuk uji lokal](CLIENT-TEST1-26.3.md). Tidak memerlukan `generated.zip`/runtime server baru untuk membangunnya. Kebutuhan staging/generator di laporan historis berikut berlaku untuk **migrasi dan integrasi server penuh**, bukan prasyarat pack client mandiri. Status runtime/panel dalam laporan ini tetap tidak berubah.

**Target tetap server dan client Java 26.3. Otomasi panel sudah dibatalkan oleh pemilik.** Tidak ada API key yang diperlukan untuk tahap ini, tidak ada workflow pemasangan, dan request recovery lama tetap disabled.

## Versi yang sekarang terkonfirmasi

Dari output console yang diberikan pemilik:

| Komponen | Versi yang sedang berjalan |
|---|---|
| Minecraft server | **1.20.1** |
| Paper | **git-Paper-196**, Git `773dd72` |
| Bukkit API | `1.20.1-R0.1-SNAPSHOT` |
| ItemsAdder | **3.5.1** |
| Java runtime | **Belum dikonfirmasi**; nomor baris `Thread.java` bukan pemeriksaan versi Java |

Peringatan `FileNotFoundException` terjadi ketika **PaperVersionFetcher mengecek update** melalui endpoint lama `/v2/projects/paper/versions/1.20.1`. Setelah peringatan itu, versi server masih berhasil dicetak. Ini **bukan bukti texture pack rusak**, bukan bukti plugin ItemsAdder tidak terpasang, dan tidak memperbarui server menjadi versi baru. `version itemadder` sebelumnya salah nama; `version ItemsAdder` kemudian berhasil.

**Jangan memakai Paper 1.20.1 + ItemsAdder 3.5.1 sebagai runtime untuk migrasi server 26.3.** Versi plugin, dependency, dan format config harus sesuai build target, bukan hanya label ZIP.

## Target versi yang diperiksa

[Snapshot metadata versi yang dipin](https://github.com/misode/mcmeta/blob/6f9f83f093e55e1f06d4511e00de73e89af58e8d/versions/data.json) mencatat:

- **26.3:** release/stable, resource format **97.1**, protocol 777.
- **26.4-rc-1:** snapshot/release candidate, resource format **104.0**; **bukan target pack utama ini**.

Metadata resource pack bukan bukti tersedia atau kompatibelnya semua JAR/plugin. Gunakan build Paper dan ItemsAdder resmi yang secara eksplisit mendukung 26.3, dengan Java/dependency yang diminta build tersebut. Jangan menentukan Java atau memilih sembarang “ItemsAdder 5.x” hanya dari stack trace atau nomor mayor.

Ada laporan upstream [ItemsAdder 5.0.0-beta-5: pack tidak terkirim karena hash null setelah perbaikan cache vanilla](https://github.com/PluginBugs/Issues-ItemsAdder/issues/5603), serta [tracking dukungan 26.3](https://github.com/PluginBugs/Issues-ItemsAdder/issues/5527) yang berstatus open saat diperiksa. **Ini bukan pernyataan bahwa semua build 5.x gagal**, tetapi beta yang disebut dalam laporan itu juga bukan rekomendasi produksi yang sudah diuji oleh agent.

## Mengapa tidak cukup mengganti `pack_format`?

Pemeriksaan terhadap file aktual menemukan tiga hal terpisah:

1. **OPTIMIZED v2 yang dilaporkan bekerja tetap pack client 1.21.11**, dengan batas format **75.0**. SHA-256 dan CRC diperiksa lagi; bytes tidak berubah.
2. **ZIP `SERVER-FILES-26.3` adalah sumber server, bukan pack client.** Source bundle tersebut meminta **1.055 definisi `item_model` bernama** di jalur `migrated26_3/...`; semua nama itu belum ada dalam v2 1.21.11 yang memakai graph CMD per material. Ini **bukan 1.055 gambar hilang**, melainkan dua artefak dengan skema mapping yang belum menjadi pasangan. Menaikkan metadata v2 tidak membuat definisi tersebut muncul.
3. Referensi vanilla 26.3 yang dipin mempunyai **12 definisi atlas**, berbeda dari **15 pada 1.21.11**. Enam file shader armor/emote legacy yang masih tersimpan dalam v2 juga tidak mempunyai path identik dalam aset core vanilla 26.3 yang diperiksa. Nama file saja tidak membuktikan binding/kompilasi runtime. Auditor 1.21.11 tidak boleh dianggap otomatis memvalidasi seluruh renderer 26.3.

**Jangan memasangkan source bundle migrasi 26.3 dengan v2 1.21.11 hanya dengan mengganti nomor format.** Source bundle 26.3 juga masih memiliki **145 item dengan dependensi bermasalah** pada audit historis; lihat [laporannya](TEXTURE-AUDIT-26.3.md). Bundle itu belum disertifikasi untuk produksi.

Tidak ada shader/particle yang dihapus untuk membungkam peringatan. Tidak ada PNG yang diperkecil, frame dibuang, model disederhanakan atau ID live yang diubah pada pemeriksaan ini.

## Urutan manual yang aman

### A. Pertahankan server dan pack yang sudah bekerja

- Jangan menimpa produksi 1.20.1 atau mengganti URL pack produksi dengan kandidat 26.3 sekarang.
- Buat backup utuh world, data pemain, plugin/config dan `ItemsAdder/storage/` sebelum migrasi runtime. **Jangan menghapus storage/cache untuk memaksa upgrade.**
- Buat **server uji/salinan terpisah** di Pterodactyl. World yang sudah dibuka versi baru tidak boleh dianggap aman dibuka ulang dengan server lama; rollback menggunakan backup yang belum di-upgrade.
- Simpan [pack v2 1.21.11 yang sudah bekerja](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/50855af91681a0fc473be97d7c0b28c303817615/deliverables/ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip) untuk pengujian client 1.21.11, bukan sebagai pack 26.3.

### B. Siapkan runtime 26.3 di server uji

1. Gunakan build **Paper 26.3** resmi dan image Java yang diminta build tersebut. Jika build/dependency yang kompatibel belum dapat dipastikan, berhenti di staging; jangan memaksa produksi.
2. Gunakan **ItemsAdder resmi yang secara eksplisit mendukung 26.3**, beserta dependency build itu. **Bukan JAR 3.5.1**. Tidak perlu mengirim JAR berlisensi atau kredensial ke agent.
3. Jalankan dulu runtime minimal di server uji agar config default versi baru dibuat. Cek kembali `version` dan `version ItemsAdder` di sana.
4. Jangan menimpa config default baru dengan `config.yml` 3.5.1. Skema hosting dapat berbeda; misalnya build 5.x memakai `pack_hosting`, bukan otomatis `resource-pack.hosting`.
5. Cek kecocokan ModelEngine, MythicMobs dan plugin skill lain dengan runtime baru. Jangan menganggap metadata pack akan memperbaiki API/NMS plugin yang tidak kompatibel.

### C. Ambil output generator baru untuk dipasangkan dan diaudit

Sumber migrasi yang sudah ada di repo dapat dipakai **sebagai bahan pengujian**, mengikuti [profil 26.3](../profiles/java-26.3/README.md), bukan paket produksi yang dianggap bebas masalah. Jangan merge ulang source duplikat atau menyalin backup lama ke folder konten aktif.

Setelah konfigurasi/content kandidat diterima oleh ItemsAdder pada **server uji 26.3**, buat output generator di sana. **Ini berbeda dari menjalankan ulang `iazip` pada produksi 1.20.1 atau sesudah pack v2 yang sudah dipatch dipasang.** Tidak ada command generator yang dijalankan oleh agent.

Input berikut yang diperlukan untuk menyelesaikan paket client yang cocok:

- **`generated.zip` dari server uji 26.3**, bukan ZIP `SERVER-FILES` dan bukan generated lama di `main`;
- log build `/iazip` dari pengujian tersebut;
- versi lengkap Paper, ItemsAdder, dan dependency yang dipakai.

ZIP dan log boleh diunggah melalui cara manual/repo seperti sebelumnya, dengan informasi privat disensor bila perlu. **API key, password, atau JAR ItemsAdder tidak diperlukan.**

Dengan output aktual itu, perbaikan berikutnya harus memeriksa pasangan `item_model`/CMD, seluruh konsumen atlas versi target, preservasi PNG/geometri/animasi/efek, dan warning yang masih terbuka. Fallback vanilla yang sebelumnya diterima tetap dicatat; upgrade versi tidak menciptakan artwork yang tidak tersedia. Jangan membagikan output kandidat ke pemain sebelum audit dan tes client selesai.

### D. Penerimaan client dan delivery

- Uji kandidat pada **client vanilla Java 26.3** tanpa pack/mod lain yang menimpa hasil.
- Periksa world, item baru hasil `/iaget`, item lama di inventory, slash, animasi, particle, suara, armor serta state bow/shield/fishing.
- Uji skill yang benar-benar dipakai server. Source migrasi memakai `item_model` bernama; skill yang membuat PAPER/COAL + CMD secara langsung tidak otomatis ikut berubah hanya karena ID ItemsAdder masih sama.
- Sesudah tes lokal lolos, host **bytes ZIP yang sama** dan uji unduhan server dengan pack lokal nonaktif. Bandingkan checksum; jangan regenerasi lagi setelah patch final.

## Status pekerjaan ini

**Belum ada ZIP client 26.3 baru yang diterbitkan sebagai siap pakai.** Pack v2 1.21.11, kedua ZIP server, semua aset sumber dan request automation tetap tidak berubah.

[Receipt pemeriksaan](client-26.3-readiness.json) mencatat runtime dari log pemilik, metadata versi yang dipin, perbandingan source/client, identitas atlas, dan batas pemeriksaan. Ini pemeriksaan read-only baru, **bukan hasil menjalankan Minecraft/ItemsAdder 26.3 atau suite tes lengkap baru**.
