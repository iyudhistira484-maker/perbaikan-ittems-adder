# Sudah support Bedrock? — jawaban dari source code

Bukan klaim. Ini rantai buktinya, dibaca dari source BedrockBundler.

---

## Pertanyaan sebenarnya

`entity: item_display` adalah entity **Java saja**. Bedrock **tidak punya**
item display. Jadi bagaimana furniture bisa muncul di Bedrock?

**Jawabannya: BedrockBundler memalsukannya dengan armor stand.**

---

## Rantai bukti (4 tahap)

### 1. Konversi item + tekstur + geometry

`common/.../convert/ItemConverter.java`

BedrockBundler membaca resource pack ItemsAdder, lalu menghasilkan:

- item spec Bedrock (Geyser)
- tekstur atlas
- **geometry** (model 3D)
- **attachable**

### 2. Attachable dengan pose `furniture`

```java
POSES.put("furniture", new BasePose(
        new float[]{0, 0, 0},
        new float[]{0, 1 - 8, 0},
        1));
```

Komentar di source:

> *"Worn by BedrockBundler's furniture stand: the model centre sits at the
> stand's feet... Bedrock draws the head attachable one model pixel lower
> than computed (measured in game: furniture sank 1 px into the block
> below), so the pose lifts it by one pixel."*

**"measured in game"** — mereka mengukur di game, bukan menebak.

### 3. Render controller: kapan pose itu dipakai

```java
"head",      "v.head && !v.on_stand"
"furniture", "v.head && v.on_stand"
```

```java
preAnimation.add("v.on_stand = q.owner_identifier == 'minecraft:armor_stand';");
```

Artinya: item dipakai sebagai **head** equipment pada **armor stand**
→ pose `furniture` aktif.

### 4. FurnitureMirror — yang menjembatani Java → Bedrock

`paper/.../FurnitureMirror.java`

Javadoc-nya, apa adanya:

> *"Makes furniture (item displays of the content plugin) visible on Bedrock.*
>
> *Bedrock has no item display entity. For every furniture display this keeps
> an invisible marker armor stand wearing the same item, **shown only to
> Bedrock players**. Geyser renders the item on the stand's head through the
> item's attachable, whose "furniture" pose (see the converter) draws the
> model like the display would."*

Jadi alurnya:

```
Java  : item_display  (pemain Java lihat ini)
             │
             │  FurnitureMirror bikin armor stand tak terlihat
             ▼
Bedrock: armor_stand + item di kepala  ->  Geyser render pakai
         attachable pose "furniture"
```

**Kedua pemain lihat hal yang sama.** Java lihat `item_display`, Bedrock
lihat armor stand tak terlihat yang membawa model yang sama.

---

## Kenapa `item_display` wajib (bukan `armor_stand`)

Kalau furniture masih `armor_stand`:

1. `FurnitureMirror` hanya bereaksi pada **item display** — tidak ada yang
   dipalsukan untuk Bedrock.
2. `armor_stand` di Java render model lewat jalur yang berbeda, dan model
   itu **tidak** otomatis jadi attachable Bedrock.

Itu sebabnya 3 furniture lama (`dracula_chest`, `starlight_chest`,
`vladimir_chest`) **harus** dikonversi. Sekarang sudah — 91/91.

Konfirmasi tambahan dari tabel resmi BedrockBundler:

| | ItemsAdder sendirian |
|---|---|
| Furniture | **❌** |

Jadi tanpa BedrockBundler, ItemsAdder **tidak** menampilkan furniture di
Bedrock. Dengan BedrockBundler: ✅ (`item_display`).

---

## Syarat versi

| | Dibutuhkan | Server kamu | |
|---|---|---|---|
| Paper | 1.21.4+ | 1.21.11 | ✅ |
| Java | 21+ | 25 | ✅ |
| ItemsAdder | 4.0.x | 4.0.18 | ✅ |
| **Geyser** | **2.11.0+** | **2.12.2-b1333** | ✅ |
| Floodgate | disarankan (wajib untuk furniture bila Geyser di proxy) | terpasang, terdeteksi di log | ✅ |

Extension-nya: `api: 2.11.0`.

---

## Yang sudah terbukti vs belum

### ✅ Terbukti

```
[BedrockBundler] Showing ItemsAdder furniture to Bedrock players (detected via Floodgate)
[Geyser-Spigot] Enabled extension BedrockBundler
[Geyser-Spigot] [bedrockbundler] Loaded bundle 2039c1d88d62: 58 items, 0 blocks
[Geyser-Spigot] [bedrockbundler] Registered resource pack BedrockBundler.mcpack
```

- mekanisme furniture aktif dan mendeteksi Floodgate
- extension termuat di Geyser
- pack Bedrock terdaftar

### ❌ Belum terbukti

- **pemain Bedrock menerima pack** — belum ada screenshot klien
- **furniture tampil di layar Bedrock** — belum ada bukti visual

Sebabnya sederhana: saat log itu diambil, server cuma punya **7 item
ItemsAdder** dan **0 furniture**. Tidak ada yang bisa ditampilkan.

---

## Kesimpulan jujur

**Support Bedrock: ya, sudah — secara mekanisme dan versi.**

Source codenya jelas: ada `FurnitureMirror` khusus untuk ini, ada pose
`furniture` yang diukur langsung di game, dan tabel resmi menyatakan
furniture `✅`.

**Tapi belum diverifikasi di server kamu**, karena belum ada furniture
untuk dites. Setelah 88 furniture terpasang dan server restart:

```
1. Masuk pakai Bedrock
2. Tunggu pack terunduh
3. /iagive <nama> iadeco:simple_chair 1
4. Klik kanan ke lantai
5. Lihat: muncul kursi, atau paper kosong?
```

Kalau muncul **paper** dengan ukuran kursi → attachable gagal, kirim log.
Kalau muncul **kursi** → berhasil, dan itu bukti pertama yang nyata.

---

## Catatan penting

BedrockBundler berstatus **Beta** (dari README mereka sendiri). Dan
baris "Sounds ❌ planned" serta "Custom mobs ❌ planned" artinya tidak
semua fitur ItemsAdder terbawa — tapi **furniture** termasuk yang ✅.
