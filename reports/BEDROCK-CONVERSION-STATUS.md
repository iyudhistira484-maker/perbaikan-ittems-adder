# Status konversi Bedrock — ItemsAdder TEST5 26.3

**Status per 2026-12-03: konversi penuh belum selesai.** Kandidat statis terbaru menggabungkan TEST5 base pack, **1.075 actor definitions**, dan **938 experimental attachable/icon/armor candidates**, dengan 15 ikon baru yang ditambahkan tanpa menghapus entri lama dari atlas. Sidecar Geyser terpisah merebind 892 row (877 prior attachables + 15 ikon generated) setelah pemeriksaan interval CMD; 46 prior candidates tetap di-hold. Pack, extension, dan sidecar belum diterima sebagai satu runtime. Extension dikompilasi terhadap source API terpin, bukan binary server. Build tidak mengubah server atau menjalankan client. Tidak ada bukti visual Bedrock atau penerimaan full conversion.

Catatan log historis dalam laporan lama menyebut probe versi terdahulu pernah ter-load dan pack terdaftar di server tes; itu bukan uji artifact carrier-probe 0.2.0 yang baru dibuat, bukan bukti ArmorStand spawn/move/cleanup, dan bukan penerimaan visual. Pada implementasi saat ini tidak ada Paper/Geyser live maupun client Bedrock yang dijalankan dari workspace. Gate tetap tertutup sampai hasil runtime terbaru bisa diverifikasi dari bukti yang disensor.

## Update terbaru: sidecar TEST5 dengan fallback native yang source-verified (2026-12-03)

Dibangun sidecar turunan terpisah, tanpa mengubah sidecar statis sebelumnya, pack, extension, atau server:

- `deliverables/ItemsAdder-TEST5-26.3-items_v2-static-assets-native-fallback-candidate.json` — **772.511 byte**, SHA-256 `1f052831715402914ec4c71e4a41a49540a639c8d04de58234e00876e604d5a3`.
- `reports/bedrock-test5-geyser-native-fallback-candidate.json` — **836.786 byte**, SHA-256 `aa64b9ca95af9b82a0afbe42c5fdef3417ae4dad199cf586e0001d54ecb12a53`.

CLI builder memang mengembalikan **exit status 2 setelah publish sukses**: status tersebut menandai candidate berhasil dibuat sementara release/runtime gate masih terbuka; build yang ditolak/error mengembalikan 1. Fresh-output rerun mengonfirmasi ukuran/hash mapping yang sama. Jadi status 2 bukan kegagalan build dan tidak berarti runtime lolos.

Sidecar baru adalah **replacement JSON penuh**, bukan delta dan belum dimuat. Ia memakai ulang static-assets `.mcpack`/extension yang sama; extension tidak memuat mapping JSON ini. Mapping berisi 2.347 row/30 carrier (2.335 legacy + 12 definition): 892 rebind yang sudah direview dari kandidat dasar, tiga row native `minecraft:golden_apple` dihapus, dan 1.455 row lain dipertahankan. `items.minecraft:golden_apple` dipertahankan sebagai array kosong; source `ItemMappingsReader_v2` hanya mengiterasi definisi di array tersebut. Reader Java v2 sumber-terpin kini telah dijalankan secara terisolasi terhadap sidecar ini; detail cakupan dan batasannya dicatat pada bagian uji Java reader di bawah.

Audit index-wide memeriksa **75** pending non-authored vanilla item/block contexts dan **178** pasangan unik `(Java item, CMD)`. Ketiga row golden apple hanya dihapus setelah seluruh graph `assets/minecraft/items/golden_apple.json`—semua threshold dan fallback—terbukti memilih model native golden apple; seluruh tiga row mapping item tersebut tidak menambah component dan dihapus bersama. Ini penting karena source Geyser menunjukkan legacy CustomModelData predicate adalah `value >= threshold` dan definisi threshold lebih tinggi diprioritaskan; menghapus satu row terisolasi bisa membuat row threshold lebih rendah tetap menangkap stack. **Hasil source-only: 1/75 context fully delegated, 74/75 tetap held; 175 pasangan mapping lain tidak dihapus.** Rekonsiliasi inventory kini teruji: 75 tersebut tepat terdiri dari 49 vanilla-reference contexts + 26 generated vanilla contexts pada equipment stage. Dari 74 yang held, 49 adalah vanilla-reference (44 leather trim + 3 bow-pulling + fishing-rod-cast + sea-lantern), sedangkan 25 generated mencakup 4 base leather armor, leather horse armor, potion tint, dan 19 model lain. Lima belas konteks tambahan (`_iainternal`: 7, `null_armor`: 4, `darkness_armor`: 4) adalah equipment-stage updates yang tidak masuk subset 75. Identifier/icon dan 15 row terkait ada di kandidat sidecar statis, tetapi sidecar belum dimuat di Geyser live dan GUI/component/dye behavior belum diterima secara visual.

**Audit lengkap per Java carrier dan seluruh source-linked mapping row:** [`bedrock-test5-native-fallback-hold-audit.md`](bedrock-test5-native-fallback-hold-audit.md) · [ledger JSON](bedrock-test5-native-fallback-hold-audit.json). Markdown 13.088 byte, SHA-256 `2c843a10c2ecee230782c24bc82adf3acd1eba23bd708ade7740346b8dd15734`; JSON 1.223.460 byte, SHA-256 `45c6c418e8283d75f9fc834d28c86b348254a2e30b9be6ff1d51cf3b98047081`. Seluruh 175 row hash-pinned diperiksa terhadap base mapping dan dipastikan tidak berubah di kedua sidecar candidate. Semua **26 held carriers** punya outcome non-native/unsupported di complete source graph dan legacy rows lain tanpa source-context; jadi **tidak ada omission tambahan yang dibenarkan dengan strategi whole-item/legacy saat ini**. Dari 175 row ledger, 12 row langsung memiliki `equippable`, 136 terkena hold komponen pada level carrier, dan 12 definition rows terpisah masih perlu review predicate/runtime. Ini hasil source-only; bukan klaim bahwa semua pilihan desain fallback telah diuji di runtime.

Uji source/index/mapping allowlist, ledger audit, parser subset, report dan artifact: **33/33 tes terfokus lulus** pada lima suite. Reproduksi dengan:

```sh
python -m unittest tests.test_bedrock_vanilla_delegation tests.test_build_bedrock_test5_vanilla_fallback_candidate tests.test_validate_geyser_v2_mapping_candidate tests.test_bedrock_test5_native_fallback_candidate_artifact tests.test_audit_bedrock_test5_native_fallback_holds -v
```

