# Setup Bedrock — Panduan Tuntas

Satu halaman. Dari nol sampai pemain Bedrock lihat furniture.

**Waktu:** ~15 menit + restart server
**Risiko:** rendah (tidak menghapus apa pun)

---

## Isi 4 bagian

| # | Bagian | Perintah |
|---|---|---|
| 1 | Geyser bisa menerima Bedrock | (tanpa perintah) |
| 2 | Ekstensi CraftEngine terpasang | (tanpa perintah) |
| 3 | `.cedata` dibuat | `/ce reload all` |
| 4 | Server restart & uji | `/stop` |

Lompati bagian yang sudah beres — tapi **cek dulu**, jangan dikira-kira.

---

## BAGIAN 1 — Geyser bisa menerima Bedrock

**Cek dulu, jangan diulang kalau sudah jalan.**

Di console server, cari:

```
[Geyser-Spigot] Started Geyser on 0.0.0.0:25568
Built-in signaling started on http://0.0.0.0:25568
```

Kalau **sudah ada** → bagian 1 selesai, lanjut bagian 2.

Kalau **belum**, ada 3 syarat keras:

| Syarat | Nilai | Kenapa |
|---|---|---|
| ViaVersion | **≥ 5.12.0** | Geyser mengaku client Java 26.3 (protocol 777), Paper 1.21.11 cuma 774 |
| Port | **25568** | allocation server 25567–25569, default 19132 tidak sampai |
| `transport` | **nethernet** | Bedrock 26.60 menghapus RakNet |

Plus di **Oracle Cloud → Security List**:

```
Ingress  TCP  0.0.0.0/0  25568
Ingress  UDP  0.0.0.0/0  25568
```

Config Geyser minimal:

```yaml
bedrock:
  address: 0.0.0.0
  port: 25568
  transport: nethernet
  clone-remote-port: false
  broadcast-port: 25568
  server-name: "CipisMP"
  signaling:
    mode: builtin

auth-type: floodgate
```

Detail lengkap: `docs/SETUP-GEYSER.md`

---

## BAGIAN 2 — Ekstensi CraftEngine

### 2a. Unduh

https://github.com/Xiao-MoMi/craft-engine/releases

Ambil rilis yang **sama dengan versi CraftEngine kamu**, aset:

```
craft-engine-geyser-extension-26.11-1130.jar
```

Cek versi core kamu dulu:

```
/ce version
```

atau lihat nama file `plugins/CraftEngine-*.jar`.

⚠️ **Versi ekstensi harus sama dengan core.** Beda versi → `.cedata`
bisa ditolak saat dimuat.

### 2b. Taruh di sini

```
plugins/Geyser-Spigot/extensions/craft-engine-geyser-extension-26.11-1130.jar
```

Bukan di `plugins/`. Bukan di `plugins/Geyser-Spigot/`. Harus di
**`extensions/`**.

### 2c. Cek terbaca

Restart server, cari di console:

```
[Geyser-Spigot] Loading extension craft-engine-geyser-extension
```

Kalau baris itu tidak muncul → JAR salah tempat atau versi Geyser terlalu tua.

---

## BAGIAN 3 — Buat `craftengine.cedata`

`cedata` = ZIP berisi **pack Bedrock lengkap + data registrasi entitas**.
Dibuat sendiri oleh CraftEngine.

### 3a. Buka config

```
plugins/CraftEngine/config.yml
```

### 3b. Cari 4 baris ini (sekitar baris 38–41)

```yaml
      # - type: generate_bedrock_pack
      #   input: "./generated/resource_pack.zip"
      #   output: "../Geyser-Spigot/extensions/craftengine/data/craftengine.cedata"
      #   protection: false  # requires premium version
```

### 3c. Hapus `# ` di depan keempat baris

**Jangan geser spasi apa pun.** Hasilnya:

```yaml
        - type: generate_bedrock_pack
          input: "./generated/resource_pack.zip"
          output: "../Geyser-Spigot/extensions/craftengine/data/craftengine.cedata"
          protection: false
```

