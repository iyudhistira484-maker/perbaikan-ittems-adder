# Plugin pengganti — Java **dan** Bedrock

Dijawab 2026-12-12 untuk: *"cariikan plugins pengganti woilah"*

Jawaban singkat, lalu buktinya.

---

## Jawaban singkat

**Plugin furniture yang perlu diganti cuma SATU: FurnitureLib.**
Penggantinya **ItemsAdder furniture** — dan itu sudah kamu punya.

Kamu **tidak perlu beli plugin baru** untuk furniture.

---

## Kenapa

Saya bandingkan 4 ekosistem. Kolom paling kanan yang menentukan:

| plugin | Java | Bedrock | harga | impor 49 pack kamu? |
|---|---|---|---|---|
| **ItemsAdder** (punya kamu) | ✅ | ✅ BedrockBundler / GeyserDisplayEntity | sudah lunas | — |
| **CraftEngine** | ✅ | ✅ **extension Geyser resmi** | gratis (GPL-3.0) | ❌ **tidak bisa** |
| **Oraxen** | ✅ | ✅ OraxenBedrock + GeyserDisplayEntity | gratis | ❌ **tidak bisa** |
| **Nexo** | ✅ | ✅ tapi butuh addon Scaffolding **berbayar** + layanan konverter online | ~$16 + addon | ❌ **tidak bisa** |

**Colom terakhir itu yang membunuh rencana ganti plugin.**

Masing-masing WordPress-like ini **tidak bisa mengimpor pack** satu sama lain.
Kalau kamu pindah ke CraftEngine/Oraxen/Nexo:

```
49 folder ItemsAdder  ->  harus ditulis ulang manual
  - armor (dracula, vladimir, mage, paladin, warrior, monk, summoner...)
  - senjata (bow of light, spear of light, celestial scythe, gale glaive...)
  - cosmetics, pride/lust/wrath/gluttony/...
  - 2.118 definisi model / 2.832 part / 66.682 face
  - 489 CustomModelData di premium.json
  - 124.444 B premium.json
```

Itu bukan migrasi. Itu **kerja ulang dari nol**, dan lisensi ItemsAdder-mu
jadi hangus.

CraftEngine cuma nyebut "itemsadder" di **1 berkas** — dan itu di
`build.gradle.kts`, bukan kode importer.

---

## Yang beneran perlu diganti

| sekarang | ganti jadi | biaya | hasil |
|---|---|---|---|
| **FurnitureLib** (2.522 armor stand, 0 model 3D) | **ItemsAdder furniture `item_display`** | **Rp0** | Java ✅ Bedrock ✅ |
| furniture pack (tidak ada) | **Furniture plus** (gratis) atau pack berbayar | Rp0 | Java ✅ Bedrock ✅ |
| — | **BedrockBundler** atau **GeyserDisplayEntity** | Rp0 | yang bikin Bedrock lihat |

Total belanja: **Rp0**.

---

## Kalau kamu tetap mau ganti ekosistem

Kalau kamu memang benci ItemsAdder dan siap kerja ulang, ini yang terbaik:

### CraftEngine — pilihan terbaik kalau nekat ganti

```
https://modrinth.com/plugin/craftengine
```

**Kenapa menang:**
- Furniture = `item_display` **bawaan**, bukan opsi
- Punya **extension Geyser sendiri**, dibuat oleh developernya sendiri:
  `https://github.com/Xiao-MoMi/craft-engine/releases/download/26.11/craft-engine-geyser-extension-26.11-1130.jar` (7.096.662 B)
- Bukan extension pihak ketiga yang bisa ditinggal — ini resmi, ikut rilis plugin
- Gratis, open source GPL-3.0, 320 ⭐, rilis 26.11 (27 Nov 2026)
- Paper / Folia / Purpur, MC 1.20 → 26.3
- Bukti furniture bekerja: `item_display` + `INTERACTION`/`shulker` hitbox + seat

**Kenapa tetap tidak saya sarankan:** 49 pack-mu hilang.

### Oraxen — alternatif gratis

```
https://modrinth.com/plugin/oraxen
```
Rilis `v1.222.1` (9 Des 2026). Butuh `OraxenBedrock` + `GeyserDisplayEntity`.
Dokumentasi resmi Oraxen menyebut furniture = "🟠 Requires GeyserDisplayEntity".
Sama: tanpa importer ItemsAdder.

### Nexo — jangan, untuk kasusmu

Kontrol Bedrock-nya di balik **addon Scaffolding berbayar** + converter hosted.
Kamu sudah punya jalan gratis di ItemsAdder. Bayar dua kali tidak masuk akal.

---

## Rekomendasi mati-matian

**Jangan ganti plugin.** Kamu akan kehilangan 49 pack RPG untuk memperbaiki
sesuatu yang ItemsAdder sudah bisa.

Lakukan ini, beres:

```
1. FurnitureLib-off                     (matikan, 2.522 armor stand)
2. Pasang furniture pack  ->  /iazip     (semua item_display)
3. BedrockBundler  atau  GeyserDisplayEntity
4. Selesai. Java ✅ Bedrock ✅
```

Detail langkah + link ada di `docs/FURNITURE-JAVA-DAN-BEDROCK.md`.

---

## Kalau kamu masih mau ganti juga

Satu pertanyaan saja: **49 pack ItemsAdder-mu — rela ditulis ulang?**

- **Tidak** → kita jalan dengan ItemsAdder. Saya siapkan skripnya sekarang.
- **Ya** → saya susun peta migrasi ItemsAdder → CraftEngine, pack per pack.

Saya tidak akan menyarankan yang kedua tanpa kamu bilang begitu.
