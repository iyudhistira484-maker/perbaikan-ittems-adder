# Ganti ItemsAdder → Nexo (Paper 1.21.11)

Kamu minta ganti plugin. Ini rencananya, sudah dicek ke dokumentasi resmi.

---

## Kenapa Nexo, bukan Oraxen

| | Nexo | Oraxen |
|---|---|---|
| Migrasi dari ItemsAdder | **otomatis, resmi** | tidak ada |
| Rilis JAR publik | berbayar di situs | source saja, harus compile sendiri |
| Status | aktif, 1.31 (Des 2026) | diambil alih, banyak laporan rusak |
| Paper 1.21.11 | ✅ (butuh 1.21.4+) | ✅ |

Oraxen **tidak punya migrasi dari ItemsAdder**. Kamu harus tulis ulang
51 namespace manual. Itu bukan "ganti plugin", itu kerja berhari-hari.

Jadi pilihannya cuma: Nexo, atau tetap ItemsAdder.

---

## Satu hal yang harus kamu tahu dulu

**Furniture yang sudah kamu pasang di dunia bisa hilang.**

Dokumentasi Nexo menyebut: *"non-Display Entity furniture placed in your
world before conversion will NOT be automatically converted."*

Kabar baik untuk pack kita: **91 dari 91 furniture memakai `item_display`**
(display entity), jadi ini jenis yang **bisa** dikonversi otomatis.

Tapi tetap **wajib backup folder world** sebelum mulai. Tanpa itu, jangan
lanjut.

---

## Langkah migrasi (dari dokumentasi resmi)

### 1. Backup
```
/stop
tar czf backup-world.tar.gz world world_nether world_the_end
```

### 2. Taruh Nexo JAR di `plugins/`

### 3. Siapkan konversi
Buat folder, lalu **copy seluruh isi** `plugins/ItemsAdder` ke situ:

```
plugins/Nexo/converter/ItemsAdder/
```

**Jangan hapus** `plugins/ItemsAdder` — masih dipakai proses konversi.

### 4. Hapus JAR lama, bukan foldernya
```
hapus: plugins/ItemsAdder.jar
hapus: plugins/LoneLibs.jar
simpan: plugins/ItemsAdder/     <- tetap ada
```

### 5. Start server

Nexo otomatis membaca `converter/ItemsAdder/`, mengubahnya jadi config Nexo,
lalu menghapus folder itu. Kalau ada item gagal dikonversi, foldernya
**tidak** dihapus — supaya kamu bisa perbaiki dan ulangi.

### 6. Cek console

Semua yang tidak bisa dikonversi dicatat di console. Cari kata `converter`
atau `error`.

### 7. Di dalam game

```
/nexo reload
```

Lalu tes: `/nexo give <player> <item>` untuk beberapa furniture.

---

## Apa yang otomatis terbawa

- Items (semua 88 item kita)
- Furniture: lights, offset, `placeable_on`
- Resource pack → `Nexo/pack/external_packs/ItemsAdder/`
- Glyphs & font images
- Recipes (crafting, cooking, anvil, smithing, brewing, stonecutter)
- Sounds

## Apa yang tidak

- Furniture **non-display-entity** (pakai armor stand / item frame) — pack
  kita pakai `item_display`, jadi aman
- Fitur ItemsAdder yang tidak ada padanannya di Nexo
- Pengaturan di `config.yml` ItemsAdder — harus diatur ulang di Nexo

---

## Yang berubah setelah pindah

| | ItemsAdder | Nexo |
|---|---|---|
| Folder config | `plugins/ItemsAdder/contents/` | `plugins/Nexo/items/itemsadder/` |
| Command | `/iazip` | `/nexo pack` atau otomatis |
| Command item | `/iagive` | `/nexo give` |
| Gembok | `permission:` di item | sama, tapi pack kita 0 permission |
| Bedrock | butuh Geyser + bundler | sama, butuh Geyser |

---

## Kalau Nexo tidak bisa kamu dapatkan

Nexo dijual di **nexomc.com**. Tidak ada rilis JAR publik di GitHub —
repo GitHub-nya cuma dokumentasi.

Artinya: kalau kamu tidak bisa beli Nexo, **Oraxen atau ItemsAdder** jadi
pilihan yang tersisa. Dan di antara keduanya, ItemsAdder jauh lebih baik
untuk kasus kamu karena config-nya sudah jadi.

**Rekomendasi jujur:** kalau tujuannya cuma supaya furniture tampil benar
tanpa gembok, ZIP 291 KB yang sudah saya buat itu **0 permission** dan
**0 senjata**. Itu masalahnya sudah selesai. Pindah plugin tidak akan
membuat furniture baru muncul — yang bikin rusak itu config pack lama,
bukan ItemsAdder-nya.
