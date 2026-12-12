# Ganti plugin furniture → yang support Bedrock

Dijawab 2026-12-12 untuk: **"aku mau ganti plugins aja, yang emang support
bedrock, dan carikan resourcepack furniturenya juga, biar konsisten."**

---

## Kondisi sekarang (dicek dari repo kamu)

| | jumlah | entitas | Bedrock |
|---|---|---|---|
| FurnitureLib | 72 model / **2.522 armor stand** | `armor_stand` | ❌ mati |
| ItemsAdder `dracula_chest` | 1 | `armor_stand` | ❌ mati |
| ItemsAdder `vladimir_chest` | 1 | `armor_stand` | ❌ mati |
| ItemsAdder `starlight` | 1 | `item_frame` | ❌ tidak didukung |

**0 furniture yang `item_display`.** Dan `item_display` satu-satunya yang
bisa dirender Bedrock.

### Hal penting yang saya temukan

Dari **49 folder** di `ItemsAdder/contents/`, **tidak ada satu pun pack
furniture**. Semuanya armor & senjata RPG (mage, paladin, warrior, angel,
dracula, vladimir, dll).

Artinya: **kamu tidak punya furniture pack.** Jadi ini kesempatan bersih —
pilih pack furniture yang benar dari awal, jangan tambal yang lama.

---

## Rencana: 3 langkah

```
LANGKAH 1  Hapus FurnitureLib        (72 model -> mati total di Bedrock)
LANGKAH 2  Pasang BedrockBundler     (render item_display ke Bedrock)
LANGKAH 3  Pasang furniture pack     (semua sudah item_display)
```

Pertahankan **ItemsAdder** — dia sudah terpasang, sudah di-hook Geyser
(`enable-custom-content: true`), dan didukung penuh oleh BedrockBundler.

---

## LANGKAH 1 — Hapus FurnitureLib

⚠️ **Sebelum hapus:** 72 model di `deliverables/furniturelib/models/` adalah
`.dModel` — format FurnitureLib, **tidak bisa dibaca ItemsAdder**. Kalau kamu
menghapus pluginnya tanpa menyimpan model, furniture itu hilang permanen.

**Yang harus kamu putuskan dulu:**

| pilihan | akibat |
|---|---|
| Simpan `.dModel`, ganti ke model ItemsAdder | butuh susun ulang 2.522 posisi — kerja berminggu-minggu |
| Buang, pakai furniture pack baru | **cepat**, konsisten, langsung jalan di Bedrock |
| Biarkan FurnitureLib di Java saja | pemain Bedrock tidak lihat furniture |

Rekomendasi saya: **pakai pack baru**. 72 model itu tumpukan item vanilla —
kualitasnya jauh di bawah pack 3D sungguhan.

Kalau sudah yakin:

```
plugins/FurnitureLib/          -> rename jadi FurnitureLib-off (jangan hapus dulu)
```

Lalu cek `furniture.db` — semua furniture yang sudah diletakkan pemain ada
di situ. Kalau plugin dimatikan, furniture lama akan hilang.

---

## LANGKAH 2 — BedrockBundler

Link **langsung** ke berkas `.jar` (tanpa halaman, tanpa login):

**Plugin utama** → `plugins/`
```
https://github.com/al2wastaken/BedrockBundler/releases/download/v0.2.1-beta/BedrockBundler-0.2.1.jar
```

**Geyser extension** → `plugins/Geyser-Spigot/extensions/`
```
https://github.com/al2wastaken/BedrockBundler/releases/download/v0.2.1-beta/BedrockBundlerExtension-0.2.1.jar
```

Versi **v0.2.1-beta**, 21 Nov 2026. Rilis resmi terbaru.

> Catatan: di repo BedrockBundler ada juga fork `VanilyaMC/BedrockBundler` dan
> nama lama `BedrockAdder`. **Pakai `al2wastaken`** — itu repo aslinya (13
> commit, 3 rilis, PR dari kontributor, ditautkan dari dokumen ItemsAdder).

