# Furniture tanpa ItemsAdder

Diminta 2026-12-12: *"tanpa item adder ih"*

Oke. Ini mengubah semuanya — dan kamu harus tahu harganya sebelum mulai.

---

## Apa yang hilang kalau ItemsAdder dicabut

| | jumlah | nasib |
|---|---|---|
| Pack armor & senjata RPG | **49 folder** | **hilang total** |
| CustomModelData | 489 (`premium.json`) | hilang |
| Definisi model | 2.118 / 2.832 part / 66.682 face | hilang |
| Furniture `dracula_chest` dkk | 3 | harus dibuat ulang |
| FurnitureLib | 2.522 armor stand | hilang (memang mau dibuang) |
| GUI pack r20 | 3,66 MB, 401 panel | **hilang** |
| Glyph 512px | 12 buah | hilang |
| Lisensi ItemsAdder | sudah dibayar | hangus (tidak bisa dijual) |

**Tidak ada importer.** Saya sudah cek: CraftEngine tidak bisa membaca pack
ItemsAdder. Jadi 49 pack itu ditulis ulang manual, atau ikhlas hilang.

Kalau kamu hanya benci **furniture**-nya ItemsAdder — jangan cabut
ItemsAdder. Cukup jangan pakai sistem furniture-nya. Armor & senjata tetap
jalan, dan item itu **sudah** tampil di Bedrock (bukan masalah).

Kalau kamu memang mau bersih dari ItemsAdder — lanjut.

---

## Yang dipasang

| # | barang | jenis | taruh di | ukuran |
|---|---|---|---|---|
| 1 | **CraftEngine** | plugin | `plugins/` | ~1 MB |
| 2 | **CraftEngine Geyser Extension** | extension | `plugins/Geyser-Spigot/extensions/` | 7.096.662 B |
| 3 | **GeyserDisplayEntity** | extension | `plugins/Geyser-Spigot/extensions/` | ~1 MB |
| 4 | **Converter** mapping | — | — | — |

**Yang dibuang:** ItemsAdder, FurnitureLib, BedrockBundler, `premium.json`.

### Link

**CraftEngine** (gratis, GPL-3.0, 320 ⭐, rilis 26.11 / 27 Nov 2026)
```
https://modrinth.com/plugin/craftengine
```

**Extension Geyser resmi** (dari developer CraftEngine)
```
https://github.com/Xiao-MoMi/craft-engine/releases/download/26.11/craft-engine-geyser-extension-26.11-1130.jar
```

**GeyserDisplayEntity** (AGPL-3.0, 64 ⭐, update 1 Nov 2026)
```
https://github.com/GeyserExtensionists/GeyserDisplayEntity
```
Ambil jar dari halaman **Releases**.

---

## Furniture-nya dari mana?

Ini bagian yang harus kamu tahu sebelum mulai.

### Bawaan CraftEngine: 6 buah

Saya cek isi repo-nya. CraftEngine mengirim **6 furniture** siap pakai:

| id | barang |
|---|---|
| `default:bench` | bangku |
| `default:candelabrum` | kandil |
| `default:flower_basket` | keranjang bunga |
| `default:globe` | globe |
| `default:showcase` | lemari pajang |
| `default:wooden_chair` | kursi kayu |

Cukup untuk mengetes bahwa Java + Bedrock dua-duanya jalan.

**Tidak cukup untuk server.**

### Menambah furniture sendiri

CraftEngine tidak menjual furniture pack terpisah. Ada dua jalan:

**A. ResourcepackBuilder** (Windows, GitHub SLNE-Development)
App `.exe` yang mengubah model Blockbench → item/furniture CraftEngine,
lengkap dengan pack.mcmeta, model, tekstur, dan `INSTALL.txt`.
Bisa juga menjalankan test server di PC-mu.
```
https://github.com/SLNE-Development/ResourcepackBuilder
```

**B. Buat YAML manual**
Satu furniture = satu blok YAML. Kursi lengkap dengan dudukan:

```yaml
furniture:
  mypack:chair:
    settings:
      item: mypack:chair
      hit_times: 3
    variants:
      ground:
        elements:
          - item: mypack:chair_model
            translation: 0,0.5,0
        hitboxes:
          - position: 0,0,0
            type: shulker
            interactive: true
            interaction_entity: true
            seats:
              - 0.5,0.3,0
    loot:
      template: default:loot_table/furniture
      arguments:
        item: mypack:chair
```

