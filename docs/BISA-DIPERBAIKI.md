# Bisa Diperbaiki? — Verdict per Item

Dijawab 2026-12-12. Semua angka diverifikasi terhadap pack & 317 config.
Gambar pendukung: `deliverables/examples/batas-panel.png`.

---

## Jawaban singkat

| # | Item | Bisa? | Yang sebenarnya terjadi kalau "diperbaiki" |
|---|---|---|---|
| **1** | Panel menu (145) | ✅ **YA** | Panel muncul, makin tajam kalau sel diperbesar |
| **2** | Latar container | 🟡 **YA, tapi berat** | Bisa, perlu tulis ulang JSON UI. Hari-an |
| **3** | Furniture (66) | ❌ **TIDAK** | Tidak ada jalur pack sama sekali |

---

## #1 Panel menu — YA, dan lebih baik dari yang saya bilang

### Koreksi dari jawaban saya kemarin

Kemarin saya bilang: *"panel 176×133 → sel 32px → 18%. Saya jamin
gambar/posisi/warna, tidak jamin ketajaman."*

Itu **terlalu pesimis**. Saya menganggap sel glyph maksimal 32px. Ternyata
**sel bisa lebih besar** — halaman glyph_XX.png tidak wajib 512px:

| Sel | Panel jadi | % asli | Halaman | Status |
|---|---|---|---|---|
| 32px | 32×24 | 18% | 512px | tidak kebaca |
| 64px | 64×48 | 36% | 1024px | masih bercak |
| 96px | 96×73 | 55% | 1536px | mulai kebaca |
| **128px** | **128×97** | **73%** | **2048px** | **hampir tajam** |
| 176px | 176×133 | 100% | 2816px | tajam sempurna |

Bukti dari proyek yang mengerjakannya:
- VoxelCore: `bedrock.oversized_glyph_size` **default 128**, clamp 16..256
- VoxelCore: *"the local Bedrock pack tests (62) pass"*
- VoxelCore: *"Kafal conversion draws rank tags at native pixel size in large cells (4096px pages)"*

Jadi pada 128px, panel **73% ukuran asli** — lihat `batas-panel.png`, kolom
ke-4. Tulisan "BLOCKS" masih terbaca, border dan tombol panah jelas.

### Yang tetap TIDAK bisa (penting, jangan sampai salah paham)

Panel ini di Java ber-`height: 133` ≈ **15 baris teks**. Bedrock mengunci
tiap glyph = **1 baris teks**. Tidak ada field `height`/`ascent`.

Konsekuensinya:
- Panel **tidak akan pernah setinggi container**. Yang dinaikkan dengan sel
  besar hanyalah **ketajaman**, bukan **tinggi**.
- Di Java panel ini *menutupi* 6 baris slot. Di Bedrock ia tetap 1 baris.

Artinya: hasilnya bukan "latar container penuh seperti Java". Hasilnya
"gambar panel yang tajam, di posisi judul menu". Untuk latar sungguhan →
jalur #2 (JSON UI).

### ⚠️ Jujur soal kepastian

Angka 128px di atas berasal dari **dokumentasi proyek lain**, bukan dari
tes di klien Bedrock kamu. Saya belum memverifikasinya sendiri. Jadi saya
tidak akan bilang "dijamin berhasil" — persis kesalahan yang saya hindari
sejak awal.

**Rencana yang saya sarankan: uji dulu, kecil.** Bikin pack uji berisi
**1 menu saja** (mis. `geyser_buy_shop/shop_blocks1`) + 1 panel di sel
128px, pasang, lihat hasilnya, baru putuskan untuk 236 file sisanya.
Risiko: 15 menit, bukan berjam-jam.

---

## #2 Latar container — YA, tapi bukan pekerjaan pack

Ini yang paling sering disalahpahami, termasuk oleh saya kemarin (dua kali
salah: pertama bilang "tidak ada API", lalu "tidak bisa di-port").

**Faktanya:** Bedrock *bisa* menampilkan gambar latar seukuran container.
Tapi tidak lewat glyph — lewat **JSON UI**:

