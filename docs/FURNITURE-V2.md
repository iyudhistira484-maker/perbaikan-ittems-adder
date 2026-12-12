# Furniture Bedrock — versi 2 (perbaikan bug)

Ditulis 2026-12-12 setelah pertanyaan **"itu udah full nampil?"**

Jawaban jujur: **belum terbukti.** Dan pertanyaan itu membuat saya memeriksa
ulang, dan menemukan **bug fatal** di versi pertama. Berikut apa yang berubah.

---

## Bug di versi pertama

Versi 1 menyembunyikan 9 bone badan lewat `part_visibility`, termasuk `head`.
Terlihat logis — `head` itu bagian dari wujud kayu.

**Tapi itu salah.** Saya hitung ulang distribusi slot dari 72 model
`deliverables/furniturelib/models/`:

| slot | jumlah item |
|---|---|
| **HEAD** | **2.293** |
| MAINHAND | 138 |
| kosong | 39 |

**94% item furniture ada di slot HEAD**, bukan MAINHAND. Di Bedrock, item
slot HEAD digambar oleh bone `head`. Jadi versi 1 akan menyembunyikan
bone yang menggambar hampir semua furniture — hasilnya bukan "furniture
tampil", tapi **furniture hilang**.

Dokumen analisis lama saya menulis "HEAD 1217 / MAINHAND 1244". Itu **salah
hitung**: saya menghitung kemunculan nama slot di dalam byte NBT, termasuk
slot kosong bernilai `NONE`. Setelah dihitung per entitas dan dicek apakah
benar-benar berisi `minecraft:*`, hasilnya 2.293 : 138.

---

## Versi 2 — pendekatan berbeda

Alih-alih mematikan bone (yang menghilangkan tempat menempelnya item),
versi 2 membuat **geometri kembar tanpa cube**:

```json
"minecraft:geometry": [
  { "description": {"identifier": "geometry.armor_stand"},           // vanilla, utuh
    "bones": [ ...11 bone, 11 cube... ] },
  { "description": {"identifier": "geometry.armor_stand_furniture"}, // baru
    "bones": [ ...11 bone SAMA, 0 cube... ] }
]
```

**Kuncinya:** bone dan `pivot` **identik** dengan vanilla (sudah diverifikasi
sama persis), hanya `cubes` yang dikosongkan. Item tidak menempel ke cube —
ia menempel ke **bone**. Bone tetap ada → item tetap tergambar di posisi yang
sama → wujud kayu hilang karena tidak ada cube.

Render controller memilih geometri menurut tanda tangan furniture:

```json
"geometry": "q.is_angry && q.is_admiring && !q.is_baby ? Geometry.furniture : Geometry.default",
"part_visibility": [{"*": "!q.is_invisible"}]
```

| armor stand | `is_angry` | `is_admiring` | `is_baby` | geometri |
|---|---|---|---|---|
| furniture (`HasArms=0`, `BasePlate=0`) | true | true | false | **kosong** |
| player (`HasArms=1`) | false | – | – | **normal** |
| kecil (`Small=1`) | – | – | true | **normal** |

`{"*": "!query.is_invisible"}` diambil **persis** dari vanilla
`creaking.render_controllers.json` — jadi invisibility asli tetap dihormati.

---

## Status jujur "sudah full nampil?"

**Belum saya ketahui.** Saya tidak bisa menjalankan Bedrock di sini. Yang
sudah pasti:

| | status |
|---|---|
| 401 panel GUI (r20) | sudah, terverifikasi struktural |
| glyph, ikon, prefix | sudah |
| furniture versi 2 | **sudah dibuat, belum diuji klien** |

Tiga asumsi yang belum teruji:

| Asumsi | Kalau salah |
|---|---|
| Molang `&&`/`!`/`q.is_angry` valid di `geometry` render controller | controller gagal dimuat → tampil default |
| Item menempel ke bone, bukan ke cube | item ikut hilang |
| Geyser mengirim `ANGRY`/`ADMIRING` untuk furniture | geometri kosong tidak terpilih |

Yang **sudah** terbukti dari sumber, bukan tebakan:

- ✅ Geyser **tidak** melewati armor stand `Marker:1b`
  (`ArmorStandEntity.setArmorStandFlags()` hanya set bounding box)
- ✅ Geyser **mengirim** `ANGRY = HasArms`, `ADMIRING = HasNoBasePlate`,
  `BABY = isSmall` — dengan komentar bahwa ini **untuk dibaca resource pack**
- ✅ `!query.is_invisible` dipakai vanilla (`creaking.render_controllers.json`)
- ✅ Bone armor stand punya `pivot` dan `parent` yang bisa dipertahankan

---

## Cara menguji, dan cara membaca hasilnya

Pasang `Furniture-ArmorStand-Fix.mcpack`, aktifkan, masuk, lihat furniture.

| yang terlihat | artinya |
|---|---|
| furniture tampil, tanpa wujud kayu | ✅ berhasil |
| furniture **hilang** total | item ikut cube → perlu pendekatan lain |
| **masih ada wujud kayu** | flag `ANGRY`/`ADMIRING` tidak sampai |
| armor stand player hilang | salah sasaran, `is_angry` bukan penanda yang benar |

Empat hasil itu memisahkan penyebabnya dengan jelas. Kirim screenshot +
sebut furniture mana yang kamu lihat.

---

## Batas

| hal | ditangani? |
|---|---|
| wujud kayu armor stand | ✅ ya (jika asumsi benar) |
| posisi item persis seperti Java | ❌ tidak — transformasi MAINHAND Java ≠ bone Bedrock |
| furniture bisa diklik | ❌ tidak — hitbox tetap 0×0 |
| rotasi per bagian (head/arm) | ⚠️ dari flag Geyser, tidak kita ubah |

**Isi pack: 1586 byte, 3 berkas** —
`manifest.json`, `models/entity/armor_stand.geo.json`,
`render_controllers/armor_stand.render_controllers.json`