Audit statis ini sendiri bukan Java reader execution; uji `ItemMappingsReader_v2` yang dijalankan terpisah dijelaskan pada bagian berikut. Hasil itu juga bukan live mapping load, bukan Paper/ItemsAdder integration, dan bukan Bedrock visual acceptance. Gate `full_conversion_complete` tetap `false`; jangan menyebut pekerjaan tinggal tes.

## Uji Java Geyser v2 reader dan source-probe konflik registry (2026-12-03)

Runner `tools/test_geyser_v2_java_reader.py` menjalankan entrypoint Java `org.geysermc.geyser.registry.mappings.versions.item.ItemMappingsReader_v2.read` pada sidecar pengganti penuh. Receipt: [`bedrock-test5-geyser-v2-java-reader.json`](bedrock-test5-geyser-v2-java-reader.json). Candidate berukuran **772.511 byte**, SHA-256 `1f052831715402914ec4c71e4a41a49540a639c8d04de58234e00876e604d5a3`.

Source core Geyser commit `dad26db885a0a5ef53f244a4e1b635b5f275d7a2` diambil hanya dari archive terpin SHA-256 `b3ed8697b8ea01f42ddd80f57635b0336674146bd193d7631b03da8d42e29290`; API source bundle terpin juga dikompilasi offline. Reader memakai source aktual `ItemMappingsReader_v2`, `ItemDefinitionReaders`, legacy/single-definition readers, predicate readers, `DataComponentReader`, dan `EquippableReader`.

**Hasil reader:** 30 carrier, **2.347/2.347** definition callback berhasil, **0** error reader; 2.335 legacy + 12 definition, 2.347 range-dispatch + 12 trim-material predicates, serta 33 equippable components (head 9, chest 8, legs 8, feet 8). Array `minecraft:golden_apple` kosong diterima tanpa callback. Harness membandingkan identifier/model/icon/options, threshold/index, trim material, dan slot parse terhadap setiap input row.

**Hasil konflik dan pemilihan mapping:** source method `validateVanillaOverride`/`checkPredicate` yang diekstrak dan dikompilasi menerima semua **12/12** definition kandidat di empat carrier. Tes negatif menangkap duplicate Bedrock ID, predicate identik, serta dua definition tanpa predicate; key carrier berbeda dinilai independen. Validator tersebut **tidak** menolak semua overlap rentang: threshold berbeda diterima. Predicate CMD bersifat inclusive lower bound (`value >= threshold`), sehingga pada CMD ≥ 10001 ketiga predicate 2008/10000/10001 sama-sama true. Source `ItemRegistryPopulator.CustomItemDefinitionComparator` mengurutkan threshold range sejenis yang lebih tinggi lebih dahulu.

Selain menguji comparator, probe kini mengekstrak dan menjalankan **seluruh body dan control flow** `CustomItemTranslator.getCustomItem` dari source terpin. Pada empat carrier, hasilnya benar untuk 28 pemilihan (7 nilai CMD per carrier) dan 4 no-match trim non-quartz: `2008 ≤ CMD < 10000` memilih suffix 2008; `10000 ≤ CMD < 10001` memilih 10000; `CMD ≥ 10001` memilih 10001; di bawah 2008 atau trim lain tidak memilih kandidat ini. Ada tambahan 4 uji fallback vanilla-model dan 4 early-return path; fallback v1 tersebut **sintetis** (flag dipaksa untuk menguji cabang), bukan klaim bahwa kandidat v2 memakai mapping v1. Total: **40 pemanggilan** body translator yang diekstrak. Jadi overlap tetap ada pada predicate truth-set, tetapi urutan/first-match memilih tier yang dituju untuk konfigurasi ini.

Receipt JSON terbaru berukuran **15.381 byte**, SHA-256 `538df14d2f280de0b86e09021ac0dffd49920bd69db983fd16b72a0b57550008`. Runner/receipt `tests.test_geyser_v2_java_reader` (4), extractor `tests.test_registry_conflict_method_extractor` (3), dan lima suite kandidat/audit terkait (33) lulus **40/40**; `py_compile` dan `git diff --check` juga lulus.

**Batas uji:** body translator yang lengkap itu dikompilasi dengan tipe/session/component dan predicate-context seam; ini bukan pemanggilan method dari class Geyser yang telah dibootstrap. `GeyserItemPredicateContext.create`, `CustomItemRegistryPopulator.populate`, `ItemRegistryPopulator.populate`, konstruksi live `SortedSetMultimap`, dan bootstrap core tidak dijalankan. Multimap, logger, lifecycle `BuiltInMappings`, `GeyserMappingItem`, API definition view, serta wrapper mapping memakai test doubles; fastutil map diganti `java.util.Map` dengan equality/hash semantics yang sesuai untuk predicate records. Reader juga memakai `GeyserApi` provider dan component-dispatch fixture. Ini **bukan** binary Geyser terpasang, live mapping load, Paper/ItemsAdder, negosiasi resource pack, atau visual Bedrock acceptance.

Reproduksi menggunakan output receipt baru agar runner yang menolak overwrite tidak menimpa artefak yang ada:

```sh
tmpdir=$(mktemp -d)
.venv/bin/python tools/test_geyser_v2_java_reader.py --report-output "$tmpdir/geyser-v2-registry.json"
```

Gate `mapping_live_loaded`, `custom_item_registry_population_live`, `paper_or_itemsadder_started`, `visual_acceptance`, dan `full_conversion_complete` tetap `false`.

## Audit input yang bisa diakses melalui Google Drive (2026-12-03)

Saya mencari nama file ItemsAdder/ModelEngine/Geyser/TEST5, artefak bertipe JAR, serta teks `R406ModelEngineProducer` dan kata `source`, `host`, `integration`, `Paper`. Hasil yang muncul langsung tidak berisi source/callsite host ItemsAdder atau JAR plugin ItemsAdder. Hasil `application/java-archive` berisi 13 JAR; dua JAR bernama ItemsAdder adalah probe Geyser TEST5, bukan plugin host. JAR probe 60.270 byte yang saya unduh sementara hash-nya `9b89780816028c30a27c22e2d74d622f418d10b65149c987e4fa05c30b592ab1`, sama dengan deliverable probe lama di workspace dan hanya memuat extension probe. Pencarian `ModelEngine` dan `R406ModelEngineProducer` masing-masing tidak menghasilkan file. `fullText` query untuk `ia-port-test5-probe` juga menghasilkan nol file; `actor-display-probe` hanya menemukan pack, bukan log penerimaan carrier. Jadi tidak ada bukti staging baru yang ditemukan di Drive.

