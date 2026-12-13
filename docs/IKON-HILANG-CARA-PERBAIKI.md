# Ikon Scoreboard & NPC Hilang — Penyebab & Cara Perbaiki

Tanggal: 2026-12-13
Gejala: ikon di scoreboard dan NPC kosong. Furniture jalan normal.
Shop furniture dan panel **tidak pernah dipasang**.

---

## Penyebab

Bukti dari pack lama kamu sendiri:

```
PremiumSetup-Bedrock-GUI.mcpack
  textures/  2301 file
  font/        12 file   <- glyph_E1..F8.png, 512x512
  ui/           2 file
  manifest.json
```

Semua ikon scoreboard, ikon NPC, dan panel menu ada di **12 halaman glyph**
itu.

Sebelum `generate_bedrock_pack` diaktifkan, pack inilah yang dikirim ke
pemain Bedrock, jadi ikon muncul.

Setelah step itu aktif (v8 ke atas), **CraftEngine mengirim pack
Bedrock-nya sendiri**. Satu client hanya bisa memakai satu pack Bedrock
utama — jadi pack CE **menggantikan** pack lama. Pack CE tidak berisi
`font/glyph_*.png`, karena CraftEngine tidak tahu apa-apa soal file itu.

Hasilnya: glyph hilang, teks biasa tetap.

Urutan kejadiannya cocok:

| Waktu | Yang berubah | Ikon |
|---|---|---|
| sebelum v8 | pack lama dipakai | muncul |
| v8, `bedrock.enable: true` | pack CE mengambil alih | **hilang** |

---

## Cara perbaiki

### Langkah 1 — Ambil paket glyph

**https://drive.google.com/file/d/1EYidtlLgbvyG8UFK_W_gpKkutXji7MMK/view**

Isinya 12 halaman glyph dari pack lama kamu, sudah disusun jadi pack CE.

### Langkah 2 — Taruh di folder resources CraftEngine

```
plugins/CraftEngine/resources/glyph-pribadi/
    pack.yml
    textures/font/glyph_E1.png ... glyph_F8.png
    ui/chest_screen.json
    ui/data_driven_container_screen.json
```

Nama folder bebas. Yang wajib: ada `pack.yml` di dalamnya.

### Langkah 3 — Reload

```
/ce reload all
```

Cek log, harus muncul baris baru:

```
Loaded pack: glyph-pribadi. Default namespace: glyph-pribadi
```

Kalau baris itu tidak ada, foldernya salah tempat.

### Langkah 4 — Restart penuh

```
/stop
```

lalu nyalakan lagi. Pack Bedrock hanya dibaca ulang saat Geyser mulai.

### Langkah 5 — Uji

Join Bedrock. Ikon scoreboard dan NPC harus kembali.

---

## Kalau `ui/` membuat menu CraftEngine aneh

Folder `ui/` berisi `chest_screen.json` dan
`data_driven_container_screen.json` dari pack lama. File ini **menimpa**
panel GUI CraftEngine.

Kalau menu CE jadi rusak:

1. Hapus `plugins/CraftEngine/resources/glyph-pribadi/ui/`
2. `/ce reload all` + restart

**Glyph tetap jalan tanpa `ui/`.** Ikon scoreboard/NPC ada di
`textures/font/`, bukan di `ui/`.

---

## Kalau ikonnya tetap hilang

Berarti ada sumber lain yang tersisa. Jalankan:

```bash
/ce reload all
grep -iE "font|glyph|pack" logs/latest.log | tail -40
```

Yang dicari:

| Baris | Arti |
|---|---|
| `Loaded pack: glyph-pribadi` | paket terbaca |
| `resource_pack.bedrock.font.provider` | ada provider font gagal dibaca — kirim barisnya |

Lalu kirim hasil:
```bash
unzip -l plugins/CraftEngine/cache/hosted/default/resource_pack.zip | grep -i "font/glyph"
```
Harus ada 12 file `glyph_*.png`.

---

## Kenapa bukan pack furniture

`craftengine-furniture.zip` isinya hanya:
- `models/*.json` 101
- `textures/*.png` 78
- `configuration/items/*.yml` 6

**Tidak ada** `assets/minecraft/font/` sama sekali. Pack furniture tidak
bisa menghapus ikon. Menghapus folder `furniture/` tidak akan membantu.

---

## Catatan: glyph di Java

Kalau ikon yang hilang ternyata di **Java**, penyebabnya beda — pack Java
tidak tergantikan oleh CraftEngine. Di kasus itu yang perlu dicek adalah
apakah pack server masih aktif di daftar Resource Packs client.