### 3d. Kalau folder Geyser kamu namanya bukan `Geyser-Spigot`

Cek dulu:

```bash
ls plugins/ | grep -i geyser
```

Kalau hasilnya `Geyser` (tanpa `-Spigot`), ganti `output`:

```yaml
          output: "../Geyser/extensions/craftengine/data/craftengine.cedata"
```

### 3e. Reload

```
/ce reload all
```

### 3f. Cek file-nya

```bash
ls -lh plugins/Geyser-Spigot/extensions/craftengine/data/craftengine.cedata
```

| Hasil | Artinya |
|---|---|
| File ada, ratusan KB – beberapa MB | ✅ berhasil |
| File tidak ada | step gagal — lihat console, cari error |
| `No such file or directory` | nama folder Geyser salah (3d) |

---

## BAGIAN 4 — Restart & uji

### 4a. Restart penuh

```
/stop
```

lalu start lagi.

> **Ini bukan opsional.** `.cedata` dibaca **saat Geyser mulai**
> (`onDefineResourcePacks` → `event.register(resourcePack)`).
> `/ce reload all` saja tidak cukup.

### 4b. Uji dari Bedrock

1. Join lewat `140.245.99.8:25568`
2. **Terima resource pack** saat diminta (jangan ditolak)
3. Tunggu download selesai, lalu masuk dunia

### 4c. Ambil furniture

```
/ce item get iadeco:white_bar_chair
```

Pasang di tanah → harus terlihat kursi 3D, bukan kotak ungu.

Klik kanan → duduk.

---

## Cara kerja singkat (biar paham, bukan hafal)

```
CraftEngine core                     Geyser + ekstensi
      │                                      │
      ├─ generate_bedrock_pack ──► craftengine.cedata  (ZIP)
      │      isi: pack Bedrock + registrasi entitas
      │                                      │
      │                              Geyser mulai → baca .cedata
      │                                      │
      │                              daftarkan entitas kustom Bedrock
      │                              daftarkan pack ke pemain
      │                                      │
      └──── kirim data furniture ──────────► pemain Bedrock lihat model
```

Furniture kita pakai `item_display` (80/80). Ekstensi mendaftarkan
entitas Bedrock pengganti lewat `CustomEntityDefinition`, lalu memetakan
tiap item ke modelnya. Seat ditangani `TextPassengerSeats`.

---

## Kalau gagal — tabel gejala

| Gejala | Penyebab | Perbaikan |
|---|---|---|
| Extensi tidak muncul di log | JAR salah tempat | taruh di `extensions/` (2b) |
| `/ce reload all` menolak config | indentasi / ada tab | `grep -Pn "\t" config.yml` |
| `.cedata` tidak dibuat | step belum aktif | cek 3c |
| `.cedata` ada tapi tak dipakai | belum restart penuh | 4a |
| Furniture tidak muncul | `.cedata` tidak dimuat | lihat log Geyser saat start |
| Kotak ungu | tekstur tidak terekspor | pastikan step **setelah** `zip` |
| Item bisa dilihat, tidak bisa dipasang | pack item tidak terkirim | `bedrock.item.creative-inventory-packet.enable: true` |
| Duduk tapi posisi ngawur | offset seat | sebut nama itemnya |

---

## Yang bisa saya pastikan vs tidak

**Bisa saya pastikan** (dari kode sumber, bukan tebakan):

- jalur entitas kustom Bedrock ada
- seat/duduk ditangani
- `.cedata` mandiri, pack Java tidak perlu dikirim terpisah
- urutan generate → zip → bedrock pack benar
- restart wajib (bukan reload)

**Tidak bisa saya pastikan** (tidak ada Minecraft di sandbox):

- apakah model 3D ter-render sempurna
- apakah tinggi/posisi sama persis dengan Java
- apakah duduknya pas

Kalau ada yang meleset di dua hal terakhir, kirim nama itemnya — saya
punya angka geometri tiap model dan bisa sesuaikan.

---

## File terkait