Saya juga mengunduh dan memeriksa inventory dua arsip kecil yang relevan: `CipiSMP-Server-Pack.zip` (89.321 byte; 53 entri) dan `CipiSMP-Ranks-ItemsAdder.zip` (317.354 byte; 30 entri). Isinya config/asset PNG, TAB/LuckPerms exports, dan pack Geyser—bukan source Java atau JAR host. Pack probe `ItemsAdder-TEST5-26.3-actor-display-probe.mcpack` dari Drive hash-nya sama dengan deliverable lokal (`d9202ad134fa7e7fdd875e34b70ce9ea35b7ca6b2d119a79af14ec458e607c59`).

Drive juga menampilkan beberapa archive backup/server berukuran lebih dari 100 MB. Saya tidak mengunduhnya: connector membatasi download langsung ke 100 MB, dan mengunduh backup multi-gigabyte tidak dibenarkan hanya untuk mengira-ngira keberadaan JAR di dalamnya. Karena itu kesimpulan yang tepat adalah *tidak ada host source/JAR yang ditemukan pada file Drive yang dapat dicari langsung, dan arsip kecil yang diperiksa hanya berisi config/asset*—bukan klaim bahwa isi semua backup sudah diperiksa. Tidak ada instalasi server atau penerimaan runtime yang dilakukan.

Beberapa error lain di startup tetap terpisah dari probe: `worldedit-mod-7.2.15.jar` bukan plugin Paper; ProtocolLib 5.4.0 gagal diproses oleh ASM Paper dengan `Unsupported class file major version 68` pada koneksi Geyser; URL external-host ItemsAdder mengembalikan `text/html`, bukan ZIP; dan warning path panjang merujuk pack produksi ItemsAdder. Error ProtocolLib dapat mengganggu koneksi/fitur terpisah, sedangkan log yang ada tetap menunjukkan extension probe berhasil dimuat.

## Audit lokal lanjutan: carrier probe 0.2.1 (2026-12-03)

Audit source menemukan bug wiring pada probe 0.2.0: `Test5ProbeExtension.onServerSpawnEntity` hanya memanggil `R406GeyserBridge.onSpawn(event)` setelah ada command fallback `probe` yang sudah di-arm. Carrier factory baru mendeklarasikan route sebelum spawn dan tidak meng-arm fallback tersebut, sehingga `/carrier` dapat membuat ArmorStand Bukkit tetapi tidak meminta Geyser mengganti definition-nya dengan actor TEST5. Kandidat 0.2.0 **superseded dan jangan dipakai untuk acceptance carrier**.

Versi 0.2.1 sekarang memanggil `bridge.onSpawn(event)` untuk setiap ArmorStand spawn sebelum fallback `probe`; route hanya diterima jika koneksi, Java entity ID, UUID, Java type, dan default definition cocok dengan deklarasi pre-spawn yang tepat. Fallback command lama tetap ada. `extension.yml`, JAR manifest, report dan contract metadata kini konsisten di versi 0.2.1. Ini memperbaiki wiring source, bukan bukti bahwa live Geyser memanggil event/consumer dengan urutan yang diharapkan.

Build source-only baru berhasil menghasilkan:

- `deliverables/ItemsAdder-TEST5-26.3-carrier-display-probe-v0.2.1.mcpack` — **4.301 byte**, 7 entri, SHA-256 `826e7aaeb6e036374e29fd94a243ad63cc11479f36c8a4b3ae576a091f890a3f`.
- `deliverables/ItemsAdder-TEST5-26.3-carrier-probe-v0.2.1-geyser-probe-extension.jar` — **231.983 byte**, 69 class proyek Java 17, SHA-256 `42152b1808a34558a4f662ca930c78b2d51dd7fc2fdae54abe679a3c4897ed85`.
- `reports/bedrock-test5-geyser-carrier-probe-build-v0.2.1.json` — hash, gates, source inventory, dan test receipts.

JAR dikompilasi terhadap 277 source file / 404 reference class API Geyser terpin dan Spigot API compile-only; tidak memuat class Bukkit/Geyser/ModelEngine/JOML. ZIP/CRC dan metadata versi diverifikasi. Support build mengulangi fake/source tests: Geyser route/property **7/321**, observer event ModelEngine **6/44**, snapshot transport **7/28**, Bukkit factory contract **8/36**, subscriptions **3/24**; seluruhnya **31 kasus / 453 checks**, bukan server/client test. Run Python terpilih sesudah perubahan: **49 tes lulus / 46,262 detik** pada `test_build_bedrock_probe_extension`, `test_bedrock_r406_geyser`, dan `test_bedrock_r406_producer`, termasuk kontrak urutan spawn dispatcher. Full test discovery belum dijalankan pada saat build v0.2.1 dibuat; percobaan lanjutan dan hasil batch dicatat di bagian triage. Builder exit `2` disengaja karena release gate tetap tertutup.

Audit repository tidak menemukan source host ItemsAdder: `ItemsAdder/` berisi content/config, dan pencarian Java/Kotlin/build files tidak menemukan callsite selain helper internal di `R406ModelEngineProducer`. Karena itu, pemanggilan factory ItemsAdder aktual dan drain serial producer→transport tidak dapat disisipkan ke host dari file yang tersedia; helper internal tidak membuat wiring otomatis. Tidak ada Paper/Geyser binary terpasang atau client Bedrock yang dijalankan dari workspace.

Gate tetap false: full TEST5 parity/pack, ModelEngine live producer, factory ItemsAdder wired, Java `item_display` translator, installed Geyser/runtime/client, visual acceptance. 49 actor hold, 1.270 regular pending context dan 23 special occurrence tetap terbuka; fitur penuh items/armor/UI/effect/font/audio juga belum selesai. Jangan klaim full conversion atau visual pass.

## Update producer, transport, dan lifecycle R4.0.6 (2026-12-03)

Kemajuan implementasi source-only menambah wiring eksplisit dan probe staging; belum mengubah status penerimaan runtime:

