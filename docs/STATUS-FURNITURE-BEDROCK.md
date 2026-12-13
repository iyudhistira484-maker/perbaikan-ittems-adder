# Status Furniture di Bedrock

> ## ⚠️ KOREKSI 2026-12-13 — dokumen ini sudah TIDAK BERLAKU
>
> Seluruh analisis di bawah ini membahas **FurnitureLib**, yang membangun
> furniture dari `armor_stand`. Itu memang tidak bisa di Bedrock.
>
> Kita **sudah pindah ke CraftEngine**, yang memakai `item_display`.
> CraftEngine punya ekstensi Geyser resmi yang mendaftarkan entitas kustom
> Bedrock (`CustomEntityDefinition`) dan menangani seat.
>
> Bukti dari data kita: **80/80 furniture pakai `item_display`, 0 pakai
> `armor_stand`.**
>
> Jadi argumen `Invisible` / `SCALE` / "armor stand tak berbadan" di bawah
> **tidak berlaku lagi**.
>
> **Yang berlaku sekarang:** `docs/FURNITURE-BEDROCK-LANGKAH.md`
>
> Dokumen ini disimpan hanya sebagai catatan sejarah — kenapa jalur
> FurnitureLib gagal.

---

Dijawab 2026-12-12 untuk pertanyaan **"untuk furniture udah? untuk bedrock"**.
 untuk pertanyaan **"untuk furniture udah? untuk bedrock"**.

---

## Jawaban singkat

**Belum. Dan tidak bisa diselesaikan lewat resource pack.**

Furniture bukan sesuatu yang *"belum saya kerjakan"* — ia sesuatu yang
**tidak punya jalur** di sisi pack. Bukan karena saya kurang berusaha, tapi
karena Bedrock memang tidak menyediakan mekanismenya.

Apa yang **sudah** selesai di Bedrock: panel GUI (401), glyph, ikon item,
menu. Furniture adalah satu-satunya yang tersisa dan tidak bisa.

---

## Masalahnya satu kalimat

> **Java bisa membuat entitas yang wujudnya nol tapi isinya terlihat.
> Bedrock tidak bisa.**

### Di Java (cara FurnitureLib bekerja)

```yaml
Invisible: 1b     # sembunyikan MODEL armor stand
Marker: 1b        # hitbox jadi 0x0
Equipment: <item> # item yang jadi bentuk furniture
```

Java punya **dua properti terpisah**: `Invisible` untuk model, `Marker` untuk
hitbox. Keduanya bisa aktif bersamaan. Hasil: model kayu hilang, hitbox
hilang, **item di Equipment tetap dirender penuh**.

### Di Bedrock

Bedrock **tidak punya** `Invisible` untuk armor stand. Yang ada `SCALE`.
Tapi `SCALE` menskalakan **seluruh entitas** — termasuk item yang menempel.

| Pilihan | Hasil |
|---|---|
| `SCALE = 1` | model kayu armor stand ikut terlihat menembus furniture |
| `SCALE = 0` | furniture ikut hilang |

Tidak ada nilai di antaranya yang benar. Itu bukan bug Geyser — itu batas
Bedrock.

**Status resmi Geyser: `#1251` berlabel Can't Fix, `#1735` ditutup.**

---

## Bukti dari data kamu sendiri

Dari `deliverables/furniturelib/models/` (72 berkas `.dModel`), saya dekode
semuanya. Model tersimpan sebagai **NBT + gzip + base64**.

```
model terbaca        : 72 / 72
total entitas        : 2.522
semua entitas adalah : armor_stand
Invisible            : 1   (di semua)
Marker               : 1   (di semua)
```

Model terbesar:

| model | armor stand |
|---|---|
| GamingDesk | 353 |
| Piano | 246 |
| Bed | 209 |
| Bench | 203 |
| Fireplace | 127 |
| Well | 100 |
| Tent2 | 87 |
| Computer | 85 |
| Tent1 | 72 |

**Satu bench = 203 armor stand.** Satu piano = 246.

Ini penting untuk memahami skalanya: bukan 72 furniture yang perlu
"digambar ulang", tapi **2.522 armor stand** yang semuanya `Invisible:1b`
+ `Marker:1b` harus dirender di Bedrock yang tidak punya `Invisible`.

---

## Kenapa pack tidak bisa menolong

Pack hanya menjawab **"gambar apa"**. Masalah furniture adalah **"ada apa"**.

| Lapisan | Kenapa gagal |
|---|---|
| **Bedrock** | tidak punya `Invisible`; `SCALE` menskalakan model **dan** item |
| **Geyser** | tidak bisa memisahkan model dari equipment |
| **Pack** | hanya menggambar; tidak bisa memunculkan yang tidak dikirim |
| **Config** | tidak ada setting Java yang menolong — masalahnya di penerima |

Tidak ada tekstur, glyph, mapping, atau JSON UI yang bisa membuat sesuatu
yang tidak pernah dikirim menjadi terlihat.

---

## Satu eksperimen yang mungkin, dan risikonya

Ada trik lama: ganti **model armor stand itu sendiri** menjadi kosong lewat
resource pack (`models/entity/armor_stand.geo.json` tanpa isi), sehingga
yang tersisa hanya equipment.

**Kalau ini berhasil**, furniture armor stand bisa tampil tanpa ganti plugin.

**Risikonya besar:**

