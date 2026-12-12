# SOLUSI Furniture Bedrock

Ditulis 2026-12-12 setelah membaca **source Geyser**, bukan mengutip issue.

---

## Dokumen lama saya SALAH. Ini koreksinya.

`docs/KENAPA-FURNITURE-GAGAL.md`, `docs/SOLUSI-FURNITURE.md`, dan
`docs/APA-YANG-HILANG.md` menulis:

> "Geyser melewati ArmorStand bertanda `Marker:1b`"
> "Bedrock tidak pernah menerima entitas itu"
> "Pack hanya menjawab *gambar apa*; masalahnya *ada apa*"

**Ketiganya salah.** Saya membaca
`core/src/main/java/org/geysermc/geyser/entity/type/living/ArmorStandEntity.java`
langsung. Isinya:

```java
public void setArmorStandFlags(ByteEntityMetadata entityMetadata) {
    ...
    isMarker = (xd & 0x10) == 0x10;
    if (oldIsMarker != isMarker) {
        if (isMarker) {
            setBoundingBoxWidth(0.0f);
            setBoundingBoxHeight(0.0f);
        }
        ...
    }
}
```

`isMarker` **hanya** memengaruhi *bounding box*. Tidak ada `return`, tidak ada
skip, tidak ada penolakan mengirim entitas. Marker hanya dipakai di
`interactAt()` untuk menolak interaksi.

**Artinya: armor stand furniture DIKIRIM ke Bedrock.** Selama ini saya
menjelaskan masalah yang tidak ada.

---

## Yang sebenarnya dikirim Geyser

```java
setFlag(EntityFlag.ANGRY,    (xd & 0x04) != 0x04); // HasArms
setFlag(EntityFlag.ADMIRING, (xd & 0x08) == 0x08); // HasNoBasePlate
setFlag(EntityFlag.BABY,     isSmall);
```

Dan komentar di source-nya sendiri:

> *"The following values don't do anything on normal Bedrock.
> But if given a **resource pack**, then we can use these values to control
> armor stand visual properties"*

**Geyser secara eksplisit menyediakan jalur untuk resource pack.** Saya
selama ini bilang "pack tidak bisa menolong" — padahal source Geyser
mengatakan sebaliknya.

Data furniture kamu: `HasArms = false`, `BasePlate = false`, `isSmall = false`.

| Java | Flag Bedrock | Nilai furniture |
|---|---|---|
| `HasArms = 0` | `ANGRY` | `true` |
| `BasePlate = 0` | `ADMIRING` | `true` |
| Small = 0 | `BABY` | `false` |

Kombinasi `is_angry && is_admiring && !is_baby` = **tanda tangan furniture**.

---

## Solusinya

`deliverables/bedrock-full/Furniture-ArmorStand-Fix.mcpack` (**879 byte**)

Isinya menimpa `render_controllers/armor_stand.render_controllers.json`.
Trik kuncinya ada di dua tempat:

### 1. Sembunyikan badan, bukan item

Model armor stand Bedrock punya bone terpisah:

| bone | isi | cubes |
|---|---|---|
| `baseplate`, `waist`, `body`, `head`, `hat`, `leftarm`, `leftleg`, `rightarm`, `rightleg` | wujud kayu | ada |
| `leftitem`, `rightitem` | titik tempel item | **0** |

`part_visibility` bekerja **per bone**. Kita matikan 9 bone badan, biarkan
2 bone item:

```json
"part_visibility": [
  {"*": "!q.is_invisible"},
  {"baseplate": "!FUR"}, {"waist": "!FUR"}, {"body": "!FUR"},
  {"head": "!FUR"}, {"hat": "!FUR"},
  {"leftarm": "!FUR"}, {"leftleg": "!FUR"},
  {"rightarm": "!FUR"}, {"rightleg": "!FUR"},
  {"leftitem": true}, {"rightitem": true}
]
```

dengan

```
FUR = !(!q.is_angry && !q.is_admiring && !q.is_baby)
```

Artinya: bone badan disembunyikan **hanya** kalau ketiga flag menunjukkan
pola furniture.

### 2. Hormati invisibility asli

`{"*": "!q.is_invisible"}` adalah **aturan pertama**, jadi bone apa pun
disembunyikan saat Geyser mengirim flag INVISIBLE — dan Geyser memang
mengirimnya (`setFlag(EntityFlag.INVISIBLE, true)` ada 2× di source).

Ini penting karena menutup lubang di paket percobaan sebelumnya: armor stand
yang di-invisible Java (bukan furniture) kini tetap tidak terlihat, sesuai
perilaku vanilla.

---

## Kenapa ini bisa bekerja sedangkan `SCALE` tidak

| | cakupan | akibat |
|---|---|---|
| `SCALE = 0` dari Geyser | **seluruh entitas** | item ikut mengecil |
| `part_visibility` | **per bone** | bone item tidak disentuh |

`SCALE` dan `part_visibility` dua sistem berbeda. Geyser memakai `SCALE`
karena ia tidak bisa memilih bone — tapi **resource pack bisa**.

---

## Yang tetap belum pasti

Saya tidak bisa menjalankan Minecraft Bedrock di sini. Tiga asumsi yang
belum teruji langsung:

| Asumsi | Kalau salah |
|---|---|
| Molang `&&`, `!`, dan `q.is_angry` valid di `part_visibility` | render controller gagal dimuat, tampil default |
| Bone item tetap tergambar saat bone induk disembunyikan | item ikut hilang |
| Geyser mengirim flag ANGRY/ADMIRING untuk furniture | tidak ada yang disembunyikan |

**Tapi kali ini dasar pemikirannya bukan tebakan** — ketiganya diturunkan dari
source Geyser dan model armor stand resmi Mojang, bukan dari ingatan.

### Kalau tidak bekerja, penyebabnya bisa diisolasi

Coba dulu versi paling sederhana: kalau kamu mau, saya buatkan pack kedua
yang **hanya** berisi `{"*": "!q.is_invisible"}`. Kalau armor stand
furniture tetap muncul berwujud kayu, berarti flag tidak sampai. Kalau
hilang, berarti `part_visibility` bekerja dan tinggal soal seleksi bone.

---

## Cara pasang

1. Pasang `Furniture-ArmorStand-Fix.mcpack` di Bedrock, **aktifkan di atas
   pack utama** (atau di bawah — tidak masalah, kontrolnya berbeda berkas).
2. Masuk, lihat furniture. Badan armor stand seharusnya hilang, item tetap.
3. Armor stand player: **tidak terpengaruh** (HasArms=1 → `is_angry=false`
   → `FUR=false` → bone badan normal).

Kalau ada yang aneh, lepas pack — tidak ada perubahan di server.

---

## Batas yang jujur

Solusi ini menangani **badan armor stand**. Yang **tidak** ditangani:

| Hal | Kenapa |
|---|---|
| Posisi item persis seperti Java | transformasi MAINHAND Java beda dari bone `rightitem` Bedrock |
| Rotasi per-entitas | Geyser sudah mengirimnya lewat flag hijack; render controller kita tidak mengubahnya |
| Furniture jadi bisa diklik | hitbox tetap 0×0 di Java, dan Geyser tetap menolak interaksi |
| 2.522 armor stand berat | itu masalah performa, bukan tampilan |

Jadi ini **memperbaiki tampilan**, bukan mengubah furniture jadi entitas
yang bisa diinteraksi. Untuk perilaku penuh, jalurnya tetap
ItemsAdder/ModelEngine + `item_display`.
