# Pack furniture — link + cara pasang

Jawaban singkat: **pack-nya belum ada di server.** Server cuma punya 7 item.
Sekarang sudah saya siapkan.

---

## Isi pack

3 furniture bertekstur custom, masing-masing **model 3D sendiri**, bukan
sekadar tekstur datar:

| item | entitas asli | tekstur | model |
|---|---|---|---|
| `dracula_chest` | armor_stand | 224×224 | 36 elemen, topi + jubah + halo ungu |
| `starlight_chest` | item_frame | 256×256 | 79 elemen, emas, sayap |
| `vladimir_chest` | armor_stand | 128×128 | 76 elemen, batuan + api |

Ketiganya sudah dikonversi:

```
entity: item_display
adjust_legacy_model: armor_stand   (atau item_frame)
```

Artinya: **Java tetap tampil sama persis** (posisi tidak meleset), dan
**Bedrock bisa merender** — ini syarat BedrockBundler.

File: `Furniture-3Chests-ItemDisplay.zip` 396.938 B · 167 entri · 3 folder.

---

## Cara pasang — 5 langkah

`plugins/ItemsAdder/contents/` di server-mu, ekstrak isi ZIP langsung ke
sana. Hasilnya:

```
plugins/ItemsAdder/contents/
├── draculaset/     <- baru
├── starlight/      <- baru
└── vladimir/       <- baru
```

Jangan bikin folder pembungkus lagi. Kalau jadi
`contents/Furniture-3Chests-ItemDisplay/draculaset/`, ItemsAdder tidak
akan membacanya.

### Lalu di konsol

```
1. /iareload
2. /iazip
3. restart server         <- WAJIB PENUH, bukan reload
```

Kenapa restart penuh: Geyser hanya membaca konten **saat start**.
BedrockBundler juga menulis bundle saat start.

### Sebelum /iazip

Pastikan `ProtocolLib` sudah di-update dulu — kalau tidak, peringatan
`Outdated builds break custom entity mount bones` masih berlaku dan
kursi/dudukan furniture bisa rusak.

---

## Cara ambil

Langsung klik:

```
https://drive.google.com/uc?export=download&id=1Ob36C5RPVfB4p43Oz1yKXeEssfgBhIfP
```

atau lihat halamannya:

```
https://drive.google.com/file/d/1Ob36C5RPVfB4p43Oz1yKXeEssfgBhIfP/view
```

File: `Furniture-3Chests-ItemDisplay.zip` · 396.938 B ·
MD5 `f74aea4e8030bd5645f1fb002352e0cc`

---

## Cara tes

Setelah restart:

```
1. Masuk server pakai Bedrock
2. Tunggu pack terunduh  (nama: BedrockBundler.mcpack)
3. /iaget dracula_chest
4. Pegang, klik kanan ke lantai
```

Kalau muncul chest hitam dengan topi dan halo ungu → **berhasil penuh**.
Kalau di Java juga muncul di posisi yang sama → `adjust_legacy_model`
bekerja.

---

## Yang perlu diingat

- Pack ini **isi 3 furniture**, bukan 50. Server-mu memang kosong;
  ini pengisi pertama supaya BedrockBundler ada bahan yang bisa dibuktikan.
- Butuh lebih banyak? `docs/REKOMENDASI-FREE.md` dan
  `docs/FULL-FURNITURE.md` berisi kandidat gratis yang bertekstur custom.
- Pack ini **tidak menimpa** apa pun. 7 item lama tetap ada, jadi totalnya
  jadi sekitar 10 item.
