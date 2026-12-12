# LANGKAH SEKARANG — Pasang Furniture (93 item)

Deliverable: **`deliverables/PLUGINS-FURNITURE-91-FINAL.zip`** (291 KB)
Download: https://drive.google.com/file/d/1ed5R2faBjLEdm05DyB0bdst9ur0rT4J7/view

---

## Langkah

### 1. Backup dulu
Rename folder `plugins/ItemsAdder/` jadi `plugins/ItemsAdder-LAMA/`.
Jangan dihapus — kalau ada yang salah, tinggal balik.

### 2. Hapus isi lama
```
plugins/ItemsAdder/contents/   →  HAPUS SEMUA ISINYA
```
Ini wajib. Kalau tidak, 46 pack senjata lama masih ada dan anak panah muncul lagi.

**Jangan** hapus `config.yml`, `storage/`, atau `data/` — itu pengaturan server.

### 3. Ekstrak ZIP
Isi ZIP sudah berbentuk folder `ItemsAdder/`. Ekstrak **ke dalam** `plugins/`:

```
plugins/ItemsAdder/contents/iadeco/
plugins/ItemsAdder/contents/furnituresplusfree/
plugins/ItemsAdder/contents/draculaset/
plugins/ItemsAdder/contents/starlight/
plugins/ItemsAdder/contents/vladimir/
```

Kalau hasilnya `plugins/ItemsAdder/ItemsAdder/contents/...` → **salah**, ekstrak satu level lebih naik.

### 4. Muat ulang
```
/iareload
/iazip
```

`/iazip` **wajib**. Tanpa ini client tidak dapat resource pack baru, dan ikon tetap lama.

### 5. Keluar-masuk server
Tutup Minecraft **sepenuhnya**, buka lagi, join. Resource pack baru hanya dipakai saat client start.

### 6. Cek
```
/iagive iadeco:red_wood_chair
```
Taruh di lantai → jadi kursi 3D.
Buka `/iazip` → tab **All** → **tidak boleh ada anak panah lagi.**

---

## Kalau masih ada anak panah

Berarti ada sisa pack lama. Cek:
```
/iainfo
```
Lihat daftar namespace. **Hanya boleh ada 5:** `iadeco`, `furnituresplusfree`, `draculaset`, `starlight`, `vladimir_pack`.
Kalau muncul nama lain (`archmage`, `assassin`, `doombringer_axe`, ...) → `contents/` belum bersih, ulangi langkah 2.

---

## Capek install manual? Pakai ForcePack

Isi `config.yml` (folder `plugins/ItemsAdder/`):
```yaml
resource-pack:
  hosting:
    enabled: true
    force: true
```
Lalu `/iazip`. Client otomatis download, tidak perlu kirim file.

---

## Yang TIDAK perlu dilakukan

- ❌ Tidak perlu install plugin lain (FurnitureLib dll) — ItemsAdder sudah cukup.
- ❌ Tidak perlu Java/Bedrock patch terpisah — `/iazip` sudah bikin dua-duanya.
- ❌ Tidak perlu ubah `config.yml` lain selain ForcePack di atas.
