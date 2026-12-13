# Furniture yang pakai tekstur sendiri — cari yang benar

Ditulis 2026-12-12 untuk pertanyaan: **"mending furniturenya itu ini gasih,
cari yang bertexture?"**

---

## Kamu benar. Ini masalahnya.

Saya sudah cek isi repo kamu. Ada **dua sistem furniture**, dan keduanya
punya masalah yang sama:

| sumber | jumlah | entitas | tekstur? |
|---|---|---|---|
| FurnitureLib | **72 model / 2.522 armor stand** | `armor_stand` | ❌ tumpukan item vanilla |
| ItemsAdder `dracula_chest` | 1 | `armor_stand` (default) | ⚠️ model, tapi di armor stand |
| ItemsAdder `vladimir_chest` | 1 | `armor_stand` (default) | ⚠️ model, tapi di armor stand |
| ItemsAdder `starlight` chest | 1 | `item_frame` | ⚠️ tidak didukung |

**Tidak ada satu pun yang pakai `item_display`.**

Dan `item_display` adalah satu-satunya entitas yang:
- punya model + tekstur sendiri (bukan tumpukan item vanilla),
- bisa dirender Bedrock **lewat Geyser extension**.

### Buktinya dari config kamu sendiri

`ItemsAdder/config.yml` **tidak punya setelan `entity:`** sama sekali. Artinya
semua furniture ItemsAdder pakai **default = `armor_stand`**.

Untuk pindah ke `item_display` cukup tambah satu baris per furniture:

```yaml
behaviours:
  furniture:
    entity: item_display    # <- ini yang belum ada
```

**Tapi itu belum cukup.** Geyser vanilla tidak merender `item_display`.
Butuh extension.

---

## Solusinya: BedrockBundler

Plugin yang **membaca pack ItemsAdder dan mengubahnya jadi Bedrock otomatis**,
lalu menampilkan furniture `item_display` ke pemain Bedrock.

> *"Makes ItemsAdder content visible to Bedrock players who join through
> Geyser. ItemsAdder only draws its content with a Java resource pack, so
> Bedrock players normally see plain paper, note blocks and missing
> furniture. BedrockBundler reads the pack ItemsAdder generates and converts
> it **on your server**."*

### Yang dikerjakan otomatis

| | keterangan |
|---|---|
| Item 2D | ikon datar |
| Item 3D | geometri Bedrock + attachable (tangan & punggung) |
| **Furniture (`item_display`)** | **posisi, rotasi, skala ikut entitas Java** |
| Armor | lengkap |
| Glyph | font Bedrock |

### Batasnya — baca ini sebelum pasang

| hal | status |
|---|---|
| Furniture `item_display` | ✅ didukung |
| Furniture `armor_stand` | ❌ **tidak** (masih masalah kita) |
| Furniture `item_frame` | ❌ tidak |
| Warna dye | ❌ tidak |
| Server | Paper 1.21.4+ / Purpur / Leaf |
| Java | 21+ |
| Geyser | 2.11.0+ |
| ItemsAdder | 4.0.x |

**Penting:** plugin ini **tidak** menolong FurnitureLib. 72 model itu tetap
armor stand. Yang ditolong hanya furniture **ItemsAdder yang di-set
`item_display`** — dan di server kamu sekarang **belum ada satu pun**.

---

## Link download (langsung, tanpa login)

Versi terbaru **v0.2.1-beta** (21 Nov 2026). Ketiga link sudah saya cek:
HTTP 302 → CDN, artinya valid dan bisa langsung diunduh.

**1. Plugin utama** — taruh di `plugins/`
```
https://github.com/al2wastaken/BedrockBundler/releases/download/v0.2.1-beta/BedrockBundler-0.2.1.jar
```
677 KB

**2. Geyser extension** — taruh di `plugins/Geyser-Spigot/extensions/`
```
https://github.com/al2wastaken/BedrockBundler/releases/download/v0.2.1-beta/BedrockBundlerExtension-0.2.1.jar
```
495 KB

**3. (opsional) CLI** — untuk konversi offline tanpa server
```
https://github.com/al2wastaken/BedrockBundler/releases/download/v0.2.1-beta/BedrockBundler-cli-0.2.1.jar
```
830 KB

Semua rilis berlabel **beta**. Backup server dulu.

---

## Cara pasang

1. **Backup** `plugins/ItemsAdder/` dan `plugins/Geyser-Spigot/`.

2. Taruh kedua jar:
```
plugins/BedrockBundler-0.2.1.jar
plugins/Geyser-Spigot/extensions/BedrockBundlerExtension-0.2.1.jar
```

3. Pastikan di `plugins/Geyser-Spigot/config.yml`:
```yaml
enable-custom-content: true
```

4. Ubah furniture ItemsAdder ke `item_display`. Contoh `draculaset.yml`:
```yaml
  dracula_chest:
    behaviours:
      furniture:
        entity: item_display      # <- tambahkan baris ini
        fixed_rotation: true
        hitbox: { height: 1, width: 1, length: 1 }
```

5. Start server → jalankan `/iazip` → **restart**.

6. Cek: `/bedrockbundler status`

```yaml
furniture:
  enabled: true
```

---

## Kenapa ini lebih baik dari pack armor stand saya

| | pack armor stand saya | BedrockBundler |
|---|---|---|
| Sumber furniture | tumpukan 2.522 armor stand | 1 entitas `item_display` |
| Tekstur | item vanilla ditata | **model + tekstur sendiri** |
| Bisa diklik | ❌ hitbox 0×0 | ✅ hitbox mengikuti model |
| Beban server | 2.522 entitas | 1 entitas per furniture |
| Status | eksperimen, belum teruji | beta, diuji penulisnya |

Kalau kamu mau furniture yang **benar** — bukan tambalan — jalurnya ini.

---

## Yang harus kamu putuskan

FurnitureLib **tidak punya opsi `item_display`**. Jadi:

| pilihan | akibat |
|---|---|
| **A. Pakai ItemsAdder saja** | 3 furniture sekarang, tapi bisa diperbanyak. Jalan di Bedrock. |
| **B. Tetap FurnitureLib** | 72 model, tapi mati total di Bedrock |
| **C. Dua-duanya** | ItemsAdder untuk Bedrock, FurnitureLib untuk Java |

Saya sarankan **A**: pindahkan model yang penting ke ItemsAdder dengan
`item_display`, lalu pakai BedrockBundler.

Kalau kamu punya file model FurnitureLib (`.dModel` — 72 berkas itu **ada**
di `deliverables/furniturelib/models/`), model itu bisa dijadikan bahan
membuat furniture ItemsAdder. Tapi itu pekerjaan desain, bukan pekerjaan pack:
2.522 posisi armor stand harus disusun ulang jadi model 3D.

---

## Ringkas

| pertanyaan | jawaban |
|---|---|
| Ada furniture bertextur untuk Bedrock? | **ya** — `item_display` + BedrockBundler |
| Bisa otomatis? | **ya**, plugin mengkonversi pack |
| Menolong FurnitureLib? | **tidak** — harus pindah ke ItemsAdder |
| Server kamu siap? | ItemsAdder 4.0.x ✅, Geyser 2.11+ perlu dicek |
