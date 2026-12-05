# Pemulihan sementara: resource reload gagal di client 1.21.11

> **Update setelah ZIP aktual diterima:** pemilik mengunggah `generated (1).zip` ke `main`. Kedua keluarga shader di bawah memang ada dalam ZIP itu. Hotfix shader-only sudah dijalankan pada salinan sebagai pemeriksaan terisolasi; hasil perbaikan model/atlas yang lebih lengkap ada di **[CLIENT-RECOVERY-1.21.11](CLIENT-RECOVERY-1.21.11.md)**. Total suite kini 228 tes; Minecraft/GPU dan hosting tetap belum diuji. Bagian berikut mendokumentasikan diagnosis serta alat shader-only, bukan status bahwa input masih ditunggu.

## Status dan penyebab yang sudah terbukti

Log client yang dikirim pada 3 Desember 2026 menunjukkan:

```text
Couldn't compile fragment shader (minecraft:core/rendertype_text)
Couldn't compile fragment shader (minecraft:core/rendertype_leash)
'FogColor' : redefinition
'linear_fog' : undeclared identifier
Failed to load required shader programs:
 - minecraft:pipeline/text_polygon_offset
 - minecraft:pipeline/gui_text
 - minecraft:pipeline/leash
 - minecraft:pipeline/text
Caught error loading resourcepacks, removing all selected resourcepacks
```

**Kegagalan fatal pada percobaan ini adalah kompilasi shader text dan leash.** Minecraft membatalkan pack karena pipeline wajib tidak terbentuk. Bukan pesan `Unused frames` atau `Missing block model: minecraft:builtin/entity` yang ditunjukkan sebagai pemicu pembatalan ini. Warning model/animasi tetap perlu ditangani secara terpisah.

Antarmuka fog vanilla 1.21.11 sudah memakai uniform block `Fog` (berisi `FogColor`) dan fungsi `apply_fog`. Deklarasi uniform `FogColor` lama bertabrakan dengan include tersebut; fungsi lama `linear_fog` tidak ada. Mengganti `pack_format`, menghapus hanya satu uniform, atau memperbaiki hanya leash **tidak** menyelesaikan semua error yang tercatat.

- Sumber repo memang memiliki shader leash lama di `ItemsAdder/contents/ᴄᴏsᴍᴇᴛɪᴄs/resourcepack/minecraft/shaders/core/`.
- Override `rendertype_text` **tidak ditemukan di sumber `ItemsAdder/` repo**, tetapi kemudian ditemukan pada ZIP hasil build yang diunggah pemilik. Karena itu perbaikan diterapkan pada salinan output aktual, bukan hanya mengedit sumber leash. Belum diverifikasi bahwa hosting live mengirim bytes ZIP yang sama.
- Log terakhir server menunjukkan **Paper 1.20.1 + ItemsAdder 3.5.1**, 1.055 item terdaftar. Itu berbeda dari client 1.21.11. ViaVersion tidak mengonversi seluruh resource pack.
- Log client memakai Fabric dengan beberapa mod renderer, termasuk Iris/Sodium. Ini alasan melakukan uji pembanding vanilla, **bukan bukti mod tersebut penyebab error**.

## Yang disediakan sekarang

[`tools/hotfix_client_shaders.py`](../tools/hotfix_client_shaders.py) membuat **salinan baru** dari ZIP hasil `/iazip`. Skrip hanya menghapus override berikut, di root pack dan seluruh overlay yang dideklarasikan dalam `pack.mcmeta`:

```text
assets/minecraft/shaders/core/rendertype_text.vsh
assets/minecraft/shaders/core/rendertype_text.fsh
assets/minecraft/shaders/core/rendertype_text.json
assets/minecraft/shaders/core/rendertype_leash.vsh
assets/minecraft/shaders/core/rendertype_leash.fsh
assets/minecraft/shaders/core/rendertype_leash.json
```

Pasangan vertex/fragment dihapus bersama supaya client dapat kembali ke pasangan shader bawaannya, bukan mencampur interface lama dan baru. JSON program lama untuk kedua nama itu juga dibuang. **Tidak menghapus seluruh folder `shaders`, font, model, texture, armor, atau data pemain.**