- `R406ModelEngineProducer.createActiveModel(...)` sekarang meneruskan renderer factory yang didekorasi ke overload publik `ModelEngineAPI.createActiveModel` yang benar-benar membuat `ActiveModel`. Ia hanya menangkap instance yang dibuat melalui helper/factory itu dengan renderer factory milik host; factory default/global dan jalur ItemsAdder yang tidak memanggil helper tetap tidak terintersep. Queue producer masih memerlukan drain serial host ke transport.
- `R406GeyserSnapshotTransport.openViewer(...)` menggunakan kembali token aktif untuk koneksi/world yang identik; reconnect atau pergantian world mengganti token dan menutup route lama. Disconnect berbasis identitas objek koneksi mencegah callback sesi lama menutup sesi baru. Carrier strategy adalah ArmorStand Bukkit yang memiliki translator Geyser—bukan translator `item_display`.
- Candidate 0.2.0 pada milestone ini mem-bootstrap actor/property/pack lifecycle, `R406GeyserSnapshotTransport`, factory ArmorStand, dan viewer join/disconnect/world-change. Audit source lanjutan kemudian menemukan dan memperbaiki dispatch spawn-route pada v0.2.1 (lihat bagian terbaru di atas). Perintah operator `carrier`, `move`, dan `clear-carrier` tetap mengirim frame sintetis, **bukan** renderer ModelEngine live.
- Receipt **48 tes Python** (`test_build_bedrock_probe_extension`, `test_bedrock_r406_geyser`, `test_bedrock_r406_producer`) adalah run source snapshot sebelum v0.2.1 dan bukan receipt runtime. Build v0.2.1 serta test terkini dirinci di bagian audit lokal terbaru. Semua compile/fake-host saja; belum ada Paper/Geyser live, carrier spawn, Bedrock client, atau visual acceptance.
- Saya belum menjalankan staging acceptance: sandbox ini tidak menyediakan endpoint Paper/Geyser atau client Bedrock yang bisa saya kendalikan. Ini status yang belum selesai pada pekerjaan saya, bukan penugasan langkah staging kepada pengguna. Gate tidak boleh dinyatakan lulus sebelum versi/hash binary, spawn-move-clear, reconnect/world-change cleanup, dan hasil visual benar-benar tervalidasi.

## Triage lokal hold actor, context, dan special renderer (2026-12-03)

Triage dihitung dengan join `reports/bedrock-attachable-index.json.gz` ke `reports/bedrock-equipment-index.json.gz` memakai context ID; actor holds dihitung terpisah dari `reports/bedrock-actor-index.json.gz`. Hash input: actor `3b94f1adcc2e51f2def5f4fedce74baf9fe6dadef8f6a591f423bab10d93073b`, attachable `ae112c73465a9fe1022e4898da5eecbbdc130b3f32dd795e81b532a31bea01b`, equipment `fc331812b5cc2479dcfd675765c66903306e3f8da9efa9ec987c461f307c0f56`.

- **49 whole-actor holds:** 47 `PENDING_SIGNED_CUBE_NATIVE_VALIDATION`, 2 `PENDING_OUTSIDE_SPRITE_SAMPLING`. Semua tetap tanpa native identifier dan tanpa file geometri/controller parsial. Witness flags pada 47 kasus signed-cube juga menandai shader/material work yang belum ada (7 di antaranya multi-texture/material); dua outside-sprite case juga multi-texture/material. Tidak ada bukti native yang membenarkan `abs(size)`, clamping UV, atau penghilangan mesh, jadi hold tidak dilonggarkan.
- **2.208 regular context:** 938 eksperimental (923 authored + 15 generated-icon; belum registered), **1.270 pending** = 1.195 `PENDING_CONTEXT_ADAPTER` + 75 `PENDING_NON_AUTHORED_CONTEXT` (49 vanilla-reference model + 26 generated-layer/GUI adapter).
- Alasan pending yang **saling tumpang-tindih:** runtime dye 1.131; signed cube 51; shade=false lighting 50; vanilla reference model 49; generated-layer extrusion/GUI 26; runtime potion 8; outside-sprite sampling 4. Tuple persis per context: dye saja 1.082; shade saja 50; vanilla reference 49; dye+signed cube 47; generated layer 26; potion 8; signed cube saja 4; outside+dye 2; outside saja 2 (jumlah 1.270).
- **23 special occurrences** semuanya `PENDING_SPECIAL_RENDERER`: 4 template-skull, 3 shield-blocking, 2 shield, dan 14 bagian player/profile. Ini bukan geometri authored statis yang aman untuk diganti dengan actor statis.

Re-audit ledger pada kelanjutan ini: `bedrock-attachable-index` mencatat 923 experimental / 1.285 pending sebelum tahap equipment; `bedrock-equipment-index` menambahkan 15 generated candidates dan merekonsiliasi hasil akhir ke 938 / 1.270. `bedrock-actor-index` tetap 1.075 terikat ke data TEST5 tetapi bukan runtime acceptance, 49 held; special ledger tetap 23. Angka cocok dengan status di atas.

Keputusan triage: **tidak ada hold yang dihapus atau status yang dipromosikan**. Default tint potion/dye bukan nilai runtime yang setara; fakta bahwa Geyser mengirim dyed color sebagai `customColor` tidak membuktikan akses warna itu pada Molang attachable. Shade=false belum mempunyai lighting adapter; signed cube/outside-UV perlu validasi native; vanilla/generated contexts butuh renderer/asset adapter; special leaves perlu renderer state/profile. Tidak ada Paper/Geyser live atau Bedrock client untuk menutup gap tersebut. Semua 49 + 1.270 + 23 tetap menjadi blocker terpisah, bukan satu inventaris yang dijumlahkan.

### Regression integrasi producer → FIFO → Geyser projector → carrier

Ditambahkan `tests/java/org/itemsadder/port/r406/geyser/R406ModelEngineToGeyserPipelineSelfTest.java` ke compile/run path offline `tools/bedrock_r406_geyser.py`. Dua kasus (13 checks) memakai interface/data-holder ModelEngine R4.0.6 dari owner JAR terpin dan host/carrier doubles: snapshot dari `rendererFactory` mengalir melalui `R406FrameQueue` dan `acceptBatch`, membuat serta memperbarui carrier dengan pose/anchor/yaw, menutup lease pada `End`, dan memastikan overflow FIFO mem-fault-kan transport serta menutup carrier. Ini membuktikan wiring internal fake-host path saja, bukan bootstrap ItemsAdder, Bukkit entity, spawn Geyser, atau client.

Verifikasi: **49 tes Python lulus dalam 47,870 s** (`test_build_bedrock_probe_extension`, `test_bedrock_r406_geyser`, `test_bedrock_r406_producer`) dan **143 tes lulus dalam 581,215 s** (`test_bedrock_actor_bindings`, `test_bedrock_attachables`, `test_bedrock_equipment`). Sesudah perubahan terakhir pada test source (penghapusan import tak terpakai) dan dokumentasi, suite Geyser final dijalankan ulang: **12/12 lulus dalam 35,092 s**, termasuk pipeline Java `cases=2`, `checks=13`, `server_or_client_started=false`. Full `unittest discover -s tests -v` sudah dicoba tetapi melewati batas 30 menit tool tanpa ringkasan akhir, jadi invocation itu sendiri tidak dihitung lulus. Run tersebut menemukan `cryptography` belum ada di `.venv`; dependensi hash-pinned dari `requirements-automation.txt` kini terpasang. Setelah itu, seluruh **39 file test** dijalankan dalam batch terpisah; test cases selesai tanpa assertion failures. Beberapa invocation batch awal punya kesalahan loader karena path package/nama file; suite yang terlewat dijalankan ulang dengan path/nama benar. Hasil khusus: Pterodactyl **36/36**, runtime qualifier **32/32**, actor/attachable/equipment **143**, dan producer/Geyser/probe **49** lulus; suite Geyser final juga diulang **12/12**. Audit ulang pack/JAR probe 0.2.1 mencocokkan byte count/hash ke build report, memeriksa seluruh ZIP CRC serta inventory; file tidak berubah. Probe tetap kandidat satu actor, dan perubahan tes/triage ini tidak membuka gate konversi.

