# Folder ItemsAdder Kehapus — Ini Cara Balikinnya

**Tenang, semuanya masih ada.** Repo ini menyimpan salinan lengkap folder
ItemsAdder kamu. Tidak ada yang hilang permanen.

---

## Yang bisa dipulihkan

| Isi | Status | Sumber |
|---|---|---|
| `config.yml` | ✅ ada | repo `ItemsAdder/config.yml` |
| `ia_gui.yml` | ✅ ada | repo `ItemsAdder/ia_gui.yml` |
| `lang/en.yml` | ✅ ada | repo `ItemsAdder/lang/` |
| `contents/` 51 namespace | ✅ ada | repo + `archive-2026-12-09` |
| `storage/` (cache, stats player) | ✅ ada | `archive-2026-12-09T042242Z.tar.gz` |

Total: **4.269 file**, 40 MB.

---

## PENTING: Furniture yang sudah kamu pasang di dunia AMAN

Furniture ItemsAdder yang sudah ditaruh di dunia **tidak** disimpan di folder
`plugins/ItemsAdder/`. Itu tersimpan di **folder world** (`world/region/*.mca`).

Jadi menghapus folder ItemsAdder **tidak** menghilangkan furniture yang sudah
kamu bangun di dunia. Furniture itu hanya butuh plugin hidup lagi untuk tampil.

---

## DUA paket dari saya — pilih satu

### A. RESTORE PENUH — kalau mau semua balik seperti semula

**`ItemsAdder-RESTORE-LENGKAP.zip`** (18 MB)
[Download](https://drive.google.com/file/d/1zBvtPrre87JPUpUnT_WQhJPmG9dagGbv/view)

Isi: 51 namespace lengkap (semua pack senjata/armor/furniture), `config.yml`,
`ia_gui.yml`, `lang/`, `storage/`.

> Catatan: versi ini masih punya **1.235 baris permission** → item akan
> bergembok lagi. Kalau mau gembok hilang tanpa ubah lain, setelah restore
> jalankan:
> ```bash
> python3 tools/hapus-permission.py plugins/ItemsAdder/contents
> ```

### B. BERSIH — furniture saja, nol gembok

**`ItemsAdder-BERSIH-FURNITURE.zip`** (291 KB)
[Download](https://drive.google.com/file/d/1uOhyLWfxdVRZQKPQraT3yQuTctcTCjd9/view)

Isi: 93 furniture (5 namespace), `config.yml`, `ia_gui.yml`, `lang/`,
`storage/` kosong. **0 permission**, **0 material senjata**, **0 gembok**.

Player tinggal pakai. Tidak ada yang terkunci.

---

## LANGKAH RESTORE

### 0. Stop server dulu
```
/stop
```
Jangan ekstrak saat server jalan — file bisa setengah tertulis dan corrupt.

### 1. Kalau folder lama masih ada (sisa setengah terhapus)
Rename saja, jangan dihapus:
```
plugins/ItemsAdder/  →  plugins/ItemsAdder-RUSAK/
```

### 2. Ekstrak
Taruh ZIP di folder `plugins/`, lalu:
```bash
cd plugins
unzip ItemsAdder-RESTORE-LENGKAP.zip
```
Sekarang harus jadi:
```
plugins/ItemsAdder/config.yml
plugins/ItemsAdder/contents/
plugins/ItemsAdder/ia_gui.yml
plugins/ItemsAdder/storage/
```

**Kalau hasilnya `plugins/ItemsAdder/ItemsAdder/...` → salah.** Pindahkan
satu level ke atas.

### 3. Start server
```
java -Xmx4G -jar server.jar nogui
```

### 4. Kalau pertama kali start error soal storage
Hapus `plugins/ItemsAdder/storage/` lalu start ulang. ItemsAdder akan
membuat ulang cache-nya sendiri. `contents/` **jangan** dihapus.

### 5. Di dalam game
```
/iareload
/iazip
```

### 6. Keluar-masuk Minecraft
Tutup penuh, buka lagi, join. Resource pack baru hanya dibaca saat client start.

---

## Kalau tidak punya akses panel/file manager

Pterodactyl: **Files** → upload ZIP → klik kanan ZIP → **Unarchive**.
Pastikan **Unarchive To** = `/plugins` (bukan `/plugins/ItemsAdder`).

---

## Cara mencegah kehapus lagi

1. **Rename, jangan hapus.** `ItemsAdder-RUSAK/` tidak mengganggu apa pun,
   dan server tidak membacanya.
2. Ambil backup rutin:
   ```bash
   tar czf itemsadder-backup-$(date +%F).tar.gz plugins/ItemsAdder
   ```
3. Simpan juga salinan di luar server (Google Drive / laptop).

---

## Ringkasan

| Paket | Ukuran | Isi | Gembok |
|---|---|---|---|
| RESTORE-LENGKAP | 18 MB | 51 namespace, semua pack | ada (bisa dihapus) |
| BERSIH-FURNITURE | 291 KB | 93 furniture | **tidak ada** |

Dunia kamu, furniture yang sudah dipasang, dan data player **tidak tersentuh**.
Yang dipulihkan hanya folder plugin.