| File | Isi |
|---|---|
| `docs/SETUP-GEYSER.md` | bagian 1 lebih detail |
| `docs/BEDROCK-CARA-PASANG-CONFIG.md` | indentasi config |
| `docs/FURNITURE-BEDROCK-LANGKAH.md` | kenapa FurnitureLib gagal, CE tidak |
| `docs/CRAFTENGINE-GRATIS-BEDROCK.md` | pasang paket furniture Java |

---

## Config kamu — sudah saya periksa & perbaiki

Config yang kamu kirim **versi 148**, isinya sudah benar dan lengkap:

| Bagian | Nilai | Status |
|---|---|---|
| `bedrock.enable` | `true` | ✅ |
| `bedrock.item.creative-inventory-packet.enable` | `true` | ✅ |
| `bedrock.container.pocket-layout` | `classic` | ✅ |
| `bedrock.display-entity.dye-max-layers` | `6` | ✅ |
| `resource-pack.validation.*` | semua `true` | ✅ |
| `resource-pack.optimization` | aktif | ✅ |
| `delivery.kick-if-declined` | `true` | ✅ |

Satu-satunya yang kurang: **step `generate_bedrock_pack`, masih dikomentari.**

### ⚠️ Jangan cuma hapus `#` — indentasinya jadi salah

Baris aslinya 6 spasi + `# ` (2 karakter) = konten di kolom 8. Kalau `#`
saja yang dihapus, kontennya jadi kolom **7** — kurang 1 spasi.

```
SALAH:  7 spasi -> '       - type: generate_bedrock_pack'
BENAR:  8 spasi -> '        - type: generate_bedrock_pack'
```

YAML lalu menganggap `input`/`output` bukan milik step itu.

### Cara aman: ganti dengan 2 spasi

| Baris | Jadi |
|---|---|
| `      # - type: ...` | `        - type: generate_bedrock_pack` |
| `      #   input: ...` | `          input: "..."` |
| `      #   output: ...` | `          output: "..."` |
| `      #   protection: false` | `          protection: false` |

`# ` (2 karakter) → **2 spasi**.

### Atau pakai file yang sudah saya siapkan

**https://drive.google.com/file/d/1BmvW07cYKN6JW8p8U9kAq8osXAfuVT_j/view**

Isi: `config-craftengine-BEDROCK.yml` — config kamu, dengan step Bedrock
sudah aktif di baris 38–41.

Cara pakai:

```bash
# backup dulu
cp plugins/CraftEngine/config.yml plugins/CraftEngine/config.yml.bak

# timpa
cp config-craftengine-BEDROCK.yml plugins/CraftEngine/config.yml
```

Sudah divalidasi: `steps` = 6 (`generate`, `validate`, `zip`, `upload`,
`send_pack`, `generate_bedrock_pack`).

### Catatan: `protection: true` di step `zip`

Hasil parse YAML menunjukkan step `zip` punya `protection: true`
(bukan false). Itu karena di config bawaan CraftEngine, baris

```yaml
      #   protection: true  # requires premium version
```

posisinya **sejajar dengan `path`**, bukan di dalam komentar blok. Jadi
kalau `#` di baris itu juga dihapus, nilainya jadi `true`.

**Aman** — di kode:

```java
this.protection = protection && VersionHelper.PREMIUM;
```

Kalau bukan Premium, CraftEngine otomatis mematikannya. Tidak error.
Tapi kalau kamu Premium, ini akan mengaktifkan proteksi pack — mungkin
bukan yang kamu mau.

Di file yang saya siapkan, baris itu **tetap dikomentari**, jadi aman.

---

## Hasil `/ce reload all` kamu — 2026-12-13 02:09

### ✅ BERHASIL

```
Generating Bedrock resource pack…
Generated the Bedrock resource pack and extension data
  in /home/container/plugins/Geyser-Spigot/extensions/craftengine/data/craftengine.cedata
  in 3030 ms.
```

`.cedata` **sudah jadi** di path yang benar. Step `generate_bedrock_pack`
aktif dan tidak error.

`Loaded furniture in 6.18ms (86)` — 86 karena termasuk furniture bawaan
CraftEngine + 80 milik kita.