### Ulangan regresi lanjutan (2026-12-03)

Sesudah audit Drive dan pembaruan runbook, saya jalankan ulang `tests.test_build_bedrock_probe_extension`, `tests.test_bedrock_r406_geyser`, dan `tests.test_bedrock_r406_producer`: **49/49 lulus dalam 48,236 detik**. Ini tetap source/build/fake-host coverage; test tidak memulai Paper, Geyser binary terpasang, atau client Bedrock dan tidak membuka gate runtime.

## Historical candidate Geyser carrier probe 0.2.0 (superseded; not for carrier acceptance)

Artifact v0.2.0 tetap disimpan sebagai riwayat build, tetapi source audit menemukan `onServerSpawnEntity` tidak meneruskan predeclared carrier route ke `R406GeyserBridge.onSpawn`. Jadi JAR ini tidak membuktikan custom actor routing untuk `/carrier`; gunakan hanya artifact v0.2.1 yang dicantumkan pada audit lokal terbaru di atas.

- `deliverables/ItemsAdder-TEST5-26.3-carrier-display-probe.mcpack` — 4.301 byte, 7 entri, SHA-256 `826e7aaeb6e036374e29fd94a243ad63cc11479f36c8a4b3ae576a091f890a3f`.
- `deliverables/ItemsAdder-TEST5-26.3-carrier-geyser-probe-extension.jar` — 231.881 byte, 69 class Java 17 milik proyek, SHA-256 `cb3c8ec4d10ae7d0bfa5b1c8dd94d10109f71bc566e3e1c6e8802bf4070c492b`. Compile terhadap 277 source files / 404 API reference classes dari pinned Geyser dan Spigot compile-only API; host/third-party class tidak dipaketkan.
- `reports/bedrock-test5-geyser-carrier-probe-build.json` — hash, inventory dan gate build. Exit code `2` sengaja mempertahankan gate full conversion tetap tertutup.

Extension v0.2.0 mendaftarkan actor + pack dan memiliki bootstrap join/disconnect/world-change serta transport/factory, tetapi event spawn untuk carrier factory belum diteruskan ke bridge; perintah `carrier`, `move`, `clear-carrier` karena itu belum dapat dianggap membuktikan actor route. Frame-nya pun sintetis, bukan ModelEngine live. Artifact ini **belum dipasang atau dijalankan** di server dan telah disupersede oleh 0.2.1. Langkah Paper/Geyser staging + client Bedrock dan screenshot tetap belum dilakukan.

## Input yang terverifikasi

- Sumber TEST5: `private-inputs/ItemsAdder-CLIENT-TEST5-26.3.zip`, 20.467.595 byte, SHA-256 `0465dd190079ea6d9547f7edd697ed06a5d7fa8c85cbc8e8416c8f66e9f68d81`.
- Salinan sumber lokal disimpan utuh; berkas ZIP sengaja dikecualikan dari Git melalui `.gitignore` karena merupakan input pengguna, bukan deliverable untuk dipublikasikan. Hash dan ukuran diverifikasi oleh builder sebelum digunakan.
- Pack TEST5 lokal yang sudah ada tetap tidak disentuh: `deliverables/ItemsAdder-TEST5-26.3.mcpack`, SHA-256 `ca4744ca392d43b0bb234e8c9dd11b22cf9f0b128131d3ab889156bdb92fcfe0`. Hash historis laporan lama `02be990210412bff0278ca6e9023f6b95ab7d543635788ab61a407b497b90e10` masih berbeda; isi/histori itu belum direkonsiliasi.

## Pemeriksaan kontrak mapping v2 Geyser — statis, bukan load runtime

Source Geyser commit `dad26db885a0a5ef53f244a4e1b635b5f275d7a2` menerima `format_version: 2` pada `items` dan menafsirkan `legacy` sebagai predicate custom-model-data lama. Reader v2 juga mendukung pasangan `range_dispatch.custom_model_data` + `match.trim_material` dan komponen `minecraft:equippable`; slot `head`, `chest`, `legs`, dan `feet` valid. Pemeriksaan lintas sumber dan laporan ber-hash ada di [`reports/bedrock-test5-geyser-v2-mapping-compatibility.json`](bedrock-test5-geyser-v2-mapping-compatibility.json), dengan validator terbatas di `tools/validate_geyser_v2_mapping_candidate.py`.

Validator memeriksa seluruh **2.350 row** (2.338 `legacy`, 12 `definition`) pada mapping dasar dan kandidat; seluruh identifier unik dan tidak ditemukan predicate duplikat di dalam file. Perbandingan sidecar memastikan **892 perubahan hanya mengganti identifier Bedrock**; 15 row icon kandidat juga mengganti `bedrock_options.icon`, sementara **1.458 row lain dan seluruh predicate, komponen, serta opsi lainnya tetap identik**. Hash kandidat tetap `018140e2be6460b5886f0d227d81eb348c6e8fdc4203b9c68316b74bf11435ce`. Laporan 5.968 byte, SHA-256 `f21f77539111136ecf7f86c95924b8908ddf4eaa79385db5d4b1fbfb789761ce`.

Hasil ini hanya *static reader-contract/schema check*: validator bukan parser Java Geyser, bukan registrasi mapping yang dijalankan, dan tidak memverifikasi Java server benar-benar mengirim component/CustomModelData tersebut. Source Geyser memindai seluruh `.json` secara rekursif di `custom_mappings`; `gameplay.enable-custom-content` harus `true`. Candidate mapping adalah **replacement penuh 2.350 row**, jadi jangan biarkan sidecar dasar dan kandidat sama-sama aktif/berada di folder itu. Extension static-assets tidak memuat mapping. Uji hanya di staging; mapping load, client Bedrock, visual, dan full conversion tetap belum diterima.

Run terfokus terkini: **90 tes lulus pada sembilan suite**, mencakup suite relevan actor/producer/runtime/probe/static candidate serta 8 tes validator baru. Full test discovery tetap belum selesai dan tidak diklaim lulus.

## Kandidat statis terbaru: TEST5 + actor + attachable/equipment resources

