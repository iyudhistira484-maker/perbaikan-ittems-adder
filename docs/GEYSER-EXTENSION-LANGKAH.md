# Ekstensi Geyser Terpasang — Langkah Selanjutnya

Ekstensi `.jar` di `plugins/Geyser-Spigot/extensions/` **belum cukup**.
Ekstensi itu cuma pembaca. Datanya (`craftengine.cedata`) belum ada.

CraftEngine harus **membuat** file itu dari pack yang sudah di-generate.

---

## Cek dulu: extension-nya terbaca?

Start server, cari di console:

```
[Geyser-Spigot] Loading extension craft-engine-geyser-extension
```

Kalau tidak muncul, JAR-nya tidak di folder yang benar. Harus:

```
plugins/Geyser-Spigot/extensions/craft-engine-geyser-extension-26.11-1130.jar
```

Bukan di `plugins/`, bukan di subfolder lain.

---

## JALUR A — Workflow terpisah (disarankan)

Keuntungan: pack Java yang sudah jalan **tidak terganggu**. Bedrock digenerate
manual kapan pun kamu mau.

### 1. Buka `plugins/CraftEngine/config.yml`

Cari bagian:

```yaml
resource-pack:
  workflows:
    default:
      steps:
        ...
```

### 2. Tambahkan workflow `bedrock` (sejajar `default`)

```yaml
resource-pack:
  workflows:
    default:
      steps:
        # ... punya kamu, JANGAN diubah ...
    bedrock:                    # <- tambahkan ini
      steps:
        - type: generate
        - type: validate
        - type: zip
          path: ./generated/resource_pack.zip
        - type: generate_bedrock_pack
          input: ./generated/resource_pack.zip
          output: ../Geyser-Spigot/extensions/craftengine/data/craftengine.cedata
          protection: false
```

**Perhatikan indentasi.** `bedrock:` harus **sejajar** dengan `default:` —
dua spasi di bawah `workflows:`.

### 3. Reload

```
/ce reload all
```

### 4. Generate pack Bedrock

```
/ce workflow bedrock
```

Tunggu sampai console menampilkan selesai.

### 5. Cek file-nya ada

```
plugins/Geyser-Spigot/extensions/craftengine/data/craftengine.cedata
```

Kalau file ini ada dan ukurannya lebih dari beberapa KB → berhasil.

### 6. Restart server

`.cedata` dibaca **saat Geyser start**, bukan saat reload. Jadi:

```
/stop
```
lalu start lagi.

### 7. Tes dari Bedrock

Join pakai Bedrock → terima resource pack → `/ce item get iadeco:white_chair`.

---

## JALUR B — Sisipkan ke workflow default

Kalau kamu mau Bedrock ikut ter-generate otomatis tiap `/ce reload all`.

Tambahkan **di akhir** `resource-pack.workflows.default.steps`, sejajar `zip`:

```yaml
        - type: generate_bedrock_pack
          input: ./generated/resource_pack.zip
          output: ../Geyser-Spigot/extensions/craftengine/data/craftengine.cedata
          protection: false
```

Lalu `/ce reload all` dan restart.

Kekurangan: setiap reload, file `.cedata` ditulis ulang. Kalau pack-nya besar
bisa memperlambat reload.

---

## Kalau `output` gagal ditulis

Path `../Geyser-Spigot/...` dihitung **relatif dari `plugins/CraftEngine/`**.
Jadi:

```
plugins/CraftEngine/../Geyser-Spigot/extensions/...
= plugins/Geyser-Spigot/extensions/...
```

Itu benar **kalau** folder Geyser kamu bernama `Geyser-Spigot`.

Cek nama aslinya:

```
plugins/Geyser-Spigot/     <- biasanya ini
plugins/Geyser/            <- kadang ini
```

Kalau beda, sesuaikan `output`-nya. Contoh kalau foldernya `Geyser`:

```yaml
          output: ../Geyser/extensions/craftengine/data/craftengine.cedata
```

Folder `extensions/craftengine/data/` dibuat sendiri oleh CraftEngine —
kamu tidak perlu membuatnya manual.

---

## Gejala & perbaikan

| Gejala | Penyebab | Perbaikan |
|---|---|---|
| `/ce workflow bedrock` → "unknown workflow" | Workflow belum ke-load / indentasi salah | Cek `bedrock:` sejajar `default:`, lalu `/ce reload all` |
| Tidak ada `craftengine.cedata` | `output` path salah | Cek nama folder Geyser, sesuaikan path |
| File ada tapi Bedrock tetap tidak lihat furniture | Server belum restart | Restart penuh, bukan reload |
| Extension tidak muncul di log | JAR salah tempat | Harus di `plugins/Geyser-Spigot/extensions/` |
| Bedrock lihat item tapi tidak bisa dipasang | Versi ekstensi ≠ versi CraftEngine | Samakan versi (26.11) |
| Furniture Java normal, Bedrock kosong | `.cedata` belum di-generate | Jalankan `/ce workflow bedrock` |

---

## Urutan ringkas

```
1. Cek log: extension ter-load?
2. Tambah workflow bedrock di config.yml
3. /ce reload all
4. /ce workflow bedrock
5. Cek craftengine.cedata ada
6. Restart server
7. Join Bedrock, terima pack, tes
```

Yang paling sering kelewat: **langkah 6**. `.cedata` hanya dibaca saat
Geyser start, jadi reload saja tidak cukup.
