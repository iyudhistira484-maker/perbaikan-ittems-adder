# Profil recovery client Java 1.21.11

Profil ini khusus salinan **generated.zip** dari server lama yang diuji dengan client 1.21.11. **Bukan** upgrade plugin/server dan tidak mengganti keputusan migrasi server + client 26.3.

**Pemasangan:** pemilik melaporkan v2 bekerja pada tes lokal. [Folder terbaru di `main` sudah diperiksa](../../reports/ITEMSADDER-INSTALL-PREFLIGHT.md), tetapi **pemasangan otomatis kemudian dibatalkan pemilik**. Tidak perlu meneruskan setup Secrets. [`deployment/install-plan-82034e9.json`](deployment/install-plan-82034e9.json) adalah catatan historis dengan hash input yang dikunci, **bukan izin atau executor live**. Runtime terkonfirmasi Paper 1.20.1 + ItemsAdder 3.5.1. Target upgrade 26.3 mengikuti [persiapan manual terpisah](../../reports/CLIENT-26.3-READINESS.md); v2 ini tetap khusus client 1.21.11.

- **File terbaru:** [CLIENT-ARMORFIX 1.21.11 — empat set di badan, ikon tersedia tetap utuh](../../reports/CLIENT-ARMOR-FIX.md). Mencakup WEAPONFIX/ENVYFIX/world/atlas; 8 ikon Dracula/Starlight yang PNG-nya hilang tetap vanilla. Compiler shader lulus, uji Minecraft/GPU belum ada. [Build offline](../client-armor-repair/README.md).
- **Baseline senjata:** [CLIENT-WEAPONFIX 1.21.11 — Doombringer Ultimate dan Avarice Evolution](../../reports/CLIENT-WEAPON-FIX.md), sudah mencakup semua portal Envy/world/atlas fixes. Dua model/leaf diperbaiki; Evo2 yang modelnya hilang tetap hoe sesuai pilihan pemilik. Uji visual setelah patch belum ada.
- **Baseline portal:** [CLIENT-ENVYFIX 1.21.11 — pemulihan tujuh portal Evolution](../../reports/CLIENT-ENVY-PORTAL-FIX.md), mempertahankan semua world/atlas fixes v2. [Build ulang offline](../client-skill-repairs/README.md). Tidak mengubah model/PNG; tujuh leaf PAPER dikembalikan dari kertas vanilla ke portal asli. Uji visual setelah patch belum ada.
- **Baseline historis:** [CLIENT-OPTIMIZED v2 — satu ZIP lengkap](../../reports/CLIENT-OPTIMIZED-V2-1.21.11.md), sudah mencakup fallback dan WORLDFIX. Mengurangi pendaftaran atlas ganda tanpa mengubah PNG, model, UV, frame/timing animasi, item, font atau suara. [WORLDFIX v1](../../reports/CLIENT-WORLDFIX-1.21.11.md) tetap tersedia sebagai arsip rollback.
- Perbaikan konflik atlas yang dibuktikan log: [`fix_atlas_ownership_1_21_11.py`](../../tools/fix_atlas_ownership_1_21_11.py); checker [`audit_atlas_ownership_1_21_11.py`](../../tools/audit_atlas_ownership_1_21_11.py) memodelkan lookup item-first, quad blok dan atlas tunggal per leaf item. **V1/per-atlas checker lama belum cukup untuk validasi rendering.**
- Optimizer historis v1, wajib dilanjutkan patch v2: [`optimize_atlases_1_21_11.py`](../../tools/optimize_atlases_1_21_11.py); [referensi lengkap konsumen atlas](atlas-reference/README.md), terpisah dari referensi recovery/world fix terdahulu.
- Tool: [`tools/recover_client_1_21_11.py`](../../tools/recover_client_1_21_11.py)
- Audit: [`tools/audit_client_1_21_11.py`](../../tools/audit_client_1_21_11.py)
- File client: [`ItemsAdder-CLIENT-RECOVERY-1.21.11.zip`](../../deliverables/ItemsAdder-CLIENT-RECOVERY-1.21.11.zip)
- **Status, batasan, instalasi dan hash:** [laporan recovery](../../reports/CLIENT-RECOVERY-1.21.11.md)
- **Varian yang dipilih pemilik:** [CLIENT-FALLBACK](../../reports/CLIENT-FALLBACK-1.21.11.md), dari [`fallback_client_1_21_11.py`](../../tools/fallback_client_1_21_11.py). Mengalihkan hanya cabang model rusak ke vanilla dengan persetujuan eksplisit. Recovery dan referensi asli tidak ditimpa.

