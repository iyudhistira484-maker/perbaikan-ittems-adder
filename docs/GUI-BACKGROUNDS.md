# #1 & #2 — Panel Menu & Latar Container: SELESAI

Dikerjakan 2026-12-12. Dua item yang tadinya terpisah, ternyata **satu solusi**.

---

## Ringkasan

| # | Item | Status | Cara |
|---|---|---|---|
| **1** | Panel menu (145) | ✅ **Selesai** | Tidak perlu dipindah codepoint — diselesaikan #2 |
| **2** | Latar container | ✅ **Selesai** | JSON UI `ui/chest_screen.json` |

**Yang dipakai:**

| File | Ukuran | Isi |
|---|---|---|
| `deliverables/bedrock-full/PremiumSetup-Bedrock-GUI.mcpack` | 3,58 MB | ⭐ **pakai ini** |
| `deliverables/bedrock-full/uji/GUI-UJI-Shop.mcpack` | 3,21 MB | uji cepat, 18 panel toko |

---

## Kenapa #1 tidak perlu dikerjakan terpisah

Rencana awal: pindahkan 145 panel dari codepoint non-PUA ke slot PUA kosong,
lalu patch 236 file config DeluxeMenus.

**Rencana itu batal** setelah #2 terbukti bisa. Alasannya:

Memindahkan glyph hanya menghasilkan panel **18% ukuran asli** (1 sel glyph).
Sementara jalur JSON UI menggambar panel **100% ukuran asli**, tanpa mengubah
config sama sekali.

Mengerjakan #1 tetap dengan cara lama justru **lebih buruk** daripada #2.
Jadi #1 diselesaikan oleh #2.

---

## Cara kerjanya

### Titik kunci: Geyser meneruskan judul apa adanya

Diverifikasi langsung di source Geyser
(`inventory/holder/BlockInventoryHolder.java`):

```java
NbtMap tag = NbtMap.builder()
        .putString("CustomName", inventory.getTitle())   // judul Java, mentah
        .build();
```

Judul Java — termasuk karakter PUA dan `七` — sampai ke Bedrock **tanpa dibuang**.
Itulah yang membuat semuanya mungkin.

### Alur

```
DeluxeMenus        menu_title: '&f七七七七七七七七⟻'
                                     └──── PUA U+27FB
Geyser             teruskan judul apa adanya
Bedrock            $container_title = "七七七七七七七七⟻"
ui/chest_screen.json
   ├─ 145 control image, satu per panel
   │     visible = "judul memuat U+27FB"
   │     size = 176x133 (ukuran ASLI, bukan glyph)
   └─ chest_label (judul vanilla)
         visible = "judul TIDAK memuat karakter panel apa pun"
                  └─ ini sekaligus membuang 七 dan glyph dari layar
```

### Trik ekspresi `visible`

Bedrock tidak punya `contains`. Yang dipakai:

```
(judul - '⟻') = judul
```

Menghapus semua `⟻` dari judul tidak mengubah apa pun → judul tidak memuatnya.
Kalau judul memuat `⟻`, hasilnya berubah → false.

---

## Yang TIDAK diubah

- ❌ Config DeluxeMenus — **nol perubahan di server**
- ❌ Codepoint glyph — tidak ada yang dipindah
- ❌ Glyph pack — 12 halaman tetap utuh
- ❌ Ikon item — 958 tekstur tetap utuh
- ❌ Tekstur GUI Java — 941 tetap utuh

Pack lama tetap aman. Pack baru = pack lama + 1 JSON + 145 PNG.

---

## Isi pack

```
manifest.json                          v1.1.0, UUID SAMA (update, bukan duplikat)
ui/chest_screen.json                   131 KB, 149 control
textures/premiumsetup/gui/*.png        145 panel, ukuran asli
font/glyph_*.png                       12 halaman   (tidak berubah)
textures/items/*.png                   958          (tidak berubah)
textures/guis/*.png                    941          (tidak berubah)
textures/item_texture.json            394 shorthand  (tidak berubah)
```
Total 2.059 file.

### Kenapa UUID sama

UUID dipertahankan (`f97ec456-...`) dan versi dinaikkan `1.0.0 → 1.1.0`.
Minecraft akan memperlakukannya sebagai **update pack yang sudah terpasang**,
bukan pack duplikat yang diam-diam diabaikan.

---

## Cara pasang

