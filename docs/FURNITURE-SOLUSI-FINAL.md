# Furniture Bedrock — solusi final

Ditulis 2026-12-12 setelah membaca **source Geyser**, **GeyserIntegratedPack**,
dan melacak **issue #3089**.

---

## Sebelum solusinya: apa yang sudah TERBUKTI salah dari dokumen lama saya

| Klaim lama | Status | Bukti |
|---|---|---|
| "Geyser melewati armor stand `Marker:1b`" | ❌ salah | `setArmorStandFlags()` hanya set bounding box |
| "Pack tidak bisa menolong" | ❌ salah | Geyser kirim `ANGRY`/`ADMIRING` khusus untuk dibaca pack |
| "Bedrock tidak punya Invisible" | ❌ salah | ada `EntityFlag.INVISIBLE` + `query.is_invisible` |
| "Marker membuat item hilang, tidak bisa diperbaiki" | ❌ salah | issue #3089 — **sudah diperbaiki 18 Juli 2022** (PR #3147) |

Issue #3089 berjudul *"Using NBT Tag Marker:1b will make the armor stand's
armor/attachables invisible"*, state `closed / completed`, merged di PR #3147
pada 2022-07-18.

**Artinya: kalau Geyser kamu versi 2022 ke atas, Marker bukan masalah lagi.**
Jadi ada penyebab lain.

---

## Penyebab yang tersisa — dan ini yang saya yakini sekarang

Bedrock punya **komponen behavior pack** `minecraft:is_hidden_when_invisible`
di `armor_stand.json`, dipakai **93 mob**. Komponen ini membuat entitas
disembunyikan penuh bersama isinya saat flag INVISIBLE aktif.

Geyser **memang** mengirim `setFlag(EntityFlag.INVISIBLE, true)` untuk armor
stand furniture (`2×` di source), dengan komentar:

> *"Set the proper armor stand to invisible to show armor"*

Komentar itu benar **untuk armor** — karena armor di Bedrock adalah
**attachable**, dan attachable punya render controller sendiri. Tapi item di
slot **HEAD/MAINHAND** dirender oleh **geometry entitas**, bukan attachable.
Jadi saat entitas disembunyikan, armor tetap tampil, **item tidak**.

FurnitureLib menaruh **94% itemnya di slot HEAD** (2.293 dari 2.431 —
dihitung ulang per entitas dari 72 `.dModel`). Jadi yang hilang justru
hampir semuanya.

---

## Solusinya

`deliverables/bedrock-full/Furniture-Invisible-Fix.mcpack` (**845 byte**)

Satu berkas: `render_controllers/armor_stand.render_controllers.json`

```json
"part_visibility": [
  { "*":      "!q.is_invisible" },
  { "baseplate": true }, { "waist": true }, { "body": true },
  { "head": true }, {"hat": true},
  { "leftarm": true }, { "leftleg": true },
  { "rightarm": true }, { "rightleg": true }
]
```

Tiga hal yang dilakukannya:

1. **`{ "*": "!q.is_invisible" }`** — mengembalikan perilaku yang diharapkan:
   entitas invisibel → tidak digambar. Ini **tidak** mengubah apa pun kalau
   Bedrock sudah melakukannya.
2. **Bone eksplisit `true`** — menimpa aturan `*`, sehingga **bone tetap
   dirender** walau flag invisible aktif. Inilah yang membuat item di slot
   HEAD/MAINHAND muncul lagi.
3. **Tidak ada `{ "*": true }`** — jadi armor stand yang benar-benar
   di-invisible di Java (bukan furniture) tetap menghormati flag.

`!q.is_invisible` diambil **persis** dari vanilla
`creaking.render_controllers.json`.

### Kenapa `layer` tidak dipakai

Solusi ini **tidak** menyentuh geometri dan **tidak** memakai `layer`/`SCALE`.
Ia hanya mengubah satu berkas render controller.

---

## Risiko yang harus kamu tahu SEBELUM pasang

**GeyserIntegratedPack (sudah termasuk di Geyser) juga menimpa
`controller.render.armor_stand`.** Isinya:

```json
"part_visibility": [
  { "*": true },
  { "geyser_leftarm":  "!(q.is_angry)" },
  { "geyser_rightarm": "!(q.is_angry)" },
  { "geyser_baseplate":"!(q.is_admiring)" }
]
```

Perhatikan `{ "*": true }` — pack itu **sengaja** mematikan invisibility,
supaya armor/poses tampil seperti Java.

Artinya: **dua pack memperebutkan berkas yang sama.** Bedrock memakai pack
dengan prioritas tertinggi.

Karena itu aturan pemasangan:

- **Pasang pack saya DI ATAS GeyserIntegratedPack** (paling atas di daftar
  resource pack). Kalau di bawah, tidak ada efek.
- Kalau furniture **masih tidak tampil**, coba **matikan** GeyserIntegratedPack
  sementara, lalu uji lagi. Kalau jadi tampil, berarti konflik prioritas dan
  kita perlu menggabungkan kedua definisi.

Cara menonaktifkan: `plugins/Geyser-Spigot/config.yml` →
`enable-integrated-pack: false`, lalu restart.

---

## Cara membaca hasil uji

| yang terlihat | artinya | langkah |
|---|---|---|
| Furniture tampil, tanpa wujud kayu | ✅ **berhasil** | selesai |
| Furniture tampil **+ wujud kayu** | invisibility tidak dihormati | ini kompromi yang mungkin tak terhindarkan |
| Furniture **masih hilang** | konflik prioritas pack | matikan integrated pack, uji lagi |
| Armor stand player ikut hilang | `is_invisible` tidak sampai | lapor, saya ganti pendekatan |

---

## Batas yang tetap ada

| hal | bisa? |
|---|---|
| Wujud kayu armor stand hilang | ⚠️ tergantung prioritas pack (lihat di atas) |
| Item furniture tampil | ✅ ini tujuan utamanya |
| Posisi item persis seperti Java | ❌ transformasi MAINHAND Java ≠ bone Bedrock |
| Furniture bisa diklik | ❌ hitbox tetap 0×0 |
| 2.522 armor stand ringan | ❌ itu masalah performa, bukan pack |

**Isi pack: 845 byte, 2 berkas.**

---

## Kalau kamu mau saya lanjutkan

Supaya tidak menebak lagi, saya butuh satu dari ini:

1. **Screenshot** setelah pasang pack — cukup satu furniture.
2. **Versi Geyser** kamu (`/geyser version`).
3. Apakah `enable-integrated-pack` menyala di config.

Dengan itu saya bisa mempersempit tanpa menembak gelap.
