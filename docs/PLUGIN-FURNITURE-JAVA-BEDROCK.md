# Plugin furniture — Java **dan** Bedrock

Dijawab 2026-12-12 untuk: *"carikan plugins furniture atuh, bukan texturepack"*

Kamu benar membedakan. Sebelumnya saya kasih **addon pack** (isi furniture
untuk ItemsAdder). Sekarang **plugin** — yang punya sistem furniture sendiri.

---

## Hasil: cuma 3 yang nyata, dan satu jebakan

| plugin | Java | Bedrock | furniture bawaan | harga |
|---|---|---|---|---|
| **CraftEngine** | ✅ | ✅ | ✅ `item_display` | **gratis** |
| **Hyengine** | ✅ | ✅ native bridge | ✅ + **konverter ItemsAdder** | gratis, ⚠️ mentah |
| **cutebear's furniture** | ✅ Paper | ✅ Geyser | 13 item saja | gratis |
| **MyFurniture** | ✅ | ❌ **TIDAK** | 277 item, bagus banget | gratis / premium |
| **Oraxen** | ✅ | ✅ | perlu bedah config | gratis |
| **Nexo** | ✅ | ⚠️ addon **berbayar** | ✅ | ~$16 + addon |
| **FurnitureEngine** | ⚠️ 1.16–1.19 | ❌ | mati | — |

---

## ⛔ JEBAKAN: MyFurniture

Ini yang bakal kamu temukan duluan kalau cari sendiri, dan kelihatan
paling bagus:

- **277 furniture** siap pakai (sofa, kasur, komputer, kompor, toilet)
- Hitbox **per-kubus model** — bukan kotak 1×1×1
- Duduk + **storage 27 slot**
- 140+ command, 9 trigger, animasi Blockbench
- 11 plugin proteksi didukung
- Free edition: 300 config, 1 activator

**Tapi: `Bedrock players (Geyser) are not supported.`**

Bukan bug, bukan belum di-setup — memang **tidak didukung**. Furniture-nya
pakai display entity yang Bedrock tidak punya, dan developer belum
menambahkan fallback armor stand.

Bukti dari review pemain:
> *"I have uninstalled the plugin... the furniture only works with display
> entities which means it does not provide compatibility for Bedrock
> players."*

**Jangan pasang.** Kamu akan dapat 277 furniture yang setengah pemainmu
tidak bisa lihat.

Sumber: https://millida.net/en/plugins/myfurniture · https://modrinth.com/plugin/myfurniture

---

## ✅ Jawaban sebenarnya: CraftEngine

Ini satu-satunya plugin furniture yang serius dan benar-benar Java+Bedrock.

**Plugin** (gratis, GPL-3.0, 320 ⭐):
```
https://modrinth.com/plugin/craftengine
```

**Extension Geyser resmi** (dari developer CraftEngine sendiri):
```
https://github.com/Xiao-MoMi/craft-engine/releases/download/26.11/craft-engine-geyser-extension-26.11-1130.jar
```
7.096.662 B · rilis 26.11 · 27 Nov 2026 · sudah diverifikasi 302

**Kenapa CraftEngine:**

| | CraftEngine | MyFurniture |
|---|---|---|
| Java | ✅ | ✅ |
| **Bedrock** | ✅ | ❌ |
| furniture entity | `item_display` **bawaan** | `item_display` |
| Bedrock path | extension resmi + GeyserDisplayEntity | — |
| duduk | ✅ seat per hitbox | ✅ |
| storage | ✅ | ✅ |
| hitbox | per-kubus | per-kubus |
| harga | gratis | gratis/premium |
| open source | ✅ GPL-3.0 | ❌ |

**Catatan teknis yang jujur:**
- Extension `craft-engine-geyser-*` buatan XiaoMoMi menangani **item & block**
- Untuk **furniture** (display entity), jalur yang didokumentasikan Kafal
  adalah **GeyserDisplayEntity** standar — gratis juga:
  https://github.com/GeyserExtensionists/GeyserDisplayEntity
- Jadi butuh 2 extension. Dua-duanya gratis.

---

## ⚠️ Hyengine — satu-satunya yang bisa impor ItemsAdder