| Risiko | Akibat |
|---|---|
| Semua armor stand jadi tak berbadan | armor stand milik player asli ikut hilang wujudnya |
| Hitbox tidak berubah | furniture tetap tidak bisa diklik dengan benar |
| Belum diuji | saya tidak bisa menjalankan Bedrock di sini |

Saya **tidak** menyarankan ini sebagai solusi utama. Kalau mau dicoba, harus
sebagai **pack terpisah** — jangan dicampur ke pack utama yang sudah jalan.

**Pack percobaan itu sudah saya buat:** `ArmorStand-Kosong-EKSPERIMEN.mcpack`
(847 byte).

Cara kerjanya bukan mengganti model, tapi menimpa **render controller**
armor stand. Model armor stand Bedrock punya bone terpisah untuk badan
(`body`, `head`, `hat`, `leftarm`, `leftleg`, `rightarm`, `rightleg`,
`baseplate`) dan untuk item (`leftitem`, `rightitem`). Bone item **tidak
punya cube** — ia hanya titik tempel. Jadi:

```json
"part_visibility": [
  {"body": false}, {"head": false}, {"hat": false},
  {"leftarm": false}, {"leftleg": false},
  {"rightarm": false}, {"rightleg": false}, {"baseplate": false},
  {"leftitem": true}, {"rightitem": true}
]
```

**Kenapa ini lebih menjanjikan dari yang saya duga:** `SCALE=0` dari Geyser
menghilangkan entitas **beserta** itemnya karena ia menskalakan seluruh
entitas. Tapi `part_visibility` bekerja **per bone**, bukan per entitas.
Kalau Bedrock menghormati `leftitem: true` saat bonenya diskalakan nol,
item tetap tergambar.

**Yang belum saya tahu dan tidak bisa saya uji:**

| Pertanyaan | Kenapa penting |
|---|---|
| Apakah bone item ikut skala induknya? | kalau ikut, item juga hilang |
| Apakah Geyser mengirim `SCALE=0` untuk furniture? | kalau ya, tak ada yang tersisa |
| Apakah equipment tetap dikirim saat `Marker:1b`? | ini asumsi dari dokumen lama |

Kalau ada satu saja yang tidak sesuai, pack ini tidak menolong. **Itu
sebabnya ia eksperimen, bukan solusi.**

**Efek samping:** semua armor stand di server — termasuk milik player —
akan kehilangan badan dan hanya menampakkan item yang dipegang. Untuk
furniture itu yang diinginkan; untuk armor stand player itu merusak.
Karena itu **pasang hanya saat menguji, lalu lepas.**

---

## Yang benar-benar bisa menolong

Semua jalan keluar mengarah ke satu hal: **jangan pakai armor stand**.

| Cara | Kenapa bisa | Usaha | Catatan |
|---|---|---|---|
| **GeyserDisplayEntity** (extension) | membuat entitas Bedrock kustom `geyser:item_display` | Sedang | **hanya menolong furniture berbasis `item_display`** |
| **ModelEngine** (sudah terpasang) | berbasis ItemDisplay | Besar | susun ulang 72 model |
| **Ganti plugin furniture** | plugin berbasis ItemDisplay/BlockDisplay | Besar | FurnitureLib tidak bisa dipindah |
| **Terima** | semua yang lain tetap jalan | Nol | 72 furniture hilang **hanya di Bedrock** |

### Tentang GeyserDisplayEntity

```
repo    : GeyserExtensionists/GeyserDisplayEntity
fungsi  : "allows players to see Nexo, CraftEngine and ItemAdder item displays"
release : 1.0.15
lisensi : AGPL-3.0
```

**Penting:** extension ini hanya menolong furniture yang entitasnya
`item_display`. FurnitureLib **tidak punya opsi itu** — pluginnya hanya
menghasilkan armor stand.

Jadi urutannya:

1. FurnitureLib → tidak tertolong, apa pun yang dipasang.
2. ItemsAdder (`vladimir_chest`, `dracula_chest`) → **bisa**, dengan
   `behaviours.furniture.entity: item_display` + extension.
3. FurnitureLib → satu-satunya jalan adalah ganti plugin.

---

## Pembagian yang jelas

| | jumlah | status Bedrock |
|---|---|---|
| Panel menu DeluxeMenus | 249 / 317 menu | ✅ **selesai** (r20, 401 panel) |
| Glyph, emote, prefix, tag | 951 | ✅ selesai |
| Ikon item CMD | 394 | ✅ selesai |
| FurnitureLib | 72 model / 2.522 armor stand | ❌ **tidak bisa — batas Bedrock** |
| ItemsAdder furniture | 3 (2 chest + 1 frame) | ⚠️ bisa lewat `item_display` |

---

## Kalau kamu mau maju soal furniture

Tiga pilihan, urut dari paling murah:

**1. Terima.** Semua yang lain sudah jalan. Furniture hilang hanya di klien
Bedrock; pemain Java tidak terpengaruh.

**2. Coba pack armor stand kosong.** Saya buatkan pack terpisah, kamu uji.
20 menit. Kalau berhasil, furniture tampil; kalau gagal, armor stand player
hilang wujudnya. Bisa dilepas lagi kapan saja.

**3. Ganti jalur furniture.** Pakai ItemsAdder/ModelEngine dengan
`item_display` + GeyserDisplayEntity, lalu susun ulang 72 model.
Ini pekerjaan berminggu-minggu, bukan pekerjaan pack.

Yang **tidak** akan menolong: mengganti pack, menambah glyph, menambah
mapping, atau mengubah config FurnitureLib.
