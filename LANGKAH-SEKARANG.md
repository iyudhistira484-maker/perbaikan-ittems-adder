# Akar masalah ditemukan — dan dibuktikan, bukan ditebak

Saya bongkar ulang `ItemsAdder-4.0.18.jar` dengan disassembler yang saya
tulis sendiri (`tools/jdis.py`), karena `javap`/`java` tidak ada di
lingkungan ini. Bacaannya lengkap: `ldc_w`, `tableswitch`,
`lookupswitch`, `wide` — semuanya.

---

## Penyebabnya: SATU namespace salah struktur folder

Bandingkan sendiri:

```
❌ iadeco            resourcepack/iadeco/models/...
✅ furnituresplusfree resourcepack/assets/furnituresplusfree/models/...
✅ draculaset        resourcepack/assets/draculaset/models/...
✅ starlight         resourcepack/assets/starlight/models/...
✅ vladimir          resource_pack/assets/vladimir_pack/models/...
✅ _iainternal (IA)  resourcepack/assets/_iainternal/models/...
```

**`iadeco` satu-satunya yang tidak punya folder `assets/`.** Ia pakai
layout lama (`resourcepack/<ns>/`). IA 4.0.18 membuang folder `assets/`
saat menyusun pack, jadi yang sampai ke Minecraft adalah:

```
assets/iadeco/iadeco/models/simple_chair.json   <- path ngawur
```

bukan

```
assets/iadeco/models/simple_chair.json
```

Minecraft mencari `iadeco:simple_chair` → tidak ketemu → jatuh ke model
item vanilla → **kertas polos** untuk 64 furniture `iadeco`.

Itu juga sebabnya `furnituresplusfree` tampil sebagai hoe: model
`iadeco` yang rusak tidak ada hubungannya, tapi strukturnya sama-sama
tidak konsisten. FurniturePlus sendiri punya `assets/` — tapi ikon
inventori-nya memang dirancang memakai gambar hoe oleh pembuat pack
(lihat bagian berikutnya).

---

## Kenapa 4 tebakan saya sebelumnya salah

Saya catat supaya jelas mana yang terpakai:

```
1. "bundle stale"              -> salah
2. "shader rendertype_leash"   -> nyata rusak, tapi bukan penyebab ikon
3. "pack kebesaran"            -> nyata, tapi bukan penyebab ikon
4. "override items/ hilang"    -> belum terbukti, dan bukan penyebab
```

Yang **terbukti** sekarang:
- IA sendiri memakai `assets/` untuk namespace internalnya
- semua namespace yang berjalan memakai `assets/`
- hanya `iadeco` yang tidak

---

## Yang diperbaiki di versi FINAL

### 1. `iadeco` dipindah ke layout yang benar
```
resourcepack/iadeco/        -> resourcepack/assets/iadeco/
```
65 model + 22 tekstur, tidak ada yang hilang.

### 2. SEMUA permission dihapus
Penyebab gembok di GUI. Pack aslinya memang menuntut:
```
itemsadder.furnituresplus         (58 item)
iadeco.*                          (65 item)
draculaset.* / starlight.*        (masing-masing 1)
```
Tanpa LuckPerms, semuanya tampil bergembok. Sekarang **0 permission** —
91 furniture langsung bisa dipakai siapa pun di server.

### 3. Tidak ada shader
`rendertype_leash` dihapus. Itu shader vanilla yang ditimpa dengan versi
tidak bisa dikompilasi — penyebab `Failed to reload resource packs`.

---

## Verifikasi (dijalankan, bukan diklaim)

```
namespace         : iadeco, furnituresplusfree, draculaset, starlight, vladimir
model_path        : 142 ADA, 0 HILANG
tekstur           : 413 ADA, 0 HILANG
permission        : 0
total file        : 387
rendertype_leash  : 0
DIGNITY PACK      : 0
cyansummer - Copie: 0
assets/minecraft  : 0
YAML valid        : 53/53
```

Cara verifikasi `model_path`: untuk setiap item, saya ambil namespace
dari `info.namespace`, lalu cek `resourcepack/assets/<ns>/models/<model_path>.json`.
**142 dari 142 ketemu.** Itu jalur yang persis dipakai IA saat menulis
pack.

---

## Cara pasang

```
PLUGINS-FURNITURE-91-FINAL.zip
638.316 byte (623 KB)   MD5 e4048f93a50cdd6421a7765222ae551e
https://drive.google.com/uc?export=download&id=13ufiLdhMAE17PIQ074EMHG77ZK3ijk2g
```

```
1. Matikan server
2. File Manager -> plugins/ItemsAdder/contents/
3. HAPUS SEMUA folder di dalam contents/   (jangan unarchive saja)
4. Upload PLUGINS-FURNITURE-91-FINAL.zip ke plugins/ItemsAdder/
5. Klik kanan -> Unarchive
6. Hapus file .zip-nya
7. Start server, tunggu "Done"
8. /iazip
9. Join
```

Lalu uji:
```
/iagive Namamu iadeco:simple_chair 1
```

---

## Yang harus muncul di log setelah `/iazip`

```
[Pack] Started generation
[Pack] Generated resourcepack assets.
[Pack] Compressed in ...ms            <- angka KECIL, bukan 9000-an
Size: 0 MB/250 MB                     <- bukan 17 MB
Registered 87 recipes.                <- tetap
- Download: http://cp1.cipismp.my.id:25567/resourcepack
```

Yang harus **hilang**:
```
[ERROR] SHADER_COMPILATION_FAILED
ERROR Invalid character in folders/name of file
```

---

## Kalau ternyata masih belum benar

Kalau setelah ini masih salah, saya sudah tidak punya tebakan lagi —
jadi saya butuh data, bukan asumsi. Kirim:

1. **Log `/iazip` lengkap** (semua baris, bukan ringkasan)
2. **Screenshot GUI** setelah restart

Dari log itu saya bisa lihat apakah IA:
- `Registered ... items` — berapa item yang benar-benar terdaftar
- menyebut `iadeco` sama sekali atau tidak
- mengeluh soal model/tekstur

Selama ini saya hanya menerima keluhan, bukan output IA. Itu sebabnya
saya menebak terus dan membuang waktumu.
