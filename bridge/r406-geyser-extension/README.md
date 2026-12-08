# TEST5 Geyser carrier probe 0.2.1 — bukan konversi penuh

Extension ini adalah **probe staging yang dibatasi**, bukan bridge produksi. Ia menguji satu aktor TEST5 (`modelengine:chest_aqua/button`, context `8afbbeee9a77f19a312ba7e02617c744`) melalui resource pack kecil dan satu carrier Bukkit `ArmorStand` yang hanya dibuat setelah operator Bedrock menjalankan command.

**Penting:** artifact 0.2.0 kini diketahui belum meneruskan spawn ArmorStand dari factory carrier ke `R406GeyserBridge.onSpawn`; jangan gunakan versi itu untuk acceptance carrier. Versi 0.2.1 mengonsumsi route yang dideklarasikan sebelum spawn sebelum menjalankan fallback probe lama. Build source-only/fake-host tetap bukan bukti live Geyser/Paper/Bedrock.

## Yang sekarang di-wire

- Registrasi satu definisi aktor dan 16 properti Geyser pada lifecycle extension.
- Bootstrap `R406GeyserSnapshotTransport` + `R406BukkitArmorStandCarrierFactory` di server Paper/Geyser-Spigot setelah definisi siap.
- Join Geyser membuka token viewer berdasarkan UUID pemain, world Bukkit, dan **objek koneksi Geyser yang tepat**. Disconnect menutup route koneksi itu; reconnect tidak boleh dibersihkan oleh callback koneksi lama.
- Bukkit `PlayerJoinEvent` menjadi retry jika event Geyser tiba sebelum pemain Bukkit tersedia; perubahan world mengganti token viewer dan melepas carrier probe lama.
- Spawn route ArmorStand diumumkan lewat callback pra-spawn Bukkit dan dibatasi per-viewer oleh factory. `ServerSpawnEntityEvent` sekarang selalu menawarkan event ke bridge terlebih dulu; bridge hanya mengganti definition jika ada route yang cocok persis pada koneksi/entity/UUID dan type. Ini tetap harus diuji pada versi Paper/Geyser target; fake test tidak membuktikan urutan packet atau efek ke Java client.
- Command operator `/ia-port-test5-probe carrier`, `move`, dan `clear-carrier` menjalankan satu stream frame sintetis untuk menguji spawn, posisi/yaw/pose update, dan cleanup. Command `probe` / `clear` lama tetap menjadi probe actor terpisah.

## Batas penting

**Ini belum menghubungkan instance ModelEngine milik ItemsAdder.** Frame carrier di atas disintesis oleh command probe, bukan dibaca dari renderer ModelEngine. `R406ModelEngineProducer` sekarang menyediakan overload `createActiveModel(...)` yang benar-benar meneruskan factory terdekorasi ke overload factory publik ModelEngine R4.0.6, tetapi hanya host yang memanggil overload itu yang teramati. Model yang dibuat melalui factory default/plug-in lain, termasuk jalur ItemsAdder yang tidak memakai integrasi tersebut, tidak otomatis di-hook atau di-rebind.

Geyser source yang dipin tidak memiliki translator spawn Java untuk `item_display`, `block_display`, atau `marker`. Definisi custom tidak menambahkan translator tersebut. Probe ArmorStand hanya menguji carrier yang memang didukung dan **bukan** konversi otomatis display ModelEngine.

Belum diuji dengan binary Geyser terpasang, server Paper live, atau client Bedrock. Belum ada bukti visual, performa, parity, ataupun efek ke pemain Java. Build/test source-only dan fake host bukan penerimaan runtime. Full conversion gate tetap tertutup; mapping yang konflik tetap ditahan.

## Build lokal

Dari root repo, input TEST5 privat, cache compiler, Spigot API compile-only, ModelEngine R4.0.6 yang dipin, dan source Geyser yang dipin harus tersedia:

```sh
.venv/bin/python tools/bedrock_r406_geyser.py prepare
.venv/bin/python tools/build_bedrock_probe_extension.py
```

Builder memverifikasi ukuran/SHA input, mengompilasi source API Geyser dan Spigot **hanya untuk compile**, serta tidak menghubungi atau mengubah server. Exit code `2` berarti kandidat probe berhasil dibuat dengan gate full conversion tetap `false`; itu bukan exit-code pass untuk full port.

