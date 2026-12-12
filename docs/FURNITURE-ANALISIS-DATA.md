# Analisis Data FurnitureLib — 72 Model

Dari `archive-2026-12-12T040359Z.tar.gz` (upload 04:04).
Tersimpan di `deliverables/furniturelib/`.

---

## Temuan yang mengubah segalanya

**Bukan 66 furniture.** Ada **72 model**, dan tiap model **bukan satu entitas**.

```
model .dModel          : 72
total entitas          : 2.522
  └ ARMOR_STAND        : 2.522   (semua entitas adalah armor stand)
total item             : 2.468
material unik          : 95
```

Satu furniture = **puluhan armor stand bertumpuk**, masing-masing memegang
satu item vanilla, ditata untuk membentuk siluet.

Contoh `Tent2` — **87 armor stand** untuk satu tenda. `Tent1` 72, `Guillotine`
28, `Sofa` 20.

---

## Kenapa ini penting

Angka 2.522 menjelaskan tiga hal yang tadinya membingungkan:

**1. Kenapa Geyser tidak bisa menampilkannya.**
Bukan karena satu armor stand bermasalah. Tapi karena 2.522 armor stand
yang semuanya `Invisible: 1b, Marker: 1b` harus dirender. Bedrock tidak punya
`Invisible` — setiap armor stand akan tampil sebagai model kayu, atau hilang
sama sekali kalau di-`SCALE 0`.

**2. Kenapa "ganti plugin furniture" jadi mahal.**
Bukan 66 item yang perlu dibuat ulang. Tapi 72 model hasil menyusun 2.468
item secara manual.

**3. TAPI kenapa sekarang ada harapan.**
Item yang dipakai **semuanya vanilla**:

```
minecraft:player_head                    445
minecraft:stone_button                   204
minecraft:quartz_slab                    159
minecraft:dark_oak_planks                142
minecraft:white_carpet                   140
minecraft:quartz_block                   122
minecraft:jungle_slab                    112
minecraft:gray_terracotta                109
minecraft:stick                          106
minecraft:oak_log                         88
...
```

Tidak ada satu pun model kustom 3D. Ini **item vanilla yang ditata posisinya**.
Artinya geometrinya bisa direkonstruksi.

---

## Distribusi slot

```
HEAD      1217 item
MAINHAND  1244 item
OFFHAND      3 item
CHEST        3 item
LEGS         1 item
----------------------
total      2468 item
entitas tanpa item: 88 (dari 2522)
```

Menarik: **MAINHAND lebih banyak dari HEAD**. Di Java, item MAINHAND
dirender dengan transformasi "tangan" yang berbeda dari HEAD. Jadi
rekonstruksi harus menangani dua sistem transformasi, bukan satu.

---

## Isi satu entitas

Contoh nyata dari `Tent2.dModel`:

```yaml
EntityType: ARMOR_STAND
Small: 1
Invisible: 1
Marker: 1
EulerAngle:
  HEAD: { X: 1.568, Y: 0.0, Z: 0.0 }    # rotasi kepala = rotasi model
Inventory:
  HEAD:
    id: minecraft:oak_log                # item yang membentuk model
    Count: 1
Location:
  X-Offset: 2.52
  Y-Offset: 1.65
  Z-Offset: -2.17
  Yaw: 180.0
```

Semua data ada, cukup untuk rekonstruksi: **model apa, di posisi mana,
rotasi berapa**.

---

## Distribusi kerumitan

| Item per furniture | Model |
|---|---|
| 1–5 | 17 |
| 6–15 | 24 |
| 16–40 | 14 |
| 41+ | 17 |

**17 model paling sederhana** — kandidat uji yang bagus:

| Model | Entitas | Item |
|---|---|---|
| `Barrels` | 1 | 0 |
| `FireworkLauncher` | 3 | 2 |
| `BearTrap` | 5 | 3 |
| `CampChair` | 4 | 3 |
| `SimpleChoppingBoard` | 4 | 3 |
| `Table` | 4 | 3 |
| `FlowerPot` | 4 | 4 |
| `Flag` | 5 | 5 |
| `SchoolTable` | 6 | 5 |
| `TrashCan` | 6 | 5 |

---

## Jalan konversi yang mungkin

Karena isinya item vanilla, ada jalur yang **sebelumnya tidak saya duga**:

### Ide: 3D model dari item vanilla

Tiap armor stand membawa satu item vanilla di slot HEAD dengan rotasi Euler
dan offset posisi. Semua data itu bisa dibaca.

Artinya: **susunan 2.522 item itu bisa dibakar menjadi model 3D statis.**
Item vanilla punya model 3D di Bedrock juga — jadi posisi + rotasinya
sebenarnya bisa direproduksi.

Tapi: **belum ada tool yang melakukannya.** Ini harus ditulis dari nol, dan
butuh:

| Langkah | Keterangan |
|---|---|
| 1. Parse `.dModel` | ✅ sudah bisa — parser NBT sudah jalan |
| 2. Ambil geometri tiap item vanilla | perlu data model Bedrock tiap item |
| 3. Gabungkan jadi satu model | 2.468 item, 72 model |
| 4. Konversi ke format Bedrock | `geometry.json` + attachable |
| 5. Entitas yang bisa dipakai Bedrock | perlu entitas pengganti armor stand |

Langkah 4–5 masih jadi pertanyaan besar. Langkah 1 sudah terbukti.

**Kelayakan: belum diketahui.** Saya tidak akan bilang bisa sebelum melihat
hasil percobaan pada satu model.

---

## 18 model pakai `player_head`

445 item `minecraft:player_head`. Ini kepala pemain — dipakai untuk
detail kecil (kenop, hiasan).

Player head dengan tekstur kustom adalah **kasus khusus** di Bedrock: teksturnya
disimpan sebagai data di item, bukan di model. Ini menambah satu lapis
kesulitan untuk 18 dari 72 model.

---

## Ringkasan jujur

| Pertanyaan | Jawaban |
|---|---|
| Berapa furniture? | 72 model, bukan 66 |
| Berapa entitas? | 2.522 armor stand |
| Berapa item? | 2.468 (95 material vanilla) |
| Model kustom 3D? | Tidak ada — semua item vanilla |
| Bisa dibaca datanya? | ✅ ya, parser NBT sudah jalan |
| Bisa dikonversi? | **belum tahu** — butuh percobaan |
| Bisa lewat pack saja? | ❌ tidak — ini soal entitas |

### Langkah paling masuk akal

Jangan langsung 72 model. Ambil **satu** yang paling sederhana (`Table`,
4 entitas 3 item), coba rekonstruksi, lihat apakah hasilnya layak.

Kalau satu model berhasil → baru bicara 72.
Kalau tidak → jawabannya "tidak bisa", dan itu juga jawaban yang berharga.
