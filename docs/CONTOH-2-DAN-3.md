# Contoh #2 dan #3 — Latar Container & Furniture

Dijawab 2026-12-12. Dua contoh visual + penjelasan teknis.
Gambar: `contoh-2-latar-container.png`, `contoh-3-furniture.png` (folder ini).

---

## #2 — Latar container inventory

### Apa yang sebenarnya dilakukan pack ini

Saya cek ulang pack sumber. **Tidak ada** folder `textures/gui/container/`.
Tidak ada satu pun `inventory.png`, `generic_54.png`, atau `dialog_background`.
Yang ada hanya `textures/guis/` (941 PNG) dan `textures/item/` (564 PNG).

Artinya pack ini **tidak mengganti latar container sama sekali.**
Yang dilakukannya adalah trik yang lebih pintar:

```
menu_title: '&f七七七七七七七七⟻'
             └──────┬──────┘ └┬┘
             8x pixel.png   panel 176x133
             1x1, ascent -2000   ascent 18, height 133
```

Panel 176×133 ditempel sebagai glyph ke-9 di judul menu. Ukurannya
**persis seukuran container**:

| Menu | `size` | Tinggi container | Panel | `height` |
|---|---|---|---|---|
| `coinshop_backpacks` | 36 | 90 px | 176×95 | 95 |
| `geyser_buy_shop/shop_blocks1` | 54 | 126 px | 176×133 | 133 |
| `teams` | 18 | 54 px | 176×76 | 76 |

Tinggi panel selalu ≈ tinggi container. Jadi panel itu **adalah** latar
container — hanya dipasang lewat mekanisme glyph, bukan lewat folder
`container/`.

### Kenapa gagal di Bedrock

Ada 326 panel dengan `height ≥ 90` — termasuk 176×133, 176×131, 176×114.
Bedrock **tidak bisa menggambar glyph seukuran satu layar**:

- Tiap karakter Bedrock digambar **persegi, setinggi satu baris teks**.
- Tidak ada field `height` atau `ascent`. Yang menentukan ukuran hanyalah
  berapa piksel di dalam sel itu.
- Sel praktis maksimal **32 px** (halaman `glyph_XX.png` 512×512, grid 16×16).

Jadi 176×133 → 32×24. **18% ukuran asli.** Lihat
`contoh-2-latar-container.png`: sisi kiri panel asli, sisi kanan hasil
pengecilan 10× — tulisan "BLOCKS" dan baris slot di dalam panel hilang
total jadi bercak abu-abu.

### KOREKSI — saya salah bilang "tidak bisa"

Sebelumnya saya bilang Bedrock "tidak punya API untuk latar container" dan
"art-nya tidak bisa di-port". Itu **kurang tepat**. Faktanya:

> "On Java, custom menus draw their background as a `gui: true` UI glyph in
> the inventory title... **Bedrock can't draw a screen-sized font glyph**, so
> these menus showed the plain chest UI."
> — VoxelCore PR #87

Artinya: masalahnya **bukan** "Bedrock tidak punya latar container", melainkan
**"glyph tidak bisa sebesar layar"**. Dan itu punya solusi — bukan lewat glyph,
tapi lewat **JSON UI**:

```
ui/chest_screen.json
  → control gambar di belakang panel chest
  → kondisi: hanya tampil kalau judul memuat karakter X
```

Geyser mengirim judul Java apa adanya sebagai `$container_title`. Jadi
karakter PUA di judul masih terbaca di sisi Bedrock, dan JSON UI bisa
memakainya sebagai pemicu untuk menampilkan gambar latar yang benar.

