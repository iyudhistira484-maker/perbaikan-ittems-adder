# Saya bikin 2 kandidat perbaikan. Tes A dulu, 3 menit.

Kamu benar. Saya cek ulang ZIP yang saya kirim dan nemu **cacat nyata**:

```
iadeco/resourcepack/iadeco/...            <- layout LAMA
furnituresplusfree/resourcepack/assets/... <- layout BARU
```

Dua namespace di pack yang **sama**, dua layout **berbeda**. Itu janggal,
dan itu tersangka utama saya sekarang.

Sebelumnya saya salah arah dua kali: mengejar shader, lalu mengejar
override `assets/minecraft/items/`. Dengan bytecode saya **tidak bisa**
membuktikan layout mana yang benar — IA tidak mencetak pesan error untuk
kasus ini.

Jadi saya berhenti menebak. Dua kandidat, kamu yang memutuskan dengan
mata sendiri.

---

## TES A — iadeco dipindah ke layout `assets/`

```
PLUGINS-TEST-A-assets.zip
293.694 byte   MD5 d780751d281eea54949a085c6a5241da
https://drive.google.com/uc?export=download&id=17WnRDhlOgKOYKJrNKzchXjg6ifYiexAg
```

Isinya **persis** ZIP v2 yang kamu punya sekarang — 91 furniture, isi
identik — **hanya satu hal yang berubah**:

```
sebelum:  iadeco/resourcepack/iadeco/models/...
sesudah:  iadeco/resourcepack/assets/iadeco/models/...
```

65 model + 22 tekstur, tidak ada yang hilang (sudah saya hitung).

---

## TES B — kalau A gagal

```
PLUGINS-TEST-B-nosit.zip
293.528 byte   MD5 69cf8a2d40f5a79809481a0369cfbc81
https://drive.google.com/uc?export=download&id=1a4W4DbZwK4LhrUrejdYA10DfyWYHtDb
```

TES A **plus** `furniture_sit` dihapus dari 8 file konfigurasi.

Alasannya: `furniture_sit` memanggil `adjust_legacy_model: armor_stand`,
dan itu bisa membuat item tampil sebagai entitas, bukan sebagai item.
Ini dugaan kedua saya — tapi jangan dipakai dulu.

---

## Langkah

```
1. Matikan server
2. File Manager -> plugins/ItemsAdder/contents/
3. Hapus SEMUA folder di dalam contents/
4. Upload PLUGINS-TEST-A-assets.zip ke plugins/ItemsAdder/
5. Klik kanan -> Unarchive
6. Start server, tunggu Done
7. /iazip
8. Join
```

Lalu **satu** tes ini:

```
/iagive Namamu iadeco:simple_chair 1
```

Taruh di lantai.

| hasil | artinya | langkah kamu |
|---|---|---|
| **kursi muncul** | layout `assets/` = jawabannya | selesai, versi final saya kirim |
| **masih kertas/hoe** | bukan layout | ganti ke TES B, ulangi 3–8 |
| **masih kertas, B juga gagal** | akar masalah lain | kirim log `/iazip` |

---

## Yang saya butuh dari kamu (kalau dua-duanya gagal)

Satu hal saja, dan ini **bukan** kesimpulan — log mentah:

```
/iazip
```

lalu salin **semua** barisnya. Dari log itu saya bisa lihat apakah IA:

- mendaftarkan item furniture (`Registered ... items`)
- menyuntik model (`[MODEL][INJECTOR]`)
- atau **menolak** dengan pesan yang selama ini terlewat

Selama ini saya hanya punya keluhanmu, bukan output IA-nya. Itu sebabnya
saya menebak terus.

---

## Jujur soal track record saya di sini

Empat kali saya bilang "ini dia", empat kali salah:

```
1. "bundle stale"            -> salah
2. "shader rendertype_leash" -> salah (betul-betul rusak, tapi bukan ini)
3. "pack kebesaran"          -> betul soal berat, tapi tidak memperbaiki ikon
4. "override items/ hilang"  -> belum terbukti
```

Yang sekarang saya kirim bukan klaim "ini pasti benar". Ini **dua kandidat
yang bisa kamu bedakan dalam 3 menit**. Kalau A benar, selesai. Kalau A
salah dan B benar, selesai. Kalau dua-duanya salah, log akan menunjukkan
jalannya — dan saya berhenti menebak.