## Referensi offline yang dipin

[`sources.json`](sources.json) mencatat SHA-256 setiap file lokal dan Git blob SHA untuk file vanilla, beserta URL sumbernya. Hash body vanilla diperiksa terhadap tree commit yang sama, bukan mencampur aset dari rilis berbeda.

| Referensi | Pin |
|---|---|
| Minecraft resource format | **75.0** |
| [Vanilla assets 1.21.11](https://github.com/misode/mcmeta/tree/c5b876288e0df01b5cd5798434b066ab97eff88c/assets/minecraft) | `c5b876288e0df01b5cd5798434b066ab97eff88c` |
| [Version summary](https://github.com/misode/mcmeta/blob/c976eb3b2cfcb9f205171527dec46b266afa3ac9/version.json) | `c976eb3b2cfcb9f205171527dec46b266afa3ac9` |
| ZIP pemilik di `main` | commit `b45b22f842af273a1cfc1f1c075b1c988f3aa573`, blob `e0f46c3f3ed9d63862f5dfb79edf78e55e1b2679` |

`reference/` memuat:

- 30 definisi item material vanilla untuk fallback/state/trim/tint/special renderer.
- Atlas vanilla `items` dan `blocks` (referensi recovery historis; referensi 15 atlas lengkap ada di `atlas-reference/`).
- 58 file model vanilla: 57 body yang digunakan audit output, ditambah referensi shield. Body model dibaca untuk menelusuri parent/texture; keberadaan namanya di index saja tidak dihitung lolos.
- `version.json` dan index lengkap 14.883 path aset vanilla (`truncated: false`). Tidak memuat PNG vanilla.
- `legacy-override-fixture.json`: tabel JSON dan daftar 16 model `builtin/entity` yang diekstrak dari ZIP pemilik. Ini **bukan** data vanilla; asal dan SHA-256 input dicatat. Fixture tidak memuat seluruh artwork.

## Semantik yang dijaga

- CMD memakai float index 0, **last matching override wins**, bukan map yang menolak setiap ID duplikat atau mengurutkan ulang prioritas.
- Gaps tetap mengikuti semantik rentang legacy; tidak memindah ID item tanpa perubahan server.
- Bow mempertahankan `using_item` dan `use_duration × 0.05`; shield dan fishing mempertahankan kondisi state. Reset vanilla mengembalikan seluruh graph bawaan, bukan sekadar satu model polos.
- Dua reset sintetis yang membulat ke float32 item terakhir digeser ke float berikutnya. Dua ID item nyata yang bertabrakan tetap ditolak.
- Texture yang hanya tersedia lewat parent vanilla, alias atlas, dan palette-generated trims diperiksa. Palette 1.21.11 memakai `textures/trims/color_palettes/`, berbeda dari profile 26.3.
- Seluruh PNG/font/metadata animasi asli tetap sama. Empat PNG Flamos yang salah folder dialias memakai bytes yang sudah tersedia; gambar baru tidak dibuat.
- Konverter menolak input modern, filter/overlay yang belum dianalisis, predicate tak dikenal, renderer tak terpetakan, output yang sudah ada, serta ZIP ambigu/tidak aman. Ini bukan converter universal setiap pack.

## Hal yang tidak disertifikasi

Tes/audit recovery historis tidak menjalankan Minecraft, shader compiler/GPU, ItemsAdder, protocol bridge, hosting atau Pterodactyl. Modul armor terbaru menjalankan compiler GLSL terpisah, tetap bukan eksekusi Minecraft/GPU. Inventaris historis masih mempunyai aset hilang/slot invalid; audit recovery lama tetap mengembalikan exit code 1. Auditor ownership v2 secara khusus lolos aturan atlas/quad dengan peringatan particle yang tetap dilaporkan, bukan sertifikasi semua aset. Recovery historis belum memulihkan custom worn armor; penghubung terbatas untuk empat set kini ada pada ARMORFIX di atas. Ikon hilang, efek emissive/outline custom, shader emote dan penerimaan runtime tetap terbuka. Mengaktifkan ulang `iazip` dapat meregenerasi format/shader lama: **build dahulu, patch terakhir, host bytes hasil patch**.
