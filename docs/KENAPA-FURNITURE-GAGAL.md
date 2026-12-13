# Kenapa Furniture Tidak Bisa di Bedrock?

> ⚠️ **DOKUMEN INI SALAH — dikoreksi 2026-12-12.**
>
> Klaim di bawah bahwa Geyser *melewati* armor stand `Marker:1b` dan bahwa
> "pack tidak bisa menolong" **terbantah oleh source Geyser sendiri**.
> `ArmorStandEntity.setArmorStandFlags()` hanya memakai `isMarker` untuk
> bounding box — entitas tetap dikirim — dan Geyser secara eksplisit
> mengirim `ANGRY`/`ADMIRING`/`BABY` **supaya resource pack bisa mengontrol
> tampilan armor stand**.
>
> Baca yang benar: **`docs/SOLUSI-FURNITURE-BEDROCK.md`**



Dijawab 2026-12-12 dengan membaca source Geyser, bukan mengutip status issue.

---

## Koreksi dulu

Jawaban saya sebelumnya: *"Geyser melewati ArmorStand bertanda `Marker:1b`"*.

**Itu tidak akurat.** Saya sudah membaca
`ArmorStandEntity.java` di Geyser. Geyser **tidak melewatinya** — armor stand
tetap dikirim ke Bedrock. Yang terjadi justru sebaliknya: Geyser
memperlakukannya sebagai armor stand **normal**, dan di sinilah masalahnya.

---

## Kenapa Bedrock tidak bisa meniru armor stand Java

Inti masalahnya satu kalimat:

> **Java bisa membuat entitas yang wujudnya nol tapi isinya terlihat.
> Bedrock tidak bisa.**

### Di Java

Armor stand furniture di-set begini oleh FurnitureLib:

```
Invisible: 1b     ← model armor stand (kayu) disembunyikan
Marker: 1b        ← hitbox jadi 0x0, tidak bisa ditabrak/diklik
Equipment: <item> ← item ber-CustomModelData yang jadi bentuk furniture
```

Java punya **dua properti terpisah**:
- `Invisible` → sembunyikan *model* armor stand
- `Marker` → ubah *hitbox* saja

Dua-duanya bisa aktif bersamaan. Hasilnya: model armor stand hilang, hitbox
hilang, **tapi item di Equipment tetap dirender penuh**.

### Di Bedrock

Bedrock **tidak punya** properti `Invisible` untuk armor stand. Yang ada
`SCALE` — dan inilah satu-satunya cara menyembunyikan wujudnya.

Tapi `SCALE` **menskalakan seluruh entitas**. Termasuk item yang menempel
padanya. Tidak ada cara memisahkan keduanya.

Jadi Geyser dihadapkan pada pilihan yang dua-duanya salah:

| Pilihan | Hasil |
|---|---|
| Biarkan `SCALE = 1` | Model armor stand **kayu** ikut terlihat menembus furniture |
| Set `SCALE = 0` | Furniture **ikut hilang** |

---

## Bukti dari source Geyser

Di `ArmorStandEntity.java`, Geyser mencoba berbagai trik untuk mendekati
perilaku Java:

```java
} else {
    // Nametag is not empty and there is no armor
    setFlag(EntityFlag.INVISIBLE, false);
    setScale(0f);
```

Perhatikan: `setScale(0f)` dipakai untuk **menyembunyikan armor stand** supaya
nametag bisa tampil. Itu bekerja untuk nametag — karena nametag bukan bagian
dari model entitas.

Untuk equipment, trik yang sama **tidak bekerja**. Geyser bahkan membuat
entitas kedua (`secondEntity`) hanya untuk menampung nametag, karena tidak
bisa memisahkan model dari isinya dalam satu entitas.

Bahkan untuk fitur yang jauh lebih sederhana (nametag), Geyser harus
mengorbankan satu entitas penuh. Untuk furniture, tidak ada trik yang
tersisa.

### Status resmi

| Issue | Judul | Label |
|---|---|---|
| #1251 | Armor stand invisibility is inconsistent with Java | **Can't Fix** |
| #1735 | Issue with furniture (armor stands) | ditutup |

Label **Can't Fix** di #1251 bukan karena malas — itu keputusan setelah
diskusi panjang, karena batasnya ada di Bedrock, bukan di Geyser.

---

## Kenapa `ItemDisplay` tidak menolong

ItemDisplay (ditambahkan Java 1.19.4) dirancang **khusus** untuk kasus ini:
entitas yang wujudnya cuma item, tanpa model bawaan. Tidak ada armor stand
kayu untuk disembunyikan.

Tapi:

```
VanillaEntities.java — daftar entity yang diterjemahkan Geyser:

  TEXT_DISPLAY   ✅ ada  → ditampilkan sebagai ARMOR_STAND di Bedrock
  (item_display) ❌ TIDAK ADA
```

Geyser **belum punya** `ItemDisplayEntity`. Paket `item_display` yang muncul
di repo Geyser hanya ada di folder **gametest**, bukan implementasi.

Jadi kalau server memakai ItemDisplay, Geyser belum menerjemahkannya
sama sekali.

Dan bahkan `TEXT_DISPLAY` pun di-Bedrock-kan sebagai `ARMOR_STAND`
(`.bedrockDefinition(BedrockEntityDefinitions.ARMOR_STAND)`) — karena Bedrock
memang tidak punya entitas display. Geyser meminjam armor stand untuk
menampilkannya.

Itulah sebabnya `GeyserDisplayEntity` ada sebagai **extension terpisah**:
ia membuat entitas Bedrock kustom (`geyser:item_display`) yang tidak ada
di vanilla Bedrock.

---

## Ringkasan sebab

| Lapisan | Kenapa gagal |
|---|---|
| **Bedrock** | Tidak punya `Invisible` untuk armor stand. `SCALE` menskalakan model + item sekaligus |
| **Geyser** | Tidak bisa memisahkan model dari equipment; belum punya `ItemDisplayEntity` |
| **Pack** | Pack hanya menjawab "gambar apa", bukan "ada apa" |
| **Config** | Tidak ada setting Java yang bisa menolong — masalahnya di sisi penerima |

---

## Yang benar-benar bisa menolong

Semua jalan keluar mengarah ke satu hal: **jangan pakai armor stand**.

| Cara | Kenapa bisa | Usaha |
|---|---|---|
| `GeyserDisplayEntity` (extension) | Membuat entitas Bedrock kustom yang tidak butuh armor stand | Sedang — pasang extension + furniture harus pakai ItemDisplay |
| `ModelEngine` (sudah terpasang) | Berbasis ItemDisplay → bisa dipetakan | Besar — susun ulang 66 furniture |
| Terima saja | Menu, item, glyph tetap jalan | Nol |

**Yang tidak akan pernah menolong:** mengganti pack, menambah glyph,
menambah mapping, atau mengubah config FurnitureLib.

---

## Satu hal yang bisa dicoba tanpa ganti plugin

Ada satu trik lama yang kadang dipakai: mengganti model armor stand itu
sendiri menjadi **kosong** lewat resource pack — sehingga tidak ada model
kayu yang mengganggu, dan hanya equipment yang terlihat.

Kalau trik ini berhasil, furniture akan tampil. **Tapi ini bertabrakan
langsung dengan pack ini**: mengganti model armor stand kosong akan membuat
semua armor stand di server — termasuk yang dipakai player asli — jadi
tak terlihat badannya.

Belum saya uji, dan risikonya tinggi untuk manfaat kecil. Kalau mau, bisa
dicoba di pack terpisah sebagai eksperimen.