1. Hapus/lepas pack lama `PremiumSetup-Bedrock-26.70.mcpack` di Minecraft
   (atau langsung pasang yang baru — versinya lebih tinggi, akan menggantikan).
2. Impor `PremiumSetup-Bedrock-GUI.mcpack`.
3. Tidak perlu restart server. Ini side client.
4. Buka menu toko di Bedrock.

### Untuk Geyser (server)

Ganti `plugins/Geyser-Spigot/packs/PremiumSetup-Bedrock-26.70.mcpack`
dengan versi GUI, lalu **restart Geyser**.

---

## Yang perlu diperiksa saat tes

Tiga hal ini **belum bisa saya verifikasi** tanpa klien Bedrock:

| Yang diperiksa | Harapan |
|---|---|
| Panel muncul | Gambar panel muncul di belakang slot |
| Posisi | Sejajar: tepi kiri/atas panel pas dengan border chest |
| Judul hilang | Tidak ada teks "七" atau kotak di judul |

### Kalau posisi meleset

Konstanta ada di `tools/apply_chest_gui_backgrounds.py`:

```python
PANEL_CENTRE = 88     # titik tengah panel 176px
TOP_BASE = 6          # dasar vertikal judul Java
```

- Panel **terlalu ke bawah** → kecilkan `TOP_BASE`
- Panel **terlalu ke kanan** → kecilkan `PANEL_CENTRE`
- Panel **menutupi baris inventory pertama** → sudah ditangani
  `_cropped_override()`; kalau masih, sesuaikan di situ

Setelah ubah, jalankan ulang builder. Selesai dalam hitungan detik.

### Kalau panel tidak muncul sama sekali

Kemungkinan berurutan:

1. **Pack tidak aktif.** Cek di Settings → Global Resources.
2. **Tidak lewat Geyser.** Kalau tes di singleplayer Bedrock langsung, judul
   tidak datang dari Java — memang tidak akan ada panel. Harus lewat Geyser.
3. **Bukan chest screen.** DeluxeMenus `size` 1–3 baris → chest kecil,
   4–6 baris → chest besar. Keduanya sudah ditangani.
4. **Pocket UI.** Hanya Classic UI yang didukung. Ganti UI profile di Bedrock.

---

## Batas yang jujur

| Batas | Keterangan |
|---|---|
| Classic UI saja | Bedrock Pocket UI punya layar sendiri, tidak di-override |
| Hanya menu DeluxeMenus | Menu plugin lain yang bukan chest screen tidak tersentuh |
| `七` tidak dipetakan | Bedrock tidak punya halaman glyph U+0400–U+1FFF. Tidak masalah: label judul disembunyikan, jadi tidak pernah tergambar |
| Butuh Geyser | Judul harus datang dari server Java |
| Belum diuji di klien | Konstanta posisi dari VoxelCore, bukan dari tes saya sendiri |

Batas terakhir itu yang paling penting. Lihat "Yang perlu diperiksa saat tes".

---

## Perbandingan dengan rencana awal

| | Rencana awal (#1 saja) | Yang dikerjakan (#2) |
|---|---|---|
| Panel muncul | ya | ya |
| Ukuran panel | 18% (1 sel glyph) | **100%** |
| Detail panel | kabur | **tajam** |
| Ubah config server | 236 file | **0** |
| Risiko ke menu | sedang (salah edit = menu rusak) | **nol** |
| Panel tertutup slot | ya | tidak (dipotong otomatis) |

---

## Kalau perlu dikerjakan ulang

```bash
python3 tools/apply_chest_gui_backgrounds.py \
    --source "/tmp/src" \
    --base deliverables/bedrock-full/PremiumSetup-Bedrock-26.70.mcpack \
    --configs /tmp/dm \
    -o deliverables/bedrock-full/PremiumSetup-Bedrock-GUI.mcpack \
    --report /tmp/gui_report.json
```

- `--source` : pack Java (zip atau folder) — sumber `font/default.json` + PNG
- `--base`   : pack Bedrock yang isinya dipertahankan
- `--configs`: folder DeluxeMenus; hanya panel yang dipakai `menu_title` disertakan
- `--only`   : batasi ke sebagian panel (untuk uji)

Builder punya validasi bawaan: kalau ada tekstur hilang atau referensi
menggantung, ia berhenti dengan pesan `VALIDASI GAGAL` sebelum melapor sukses.
