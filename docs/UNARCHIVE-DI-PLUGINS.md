# ZIP siap unarchive di folder `plugins`

## Download

```
https://drive.google.com/uc?export=download&id=1svHwUkr29nmR0XmIyug2mjGW_5yfnpw5
```

`PLUGINS-ItemsAdder-contents-91furniture.zip`
17.988.079 B (17,2 MB) · MD5 `e6b6a47b13842499c3cdefed1b1f9400`

---

## Kenapa ZIP ini beda

ZIP sebelumnya berakar di `contents/`. Kalau diekstrak di `plugins/`,
hasilnya `plugins/contents/` — **salah**, ItemsAdder tidak akan membacanya.

ZIP ini berakar di **`ItemsAdder/`**:

```
PLUGINS-ItemsAdder-contents-91furniture.zip
└── ItemsAdder/
    └── contents/
        ├── iadeco/
        ├── furnituresplusfree/
        ├── draculaset/
        └── ... (51 pack total)
```

Jadi ekstrak di `plugins/` **langsung benar**:

```
plugins/
└── ItemsAdder/
    └── contents/
```

Sudah diuji: ekstrak ke folder kosong menghasilkan `ItemsAdder/contents`
dengan 51 pack, 4140 file, 91 furniture, 91 `item_display`, 0 sisa
`armor_stand`, 50 bisa diduduki.

---

## Cara pasang

### 1. Backup dulu (wajib)

```
plugins/ItemsAdder/  ->  ItemsAdder-BACKUP-2026-12-12/
```

### 2. Ekstrak di `plugins/`

Lewat panel Pterodactyl:
- masuk **File Manager**
- buka folder `plugins/`
- **Upload** ZIP ini ke sana
- klik kanan ZIP -> **Unarchive**

Hasilnya `plugins/ItemsAdder/contents/` diperbarui. File lama dengan nama
sama akan ditimpa; pak tidak dikenal tetap ada.

### 3. Konsol

```
/iareload
/iazip
```
lalu **restart PENUH** (Stop -> Start, bukan Reload).

---

## Sebelum ekstrak — 2 hal

**Update ProtocolLib**
```
https://github.com/dmulloy2/ProtocolLib/releases/download/dev-build/ProtocolLib.jar
```
50 furniture bisa diduduki, dan ItemsAdder memperingatkan
*"Outdated builds break custom entity mount bones"* — itu persis
`furniture_sit`.

**Hapus DiceFurniture**
```
plugins/DiceFurniture-3.9.4 (1).jar  ->  hapus
```
Sudah gagal load sejak FurnitureLib di-rename, dan FurnitureLib sendiri
menulis *"Incompatible: Geyser"* — tidak akan pernah tampil di Bedrock.

---

## Tes

```
/iagive <nama> iadeco:simple_chair 1
/iagive <nama> iadeco:tv 1
/iagive <nama> furnituresplusfree:red_wooden_sofa_left 1
```

Klik kanan ke lantai. Kursi/sofa: klik kanan lagi untuk duduk.

---

## Kalau ZIP ditolak panel

Beberapa panel punya batas upload. Kalau 17 MB ditolak, pakai yang ini
(furniture saja, 2 folder, 218 KB):

```
https://drive.google.com/uc?export=download&id=11ywJ307aG_ZAgIW0xbyxhzzb4T1hWxBJ
```

Ekstrak **di dalam** `plugins/ItemsAdder/contents/`.

---

## Alternatif tanpa upload sama sekali

Repo ini sudah berisi semuanya. Kalau panel bisa akses git:

```
git clone https://github.com/iyudhistira484-maker/perbaikan-ittems-adder
cp -r perbaikan-ittems-adder/ItemsAdder/contents/*  plugins/ItemsAdder/contents/
```