**Konsekuensi:** efek custom yang dibuat dua shader ini dinonaktifkan sementara. Perilaku teks/HUD yang bergantung pada shader bisa berubah; leash yang sebelumnya disembunyikan bisa terlihat. Karena semua overlay termasuk dalam cakupan, salinan ini juga kehilangan efek kedua shader pada client lama. Sumber 1.20.1 dan bundle migrasi 26.3 tidak disentuh.

Skrip tidak membutuhkan PyYAML/Pillow, tidak mengunduh apa pun, dan tidak mengekstrak isi ZIP ke filesystem. Hanya Python 3.10+ standar.

### Perlindungan dan bukti pemeriksaan

- File input tetap utuh sebagai rollback; output dan laporan yang sudah ada tidak pernah ditimpa.
- Menolak ZIP `SERVER-FILES`, root yang salah, path tidak aman, entry duplikat, symlink, enkripsi, kompresi yang tidak didukung, CRC rusak, serta batas ukuran/jumlah entry terlampaui.
- Memeriksa CRC **semua entry**, termasuk shader yang akan dibuang.
- Memverifikasi hash bytes hasil dekompresi **setiap entry yang dipertahankan**, termasuk `pack.mcmeta`. Tidak mengubah metadata agar seolah-olah pack sudah kompatibel 1.21.11.
- Memeriksa root dan overlay. Jika ada filter resource atau override shared include `fog.glsl`, `dynamictransforms.glsl`, atau `projection.glsl`, skrip berhenti untuk pemeriksaan manual; fallback vanilla tidak boleh diasumsikan aman.
- Mencatat shader lain yang masih ada dan keluarga shader target yang tidak ditemukan. Jika text tidak ada dalam ZIP tetapi client tetap gagal di text, periksa pack/mod lain dan apakah file hosting benar-benar sama.
- Laporan `<nama-output>.report.json` berisi SHA-1/SHA-256 input/output, daftar file yang dibuang, verifikasi entry yang tersisa, dan batasan pengujian. `minecraft_client_tested` tetap `false`.

## Cara menjalankan

### 1. Ambil input yang benar

Gunakan **`generated.zip` aktual yang dikirim ke pemain**, biasanya dari:

```text
plugins/ItemsAdder/output/generated.zip
```

Jika perlu build baru, jalankan `/iazip` **lebih dulu**, tunggu selesai, lalu salin output. Jangan mengambil file saat sedang ditulis. Apabila file hosting berbeda dari hasil build ini, simpan keduanya untuk dibandingkan. **Jangan masukkan ZIP `ItemsAdder-SERVER-FILES-*.zip`.**

### 2. Buat salinan hotfix

Dari root checkout repo, dengan `generated.zip` yang sudah disalin ke komputer:

```bash
python3 tools/hotfix_client_shaders.py generated.zip --output build/generated-shader-hotfix.zip
```

Di Windows:

```powershell
py -3 tools\hotfix_client_shaders.py generated.zip --output build\generated-shader-hotfix.zip
```

Bisa juga mengunduh **satu file skrip** saja lewat tombol **Download raw file**, menyimpannya di folder yang sama dengan `generated.zip`, lalu menjalankan:

```powershell
py -3 hotfix_client_shaders.py generated.zip --output generated-shader-hotfix.zip
```

Output: ZIP baru dan satu laporan `.report.json`. Nama file input/output wajib berbeda. Jika perintah mengeluarkan `ERROR`, jangan mengganti file hosting; kirim ZIP dan pesan error untuk diperiksa. Jika tidak punya Python, unggah `generated.zip` untuk diproses—jangan menebak isi shader dari nama file saja.

### 3. Uji dan perbarui hosting