### ⚠️ 3 furniture DILEWATI — tidak akan muncul di Bedrock

```
Skipped Bedrock item variant ce:iadeco/dark_throne
  for model iadeco:dark_throne at $.model:
  Display scale is outside the Bedrock range [0, 4] in HEAD: (6.267...)

Skipped Bedrock item variant ce:starlight/starlight_chest
  ... in FIXED: (5.719...)

Skipped Bedrock item variant ce:vladimir_pack/vladimir_chest
  ... in FIXED: (4.363...)
```

Artinya **3 item ini tidak akan muncul sama sekali** di Bedrock:

| Item | Penyebab |
|---|---|
| `iadeco:dark_throne` | HEAD scale 6.267 |
| `starlight:starlight_chest` | FIXED scale 5.719 |
| `vladimir_pack:vladimir_chest` | FIXED scale 4.363 |

### Kenapa bisa lewat batas

Bedrock menolak `display scale` di luar **[0, 4]**. Yang diuji **bukan**
scale mentah, tapi:

```
scale_diuji = display.scale / geometryScale
```

`geometryScale` = faktor pengecilan yang dipakai CraftEngine saat model
terlalu besar untuk batas blok Bedrock (`MAX_GEOMETRY_SIZE = 30 px`,
`MAX_CENTER_DISTANCE = 22 px`).

Jadi model dengan `display.fixed.scale = 4` **tetap bisa ditolak** kalau
geometrinya juga dikecilkan.

Diverifikasi: `dark_throne` → `4 / 0.63830 = 6.267` = **persis** angka di
log kamu. Rumusnya benar.

### Perbaikan: v9

**https://drive.google.com/file/d/1s5AnU2bml_gZVoLQqXOCW_gMW2Z3nmag/view**

Konverter sekarang membatasi scale supaya rasionya ≤ 4:

```
[scale] dark_throne: head:6.27->4.00
[scale] chest: head:4.02->4.00, fixed:5.84->4.00
[scale] vladimir_pack_vladimir_chest: fixed:4.18->4.00
```

Geometri model **tidak diubah** — hanya nilai display. Model lain
(101 total) dicek: **0 yang masih di atas batas**.

### ⚪ WARN lain — bukan masalah kita

Semua ini berasal dari **pack bawaan CraftEngine**, bukan furniture kita:

| WARN | Jumlah | Perlu tindakan? |
|---|---|---|
| `Skipped block default:*: Weighted block models are unsupported` | 11 | ❌ bukan kita |
| `States sharing minecraft:barrier[...] have conflicting...` (sofa, table_lamp) | 21 | ❌ bukan kita |
| `Skipped Bedrock override for vanilla item minecraft:arrow` | 1 | ❌ bukan kita |
| `Scaled the Bedrock model for block default:palm_pressure_plate` | 1 | ❌ bukan kita |

Kata `default:` = namespace pack bawaan CraftEngine.

### Langkah selanjutnya

1. Pasang v9 (ganti folder `furniture/`)
2. `/ce reload all`
3. **`/stop` lalu start** ← wajib, `.cedata` dibaca saat Geyser mulai
4. Join Bedrock, terima pack
5. `/ce item get iadeco:dark_throne` → sekarang harus muncul

Kalau 3 item itu tetap tidak muncul, kirim log-nya lagi — saya cek apakah
`Skipped Bedrock item variant`-nya masih ada.

---

## Update v10 — 2026-12-13 02:13

### Hasil `/ce reload all` kedua

```
Generated the Bedrock resource pack and extension data in 1596 ms.  ✅
```

Dari **3** furniture yang di-skip, tinggal **1**:

```
Skipped Bedrock item variant ce:vladimir_pack/vladimir_chest
  ... in FIXED: ( 4.180E+0  4.180E+0  4.180E+0)
```

`dark_throne` dan `starlight_chest` **sudah lolos**. Berarti arah
perbaikannya benar, cuma `geometryScale` saya masih meleset 0.19.

### Kenapa v9 masih meleset