Konfigurasi:
```yaml
# plugins/Geyser-Spigot/config.yml
enable-custom-content: true

# plugins/BedrockBundler/config.yml
source: ITEMSADDER
auto-convert: true
furniture:
  enabled: true
```

---

## LANGKAH 3 — Furniture pack

Saya cek **`ItemsAdder/DefaultPack`** (repo resmi ItemsAdder) — ternyata
**tidak punya furniture**. Isinya alchemy. Jadi furniture harus dari pack
pihak ketiga.

Semua pack di bawah adalah addon ItemsAdder: **ekstrak ke
`plugins/ItemsAdder/` lalu `/iazip`**.

| pack | isi | harga | link |
|---|---|---|---|
| **Furniture plus** (gratis) | sofa, meja, lampu, 6-9 koleksi warna | **gratis** | https://www.spigotmc.org/resources/addon-furniture-plus-itemsadder-free-version.100212/ |
| **FurniturePack** | 94 item, kota/kantor/kamar | $6.99 | https://polymart.org/resource/furniturepack.5299 |
| **Modern Furniture Pack** | 94 model | €11.99 | https://polymart.org/resource/modern-furniture-pack-94-model.6221 |
| **Park Plus** | 19 furniture taman | $16 | https://polymart.org/resource/itemsadder-park-plus-furniture.2590 |
| **Indoor Furniture** | 14 model dalam ruangan | $9.99 | https://builtbybit.com/resources/indoor-furniture-models-itemsadder.53489/ |
| **Medieval Furniture** | 16 model, ada config Nexo juga | $16 | https://polymart.org/resource/medieval-furniture.4318 |

**Mulai dari yang gratis.** Kalau cocok, baru beli.

⚠️ **Penting:** pack lama (2022) mungkin masih `armor_stand`. Setelah
`/iazip`, cek satu berkas `.yml` di pack baru:

```yaml
behaviours:
  furniture:
    entity: item_display     # <- HARUS ini
```

Kalau belum, tambahkan manual per furniture — satu baris, atau minta saya
skrip untuk mengubah seluruh pack sekaligus.

---

## Yang TIDAK konsisten kalau kamu campur

| skenario | hasil di Bedrock |
|---|---|
| ItemsAdder + `item_display` + BedrockBundler | ✅ **konsisten** |
| FurnitureLib + ItemsAdder campur | ❌ FurnitureLib mati, jelek |
| ItemsAdder `armor_stand` | ❌ mati |
| Pack campur (sebagian `item_display`, sebagian `armor_stand`) | ⚠️ sebagian jalan |

**Konsisten = satu sistem.** Jangan campur FurnitureLib dengan ItemsAdder
untuk furniture.

---

## Urutan eksekusi

```
1. Backup: plugins/ItemsAdder/ , plugins/Geyser-Spigot/ , plugins/FurnitureLib/
2. Rename FurnitureLib -> FurnitureLib-off , restart , cek apakah ada yang rusak
3. Pasang BedrockBundler + extension
4. Ekstrak furniture pack ke plugins/ItemsAdder/
5. Pastikan semua entity: item_display  (saya bisa bantu skrip)
6. /iazip
7. Restart server  (Geyser hanya baca konten saat start)
8. /bedrockbundler status
9. Tes di Bedrock: /furniture atau menu furniture pack
```

---

## Perlu kamu konfirmasi

1. **Versi ItemsAdder** kamu 4.0.x? BedrockBundler butuh itu.
2. **Versi Geyser** 2.11+? Butuh itu.
3. **Server**: Paper 1.21.4+?
4. **FurnitureLib**: mau disimpan atau dibuang? Kalau disimpan, saya bisa
   bantu ubah ke model ItemsAdder (tapi lama).
5. **Pack mana** yang kamu mau? Kalau bilang, saya bantu sesuaikan.

Kalau semua cocok, kirim satu jawaban saja: *"gas, pack gratis"* — dan saya
siapkan berkas config + skrip konversi `entity: item_display`.