Proyek yang sudah membuktikan ini bekerja: **VoxelCore** (PR #87),
**Twilight** (`ui.java-container-layout`), **BedrockGen** (Oraxen,
`plugins/BedrockGen/gui.yml` dengan `container: chest_6`), **java2bedrock**.
Semuanya memakai pola yang sama: baca glyph latar → tulis control JSON UI di
`chest_screen.json` → gambar ditempel di ukuran asli, bukan di dalam sel glyph.

### Jadi statusnya

| | |
|---|---|
| Bisa? | ✅ **Bisa** — tapi lewat JSON UI, bukan glyph |
| Usaha | **Besar.** Ini bukan lagi kerja pack, ini kerja UI engine |
| Risiko | **Sedang–tinggi.** `chest_screen.json` adalah file inti Bedrock UI |
| Porting langsung | ❌ Art 176×133 per menu tetap tidak muat sebagai glyph |

**Kenapa saya bilang "besar":** harus menulis `chest_screen.json` yang
menimpa struktur chest vanilla, dengan satu control gambar per latar
(145 latar), masing-masing dengan kondisi judul sendiri. Lalu
menyelaraskan posisi slot, tinggi baris, dan dua varian chest
(small 1–3 baris / large 4–6 baris). Proyek VoxelCore butuh beberapa PR
hanya untuk menggeser panel 1–2 px. Ini pekerjaan berhari-hari, bukan
sekali jalan.

### Rekomendasi jujur

Jangan kerjakan sekarang. Alasan:

1. Butuh **tes langsung di Bedrock** — tidak bisa diverifikasi dari sini.
   VoxelCore sendiri menulis *"pixel alignment may need a tweak after a
   live test"*, dan itu mereka yang punya klien Bedrock.
2. Kalau posisi meleset, hasilnya **lebih buruk** daripada tanpa latar
   (panel menutupi baris slot pertama — persis bug yang mereka laporkan).
3. Untungnya kosmetik: menu tetap berfungsi penuh, cuma latar abu-abu
   vanilla.

Kalau nanti mau dikejar, urutannya: satu menu dulu (`shop_blocks1`),
verifikasi di klien, baru sisir 145.

---

## #3 — Furniture

Lihat `contoh-3-furniture.png`.

### Alurnya

```
FurnitureLib  →  ArmorStand (Invisible:1b, Marker:1b)
                 └─ Equipment: item dengan CustomModelData
                    └─ Java render item itu → furniture terlihat

                 Geyser lihat armor stand bertanda Marker:1b
                 └─ SKIP, tidak dikirim ke Bedrock
                    └─ Bedrock tidak pernah tahu ada apa pun di sana
```

Kuncinya: **Bedrock tidak pernah menerima armor stand itu.** Jadi ini bukan
soal tekstur hilang, bukan soal pack salah. Tidak ada yang diminta untuk
digambar. Berapa pun tekadnya, pack tidak bisa memperbaiki ini — karena
pack hanya menjawab "gambar apa", sedangkan pertanyaannya "ada apa".

### Kenapa Geyser skip

`Marker: 1b` adalah penanda internal Java: armor stand tanpa hitbox, tanpa
interaksi, murni wadah. Geyser menganggapnya bukan entitas yang perlu
dirender. Status di tracker Geyser: **Can't Fix** — #1251, #1735.

Bukan bug yang belum dikerjakan; ini keputusan desain yang sudah ditutup.

### 66 model terdampak

Semua furniture FurnitureLib/DiceFurniture yang memakai pola Marker.
**Jangan disable plugin-nya** — di Java tetap jalan normal. Yang hilang
hanya tampilan untuk pemain Bedrock.

### Kalau furniture penting

Jalurnya ganti **jenis entitas**, bukan ganti pack:

| Plugin | Entitas | Bedrock? |
|---|---|---|
| FurnitureLib / DiceFurniture | ArmorStand `Marker:1b` | ❌ |
| **GeyserDisplayEntity** | `geyser:item_display` | ✅ |
| ItemsAdder | ItemDisplay | ✅ (via item_display) |
| ModelEngine 4.1.1 *(sudah terpasang)* | ItemDisplay | ✅ |

`ModelEngine-4.1.1.jar` sudah ada di daftar plugin server. Tapi
FurnitureLib dan ModelEngine dua sistem terpisah — pindah berarti susun
ulang 66 furniture, bukan sekadar pasang plugin.

**Catatan:** GeyserDisplayEntity adalah **extension Geyser**, dipasang di
`plugins/Geyser-Spigot/extensions/`, bukan plugin Paper biasa.

---

## Ringkasan beda ketiganya

| | Yang sebenarnya rusak | Diperbaiki lewat |
|---|---|---|
| **#1 Panel menu** | Glyph ada, tapi codepoint di luar jangkauan Bedrock | Pindah codepoint ke PUA kosong |
| **#2 Latar container** | Glyph terlalu besar untuk sel Bedrock | Tulis ulang `chest_screen.json` (JSON UI) |
| **#3 Furniture** | Entitasnya tidak pernah dikirim ke Bedrock | Ganti plugin furniture |

Tiga masalah, tiga lapisan berbeda: **codepoint**, **ukuran**, **entitas**.
Tidak ada satu perbaikan yang menyelesaikan ketiganya.