Output versi probe ini:

- `deliverables/ItemsAdder-TEST5-26.3-carrier-display-probe-v0.2.1.mcpack`
- `deliverables/ItemsAdder-TEST5-26.3-carrier-probe-v0.2.1-geyser-probe-extension.jar`
- `reports/bedrock-test5-geyser-carrier-probe-build-v0.2.1.json`

SHA dari report adalah sumber identitas artifact yang akan diuji. Builder fresh-only dan tidak menimpa file lama. Jangan menaruh extension lama dan baru sekaligus: keduanya memakai ID extension/aktor yang sama. Backup lalu ganti extension probe sebelumnya pada staging.

## Uji staging Paper + Geyser (belum dijalankan)

Langkah berikut disimpan sebagai runbook acceptance, bukan penugasan kepada pengguna. Agent belum menjalankannya karena workspace ini tidak menyediakan server Paper/Geyser atau client Bedrock yang dapat dikendalikan. Jangan menjalankan eksperimen di production; tes perlu staging terisolasi, backup/rollback, cleanup ArmorStand, dan area uji tanpa entity lain yang mengganggu.

1. Catat versi/hash **binary Geyser yang benar-benar terpasang**, versi Paper/Minecraft dan versi Bedrock client. Cocokkan SHA pack/JAR dengan report build.
2. Dengan Geyser/Paper dihentikan sesuai prosedur staging setempat, salin pack dan extension versi baru ke:
   ```text
   plugins/Geyser-Spigot/packs/ItemsAdder-TEST5-26.3-carrier-display-probe-v0.2.1.mcpack
   plugins/Geyser-Spigot/extensions/ItemsAdder-TEST5-26.3-carrier-probe-v0.2.1-geyser-probe-extension.jar
   ```
   Simpan backup file lama di luar direktori yang discan Geyser agar tidak termuat dua kali. Pastikan `gameplay.enable-custom-content` aktif pada konfigurasi Geyser staging.
3. Start ulang staging. Periksa log untuk extension, aktor/properti, dan pack; hentikan tes jika ada konflik identifier, plugin gagal load, atau pesan checksum.
4. Login memakai client Bedrock dengan resource pack diterima. Di area aman, jalankan:
   ```text
   /ia-port-test5-probe carrier
   ```
   Harapkan satu `ArmorStand` Bukkit yang diarahkan hanya ke sesi Geyser yang sedang diuji. Amati apakah aktor terlihat, tekstur/warna benar, atau ada masalah. Periksa juga apakah pemain Java lain melihat carrier; factory bermaksud menyembunyikannya, tetapi hal itu belum dibuktikan pada live server.
5. Jalankan `/ia-port-test5-probe move`; amati perpindahan sekitar satu blok, perubahan yaw/pose, jitter, keterlambatan, atau duplikasi. Jika ada pemain Java kedua, catat apakah efek carrier berbeda di sisi Java.
6. Jalankan `/ia-port-test5-probe clear-carrier`. Pastikan ArmorStand hilang dari Bedrock dan Java. Uji juga disconnect/reconnect dan pindah world/dimension. Jika cleanup gagal, hentikan sesi dan bersihkan staging sebelum melanjutkan.
7. Secara terpisah, `/ia-port-test5-probe probe` / `clear` tetap menguji jalur route event spawn sederhana; command ini **bukan** producer ModelEngine dan tidak perlu dijalankan untuk tes carrier.

## Kriteria penerimaan runtime (belum terpenuhi)

Gate runtime baru dapat ditutup setelah hasil tersensor mencatat:

- versi Paper/Geyser dan SHA binary Geyser; versi Bedrock client;
- baris log load extension, registrasi actor/properti/pack, serta hasil spawn/move/clear;
- hasil visual: benar / invisible / tekstur hilang / warna atau pose salah / gagal spawn, beserta screenshot yang tidak menampilkan alamat server, UUID, nama pemain, atau credential;
- apakah carrier hilang pada Bedrock **dan** Java setelah clear, reconnect, dan world change;
- jika ada exception, stack trace yang sudah disensor.

Jika log atau screenshot dipakai untuk verifikasi, redaksikan alamat server, token, UUID pemain, credential, dan konfigurasi rahasia terlebih dahulu. Saya tidak akan menandai runtime/visual lulus tanpa hasil uji yang benar-benar dapat saya verifikasi.
