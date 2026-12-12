# Solusi Furniture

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



Dijawab 2026-12-12. Diverifikasi terhadap source Geyser, ItemsAdder yang
terpasang di server, dan release GeyserDisplayEntity.

---

## Ringkas

| Solusi | Furniture tampil? | Usaha | Risiko |
|---|---|---|---|
| **A. GeyserDisplayEntity** | ✅ ya | Pasang extension + tambah converter | Rendah |
| **B. Pindah ke `item_display`** | ✅ ya | Tinggi (ubah config) | Sedang |
| **C. Terima** | ❌ | Nol | Nol |

**Rekomendasi: A.**

---

## Fakta yang menentukan

Di server kamu ada **dua** sistem furniture, bukan satu:

| Sumber | Jenis | Di Bedrock |
|---|---|---|
| FurnitureLib / DiceFurniture | `armor_stand` + `Marker:1b` | ❌ mati |
| ItemsAdder `dracula_chest`, `vladimir_chest` | `armor_stand` (default) | ❌ mati |
| ItemsAdder `starlight` chest | **`item_frame`** | ⚠️ lihat bawah |

Yang **paling penting**:

> Geyser **belum punya** `ItemDisplayEntity`.
> `VanillaEntities.java` hanya punya `TEXT_DISPLAY` — tidak ada
> `ITEM_DISPLAY`. Yang ada di repo cuma file di folder `gametest`.

Artinya: **bahkan kalau kamu pindah furniture ke ItemDisplay,
Geyser vanilla tetap tidak akan menampilkannya.** Ini yang membuat solusi B
tidak bisa dikerjakan tanpa A.

---

## Solusi A — GeyserDisplayEntity

Extension Geyser yang menambahkan entitas Bedrock kustom `geyser:item_display`.
Persis yang tidak dimiliki Geyser vanilla.

**Terverifikasi:**

```
repo     : GeyserExtensionists/GeyserDisplayEntity
fungsi   : "allows players to see Nexo, CraftEngine and ItemAdder item displays"
stars    : 64 | tidak di-arsip | update terakhir 2026-12-02
release  : 1.0.15 (2026-02-03)
aset     : GeyserDisplayEntity-1.0.15.jar
           GeyserDisplayEntityPack.mcpack
lisensi  : AGPL-3.0
```

Perhatikan: README-nya menyebut **Nexo, CraftEngine, dan ItemAdder**.
ItemsAdder didukung langsung.

### Langkah pemasangan

**1. Pasang extension**

```
plugins/Geyser-Spigot/extensions/GeyserDisplayEntity-1.0.15.jar
```

Lalu **restart Geyser** (bukan reload) — extension hanya dibaca saat startup.

**2. Pasang pack bawaan extension**

Release menyertakan `GeyserDisplayEntityPack.mcpack`. Itu berisi definisi
entitas `geyser:item_display`. Tanpa pack ini, entitasnya tidak punya bentuk.

```
plugins/Geyser-Spigot/packs/GeyserDisplayEntityPack.mcpack
```

**3. Pastikan furniture-nya ItemDisplay**

Ini bagian yang perlu dicek dulu — **extension ini hanya menolong furniture
yang berbasis `item_display`**. Armor stand tetap armor stand.

### Yang perlu dicek sebelum pasang

FurnitureLib/DiceFurniture yang kamu pakai **tidak bisa** dipindah ke
`item_display` lewat config — plugin itu tidak mendukungnya.

Jadi urutannya:

1. Cek `vladimir_chest` dan `dracula_chest` — apakah sudah `item_display`
   atau masih default `armor_stand`.
   Kalau masih `armor_stand`, tambahkan satu baris di config ItemsAdder:
   ```yaml
   behaviours:
     furniture:
       entity: item_display
   ```
2. FurnitureLib/DiceFurniture **tidak bisa ditolong** lewat cara ini.
   Kalau 66 model itu semuanya dari FurnitureLib, solusi A tidak menyentuhnya.

**Ini yang perlu kamu konfirmasi:** 66 furniture yang mati itu dari plugin mana?
Kalau dari ItemsAdder → solusi A langsung bekerja.
Kalau dari FurnitureLib → tidak ada solusi di sisi pack, harus ganti plugin.

---

## Solusi B — kenapa tidak dianjurkan

Pindah semua furniture ke `item_display`:

| Masalah | Keterangan |
|---|---|
| Geyser vanilla tidak dukung | `ItemDisplayEntity` tidak ada di `VanillaEntities.java` |
| Harus pakai A dulu | Jadi B bukan alternatif A, tapi **tambahan** setelah A |
| FurnitureLib tidak bisa | Plugin itu tidak punya opsi `item_display` |
| Model harus disesuaikan | Transformasi `item_display` beda dari armor stand |

---

## Solusi C — terima

Yang tetap jalan tanpa furniture:

- Semua menu DeluxeMenus + panel latar (145)
- Semua glyph (568)
- Semua ikon item CMD (493 mapping)
- Emote, bendera, prefix, tag

Yang hilang: 66 model furniture **hanya di klien Bedrock**.
Pemain Java tidak terpengaruh sama sekali.

---

## Satu eksperimen murah (belum diuji)

Ada trik lama: ganti **model armor stand itu sendiri** jadi kosong lewat
resource pack, sehingga yang tersisa hanya equipment.

**Kenapa ini menarik:** kalau berhasil, furniture armor stand bisa tampil
tanpa ganti plugin sama sekali.

**Kenapa berisiko:**

| Risiko | Akibat |
|---|---|
| Semua armor stand jadi tak berbadan | Armor stand milik player asli ikut hilang wujudnya |
| Hitbox tidak berubah | Furniture tetap tidak bisa diklik dengan benar |
| Tabrakan dengan pack ini | Pack sudah punya model glyph di halaman berbeda, tapi armor stand ada di `models/entity/` — perlu dites |

**Cara aman mencobanya:** buat pack **terpisah** (bukan dicampur ke pack
utama), isinya hanya `models/entity/armor_stand.geo.json` kosong. Pasang,
lihat. Kalau berhasil, furniture muncul tapi armor stand player hilang.

Ini eksperimen 20 menit. **Saya tidak menyarankan menjadikannya solusi utama**
karena efek sampingnya ke semua armor stand.

---

## Urutan yang saya sarankan

1. **Konfirmasi dulu:** 66 furniture itu dari ItemsAdder atau FurnitureLib?
   Ini menentukan apakah solusi A berguna sama sekali.
2. Kalau ItemsAdder → pasang GeyserDisplayEntity (extension + pack), lalu
   set `entity: item_display` di config furniture-nya.
3. Kalau FurnitureLib → tidak ada jalan di sisi pack. Pilihannya: ganti plugin
   furniture, atau terima.
4. Eksperimen armor stand kosong hanya kalau kamu mau coba-coba — di pack
   terpisah, jangan dicampur.
