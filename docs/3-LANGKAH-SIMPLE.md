# CUMA 3 LANGKAH

**Download:** https://drive.google.com/file/d/1888YOXLf-CwiOZLMYmMtsdypIhqwpWUx/view

---

## 1. Stop server
```
/stop
```

## 2. Upload & Unarchive

Pterodactyl → **Files** → masuk ke `plugins/ItemsAdder/`

Upload `1-KLIK-contents-furniture.zip` di situ.

Klik kanan ZIP → **Unarchive**

**Kalau ada kolom "Unarchive To" → kosongkan / biarkan default.**

Penting: ZIP ini isinya `contents/` + `ia_gui.yml`, jadi **harus** diekstrak
di dalam `plugins/ItemsAdder/`. Bukan di `plugins/`.

## 3. Start
```
/iazip
```

Terus tutup Minecraft lo, buka lagi.

---

## Kalau langkah 2 bikin pusing

Ganti aja: hapus folder `plugins/ItemsAdder/contents/` **dan**
`plugins/ItemsAdder/ia_gui.yml`. Upload ZIP. Unarchive. Beres.

`config.yml` jangan disentuh. `storage/` jangan disentuh.

---

## Isi paket

- `contents/` → 5 folder: iadeco, furnituresplusfree, draculaset, starlight, vladimir
- `ia_gui.yml` → tanpa permission (biar tab All ga kegembok)
- 93 furniture, 0 permission, 0 senjata