Builder `tools/build_bedrock_test5_static_candidate.py` merekonsiliasi atlas item dan mapping sebelum mempublikasikan kandidat baru. Tes menegaskan seluruh entri atlas lama tetap sama, konflik alias atlas ditolak, row sidecar lama dipertahankan kecuali identifier yang sengaja diganti (serta icon untuk 15 row generated), dan interval CMD yang tidak tepat ditolak. Builder selesai membuat kandidat internal dengan exit code **2** yang disengaja karena gate penerimaan penuh tetap tertutup.

1. `deliverables/ItemsAdder-TEST5-26.3-geyser-static-assets-candidate.mcpack` — **72.151.423 byte**, 22.511 entri, SHA-256 `2609f6086c94e98f0c4246703b1e6611be9362ae7e4c6cfff0a4e779d2d7bdc3`, manifest `[1,58,66]`. Berbasis pack TEST5 lokal terpin (11.334 entri); menambahkan 11.177 path baru. Selain manifest dan atlas yang menerima penambahan eksplisit, semua payload dasar diverifikasi byte-identik. Atlas `textures/item_texture.json` mempertahankan **2.381 entri lama** dan menambahkan tepat **15 icon key**.
2. `deliverables/ItemsAdder-TEST5-26.3-items_v2-static-assets-candidate.json` — **773.385 byte**, SHA-256 `018140e2be6460b5886f0d227d81eb348c6e8fdc4203b9c68316b74bf11435ce`. Ini sidecar terpisah **belum dipasang/dimuat**: jumlah carrier/row tetap 30/2.350, identifier unik. Dari 923 prior attachable candidates, tepat 877 row single-occurrence dengan interval legacy yang cocok direbind; 15 registration contracts generated ikut direbind ke 15 ikon atlas. Semua fields lain pada row legacy dipertahankan.
3. `deliverables/ItemsAdder-TEST5-26.3-geyser-static-assets-candidate-extension.jar` — **211.511 byte**, SHA-256 `9b39a8729b268fbd44b690f3af96c0c1fec1821200f3ab5303c87da45683e9c3`. Mengemas actor catalog dan explicit operator preview, mendaftarkan pack kandidat; extension **tidak** memuat sidecar mapping baru. Kompilasi memakai pinned Geyser source API, bukan binary Geyser terpasang.
4. `reports/bedrock-test5-geyser-static-assets-candidate.json` — laporan build/hash/gates, SHA-256 `1ee644e942ffbaac06621792b1b67f57f83cdf7b0b0eb8d4c15ce14f210a8b70`.

Kandidat masih belum full port: 49 source-held actors, 1.270 regular contexts, 23 special occurrences serta dye/GUI dan source-icon acceptances masih unresolved. Dari 923 prior attachables, 46 tidak direbind: 21 occurrence graph tidak direct/unsupported (termasuk satu identitas multi-occurrence), 23 mismatch batas interval upper CMD, dan 2 tanpa row legacy tepat. Mapping/extension pack belum diuji bersama di Geyser terpasang. Extension source dikompilasi terhadap 277 source files/404 reference classes dari Geyser commit `dad26db885a0a5ef53f244a4e1b635b5f275d7a2`; tidak ada Geyser core binary yang dipakai. Extension ID-nya sama dengan actor-only candidate terdahulu (`ia-port-test5-actors`), jadi jangan instal kedua JAR candidate itu sekaligus.

Empat tes reconciler dan lima tes pack-builder lulus; empat tes artifact candidate lulus termasuk hash, CRC, preserved base atlas/payloads, dan verifikasi bahwa hanya 892 row yang dimodifikasi. Total **82 focused tests pada delapan suite terkait** lulus, termasuk aktor, producer/API, runtime bridge, dan probe. Full test discovery belum dijalankan sampai selesai; tidak mengklaim full-suite pass. Kandidat memuat stage 1.075 actor + 938 attachable/equipment resources, bukan penerimaan resource import/visual.

## Candidate actor-only terdahulu (bukan latest, tetap bukan full runtime port)

1. `deliverables/ItemsAdder-TEST5-26.3-geyser-actor-candidate.mcpack` — **54.845.727 byte**, 15.160 entri, SHA-256 `97a3fcffb47e20f3d6be1439af59bb1e70e0ecdb804b4a54229392478c266cc3`. Ini pack TEST5 lokal yang sudah ada ditambah **3.826 resource**, dengan versi manifest dinaikkan menjadi `[1,58,66]`. Seluruh 11.334 path/payload dasar selain manifest dipertahankan. Actor stage memiliki 1.075 entity/geometry/controller set dan 599 texture files; CRC ZIP dan JSON lolos inspeksi offline.
2. `deliverables/ItemsAdder-TEST5-26.3-geyser-actor-candidate-extension.jar` — **211.277 byte**, 57 class, SHA-256 `ff0d065fc5f107e7c68b7a3c4c4224dc3d15ab94b83b986ff26df40e308fa601`. Berisi 1.075 registrasi definisi custom entity dan command preview operator yang memakai temporary ArmorStand. JAR dikompilasi terhadap source API Geyser commit `dad26db885a0a5ef53f244a4e1b635b5f275d7a2`/API `2.11.0`, bukan binary Geyser terpasang; belum diinstal atau dijalankan.
3. `reports/bedrock-test5-geyser-actor-candidate.json` — build report, SHA-256 `ac5cb80df3b2629e8ed5e6f85d96005fd63680944974a28ebc7aad47b2b28439`. Gate full conversion, automatic ModelEngine bridge, item-display translator, dan visual acceptance semuanya eksplisit `false`.
4. Sidecar Geyser `deliverables/ItemsAdder-TEST5-26.3-items_v2.json` **tidak diubah dan tidak tertanam di `.mcpack`**. Validator kini menerima skemanya yang benar: 30 carrier, **2.350 mapping rows** (2.338 `legacy`, 12 `definition`), seluruh identifier Bedrock unik. Angka **2.381 item records** pada conversion report adalah hitungan artefak/skema lain; tidak dipakai sebagai row count sidecar.

Builder final berhasil berjalan ulang ke direktori verifikasi sementara dan membangun ulang pack/JAR dengan hash yang sama seperti deliverable. Extension compilation terhadap source API berhasil; 13 tes targeted kandidat lulus dan ZIP/JAR lulus pemeriksaan CRC/inventory. Builder mengembalikan exit code **2 dengan sengaja** karena gate port penuh masih tertutup—bukan berarti hasil build gagal. Tes ini tidak menjalankan binary Geyser, Paper, atau Bedrock client.

**Runbook kandidat actor (belum dijalankan; bukan penugasan kepada pengguna).** Log sebelumnya menunjukkan probe satu-actor lama pernah dimuat; tidak ada konfirmasi cleanup. Build tidak memasang atau mengubah server. Jika pekerjaan ini nanti dijalankan oleh lingkungan otomasi yang memang memiliki staging, jalurnya harus mengisolasi satu candidate, memverifikasi hash, mengecek registrasi extension/pack/1.075 definitions/16 properties, lalu menguji `list`/`probe`/`clear` dari client Bedrock dan memverifikasi cleanup. Satu probe sukses di sisi server tetap tidak membuktikan rendering; jangan gunakan production.

