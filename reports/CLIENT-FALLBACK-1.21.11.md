# Solusi sementara yang dipilih: fallback vanilla 1.21.11

> **File terbaru adalah [CLIENT-OPTIMIZED v2](CLIENT-OPTIMIZED-V2-1.21.11.md), sudah termasuk [WORLDFIX](CLIENT-WORLDFIX-1.21.11.md) dan fallback ini.** Pemilik melaporkan reload v1 berhasil tetapi objek dunia ungu-hitam; audit v1 di bawah hanya mencakup graph item, bukan cakupan blockstate. WORLDFIX memperbaiki pemetaan blok; OPTIMIZED mengurangi registrasi atlas ganda tanpa pengurangan PNG/model/animasi baru. ZIP v1 tetap tersedia pada commit lama untuk rollback, sedangkan receipt/CSV/checksum historis tetap di `reports/fallback-v1/` tanpa mengubah isinya. **V1 melewatkan konflik pemilik atlas yang dibuktikan oleh log client berikutnya; v2 memperbaiki routing tanpa mengubah aset.**

## Arsip fallback v1 — gunakan OPTIMIZED v2 untuk uji berikutnya

**[Arsip ZIP fallback v1 — bukan file terbaru](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/blob/e580acea2512495361270f687179c23897440fb8/deliverables/ItemsAdder-CLIENT-FALLBACK-1.21.11.zip)**

**20.429.523 byte · 5.661 entri · resource format 75.0 · khusus Minecraft Java 1.21.11.**

Pemilik memilih **“Buat fallback sementara”**: cabang model yang dependensinya rusak memakai tampilan vanilla material yang sama, tanpa mengganti ID item. Pack recovery sebelumnya dan upload asli tetap disimpan. Ini bukan ZIP file server, bukan pemulihan artwork asli, dan **bukan hasil migrasi server + client 26.3**.

### Hasil yang sudah diperiksa

| Pemeriksaan | Sebelum fallback | Sesudah fallback |
|---|---:|---:|
| Definisi material modern | 30 | 30 |
| Rentang CMD | 2.316 | 2.316 |
| Rentang CMD dengan dependensi model/texture bermasalah | **161** | **0** |
| Rentang CMD sehat yang tetap tidak berubah | — | **2.155** |
| PNG dalam ZIP | 2.644 | **2.644, seluruh bytes identik** |

**258 tes otomatis lulus**, termasuk 30 tes fallback baru. CRC seluruh member dan preservasi bytes diperiksa; build ulang independen menghasilkan ZIP identik. Tes mencakup state interaktif, tint/trim, batas CMD, model sehat yang tidak berubah, penolakan input ambigu, serta perlindungan agar output lama tidak ditimpa.

**0 di tabel berarti hasil audit statis cabang item, bukan bukti Minecraft berhasil reload/render.** Tidak ada uji Minecraft/GPU, perubahan hosting, restart, akses panel/Secrets, atau deploy live.

## Apa yang berubah secara sengaja

Hanya **10 file definisi material** di `assets/minecraft/items/` dan label deskripsi `pack.mcmeta` yang berubah. Semua nama member ZIP tetap sama. Tidak ada model, PNG, atlas, font, sound, metadata animasi, source server, storage, world, atau angka CMD yang diganti/dihapus.

| Material | Rentang yang dialihkan | Tampilan pengganti |
|---|---:|---|
| Coal | 123 | Coal vanilla |
| Paper | 21 | Paper vanilla |
| Golden apple | 3 | Golden apple vanilla |
| Stone sword | 3 | Stone sword vanilla |
| Diamond hoe | 2 | Diamond hoe vanilla |
| Diamond axe | 1 | Diamond axe vanilla |
| Leather helmet/chestplate/leggings/boots | 2 per material, total 8 | Armor item vanilla dengan graph dye/trim bawaan |
| **Total** | **161** | |

