# Cara Agar Item Tidak Bergembok (Lock) di GUI ItemsAdder

Gembok emas di GUI ItemsAdder **selalu** berasal dari satu baris di config:

```yaml
permission: sesuatu.izin
```

Kalau item punya `permission:` dan player belum punya izinnya → ItemsAdder
menggambar **gembok emas** di kanan-bawah ikon.

Jadi: **hilangkan baris `permission:` → gembok hilang.** Tidak ada setting
lain yang perlu diutak-atik.

---

## Angka di server kamu

```
1236 baris permission  di  82 file
```

Kalau semuanya dibiarkan, ratusan item akan bergembok untuk player biasa.

---

## CARA 1 — Pakai pack bersih (paling gampang, direkomendasikan)

Pack `PLUGINS-FURNITURE-93-FINAL.zip` **sudah 0 permission** dari awal.
Kalau `contents/` benar-benar dikosongkan dulu, gembok tidak akan ada.

Yang perlu dipastikan:

1. Stop server.
2. Rename `plugins/ItemsAdder/` → `plugins/ItemsAdder-LAMA/`.
3. Buat folder baru `plugins/ItemsAdder/`.
4. Salin `config.yml` punya lama ke folder baru.
5. Ekstrak ZIP ke `plugins/ItemsAdder/` → jadi `plugins/ItemsAdder/contents/iadeco/` dst.
6. Start server, `/iazip`.

Kalau ada 1 saja dari 46 pack senjata yang ikut, gemboknya balik lagi.

---

## CARA 2 — Hapus permission otomatis dari pack yang ada

Kalau kamu **memang mau tetap pakai** pack senjata/armor RPG itu dan hanya
ingin gemboknya hilang (semua item bebas dipakai), jalankan:

```bash
python3 tools/hapus-permission.py plugins/ItemsAdder/contents
```

Contoh hasil di server kamu:

```
Folder   : plugins/ItemsAdder/contents
File     : 81 berisi permission
Total    : 1235 baris permission

   127  avarice/configs/reaper/reaper.yml
    91  martial_artist/configs/...
    72  paladin/configs/paladin/paladin.yml
   ...
Backup dibuat: plugins/ItemsAdder/contents.backup-20261213-000828
[OK] 1235 baris permission dihapus dari 81 file.
```

Setelah itu:
```
/iareload
/iazip
```
Restart server, lalu tutup-buka Minecraft.

**Mau coba dulu tanpa mengubah apa pun?**
```bash
python3 tools/hapus-permission.py plugins/ItemsAdder/contents --dry-run
```
Ini hanya menghitung, tidak menyentuh file.

**Backup otomatis** dibuat sebelum mengubah, jadi bisa dibalik kapan saja.

---

## CARA 3 — Beri izin ke player (bukan menghapus)

Kalau kamu **mau** item tetap terkunci untuk player biasa, tapi kamu sendiri
ingin bisa pakai:

```
/lp user <namamu> permission set * true
```
(atau `op <namamu>`)

Tapi cara ini **tidak menghilangkan gembok** untuk player lain — gembok
tetap muncul bagi mereka. Kalau tujuannya membersihkan GUI, pakai Cara 1 atau 2.

---

## Kalau gembok masih muncul setelah Cara 1 atau 2

Berarti ada sumber lain. Cek:

### a) Kategori di `ia_gui.yml`

Kategori **All** punya sendiri:
```yaml
categories:
  all:
    permission: ia.menu.seecategory.all
```

Kalau player tidak punya izin ini, seluruh tab **All** bisa terkunci.
Untuk membuka, edit `plugins/ItemsAdder/ia_gui.yml` → hapus baris itu,
atau beri izinnya.

### b) Recipe book

Item dengan resep yang belum di-unlock bisa tampil terkunci di recipe book,
bukan di GUI kategori. Ini beda hal. Setting di `config.yml`:
```yaml
recipes:
  show-no-permission-popup-in-recipebook: false
```

### c) Pack lain (bukan ItemsAdder)

Plugin economy/crate/rank juga bisa menggambar gembok di GUI-nya sendiri.
Cek dengan `/iainfo` — kalau namespace di luar 5 yang kita pakai, itu pack lain.

---

## Ringkasan

| Cara | Hasil | Cocok untuk |
|---|---|---|
| **1. Pack bersih** | 0 gembok, 88 item furniture | Kamu hanya butuh furniture |
| **2. Hapus permission** | 0 gembok, semua pack tetap ada | Mau semua item bebas dipakai |
| **3. Beri izin** | Gembok tetap ada untuk player lain | Kamu admin, item tetap terkunci |

Alat `tools/hapus-permission.py` sudah diuji: menghapus `permission:` dari
file, merapikan baris kosong, dan **membuat backup otomatis** sebelum mengubah.
