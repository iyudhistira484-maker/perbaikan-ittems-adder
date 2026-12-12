LIFESTEAL + RPG (WEAPONS/SL) - STAGING MERGE (NO RUNTIME TEST)
Date: 2026-12-11
Branch/workspace: arena/ced528c7-perbaikan-ittems-adder (staging prep only)

STATUS / BATASAN (WAJIB DIBACA)
- STAGING ONLY. Belum dipasang ke server, belum runtime-tested. Jangan klaim sudah fix di server.
- Jangan ubah production. Jangan overwrite/replace texture pack lifesteal sumber.
- Target user: "1.21.11 bisa di atasnya" (Paper/Spigot 1.21.11+). Pack Java ini diset ke pack_format 75 (1.21.11) dengan min/max 75..99.
- Bedrock (Geyser) BELUM saya hasilkan sebagai .mcpack gabungan. Pack gabungan ini adalah JAVA resource pack. Untuk Bedrock, biasanya butuh generate ulang lewat plugin (ItemsAdder/Geyser/ModelEngine) di server setelah config terpasang; saya tidak bisa klaim Bedrock sudah OK tanpa test server.

REFERENSI INSTALL LIFESTEAL SETUP (dari user)
https://docs.nitrosetups.com/docs/setup-guides/premium-setups/lifesteal-setup

SUMBER (BUKTI / INVENTARIS)
- Lifesteal setup (dibongkar): 1.21.11-PremiumLifestealSetupV3.7.5-NitroSetups.zip
  Drive file (setup CL): 15lCOf7nQqFUFrcUmgtA5pbk84PQEtvnL (168091410 bytes)
- Texturepack lifesteal aktif (baseline, JANGAN DIUBAH): PremiumSetupTexturepack-1.21.4+.zip
  Drive file (setup CL): 17XXeAMXXfh1RnHVpGR0aR0Bg7uWAfXNV (2279558 bytes)
  SHA256: 4c0ea84d26bf815fd51dd6c54f6faecfb4c5055c2a367fd16239eb55345b8a47
  (identik byte-per-byte dengan copy di dalam setup lifesteal)
- Bahan RPG (config+ItemsAdder+MM+ML+ME) yang diupload user:
  archive-2026-12-11T073034Z.tar.gz (Drive setup CL: 1HYsXQoVeGiBFHDrh8IcxhcPwOPnIAb40, 63994837 bytes)
  Isi top-level: ItemsAdder/, ModelEngine/, MMOItems/, MythicMobs/, MythicLib/
- Jar plugin (setup CL): ItemsAdder-4.0.18 (1).jar, MMOItems-6.10.1.jar, ModelEngine-4.1.1.jar, MythicLib-dist-1.7.1-.jar, MythicMobs-5.13.0.jar

