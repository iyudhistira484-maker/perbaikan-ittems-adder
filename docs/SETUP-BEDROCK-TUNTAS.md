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
