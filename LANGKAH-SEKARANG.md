# Screenshot itu: pack BERHASIL, bukan gagal

Sudah saya buka: `Screenshot 2026-12-12 231539.png`.

Latar perkamen, border merah, judul **"Furnitures plus - Free Version"**
— itu tekstur kustom yang **hanya ada di dalam resource pack**. Jadi
pack-nya **sudah termuat**. Kalau pack gagal, GUI itu tampil polos abu-abu
tanpa border.

Tapi isinya 24 ikon **hoe emas dengan gembok**. Ini dua masalah berbeda.

---

## 1. Gembok = permission, bukan error pack

24 item `furnituresplusfree` memakai permission:
```
itemsadder.furnituresplus
```

Akun kamu belum punya. Yang bikin aneh: pemilik server (OP) mestinya
otomatis lolos semua permission.

Maka tambahkan dulu, di server:
```
/lp user Namakamu permission set itemsadder.furnituresplus true
```

Atau kalau pakai LuckPerms:
```
/lp editor
```
→ cari user → add permission `itemsadder.furnituresplus`.

Kalau kamu **tidak** pakai LuckPerms, coba dulu:
```
/op Namakamu
```

Setelah itu `/iainv` lagi. Kalau gembok **hilang** → sudah beres.
Kalau **tetap ada** → permission-nya bukan akar masalahnya, dan saya
butuh tau.

---

## 2. Ikon hoe = bug di pembungkusan pack ini

Ini terpisah dari gembok. Saya sudah bongkar arsip pack asli yang
dibangun IA (`deliverables/ItemsAdder-CLIENT-OPTIMIZED-v2-1.21.11.zip`)
dan membandingkannya.

IA versi baru (1.21.11) tidak lagi memakai `CustomModelData`. Ia menulis
**override item vanilla**:

```
assets/minecraft/items/diamond_hoe.json   <- dioverride
assets/minecraft/items/paper.json         <- dioverride
```

Isinya memetakan 1..N ke model. Contohnya `paper.json` memuat
`doombringer_axe:doombringer_axe_blaze_leap_1` di threshold 1.

**Di pack yang sekarang, override itu tidak ada.** Jadi Minecraft
memakai item `/items/paper.json` **bawaan** untuk semua 64 furniture
iadeco — dan itu cuma menampilkan tekstur `paper.png` polos.

Untuk `furnituresplusfree`, ikon hoe itu **memang disengaja oleh
pembuat pack-nya**: material item-nya `PAPER`, tapi ikon inventori yang
mereka pakai adalah gambar hoe. Kalau override-nya hilang, Minecraft
jatuh ke model vanilla, dan yang paling mirip adalah hoe.

Artinya: **model 3D-nya 100% benar** — sudah saya periksa, 14 elemen,
tekstur `red_wool` + `oak_planks` + `redfabricmotif` semua ada, ukuran
32×32 untuk motif. Yang rusak cuma cara menunjuk model dari item-nya.

> Kenapa ini tidak muncul sebagai error? Karena `generate: false`. IA
> tidak membuat model ikon, dan tidak ada yang memvalidasi override-nya.
> Log-nya bersih, hasilnya salah. Itu sebabnya saya tidak melihatnya
> selama ini.

---

## Mungkin ini bukan masalah pack sama sekali

Sebelum lanjut, ada satu kemungkinan yang harus disingkirkan dulu.

Pack lama (17 MB, 30+ namespace RPG) yang dulu **pernah jalan** — dan
arsip build-nya ada di repo, artinya pack itu pernah dibangun IA dengan
sukses.

Yang saya kirim ke kamu (ZIP v2, cuma 5 namespace) **belum pernah**
dibangun IA dengan sukses. Setiap `/iazip` sejauh ini selalu pada
`contents` 38 MB yang utuh.

Jadi kalau kamu mau, ada satu tes murah dan cepat sebelum saya modif
apa pun:

```
/iazip
```

lalu tempel **seluruh isi log-nya** ke sini — bukan kesimpulan, log
mentahnya.

Yang saya cari di log itu:

```
[MODEL][INJECTOR] ...   <- IA menyuntik override item
Registered N recipes
Ingredient not found
[Pack] Compressed in ...ms
```

Kalau `[MODEL][INJECTOR]` muncul dan tetap ada furniture yang rusak,
berarti bug di pack. Kalau tidak muncul sama sekali, berarti IA gagal
menyuntik dan akar masalahnya di situ — bukan di 91 file YAML kita.

---

## Jangan diulang: jangan pakai `/iainv` untuk menilai

GUI kategori `Furnitures plus - Free Version` itu **bukan bukti**
furniture-nya jalan atau tidak:

| | icinventory | di dunia |
|---|---|---|
| butuh | override `assets/minecraft/items/*` | hanya `model_path` |
| kena permission | ya | tidak |
| kena bug override | ya | tidak |

Cara tes yang **tidak bisa menipu**: ambil itemnya langsung, taruh di
lantai.

```
/iagive Namakamu furnituresplusfree:red_wooden_sofa_left 1
```

Tempatkan. Kalau **sofa merah muncul di lantai**, berarti pack-nya
sehat dan yang rusak cuma ikon di inventori — masalah kosmetik.

Kalau **masih hoe di lantai**, berarti IA memang tidak menyuntik model
sama sekali, dan itu yang harus saya kejar.

---

## Ringkas

```
1. /lp user NAMAMU permission set itemsadder.furnituresplus true
2. /iagive NAMAMU furnituresplusfree:red_wooden_sofa_left 1
3. Taruh di lantai
4. Kirim HASILNYA (bukan kesimpulan) + log /iazip terakhir
```

Saya tidak akan menyentuh file pack lagi sebelum lihat log. Empat kali
terakhir saya menebak, dan empat kali itu kamu yang menanggungnya.