### Batasan yang menghalangi full conversion

- Candidate extension 0.2.1 memperbaiki dispatch route ArmorStand pre-spawn dan menyediakan preview test-only dengan frame sintetis; **belum diuji live**. Producer internal R4.0.6 sudah memiliki helper yang meneruskan factory terdekorasi ke `ModelEngineAPI.createActiveModel`; tidak ditemukan source host ItemsAdder yang dapat memanggil helper tersebut atau menguras queue ke transport. ModelEngine hanya tertangkap untuk jalur yang secara eksplisit memakai factory itu; default/global dan jalur plugin lain tidak terintersep.
- Pinned Geyser belum memiliki translator Java `item_display`/`block_display`/`marker`; actor definitions saja tidak membuat display Java diterjemahkan otomatis.
- **49 whole actors** masih held, **1.270 item/display contexts** masih pending; laporan stage lama juga mencatat 23 special occurrences. Belum ada keputusan pengecualian/adapter yang menutup seluruhnya.
- Items/armor/UI/effect/font/audio parity, animasi/timing, alpha/material/UV, dye/pose/inventory/worn/drop, lifecycle multi-viewer/performance, serta penerimaan resource pack penuh belum diverifikasi.
- **Tidak ada Bedrock 26.66 import/content log atau visual result** yang disediakan. Kesimpulan tetap *candidate built, full conversion incomplete, visual acceptance not tested*.

## Deliverable sebelumnya: probe satu actor, bukan port penuh

1. `deliverables/ItemsAdder-TEST5-26.3-actor-display-probe.mcpack` — 4.299 byte, SHA-256 `d9202ad134fa7e7fdd875e34b70ce9ea35b7ca6b2d119a79af14ec458e607c59`. Archive valid berisi **7 entri**: satu custom actor beserta geometri/controller, satu tekstur sumber, material dan animasi sample; bukan full TEST5 pack.
2. `deliverables/ItemsAdder-TEST5-26.3-geyser-probe-extension.jar` — 60.270 byte, SHA-256 `9b89780816028c30a27c22e2d74d622f418d10b65149c987e4fa05c30b592ab1`. Memuat descriptor bernama `ItemsAdder-TEST-Runtime-Probe`, 33 class proyek Java 17, dan 38 entri arsip; tidak membundel class API Geyser, Bukkit, ModelEngine, atau pihak ketiga.
3. `reports/bedrock-test5-geyser-probe-build.json` — inventaris, hash input/pack/JAR, sumber compile, self-test internal, serta gate yang masih tertutup.

Probe hanya memuat actor `modelengine:chest_aqua/button` (`ia_port:me4_8afbbeee9a77f19a312ba7e02617c744`) dengan transform identitas dan warna default. Command Bedrock extension meminta satu ArmorStand bertag unik; spawn ArmorStand tersebut menjadi carrier untuk menguji satu custom-entity route Geyser dan pengiriman pack. Hanya actor/tekstur itu yang dicoba—bukan semua rig, bukan instance ModelEngine hidup.

Build mengompilasi terhadap source API Geyser pin `dad26db885a0a5ef53f244a4e1b635b5f275d7a2` (source API 2.12.1-SNAPSHOT), bukan binary Geyser yang terpasang. Self-test support library melaporkan 7 kasus/321 checks untuk route/property dan 6 kasus/44 checks untuk observer event ModelEngine. Build berakhir exit code **2** dengan sengaja: probe berhasil dibuat, tetapi gate full-conversion tetap tertutup. Pack rebuild byte-identik dengan pack sebelumnya; JAR dibangun ulang dengan hash baru yang tercantum di atas. Builder test setelah perbaikan descriptor lulus 8/8, termasuk nama yang tidak valid dan rollback saat write parsial; targeted regression set 113 tes telah lulus pada pemeriksaan sebelumnya. Build report mencatat binary terpasang tidak dipakai saat proses build; log operator yang datang kemudian mengonfirmasi extension bootstrap dan pack terdaftar, tetapi bukan hasil command atau penerimaan client Bedrock.

## Runbook acceptance runtime (belum dijalankan; bukan permintaan kepada pengguna)

Bagian ini hanya prosedur reproduksi untuk lingkungan otomatisasi yang nantinya memiliki akses staging; bukan klaim bahwa tes ini sudah dilakukan dan bukan penugasan kepada pengguna. Log historis tentang probe yang pernah ditemukan/terdaftar tidak membuktikan spawn, cleanup, atau hasil visual. Sandbox sesi ini tidak memiliki server/client runner; karena itu langkah di bawah tetap pending, bukan sesuatu yang saya tandai selesai. Path berikut hanya dokumentasi lokasi file bila integrasi runtime tersedia:

```text
plugins/Geyser-Spigot/packs/ItemsAdder-TEST5-26.3-actor-display-probe.mcpack
plugins/Geyser-Spigot/extensions/ItemsAdder-TEST5-26.3-geyser-probe-extension.jar
```

Runbook historis untuk lingkungan staging yang memiliki client Bedrock: command `/ia-port-test5-probe probe` menguji route, lalu `/ia-port-test5-probe clear` menguji cleanup. Permission extension default-nya operator; summon/kill juga bergantung izin server Java. Event spawn API tidak mengungkap tag NBT, jadi runtime test harus mengisolasi probe dari ArmorStand lain dan menyiapkan jalur cleanup. Langkah ini **belum dijalankan** dalam sesi ini dan tidak diminta sebagai pekerjaan pengguna.

Acceptance carrier masih belum tervalidasi dalam sesi ini. Kriteria penutup gate (bukan permintaan agar pengguna menjalankan langkah ini) adalah: hasil `/ia-port-test5-probe probe` dan `clear`, log spawn/cleanup, hasil visual di client Bedrock, dan versi/hash binary Geyser serta versi Bedrock yang benar-benar diuji. Saya belum punya sarana di workspace untuk menjalankan server/client itu; tanpa hasil runtime saya tidak akan menandai penerimaan lulus.

## Gate konversi penuh yang tetap tertutup

