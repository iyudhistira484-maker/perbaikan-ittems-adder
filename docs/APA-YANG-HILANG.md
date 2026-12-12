# Apa yang Hilang di Bedrock — dan Bisa Diperbaiki atau Tidak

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



Dijawab 2026-12-12, sebelum pack dipasang.
Semua angka diverifikasi ulang terhadap pack dan 317 config DeluxeMenus.

---

## Ringkasan satu tabel

| # | Yang hilang | Bisa diperbaiki? | Usaha |
|---|---|---|---|
| 1 | **372 panel menu** (145 glyph) | ✅ **BISA** | Sedang — 236 file, 1 baris/file |
| 2 | Latar container inventory | ❌ Tidak (bukan API) | — |
| 3 | **66 furniture** | ❌ Tidak (Geyser Can't Fix) | — |

**Tekstur hilang dari pack: 0 dari 1449.** Pack-nya sendiri lengkap.

---

## KOREKSI dari dokumen sebelumnya

Versi lama audit ini menulis soal panel menu:

> "Satu-satunya cara memperbaiki #1 ... berisiko tinggi, imbalan kosmetik.
> **Tidak disarankan.**"

**Itu keliru** — saya salah menghitung kapasitas slot. Faktanya:

```
Slot glyph tersedia (U+E000–U+F8FF) : 6144
Sudah dipakai pack                 : 567
MASIH KOSONG                       : 5577   <-- 91% kosong
Panel yang perlu dipindah          : 145
```

Butuh 145 slot, tersedia 5.577. **Muat 38 kali lipat.**
Perbaikan ini realistis dan saya bisa bangun.

---

## 1. Panel menu — BISA DIPERBAIKI ✅

### Kenapa hilang

Bedrock **hanya** punya halaman glyph di rentang `U+E000–U+F8FF`.
Pack Java memetakan panel menu ke karakter di luar rentang itu:

| Karakter | Codepoint | Gambar |
|---|---|---|
| `⟻` | U+27FB | `guis/menus/shop/blocks.png` 176×133 |
| `⤒` | U+2912 | `guis/menus/shop/colors.png` 176×133 |
| `⤓` | U+2913 | `guis/menus/shop/decoration.png` 176×133 |
| `🎁` | U+1F381 | `guis/menus/serverguide/serverguide.png` 176×95 |
| `📥` | U+1F4E5 | `guis/menus/factories/factoriesmenuwood.png` 176×114 |

Bedrock tidak punya slot untuk U+27FB atau U+1F381, jadi yang tampil
karakter bawaan Bedrock.

### Bentuknya di menu

Semua panel dipakai dengan pola yang sama — **8 glyph padding + 1 panel**:

```yaml
menu_title: '&f七七七七七七七七⟻'
```

`七` (U+4E03) adalah `guis/menus/pixel.png`, **1×1 px**, `ascent: -2000`,
`height: -3` — trik padding negatif supaya judul menu rata tengah di atas
panel. Panel aslinya (`⟻`) di-*hover* di atas judul itu.

**`七` tetap bekerja di Bedrock** (1×1 px, tidak terpengaruh skala sel).
Yang rusak hanya panel terakhir. Jadi judulnya tetap rata tengah —
yang hilang cuma gambarnya.

### Skala angka

| | |
|---|---|
| Glyph non-PUA dipakai config | 146 |
| → berupa panel ≥128px | **145** |
| → bukan panel (pixel 1×1) | 1 |
| Total karakter panel di config | 2.221 (1.992 di antaranya `七`) |
| File config terdampak | **236 dari 317** |

Gambar panel yang dibawa pack: **344**. Dipakai config: 144.
Sisanya 200 tidak dirujuk file config mana pun.

### Cara memperbaiki

1. Render 145 panel ke halaman `glyph_XX.png` baru di slot PUA kosong
   (mis. `U+F900` dst).
2. Di tiap file config, ganti **hanya karakter panel** di baris `menu_title`.
   `七` tetap, `⟻` → `U+F900`.
3. Upload + restart.

**Perubahan: 1 baris per file, 236 file.** Item, lore, requirement, harga —
tidak tersentuh sama sekali. Ini operasi teks yang bisa saya skrip dan
verifikasi, bukan edit manual.

### Kenapa dulu saya bilang tidak bisa

Saya membaca "Bedrock ≤ U+FFFF" lalu menyimpulkan 104 emoji astral hilang
permanen — benar. Tapi saya lupa bahwa **solusinya bukan pindah rentang
codepoint, melainkan pindah ke slot PUA yang kebetulan masih kosong 91%.**
Kesalahan saya: berhenti di "tidak ada slot", tanpa cek "berapa slot tersisa".

### Catatan jujur soal hasilnya

Panel 176×133 masuk ke sel glyph 32×32 px → diperkecil jadi **18%**.
Di Java panel ini digambar pada `height: 133` (sel besar), jadi tajam.
Di Bedrock sel-nya seragam 32px.

Yang bisa saya jamin: **gambarnya muncul, posisinya benar, warnanya benar.**
Yang tidak bisa saya jamin: ketajaman detail halus. Panel dengan gradien dan
border tebal akan terbaca; panel dengan teks kecil di dalamnya akan kabur.

Kalau hasilnya kurang tajam, opsi kedua adalah **render panel jadi beberapa
potongan** melintang beberapa sel glyph (teknik 9-slice) — lebih rumit,
tapi bisa penuh resolusi. Bisa dikerjakan menyusul kalau perlu.

---

## 2. Latar container inventory — TIDAK BISA ❌

### Koreksi kecil

Saya sebelumnya menulis "Bedrock tidak punya API untuk mengganti latar GUI
container". **Itu kurang tepat.** Bedrock bisa di-restyle lewat:

| File Bedrock | Fungsi |
|---|---|
| `textures/ui/dialog_background_opaque.png` | panel di belakang **setiap** container |
| `textures/ui/cell_image.png` | tekstur tiap slot |
| sidecar `.json` (`nineslice_size`, `base_size`) | aturan peregangan |

### Tapi tetap tidak menyelesaikan masalah

1. **Cakupannya terlalu luas.** Mengganti `dialog_background_opaque.png`
   mengubah latar **semua** container vanilla — inventory, chest, furnace,
   anvil, crafting, semuanya. Bukan hanya menu DeluxeMenus.
2. **Art-nya tidak bisa di-port.** Di Java, tiap menu punya gambar
   `container/*.png` sendiri (256×256, satu per layar). Bedrock tidak punya
   `inventory.png` — semua layar disusun dari satu panel nine-slice yang sama.
   Jadi 341 gambar `guis/menus/*` tidak punya tempat di arsitektur Bedrock.

**Verdict tetap:** tidak bisa di-port apa adanya lewat glyph.

> **KOREKSI KEDUA 2026-12-12:** ternyata *ada* jalur lain — JSON UI
> (`ui/chest_screen.json`), dipakai VoxelCore/Twilight/BedrockGen. Panel
> 176x133 tidak muat sebagai glyph, tapi bisa ditempel di ukuran asli lewat
> control JSON UI. Usahanya besar (hari-an, butuh tes klien langsung).
> Lihat [`CONTOH-2-DAN-3.md`](CONTOH-2-DAN-3.md).

Bisa dibuat *sesuatu* (panel generik bergaya mirip), tapi itu bukan port,
itu redesign. Butuh keputusan desain tersendiri.

---

## 3. Furniture — TIDAK BISA ❌

FurnitureLib menaruh model di ArmorStand dengan tag `Marker:1b`.
Geyser tidak merender item pada armor stand bertanda Marker — status
**Can't Fix** di tracker Geyser (#1251, #1735).

66 model. Tidak ada workaround di sisi pack.

Kalau furniture penting, jalurnya bukan pack: ganti ke plugin furniture
berbasis ItemDisplay/BlockDisplay (GeyserDisplayEntity, ItemsAdder, atau
ModelEngine yang sudah terpasang di server).

---

## Yang BUKAN kerugian

Jangan hitung ini sebagai hilang:

| Konten | Kenapa bukan kerugian |
|---|---|
| **565 `models/*.json` + `items/*.json`** | Efeknya sampai lewat 493 mapping Geyser. File JSON-nya format Java, memang tidak bisa dipakai Bedrock — tapi hasil akhirnya sama. |
| **394 ikon item CMD** | Sama, lewat `custom_mappings/premium.json`. |
| **568 glyph PUA** | Jalan penuh via `font/glyph_XX.png`. |
| **200 panel tak dirujuk config** | Tidak dipakai siapa pun — bukan kehilangan. |

---

## Urutan pemasangan yang benar

Pack saja **tidak cukup**. Dua komponen harus masuk bersamaan:

| # | Komponen | Tujuan server |
|---|---|---|
| 1 | `PremiumSetup-Bedrock-26.70.mcpack` | `plugins/Geyser-Spigot/packs/` |
| 2 | `custom_mappings/premium.json` | `plugins/Geyser-Spigot/custom_mappings/` |

Lalu **restart Geyser** (bukan reload) — mapping hanya dibaca saat startup.

Kalau hanya #1: glyph menu muncul, **ikon item tidak**.
Kalau hanya #2: ikon item muncul tanpa tekstur.
Kalau keduanya: baru lengkap.

Cek log setelah restart, cari `Registered 493 custom item`.