Saya awalnya menghitung `geometryScale` dari `from`/`to` mentah. Itu
salah, karena CraftEngine menghitungnya dari geometri Bedrock hasil
`convert()` — dan kubus yang **dirotasi** melebar melewati `from..to`.

(`vladimir_chest` punya 76 elemen, **semuanya** punya `rotation`.)

### Rumus yang benar (v10)

Port persis dari `BedrockElementGeometry.fittingScale`:

1. Untuk tiap elemen: ambil 8 sudut kubus
2. Putar tiap sudut di `rotation.origin` dengan `rotationZYX`
3. Ambil AABB gabungan
4. Terapkan `MAX_GEOMETRY_SIZE = 30`, `MAX_CENTER_DISTANCE = 22`

Diuji ke **3 angka di log kamu**:

| Model | Hitung | Log | |
|---|---|---|---|
| `dark_throne` | 6.267 | 6.267 | ✅ |
| `starlight_chest` | 5.719 | 5.719 | ✅ |
| `vladimir_chest` | 4.363 | 4.363 | ✅ |

**3/3 cocok dalam 0.001** — artinya rumusnya sudah identik.

### v10

**https://drive.google.com/file/d/1vlut2UkSOY-sIltJSY2vZnXRhcmooZM4/view**

```
[scale] dark_throne: head:6.27->4.00
[scale] chest: fixed:5.72->4.00
[scale] vladimir_pack_vladimir_chest: fixed:4.36->4.00
```

Dicek **547 display** di **101 model**: **0** yang masih di atas batas.

### Langkah

1. Pasang v10 (ganti folder `furniture/`)
2. `/ce reload all`
3. Pastikan **tidak ada lagi** baris `Skipped Bedrock item variant ... Display scale`
4. **`/stop` lalu start**
5. Join Bedrock → `/ce item get iadeco:dark_throne`

Setelah v10, seluruh `Skipped block default:*` **boleh diabaikan** — itu
pack bawaan CraftEngine, bukan furniture kita.

---

## Update v11 — 2026-12-13 02:21

### Hasil reload ketiga

```
Generated the Bedrock resource pack and extension data in 1403 ms.  ✅
```

Dari **1** furniture tinggal... **1** lagi. Tapi kali ini angkanya beda:

```
Skipped Bedrock item variant ce:starlight/starlight_chest
  ... FIXED: ( 4.000E+0  4.000E+0  4.000E+0)
```

**Persis 4.000** — dan tetap ditolak.

### Kenapa 4.000 masih ditolak

Bedrock menolak `> 4`. Kalau nilainya **tepat 4.0**, seharusnya lolos.

Tapi lihat: `4.000E+0` itu **hasil pembulatan tampilan** — nilai aslinya
`4.00023`. Dan kenapa bisa lewat sedikit? Karena port Python saya
menghitung `geometryScale` meleset **0.0056%** dari Java:

```
geo Python  : 0.69946241
geo CE      : 0.69942298   (dari 4/5.719)
selisih     : +3.94e-05
```

Bukan `float32` — sudah saya uji, bedanya cuma 3e-8. Ini beda urutan
operasi.

**Intinya: batas 4.0 tidak punya ruang sama sekali.** Error sekecil apa
pun langsung membuatnya ditolak.

### Perbaikan: batas 3.9

Margin 2.5% dari batas keras. Jauh melebihi error pembulatan mana pun.

Yang kena **8 display di 7 model**:

```
chest: fixed 4.00->3.90, head 3.93->3.90
dark_throne: head 6.27->3.90
vladimir_chest: fixed 4.36->3.90
chandeliers (hitam, hitam-merah, putih): head 4.00->3.90
```

### ⚠️ Yang berubah cuma tampilan di tangan/rak

Semua yang kena adalah slot **`head`** dan **`fixed`**:

| Slot | Artinya |
|---|---|
| `head` | tampilan saat item dipegang di kepala / di item frame |
| `fixed` | tampilan di rak item frame |

**Ukuran furniture di dunia tidak berubah sama sekali** — itu pakai
`ground`, dan tidak ada satu pun yang kena.