Model 3D-nya tetap harus kamu punya (Blockbench). **Ini tidak bisa
dihindari** — sama seperti FurnitureLib tadi, isi modelnya tidak ada.

### Pack pihak ketiga?

Banyak furniture pack di Polymart/BuiltByBit ditulis untuk **ItemsAdder** atau
**Oraxen**, bukan CraftEngine. Format YAML-nya beda — tidak bisa dipakai
langsung. Hanya pack yang menyebut "CraftEngine" yang bisa.

---

## Furniture di Bedrock — jujur

CraftEngine menulis di halaman resminya:

> *"Bedrock players can see custom **items and blocks**"*

**Furniture tidak disebut.** Jadi furniture butuh **GeyserDisplayEntity**
(komponen ke-3) **plus converter** untuk membuat mapping-nya.

Converter, pilih satu:

| | cara | biaya |
|---|---|---|
| **Kafal** | hosted, perlu akun, upload pack ke layanan mereka | gratis (akun) |
| **java2bedrockclient** | jalan di browser, pack tidak keluar dari PC | gratis |

Ini 3 komponen untuk satu fitur. Bisa jalan — tapi bukan *install dan selesai*.

---

## Urutan

```
 sebelum mulai: BACKUP SELURUH plugins/
 │
 1. STOP server
 2. rename plugins/ItemsAdder          -> ItemsAdder-OFF
 3. rename plugins/FurnitureLib        -> FurnitureLib-OFF
 4. hapus  plugins/Geyser-Spigot/custom_mappings/premium.json
 5. hapus  BedrockBundler*.jar         (tidak berguna tanpa ItemsAdder)
 │
 6. taruh CraftEngine-*.jar                     -> plugins/
 7. taruh craft-engine-geyser-extension-*.jar   -> plugins/Geyser-Spigot/extensions/
 8. taruh GeyserDisplayEntity-*.jar             -> plugins/Geyser-Spigot/extensions/
 │
 9. START server  (CraftEngine bikin plugins/CraftEngine/ + pack)
10. /ce reload all       -> pack Java dibuat
11. converter (Kafal / java2bedrockclient) -> ambil mapping + pack Bedrock
12. taruh hasil converter -> Geyser packs/ + custom_mappings/ + GDE mappings
13. RESTART PENUH
14. /ce  -> buka browser item, ambil default:wooden_chair
15. Tes: Java lihat? Bedrock lihat?
```

⚠️ Langkah 13 wajib restart penuh. Geyser hanya baca mapping saat start.

---

## Yang akan kamu rasakan

| | sebelum (ItemsAdder) | sesudah (CraftEngine) |
|---|---|---|
| Furniture | 3, tak tampil di Bedrock | **6 bawaan**, Java + Bedrock |
| Armor & senjata RPG | 49 pack, jalan | **hilang** |
| GUI 401 panel | jalan | **hilang** |
| Glyph | 12 | hilang |
| Biaya | sudah lunas | **Rp0** |
| Kerja | — | tulis ulang 49 pack kalau mau balik |

---

## Rekomendasi saya, sekali lagi

**Jangan cabut ItemsAdder.** Kalau masalahnya cuma furniture:

| masalah | obat |
|---|---|
| Furniture ItemsAdder tak tampil di Bedrock | BedrockBundler (gratis) |
| Tidak ada furniture bertekstur | Furniture plus (gratis) |
| FurnitureLib jelek | rename ke `-OFF` |

Tiga langkah, Rp0, dan **49 pack tetap hidup**.

Cabut ItemsAdder hanya kalau kamu memang ingin membangun ulang dari nol.
Itu keputusan yang sah — tapi jangan ambil karena mengira ItemsAdder
menghalangi Bedrock. **Tidak.** Item & armor ItemsAdder sudah tampil di
Bedrock-mu sekarang.

---

## Kalau tetap lanjut

Bilang **"lanjut tanpa IA"** — saya siapkan:

1. Daftar pack mana yang paling berharga untuk ditulis ulang duluan
2. Skrip konversi YAML ItemsAdder → CraftEngine yang bisa (model & tekstur
   bisa dipindah, config ditulis ulang)
3. Config Geyser + GDE lengkap

Saya tidak akan bilang ini cepat. 2.118 definisi model bukan pekerjaan
sehari.
