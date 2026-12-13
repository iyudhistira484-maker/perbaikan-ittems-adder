# Furniture: Java **dan** Bedrock

Koreksi user: *"untuk bedrock dan java, woi, bukan only bedrock aja"*

`docs/GANTI-PLUGIN-FURNITURE.md` **salah arah** — dokumen itu mengoptimalkan
Bedrock saja. Dokumen ini menggantikannya.

---

## Artinya apa

Setiap pilihan furniture sekarang harus lolos **dua kolom**, bukan satu:

```
                    Java    Bedrock
item_display         ✅       ✅      <- satu-satunya yang lolos dua-duanya
armor_stand          ✅       ❌
item_frame           ✅       ❌
FurnitureLib         ✅       ❌
```

**Kesimpulan: `item_display` bukan "fitur Bedrock" — dia justru
satu-satunya furniture entity yang native di Java *dan* Bedrock.**

Java dapat `item_display` di **1.19.4**. Bedrock butuh Geyser ≥2.11.
Server kamu sudah di jalur 1.21.11 → **Java kamu sudah bisa semua**.

Jadi targetnya **satu sistem, dua platform** — bukan porting.

---

## Temuan: FurnitureLib tidak perlu "dibuang", tapi memang mati

Saya bongkar isi `.dModel` yang sebenarnya. Ternyata **bukan model 3D** —
isinya objek Java terserialisasi:

```
EntityType: ARMOR_STAND
BasePlate: true, Invisible: true, Marker: true
EulerAngle: HEAD / RIGHT_ARM
Inventory: HEAD -> minecraft:gold_block
           MAINHAND -> minecraft:oak_leaves
Location: ...
```

**Tidak ada geometri.** Tidak ada `model_path`, tidak ada data Blockbench.
FurnitureLib cuma menyimpan *armor stand + item vanilla apa di slot mana*.

Konsekuensinya:

| yang dikira | kenyataan |
|---|---|
| "72 model 3D, sayang kalau hilang" | 72 susunan item vanilla, **tanpa geometri** |
| "bisa dikonversi ke ItemsAdder" | tak ada yang bisa dikonversi — modelnya tak ada |
| "makanya jelek di Bedrock" | makanya jelek **di Java juga** — itu cuma item vanilla ditumpuk |

Jadi jawabannya bukan "buang karena Bedrock" — tapi **memang tak ada isi
yang layak dipertahankan**. Kalau kamu mau furniture yang sama persis di
Java, itu bisa dibuat ulang dari daftar item di `.dModel` (saya bisa
ekstrak jadi daftar kalau perlu). Tapi kualitasnya tetap item vanilla.

---

## Kunci dual-platform: `adjust_legacy_model`

Ini yang membuat pack lama tetap bisa dipakai di **dua platform**.

ItemsAdder punya properti di `behaviours.furniture`:

```yaml
behaviours:
  furniture:
    entity: item_display
    adjust_legacy_model: armor_stand     # atau: item_frame
```

Fungsinya: **memindahkan furniture lama (`armor_stand`/`item_frame`) ke
`item_display` tanpa kamu menyetel ulang posisi/rotasi model satu per satu.**

Bayangkan bedanya:

| tanpa | dengan |
|---|---|
| ubah `entity:` → posisi furniture meleset, harus rapikan manual tiap model | posisi dirapikan otomatis |