1. Uji ZIP baru secara lokal menggunakan **Minecraft Java 1.21.11 vanilla**, tanpa mod/pack lain dan tanpa server pack aktif yang bisa menimpanya. Salin ZIP ke folder `resourcepacks`, aktifkan, lalu uji reload. Metadata pack lama dipertahankan, sehingga peringatan versi lama masih mungkin muncul; hotfix ini bukan konversi format pack.
2. Jika reload berhasil, unggah **ZIP hasil hotfix**, bukan input lama atau laporan JSON, ke hosting resource pack. External hosting tidak diperbarui otomatis oleh `/iazip`.
3. Perbarui `resource-pack.hosting.external-host.url` pada runtime 3.5.1 jika URL berubah. Jangan menyalin key config lama ini ke runtime modern yang memakai schema lain.
4. Muat ulang config dengan `/iareload`, lalu reconnect atau `/iatexture <nama_pemain>`. Unduh ulang file dari URL hosting dan cocokkan SHA-256 dengan laporan; `URL is valid` saja belum membuktikan bytes yang benar.
5. Periksa log client: empat pipeline di atas tidak boleh lagi gagal. Setelah reload lolos, periksa model item, armor, HUD/font dan kosmetik. **Reload lolos tidak otomatis berarti model sudah benar atau tidak ada texture ungu-pink.**
6. Jika masih gagal, kirim ZIP yang diuji dan log client terbaru. Jangan menghapus semua shader atau seluruh cache/data server tanpa mengetahui error berikutnya.

**Penting:** setiap `/iazip` berikutnya dapat memasukkan shader lama lagi. Ini patch pasca-build sementara, bukan perbaikan generator/plugin. Jika membangun ulang, patch ulang hasil baru lalu unggah bytes baru. Jangan mengganti sumber 1.20.1 dengan file 26.3 untuk menghindari langkah ini.

## Bukan klaim kompatibilitas penuh

- Saat alat ini pertama dibuat, ZIP pengguna belum diterima. **Kini salinan ZIP aktual sudah dipatch** (lihat laporan recovery baru); hosting belum diubah dan Minecraft belum diuji.
- 34 tes regresi hotfix lulus; bersama 108 tes yang sudah ada, **142 tes alat lulus**. Tes hotfix memakai ZIP sintetis, bukan bukti shader berhasil dikompilasi GPU atau pack diterima client.
- Format item/CustomModelData, equipment, atlas dan efek lain dari runtime 1.20.1 tetap perlu penanganan untuk client 1.21.11. Hotfix ini sengaja tidak menyamarkan pekerjaan itu dengan mengganti angka metadata.
- Target migrasi **server dan client 26.3** yang dipilih sebelumnya tetap terpisah; belum disertifikasi atau diterapkan oleh langkah ini.
- Audit texture bundle 26.3 tetap **FAIL, 145/1.055 item terdampak**. Artwork yang hilang belum dipulihkan oleh hotfix shader ini.
- Kedua ZIP `SERVER-FILES` yang sebelumnya dikirim tidak dibangun ulang untuk perubahan ini. Alat dan panduan baru tersedia sebagai file terpisah di repo.

## Referensi antarmuka client

Versi aset dipin ke commit `c5b876288e0df01b5cd5798434b066ab97eff88c` pada tag `1.21.11-assets` dari indeks ekstraksi vanilla `misode/mcmeta`:

- [Shader text vertex](https://github.com/misode/mcmeta/blob/c5b876288e0df01b5cd5798434b066ab97eff88c/assets/minecraft/shaders/core/rendertype_text.vsh) dan [fragment](https://github.com/misode/mcmeta/blob/c5b876288e0df01b5cd5798434b066ab97eff88c/assets/minecraft/shaders/core/rendertype_text.fsh).
- [Shader leash vertex](https://github.com/misode/mcmeta/blob/c5b876288e0df01b5cd5798434b066ab97eff88c/assets/minecraft/shaders/core/rendertype_leash.vsh) dan [fragment](https://github.com/misode/mcmeta/blob/c5b876288e0df01b5cd5798434b066ab97eff88c/assets/minecraft/shaders/core/rendertype_leash.fsh).
- [Fog](https://github.com/misode/mcmeta/blob/c5b876288e0df01b5cd5798434b066ab97eff88c/assets/minecraft/shaders/include/fog.glsl), [dynamic transforms](https://github.com/misode/mcmeta/blob/c5b876288e0df01b5cd5798434b066ab97eff88c/assets/minecraft/shaders/include/dynamictransforms.glsl), [projection](https://github.com/misode/mcmeta/blob/c5b876288e0df01b5cd5798434b066ab97eff88c/assets/minecraft/shaders/include/projection.glsl).

Alat memilih fallback vanilla, bukan menyalin atau memodifikasi shader vanilla dari jaringan. Referensi ini menjelaskan penyebab ketidakcocokan; validasi Minecraft/GPU masih diperlukan.