JAWABAN PERTANYAAN: "apakah ada material senjata SL kaya paper untuk slash yang sama dengan di PremiumSetupTexturepack-1.21.4+.zip?"
- YA untuk material: banyak item SL/slash (MythicMobs) memakai material PAPER (Id: paper) + Model (custom model data). Contoh SL/flamos: flamos_flame_slash_1..7 = PAPER CMD 8..14; flamos_hellfire_slash_1..7 = PAPER CMD 16..22; doombringer_axe_warrior_slash_1..7 = PAPER CMD 39..45 (juga arcane_slash, assassin_slash, dragon_slash, laceration_slash, shadow_slash, paladin_slash, wrath_slash, dll; total 104 item MM bernama mengandung "slash" memakai PAPER).
- TAPI untuk CMD yang sama dengan lifesteal paper.json: item slash SL tersebut TIDAK bentrok dengan range lifesteal. Lifesteal paper.json memakai CMD 2001-2022,3001-3010,3167-3168,3185-3186,3301-3306,3401-3404,3501-3506,3655-3659,4001-4003,4101-4114,5301-5303,5310-5312,5711-5715,5831-5833,5962-5964,5972-5980,6001-6019,8001-8019,11061-11070,12501-12516,12600-12601,12700-12701,13001-13007,13107,14101-14114,14120-14122,14201-14211,14301-14302,15101-15106,15121-15133,15201-15212,15251-15274,15301-15303,15401-15402,110007 (total 267 threshold). Slash SL berada di CMD rendah/berbeda (mis. 8-14,16-22,39-45,2117-2122,2702-2708,2899-2932,9930-9936,20335-20340,dst) -> TIDAK overlap dengan lifesteal.
- KONFLIK NYATA (PAPER CMD sama persis) ditemukan pada 9 item RPG (reaper, slice/evo, bukan bernama "slash" tapi efek slice): death_slice_evo_2..8 = PAPER CMD 3001..3007, soul_slice_evo_1..2 = PAPER CMD 3008..3009. Ini bentrok dengan lifesteal paper.json CMD 3001..3009 (keys/crates: vote/common/rare/epic/superior/coin/factories/money/rankup). Konflik ini SUDAH DIREMAP di sisi RPG (lihat bawah). Tidak ada perubahan pada texturepack lifesteal.

KONFLIK YANG DITEMUKAN (PAPER / PLAYER_HEAD)
1) PAPER CMD 3001-3009 (KONFLIK LANGSUNG, DIREMAP)
   - RPG (MM reaper_items.yml + IA avarice/configs/reaper/reaper.yml): death_slice_evo_2..8 + soul_slice_evo_1..2
   - Lifesteal paper.json: 3001 vote, 3002 common, 3003 rare, 3004 epic, 3005 superior, 3006 coin, 3007 factories, 3008 money, 3009 rankup
   - Dampak jika tidak diremap: item reaper slice akan tampil sebagai icon key/crate lifesteal (atau sebaliknya bentrok visual).
   - Fix (minimal, sisi RPG saja): 3001->30301, 3002->30302, 3003->30303, 3004->30304, 3005->30305, 3006->30306, 3007->30307, 3008->30308, 3009->30309.

2) PLAYER_HEAD CMD 1 (KONFLIK, DIMITIGASI DI PACK - TETAP BUTUH TEST RUNTIME)
   - RPG IA generated pack: player_head CMD 1 = custom/entities/player/head (IA internal player-entity model)
   - Lifesteal player_head.json: CMD 1 = special model player_head_1 (GUI/head display lifesteal)
   - Keputusan (sesuai constraint "jangan ubah texture pack lifesteal"): merged pack MEMPERTAHANKAN lifesteal CMD 1 (lifesteal tetap aman).
   - Mitigasi tambahan (pack-only): model IA custom/entities/player/head juga ditambahkan di CMD 10007 (dispatcher + old-override) agar model tersedia di CMD aman tanpa menimpa lifesteal.
   - Batasan: jika ItemsAdder/plugin menetapkan CMD 1 secara hardcode saat runtime, remap pack-only ini TIDAK cukup. Perlu test staging.

3) TIDAK ADA konflik CMD langsung lain pada material yang diperiksa (diamond_*/netherite_*/bow/fishing_rod/crossbow/wooden_hoe) antara IA generated overrides dan lifesteal dispatchers. (Tetap perlu runtime test.)