```
ui/chest_screen.json
  ├─ control gambar, ukuran asli 176x133
  ├─ kondisi: tampil hanya kalau judul memuat karakter X
  └─ override label judul supaya karakternya tidak tampil sebagai kotak
```

Geyser mengirim judul Java apa adanya (`$container_title`), jadi karakter
PUA di judul masih terbaca di sisi Bedrock dan bisa jadi pemicu.

Sudah dibuktikan: **VoxelCore** (PR #87), **Twilight**
(`ui.java-container-layout`), **BedrockGen** (Oraxen), **java2bedrock**.

### Kenapa saya bilang "berat"

| Aspek | Kenyataan |
|---|---|
| File yang ditulis | `chest_screen.json` — file inti Bedrock UI |
| Jumlah control | 145 latar × 1 kondisi masing-masing |
| Penyesuaian | posisi slot, tinggi baris, chest 3-baris vs 6-baris |
| Riwayat | VoxelCore butuh beberapa PR hanya untuk geser 1–2 px |
| Verifikasi | **wajib** tes klien Bedrock langsung |

VoxelCore sendiri menulis: *"pixel alignment may need a tweak after a live
test"*. Mereka punya klien Bedrock, saya tidak.

### Risiko kalau dikerjakan asal

Kalau posisi meleset, panel **menutupi baris slot pertama** — persis bug
yang mereka laporkan di PR mereka. Hasilnya **lebih buruk** daripada tanpa
latar.

### Verdict

Bisa, tapi **jangan sekarang**. Kerjakan setelah pack terpasang dan kamu
lihat sendiri kondisi nyatanya. Kalau ternyata mengganggu, baru dikejar,
mulai dari 1 menu.

---

## #3 Furniture — TIDAK BISA

Ini satu-satunya yang saya jawab tegas **tidak**.

```
FurnitureLib  →  ArmorStand (Marker:1b, Invisible:1b)
                  └─ Equipment: item + CustomModelData
                     Java gambar item itu → furniture terlihat

                  Geyser lihat Marker:1b → SKIP, tidak dikirim
                  └─ Bedrock tidak pernah tahu ada apa pun di sana
```

Bedrock **tidak pernah menerima entitas itu**. Pack hanya menjawab
*"gambar apa"*; masalahnya *"ada apa"*. Tidak ada tekstur, glyph, mapping,
atau JSON UI yang bisa membuat sesuatu yang tidak pernah dikirim menjadi
terlihat.

Status Geyser: **Can't Fix** — #1251, #1735. Ditutup, bukan tertunda.

### Satu-satunya jalan

Ganti **jenis entitas**, bukan ganti pack:

| Plugin | Entitas | Bedrock |
|---|---|---|
| FurnitureLib / DiceFurniture | ArmorStand `Marker:1b` | ❌ |
| GeyserDisplayEntity | `geyser:item_display` | ✅ |
| ModelEngine 4.1.1 *(terpasang)* | ItemDisplay | ✅ |

Catatan: GeyserDisplayEntity adalah **extension Geyser** →
`plugins/Geyser-Spigot/extensions/`, bukan plugin Paper biasa.

Susahnya: FurnitureLib dan ModelEngine dua sistem terpisah. Pindah = susun
ulang 66 furniture, bukan pasang plugin.

**Jangan disable FurnitureLib** — di Java tetap jalan normal. Yang hilang
hanya tampilan pemain Bedrock.

---

## Urutan yang saya sarankan

1. **Pasang pack + mapping** (lihat `APA-YANG-HILANG.md`). Lihat kondisi nyata.
2. **Uji #1 dengan 1 menu** di sel 128px. 15 menit. Kalau bagus → sisir 236 file.
3. **#2** hanya kalau latar memang mengganggu. Berat, butuh tes klien.
4. **#3** keputusan terpisah: ganti sistem furniture, atau terima.

Jangan kerjakan 1–3 sekaligus. Tiap langkah mengubah tampilan, dan tanpa
klien Bedrock di tangan, hasilnya harus dilihat dulu sebelum lanjut.