Ini penting karena kalau kamu pindah entity, posisi model **memang
meleset** — ada bug resmi ItemsAdder soal ini (issue #3821, milestone 4.1.0).
`adjust_legacy_model` yang menutupinya.

---

## Rencana final — satu sistem, dua platform

Tetap pakai **ItemsAdder**. Itu keputusan yang sudah terkunci (kamu sudah
punya, dan Geyser sudah di-hook). Yang berubah dari rencana saya sebelumnya:

| | sebelumnya | sekarang |
|---|---|---|
| FurnitureLib | buang | **matikan** — tidak ada isi yang bisa diselamatkan, tapi bukan karena Bedrock |
| BedrockBundler | wajib | **tetap dipakai** — berjalan di server, Java tidak kena dampak |
| furniture pack | cari yang Bedrock | cari yang **`item_display`** — otomatis dual-platform |
| verifikasi | tes Bedrock | **tes Java dulu**, baru Bedrock |

**BedrockBundler tidak mengganggu Java sama sekali.** Dia membaca pack
ItemsAdder di server dan menghasilkan pack Bedrock terpisah. Pemain Java
tetap terima pack Java biasa.

---

## Langkah

### 1. Matikan FurnitureLib

```
plugins/FurnitureLib/   ->   FurnitureLib-off
```

Simpan `.dModel` sebagai arsip — bukan karena berharga, tapi supaya
`furniture.db` bisa dibaca kalau ada furniture pemain yang perlu
dibereskan.

### 2. Pasang BedrockBundler

Plugin → `plugins/`
```
https://github.com/al2wastaken/BedrockBundler/releases/download/v0.2.1-beta/BedrockBundler-0.2.1.jar
```

Extension → `plugins/Geyser-Spigot/extensions/`
```
https://github.com/al2wastaken/BedrockBundler/releases/download/v0.2.1-beta/BedrockBundlerExtension-0.2.1.jar
```

```yaml
# plugins/Geyser-Spigot/config.yml
enable-custom-content: true

# plugins/BedrockBundler/config.yml
source: ITEMSADDER
furniture:
  enabled: true
```

### 3. Pasang furniture pack

Syarat: semua furniture harus `entity: item_display`.

| pack | isi | harga |
|---|---|---|
| **Furniture plus** | sofa, meja, lampu | **gratis** — https://www.spigotmc.org/resources/addon-furniture-plus-itemsadder-free-version.100212/ |
| FurniturePack | 94 item | $6.99 — https://polymart.org/resource/furniturepack.5299 |
| Modern Furniture Pack | 94 model | €11.99 — https://polymart.org/resource/modern-furniture-pack-94-model.6221 |
| Park Plus | 19 taman | $16 — https://polymart.org/resource/itemsadder-park-plus-furniture.2590 |

Ekstrak ke `plugins/ItemsAdder/`, lalu `/iazip`.

### 4. Kalau pack-nya masih `armor_stand`/`item_frame`

Jangan ubah manual satu-satu. Tambahkan dua baris:

```yaml
behaviours:
  furniture:
    entity: item_display
    adjust_legacy_model: armor_stand
```

Saya bisa buatkan skrip yang menyisipkan ini ke **seluruh pack** sekaligus.

### 5. Tes berurutan

```
Java     -> /iazip, masuk, lihat furniture
Bedrock  -> restart, /bedrockbundler status, masuk, lihat furniture yang SAMA
```

Kalau Java jalan tapi Bedrock tidak (atau sebaliknya), itu bug BedrockBundler —
bukan masalah pack.

---

## Ringkas siapa dapat apa

| komponen | Java | Bedrock |
|---|---|---|
| ItemsAdder (item, armor, senjata) | ✅ sudah jalan | ✅ sudah jalan |
| Furniture `item_display` (baru) | ✅ | ✅ |
| BedrockBundler | — (tak terlihat) | ✅ |
| FurnitureLib | ⛔ mati | ⛔ mati |
| `dracula_chest` / `vladimir_chest` | ✅ Java saja | ❌ |
| `starlight_chest` | ✅ Java saja | ❌ |

Untuk dua chest itu dan `starlight_chest`: kalau mau ikut tampil di
Bedrock, ubah ke `item_display` + `adjust_legacy_model`. Modelnya sudah
ada (bukan dari FurnitureLib), jadi ini cuma 3 baris config.

---

## Yang masih saya butuh

1. **Pack mana** — mulai dari yang gratis?
2. **3 furniture lama** (`dracula_chest`, `vladimir_chest`, `starlight_chest`) —
   mau saya pindahkan ke `item_display` juga, atau biarkan Java saja?
3. **Versi ItemsAdder kamu** 4.0.x? (butuh untuk `adjust_legacy_model`)

Balas *"gas"* → saya siapkan skrip konversi + config-nya.