Penggantian dilakukan **hanya pada leaf model yang gagal audit**; state/condition/sibling yang sehat dipertahankan. Angka batas/rentang CMD tidak berubah. Graph vanilla lengkap digunakan, bukan semua item dibuat menjadi PAPER. Pada pack ini seluruh penggantian berada pada 161 leaf dalam 161 rentang.

- Bow, shield, fishing rod, serta 1.124 model ModelEngine tetap seperti pack recovery sebelumnya. Tabel `leather_horse_armor` tidak mendapat substitusi fallback baru.
- Model/efek custom yang rusak **tidak tampil seperti aslinya**. Misalnya icon skill berbasis COAL menjadi coal, dan efek berbasis PAPER dapat terlihat seperti kertas. Ini konsekuensi pilihan fallback, bukan perbaikan desain efek.
- Tool tidak mengubah data atau logika skill di server. Fungsionalitas server tetap perlu diuji; jangan menganggap tampilan vanilla membuktikan seluruh skill berfungsi.
- Item armor vanilla di inventory bukan sertifikasi custom armor saat dipakai. Emote/player-body/shader armor lama tetap memiliki batasan recovery sebelumnya.
- Label di menu Resource Packs sekarang secara eksplisit bertuliskan **TEMPORARY VANILLA FALLBACK** agar tidak tertukar dengan recovery/artwork asli.

**Daftar tepat material, rentang CMD, model asal, pengganti dan penyebab:** [CSV substitusi](fallback-v1/ItemsAdder-CLIENT-FALLBACK-1.21.11.zip.changes.csv).

## Mengapa laporan seluruh aset masih bertuliskan FAIL?

Audit ketat juga memeriksa model yang **tidak terjangkau graph item modern yang diaudit**. File-file itu sengaja tidak dibuang agar artwork/geometry yang ada tetap tersedia untuk pemulihan nanti. Hasilnya:

- **0** temuan pada graph material/rentang CMD/fallback default yang aktif dalam cakupan audit.
- **44** temuan pada inventaris lain: 1 missing model, 23 missing texture, 20 slot texture tidak terdefinisi; tidak satu pun ditautkan ke graph item modern yang diaudit.
- Audit inventaris tetap **FAIL**, bukan diubah menjadi “semua artwork telah pulih”. Tidak berarti file tersebut mustahil digunakan oleh sistem/pack lain di luar cakupan pemeriksaan.
- Sumber asli untuk 161 substitusi tetap dicatat dalam CSV/receipt. Model yang memang tidak pernah disertakan pada input tidak dibuat secara fiktif.

Bukti tersimpan:

- [Receipt perubahan dan preservasi](fallback-v1/ItemsAdder-CLIENT-FALLBACK-1.21.11.zip.report.json)
- [Audit ketat output, termasuk 44 temuan inventaris](fallback-v1/ItemsAdder-CLIENT-FALLBACK-1.21.11.zip.audit.json)
- [Verifikasi tes dan build ulang](client-fallback-verification-1.21.11.json)
- [Diagnosis dan batasan recovery sebelumnya](CLIENT-RECOVERY-1.21.11.md)

## Langkah berikutnya: uji file yang benar

1. Unduh **CLIENT-FALLBACK** di atas, bukan `CLIENT-RECOVERY`, `SERVER-FILES`, atau input `generated (1).zip`.
2. Gunakan **Minecraft Java 1.21.11 vanilla**, sementara tanpa shader/mod/pack lain. Jangan aktifkan recovery lama dan fallback bersamaan saat membandingkan.
3. Taruh ZIP **tanpa diekstrak** di `.minecraft/resourcepacks/`, pilih yang berlabel **TEMPORARY VANILLA FALLBACK**, masuk world pengujian, lalu `F3+T`.
4. Contoh perintah di world creative dengan cheats (contoh ini belum dijalankan pada client di workspace):

   ```text
   /give @s minecraft:coal[minecraft:custom_model_data={floats:[34.0f]}]
   /give @s minecraft:paper[minecraft:custom_model_data={floats:[28577.0f]}]
   /give @s minecraft:paper[minecraft:custom_model_data={floats:[28611.0f]}]
   /give @s minecraft:bow[minecraft:custom_model_data={floats:[10000.0f]}]
   ```

   Dua pertama **diharapkan vanilla** karena model asal rusak. PAPER 28611 dan bow Starlight 10000 tetap memakai graph custom yang sehat; uji tarikan bow juga. Periksa GUI/font/armor/efek yang digunakan server.