Kalau pun ada yang sedikit lebih kecil saat dipegang, itu wajar dan tidak
mengganggu.

### v11

**https://drive.google.com/file/d/17UKuWlmeAPqGpHuZHgk-K10nPEsF5wCF/view**

Dicek **547 display** di **101 model**:

| Ambang | Jumlah |
|---|---|
| Rasio tertinggi | **3.90000** |
| > 4.0 (batas keras) | **0** |
| > 3.95 (ruang aman) | **0** |

### Langkah

1. Pasang v11
2. `/ce reload all`
3. Cari kata `Display scale` di log → **harus 0 baris**
4. `/stop` lalu start
5. Join Bedrock → `/ce item get iadeco:dark_throne`

Setelah ini, **satu-satunya WARN yang tersisa** adalah `Skipped block
default:*` — itu pack bawaan CraftEngine, bukan furniture kita. Abaikan.

---

## ✅ v11 BERSIH — 2026-12-13 02:24

```
Generating Bedrock resource pack…
Generated the Bedrock resource pack and extension data
  in .../craftengine.cedata in 1700 ms.
```

**Tidak ada satu pun baris `Skipped Bedrock item variant`.**
Kedelapan puluh furniture ikut masuk ke pack Bedrock.

### Rekap perjalanan

| Waktu | Versi | Furniture di-skip |
|---|---|---|
| 02:09 | v8 | 3 — dark_throne, starlight_chest, vladimir_chest |
| 02:13 | v9 | 1 — vladimir_chest |
| 02:21 | v10 | 1 — starlight_chest (dilaporkan 4.000E+0) |
| **02:24** | **v11** | **0** ✅ |

### Sisa WARN — semua dari pack bawaan CraftEngine

Yang masih muncul semuanya berawalan `default:` atau `minecraft:`:

| WARN | Asal |
|---|---|
| `Skipped block default:fairy_flower/flame_cane/pebble/reed/magma_plant` | `default:` |
| `Skipped block default:sofa`, `default:table_lamp`, `default:togglable_light_block` | `default:` |
| `Scaled the Bedrock model for block default:palm_pressure_plate` | `default:` |
| `Skipped Bedrock override for vanilla item minecraft:arrow` | `minecraft:` |

**Tidak ada satu pun** yang berawalan `iadeco:`, `starlight:`,
`vladimir_pack:`, atau namespace furniture kita. Abaikan semuanya.

### ⚠️ LANGKAH YANG MENENTUKAN — jangan dilewat

`.cedata` **sudah digenerate**, tapi **belum dibaca Geyser.**

Buktinya: CraftEngine bilang "Generated ... in 1700 ms", bukan
"loaded". File `.cedata` dibaca di `onDefineResourcePacks`, yang jalan
**saat Geyser mulai** — bukan saat `/ce reload all`.

```
/stop
```

lalu start ulang server.

Kalau cuma `/ce reload all`, Bedrock akan tetap memakai `.cedata` lama
(dari v8) dan 3 furniture itu **masih hilang**.

### Cek setelah restart

```bash
ls -lh plugins/Geyser-Spigot/extensions/craftengine/data/craftengine.cedata
```

Tanggal modifikasinya harus **02:24** (bukan 02:09).

### Uji di Bedrock

```
/ce item get iadeco:dark_throne
/ce item get starlight:starlight_chest
/ce item get vladimir_pack:vladimir_chest
```

Ketiganya dulu yang hilang. Sekarang harus muncul.

Lalu uji furniture biasa:
```
/ce item get iadeco:white_bar_chair
```
Taruh di lantai → harus ikut duduk (44 kursi punya seat).

### Kalau masih hilang

Kirim output ini:
```bash
/ce version
ls -l plugins/Geyser-Spigot/extensions/
```

Yang dicek: versi ekstensi **harus sama** dengan versi core.
Core 26.11 → `craft-engine-geyser-extension-26.11-*.jar`.
Kalau beda, `.cedata` ditolak saat dimuat.