APA YANG DIKERJAKAN
A) Merged Java resource pack (1 zip): lifesteal-rpg-merged-resourcepack-java-1.21.11-staging.zip
   - Base: PremiumSetupTexturepack-1.21.4+ (lifesteal) - semua entry dispatcher lifesteal dipertahankan (diverifikasi: 16 dispatcher, semua PRESERVED).
   - Ditambah: asset/model/texture/namespace dari ItemsAdder output generated pack + ModelEngine resource pack (tanpa overwrite file lifesteal).
   - Font: digabung (lifesteal 951 providers + IA 84 providers unik = 1035; tidak ada overlap).
   - Dispatcher 1.21.4+ (items/*.json): untuk material yang lifesteal punya dispatcher, entry RPG ditambahkan (paper/bow/diamond tools/fishing_rod/netherite_axe/player_head). Lifesteal entries tetap urutan asli.
   - Paper remap konflik 3001-3009 diterapkan di dispatcher merged.
   - pack.mcmeta di-set ke pack_format 75, min_format [75,0], max_format [99,0] (target 1.21.11+).

B) Config patch overlay (hanya file berubah): config-patch-overlay-reaper-cmd-remap-staging.zip
   - MythicMobs/Items/reaper_items.yml (9 model_id remap)
   - ItemsAdder/contents/avarice/configs/reaper/reaper.yml (9 model_id remap)
   - Ini hanya patch; config RPG lain tetap pakai archive asli yang user upload.

FILE YANG DIUBAH (MINIMAL)
1. MythicMobs/Items/reaper_items.yml
   - death_slice_evo_2 Model 3001->30301
   - death_slice_evo_3 Model 3002->30302
   - death_slice_evo_4 Model 3003->30303
   - death_slice_evo_5 Model 3004->30304
   - death_slice_evo_6 Model 3005->30305
   - death_slice_evo_7 Model 3006->30306
   - death_slice_evo_8 Model 3007->30307
   - soul_slice_evo_1 Model 3008->30308
   - soul_slice_evo_2 Model 3009->30309
2. ItemsAdder/contents/avarice/configs/reaper/reaper.yml
   - death_slice_evo_2 model_id 3001->30301 (dst sama)
   - ... soul_slice_evo_2 model_id 3009->30309
3. merged resource pack (deliverable baru, bukan file lifesteal sumber): dispatcher paper.json + player_head.json + bow/diamond/fishing_rod/netherite_axe dispatchers merged; font merged; pack.mcmeta updated; old-override paper.json dedup+remap.

CARA PAKAI (STAGING / PTERODACTYL FILE MANAGER) - SARAN, BELUM DITEST
A. Backup dulu (wajib):
   - backup folder plugins/MythicMobs/Items, plugins/ItemsAdder/contents, dan resource pack/server pack yang aktif.
B. Install config RPG (dari archive user) ke server staging:
   - Extract archive-2026-12-11T073034Z.tar.gz (sumber user) sesuai struktur plugin (MythicMobs/, MythicLib/, MMOItems/, ItemsAdder/, ModelEngine/) ke folder plugins/ masing-masing.
   - Jangan timpa config server lifesteal yang tidak relevan tanpa cek.
C. Terapkan patch CMD remap (WAJIB, setelah langkah B):
   - Upload & extract config-patch-overlay-reaper-cmd-remap-staging.zip ke folder plugins/ (atau copy 2 file manual ke path yang sama) sehingga menimpa 2 file tujuan:
     - plugins/MythicMobs/Items/reaper_items.yml
     - plugins/ItemsAdder/contents/avarice/configs/reaper/reaper.yml
D. Resource pack Java (merged):
   - Gunakan lifesteal-rpg-merged-resourcepack-java-1.21.11-staging.zip sebagai resource pack gabungan (Java 1.21.11+).
   - CARA DISTRIBUSI tergantung setup server (ItemsAdder hosting/zip/ForcePack/etc). Saya TIDAK mengubah ForcePack/config server secara spekulatif.
   - Jangan replace pack lifesteal asli sebelum backup.
E. Restart/reload sesuai kebutuhan plugin (staging). Catat log.

BEDROCK (Geyser) - BELUM SIAP PAKAI OTOMATIS
- User minta "bisa dipake user bedrock". Secara teknis butuh pack Bedrock yang sesuai (atau generate oleh ItemsAdder/ME+Geyser di server).
- Deliverable ini hanya merged Java pack. Untuk Bedrock: setelah config terpasang di server staging, jalankan mekanisme generate pack bawaan plugin (mis. ItemsAdder/ModelEngine) lalu uji di client Bedrock. Saya tidak bisa menghasilkan/menjamin hasil Bedrock dari sandbox ini.

ROLLBACK
- Restore backup folder/file yang ditimpa (2 file patch + folder config yang dicopy).
- Restore resource pack lama (lifesteal pack asli) dan config distribusi pack sebelumnya.
- Restart/reload plugin.

CHECKLIST UJI STAGING (WAJIB)
1) Server start tanpa error YAML/ItemsAdder/MM/MythicLib/ModelEngine.
2) Java 1.21.11: resource pack ter-load (lifesteal GUI/icon tetap normal).
3) Cek lifesteal icon yang sensitif bentrok: paper CMD 3001-3009 (vote/common/rare/epic/superior/coin/factories/money/rankup) harus tetap icon lifesteal.
4) Cek item RPG reaper yang diremap: death_slice_evo_2..8, soul_slice_evo_1..2 tampil model RPG (bukan icon key/crate lifesteal).
5) Cek senjata SL/slash (sample): flamos flame_slash/hellfire_slash, doombringer_axe_warrior_slash, dragon_slash, arcane_slash, laceration_slash, shadow_slash, paladin_slash, wrath_slash - model tampil benar.
6) Cek senjata RPG lain (spot check semua class/weapon dari archive) - item muncul, texture/model benar.
7) Bedrock (jika dipakai): pastikan pack bedrock digenerate & didistribusi; cek item yang sama.
8) Catat log error/missing model/texture.

HAL YANG TIDAK SAYA UBAH / TIDAK DIBUKTIKAN
- Tidak ada perubahan ke texturepack lifesteal sumber.
- Tidak ada install ke server / tidak ada test runtime.
- Tidak mengubah ForcePack.
- Tidak memperbaiki semua potensi mismatch model-ID internal RPG di luar konflik yang terbukti dengan lifesteal pack (perlu test staging).
- player_head CMD 1 dipertahankan untuk lifesteal (mengorbankan IA player-entity head CMD 1 di pack gabungan ini) - perlu keputusan.
- Shader/ModelEngine compatibility untuk 1.21.11+ tidak divalidasi runtime.

SHA256
38c4d9cf9b0f2d4135f9787bac2f46b1b20a1fa2e4c958df4f1687c1fc02cf55  lifesteal-rpg-merged-resourcepack-java-1.21.11-staging-v2-playerheadfix.zip (v2: +player_head IA model at CMD 10007)
d0f2a859a7c3d3fb5d3f7a84f3557d19fbf4225e697a976fe37f255e46b6a22e  lifesteal-rpg-merged-resourcepack-java-1.21.11-staging.zip (v1, superseded)
9bcc09a0944e11b2bf2b35c9160434d8d9bc6d5ce80a8bde968494c950e415e7  config-patch-overlay-reaper-cmd-remap-staging.zip
122749ea37d6ee4c6528e8db94760bcb86358d0ace3c9a9d99e8d520e8b111d8  MythicMobs/Items/reaper_items.yml (patched)
32b7cd4cdf00154cbb115163eb3767d6954458f00c458d21650165539e03e94e  ItemsAdder/contents/avarice/configs/reaper/reaper.yml (patched)
4c0ea84d26bf815fd51dd6c54f6faecfb4c5055c2a367fd16239eb55345b8a47  PremiumSetupTexturepack-1.21.4+.zip (lifesteal baseline, unchanged)

CATATAN FILE
- lifesteal-rpg-merged-resourcepack-java-1.21.11-staging.zip = resource pack JAVA gabungan (lifesteal + RPG), staging.
- config-patch-overlay-reaper-cmd-remap-staging.zip = patch 2 file config (remap konflik 3001-3009).
- Archive RPG lengkap tetap pakai sumber user: archive-2026-12-11T073034Z.tar.gz (tidak diubah kecuali 2 file patch di atas).