5. Jika local reload lolos, unggah **ZIP fallback yang sama** ke external hosting resource pack. Jangan mengunggah ZIP `SERVER-FILES` atau memakai URL halaman preview GitHub. Mengubah file di panel tidak otomatis mengubah Dropbox/external host.
6. Unduh ulang lewat URL yang akan dipakai pemain, lalu cocokkan SHA-256. Setelah konfigurasi URL/hash runtime sesuai, kirim ulang pack/reconnect dengan mekanisme versi ItemsAdder yang terpasang. **Langkah hosting/server ini belum dijalankan oleh agent.**

### Checksum output

```text
SHA-256: a4771db56b6a613cad3de706feb43bebba5bf890c922319e7abce554d58d1f53
SHA-1:   cf24a91e28867ffca51cfa6adadfb24d04d3cc6e
```

Windows:

```powershell
Get-FileHash .\ItemsAdder-CLIENT-FALLBACK-1.21.11.zip -Algorithm SHA256
```

Pack harus menerima CMD dari server/protocol bridge sebagai `custom_model_data.floats[0]`. ViaVersion tidak memperbaiki artwork. Target server + client **26.3** tetap membutuhkan runtime serta pack format 97.1 tersendiri; jangan gunakan fallback 75.0 ini sebagai pack 26.3.

### Jika masih gagal reload

Jangan menghapus semua cache/world atau mengganti ID item. Gunakan `latest.log` client dari percobaan baru untuk menentukan error berikutnya. Pack masih mempunyai beban atlas yang besar (**lebih dari 85 juta piksel frame pack dalam atlas item**, tidak dikurangi oleh fallback ini), dan efek shader/armor lama belum dipulihkan. Fallback dependensi tidak mengatasi batas GPU/VRAM atau konflik pack lain.

## Buat ulang dan rollback

Konverter fallback menolak berjalan tanpa persetujuan eksplisit, menolak output/sidecar yang sudah ada, dan memeriksa ZIP hasil tulis sebelum menerbitkannya:

```bash
.venv/bin/python tools/fallback_client_1_21_11.py \
  deliverables/ItemsAdder-CLIENT-RECOVERY-1.21.11.zip \
  --output build/generated-client-fallback.zip \
  --accept-vanilla-fallback
```

Output: ZIP, `.report.json`, `.audit.json`, `.changes.csv`, `.sha256`, dan `.sha1`. Audit menggunakan Pillow/PyYAML dari `requirements-dev.txt`. Seluruh suite juga membutuhkan `requirements-automation.txt`.

**Urutan setelah build server baru:** `/iazip` selesai → `recover_client_1_21_11.py` pada output baru → `fallback_client_1_21_11.py` bila masih perlu → uji → host bytes hasil terakhir. Jangan menjalankan `/iazip` sesudah patch lalu mengunggah hasil lama yang belum dipatch.

**Rollback:** nonaktifkan fallback dan pilih kembali recovery sebelumnya, atau kembalikan file hosting/URL/hash dari backup yang sesuai. Jangan menghapus data pemain. Untuk mengembalikan desain asli, pulihkan file dalam daftar substitusi lalu bangun ulang dari recovery sebelum fallback; jangan menjalankan recovery converter pada ZIP fallback yang sudah modern.