- Producer runtime ModelEngine R4.0.6 dan projector/transport per-viewer sudah dikompilasi, tetapi belum dijalankan di Paper/Geyser. Extension probe 0.2.1 memberi bootstrap/lifecycle untuk carrier test sintetis dan dispatch spawn-route yang diperbaiki; belum menghubungkan frame ModelEngine live. Integrasi ItemsAdder tetap mengharuskan host memanggil helper pada creation factory yang dipakai dan menguras queue secara serial; tidak ada hook global/retroaktif. Add/Remove events internal hanya notifikasi pre-commit, bukan bukti model committed. Culling/timing native, full host bootstrap/producer drain, dan runtime acceptance masih terbuka.
- Tidak ada translator Java `item_display`/`block_display`/`marker`; ArmorStand pada probe adalah carrier yang diminta secara eksplisit, bukan konversi otomatis display ModelEngine.
- Combined candidate `.mcpack` sekarang tersedia, tetapi bukan full-conversion pack: item/armor/UI/effect/font/audio registration/runtime parity penuh masih belum dibangun atau diterima.
- Stage audit mempertahankan 1.075 definisi actor yang eligible dan 49 whole-actor holds; 1.270 regular pending contexts dan 23 special occurrences masih terbuka. Producer internal belum dihubungkan ke factory/instance ModelEngine live yang dipakai host.
- Scan geometri sebelumnya hanya mendapat 367/1.075 aktor dengan seluruh dimensi cube nonzero; 708 perlu kebijakan/validasi tambahan.
- Audit pack lokal baseline sebelum merge menemukan nol path actor pada prefix `textures/ia_port`, `models/entity/ia_port`, `entity/ia_port`, `materials`, dan `render_controllers/ia_port`. Candidate baru memang menambahkan actor stage itu, tetapi merge offline bukan bukti import, material, atau render runtime.
- Acceptance visual, material/alpha/light, jadwal texture global, performance, import penuh, serta server/client runtime masih belum dilakukan.

Empat aproksimasi audio sebelumnya disetujui dan tetap dilabeli **bukan audio asli**: Doombringer `ror` → `dragon_roar_1`; Surthar `dragon_arrow_hit` → `dragon_impact`; Sympathy `judgement_pierce` → `judgement_heaven_rage_pierce`; Warrior `judgement_smash1` → `judgement_smash2`.

## Rebuild lokal

Dengan ZIP sumber lokal yang hash-pinned serta toolchain/SDK/JAR R4.0.6 terpin:

```sh
.venv/bin/python tools/bedrock_r406_geyser.py prepare
.venv/bin/python tools/build_bedrock_probe_extension.py

out="$(mktemp -d)"
.venv/bin/python tools/build_bedrock_test5_static_candidate.py \
  --pack-output "$out/ItemsAdder-TEST5-26.3-geyser-static-assets-candidate.mcpack" \
  --extension-output "$out/ItemsAdder-TEST5-26.3-geyser-static-assets-candidate-extension.jar" \
  --mapping-output "$out/ItemsAdder-TEST5-26.3-items_v2-static-assets-candidate.json" \
  --report-output "$out/bedrock-test5-geyser-static-assets-candidate.json"
# Exit 2 is intentional when a candidate builds while full-conversion gates remain open.

# Derive a separate replacement sidecar from the reviewed static-assets candidate:
.venv/bin/python tools/build_bedrock_test5_vanilla_fallback_candidate.py \
  --mapping-output "$out/ItemsAdder-TEST5-26.3-items_v2-static-assets-native-fallback-candidate.json" \
  --report-output "$out/bedrock-test5-geyser-native-fallback-candidate.json"
# This does not rebuild/install the pack or extension; exit 2 still means runtime gates are closed.
```

Builders bersifat fresh-only dan menolak overwrite; gunakan jalur verifikasi baru seperti di atas. ZIP sumber sengaja gitignored agar tidak ikut commit/publikasi. Tidak ada langkah yang memasang file ke server atau memulai Minecraft.

## Audit terpisah: CipiSMP rank-font packs dari Drive (2026-12-03)

Audit diperbarui memakai `CipiSMP-Server-Pack.zip` sebagai deployment bundle yang berisi ItemsAdder dan pack Geyser, serta Java font JSON dari `CipiSMP-Vanilla-Server-Pack.zip`. Receipt lengkap: `reports/cipismp-rank-font-audit.json`. SHA-256 bundle server `e950bda1812eed8059bb81f23032b8294a3f1504c64eea21654c7cdf3f30073e`; mcpack yang tertanam di bundle `4bc04ca8c1fadb0e37003d488fd8425607499ab3266ae86fbf2bd430307e9eba`. Semua **30/30** member ItemsAdder pada ZIP terpisah `CipiSMP-Ranks-ItemsAdder.zip` byte-identik dengan member yang sama di deployment bundle.

- YAML mengikat **23 codepoint unik U+E700–U+E716**. `font/glyph_E7.png` pada mcpack embedded adalah atlas RGBA 2048×2048 (16×16 sel 128×128); semua 23 sel target terisi dan tidak ada sel tambahan occupied. Java `default.json` memetakan semua 23 codepoint ke PNG/provider yang sesuai; seluruh `height` cocok dengan `scale_ratio` dan `ascent` dengan `y_position`.
- **22/23** source PNG identik pixel setelah trim transparansi dan resize sederhana. Logo U+E715 punya resampling pixel berbeda, tetapi komposisi visualnya sama; ukuran atlas 92×46 hanya berbeda 1 px dari ukuran alpha yang diprediksi dari `scale_ratio: 48` (91×45). Jadi ini variasi rasterisasi, bukan bukti logo lain. Semua 23 sel cocok dengan dimensi source-scale dalam toleransi 1 px.
- Ada standalone `.mcpack` berukuran 25.276 byte di Drive dengan hash `ed86962e6bbdbcf547f9ff9921bc8636dc513cf1d4a12715f9740a958637b7e0` yang **berbeda** dari pack dalam deployment bundle: versi itu memiliki 10 sel occupied ekstra U+E717–U+E720 dan ukuran glyph logo 73×50, tidak cocok dengan skala sumber. Receipt pembanding ada di `reports/cipismp-rank-font-standalone-variant-audit.json`. Saya tidak mengganti pack embedded dengan varian standalone tersebut.
- **Untuk rank-font saja**, codepoint, Java provider, sel Bedrock, dan skala sekarang siap masuk ke tes runtime; belum diuji import Bedrock, delivery Geyser, font advance/baseline, atau rendering chat/nametag. Pack ini tetap terpisah dari TEST5 dan tidak menurunkan actor/context holds. Gate konversi TEST5 penuh tetap false.

Auditor `tools/audit_bedrock_rank_fonts.py` kini memeriksa Java provider, provenance mcpack embedded, serta ukuran source-scale. Regression sintetis: `tests.test_audit_bedrock_rank_fonts` **8/8 lulus**, termasuk ZIP bundle ber-prefix, Java mapping/metric, mismatch, missing cell, alpha, dan traversal. Hasil ini source-level saja, bukan client acceptance.