Ini temuan penting: sebelumnya saya bilang "tidak ada yang bisa impor
ItemsAdder". **Hyengine punya.**

```
https://github.com/Kautoo/hyengine/releases/download/v0.20.1/HyEngine-0.20.1.jar
https://github.com/Kautoo/hyengine/releases/download/v0.20.1/HyEngineBridge-0.20.1.jar
```
Dua-duanya sudah diverifikasi **302**. GPL-3.0.

**Fitur:**
- Furnitur display entity + seat + storage
- **Native Geyser bridge** — mapping v2 + extension (bukan pihak ketiga)
- `/hy convert --analyze` → **analisa config ItemsAdder & Oraxen untuk migrasi**
- Generate pack Java **dan** Bedrock dari satu YAML
- 480+ test, kode error `HY-XXXX`

**Kenapa saya TIDAK menyarankan:**
- ⭐ **2 star**, 0 fork
- Dibuat **3 Sep 2026**, terakhir di-push **12 Sep 2026** → **3 bulan mati**
- v0.20.1, belum 1.0
- Satu orang, tanpa komunitas

Ini proyek yang menjanjikan segalanya dan belum dibuktikan siapa pun.
Kalau kamu pasang dan rusak, tidak ada yang bisa menolong.

**Tapi simpan linknya** — kalau suatu hari kamu benar-benar mau pindah dari
ItemsAdder, ini satu-satunya alat yang bisa memindahkan 49 pack-mu.

---

## cutebear's furniture — kecil tapi jujur

```
https://modrinth.com/plugin/cutebears-furniture
```
AGPL-3.0 · ~1.1K unduhan · Paper only · 1.21.3–1.21.11 · diperbarui 2 bulan lalu

- 13 furniture: kursi oak, meja makan, meja kopi, desk, stool, bathtub,
  sink, toilet, trash can, arm chair
- Dibuat di **stonecutter** dari bahan vanilla
- **Bedrock didukung** — tapi butuh 6 langkah: Geyser ≥ commit b3cb9ff,
  Floodgate, **ProtocolLib** (cegah Bedrock crash), extension, mcpack, JSON mapping

Ini port tidak resmi dari paladins-furniture. Kecil, tapi tidak bohong
soal Bedrock-nya.

---

## Rekomendasi

### Kalau kamu mau tetap pakai ItemsAdder (paling murah)
ItemsAdder **sudah** plugin furniture. Yang kurang cuma isinya.
Pasang **furniture pack** + **BedrockBundler/GeyserDisplayEntity** → Rp0.

### Kalau kamu memang mau plugin furniture terpisah
**CraftEngine.** Gratis, resmi, Java+Bedrock, dan bisa kamu pakai
berdampingan dengan ItemsAdder (item lama tetap jalan).

⚠️ Tapi **jangan** pakai CraftEngine untuk furniture sambil ItemsAdder
juga pegang furniture — dua sistem furniture di satu server = pemain
bingung dan kamu punya 2 pack yang berebut resource pack.

### Jangan
**MyFurniture** — Bedrock tidak didukung.
**Nexo** — Bedrock di balik addon berbayar.
**Hyengine** — belum terbukti, 3 bulan mati.

---

## Yang perlu kamu tahu soal FurnitureLib

Tidak ada plugin di daftar ini yang bisa memperbaiki FurnitureLib-mu.
Bukan karena pluginnya kurang bagus — tapi karena `.dModel` FurnitureLib
**tidak berisi model 3D sama sekali** (saya sudah bongkar: cuma
`EntityType: ARMOR_STAND` + daftar item vanilla).

Pindah ke plugin apa pun tetap butuh **model baru**. Itu tidak bisa
dihindari. Yang bisa dihindari: membeli plugin mahal untuk itu.

---

## Ringkas

```
Butuh plugin furniture Java+Bedrock?
  -> CraftEngine (gratis)                          [paling kuat]

Butuh isi furniture, plugin sudah ada?
  -> furniture pack untuk ItemsAdder                [paling murah]

Butuh pindah dari ItemsAdder, sadar risikonya?
  -> Hyengine (2 star, 3 bulan mati)                [berani?]

Jangan:
  -> MyFurniture (Bedrock tidak didukung)
  -> Nexo (addon berbayar)
```
