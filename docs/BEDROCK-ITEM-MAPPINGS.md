# Item CustomModelData di Bedrock — PremiumSetup

**493 item custom** milik server sekarang bisa tampil di Bedrock. Sebelumnya tidak terlihat
sama sekali: pemain Bedrock hanya melihat item vanilla (kertas, pedang besi, dst).

## Isi

| File | Ukuran | Tujuan di server |
|---|---|---|
| `premium-items.mcpack` | 883 KB | `plugins/Geyser-Spigot/packs/` |
| `premium.json` | 125 KB | `plugins/Geyser-Spigot/custom_mappings/` |

Total 394 ikon unik, 493 definisi, 15 base item, **0 gagal**.

| Base item | Jumlah |
|---|---|
| `paper` | 271 |
| `bow`, `crossbow`, `diamond_*` (7), `fishing_rod`, `netherite_*` (6) | 17 masing-masing |
| `wooden_hoe` | 1 |

Range CMD: `2001` (menu) sampai `110007` (blank), termasuk toolskin `50001–50017`,
prison `14101+`, RPG `15101–15402`.

## Instalasi

1. **Stop server.**
2. Upload:
   ```
   plugins/Geyser-Spigot/packs/premium-items.mcpack
   plugins/Geyser-Spigot/custom_mappings/premium.json
   ```
3. Pastikan `plugins/Geyser-Spigot/config.yml`:
   ```yaml
   gameplay:
     enable-custom-content: true    # default true; ubah butuh restart
   ```
4. **Start server** (Geyser hanya membaca mapping saat start — `/geyser reload` tidak cukup).
5. Pemain Bedrock **harus keluar lalu masuk lagi** agar pack baru terunduh.

## Cara kerja

Untuk setiap `range_dispatch` pada `custom_model_data` di
`assets/minecraft/items/*.json`, script membuat satu definisi Geyser bertipe `legacy`:

```json
{
  "type": "legacy",
  "custom_model_data": 50001.0,
  "bedrock_identifier": "premium:netherite_sword_50001",
  "bedrock_options": {
    "icon": "premium.item_toolskins_atlantis_sword_png",
    "display_handheld": true
  }
}
```

`icon` menunjuk ke shorthand di `textures/item_texture.json` dalam `.mcpack`.
Item yang `display_handheld: true` ditampilkan seperti alat/senjata di tangan
(semua pedang, kapak, pickaxe, shovel, hoe, bow, crossbow, fishing rod).

Model `condition` (mis. bow yang sedang ditarik) diselesaikan ke cabang `on_false`
— tampilan diam, itulah ikon yang benar untuk inventori.

## Yang belum sempurna

1. **Item yang sedang ditahan.** 3D/animasi tidak dibuat. Pedang toolskin akan tampil
   sebagai ikon datar di tangan, bukan model 3D. Semua model di pack ini memang
   `item/handheld` atau `item/generated` (flat), jadi tidak ada geometri yang hilang —
   hanya tidak ada efek ayun khusus.
2. **Durabilitas/glint** mengikuti base item vanilla, bukan toolskin.
3. **`player_head` (CMD 1)** dan `template_skull` dilewati karena memakai tekstur
   dinamis (profil kepala), bukan PNG statis.
4. **Bertabrakan dengan glyph pack.** Kalau `PremiumSetup-Glyphs` juga dipasang
   lewat Geyser `packs/`, keduanya dimuat — tapi pemain yang sama tidak bisa punya
   dua pack `glyph_XX.png`. Glyph dan item pack aman digabung karena file-nya berbeda.

## Verifikasi setelah start

Console Geyser akan menyebut jumlah custom item yang terdaftar, contoh:

```
[Geyser-Spigot] Registered N custom items
```

Sebelumnya hanya `1`. Setelah mapping dipasang harusnya jauh lebih banyak.

Uji di Bedrock: buka menu yang memakai item `paper` CMD (mis. `/menu`, helpmenu,
toolskin shop). Ikon harus muncul, bukan kertas polos.

## Regenerasi

```bash
python3 tools/build_bedrock_cmd_pack.py <pack.zip> -o outdir --namespace premium --cell 32
```
`--cell 32` = ikon 32×32 (lebih tajam di Bedrock). Pakai `--cell 16` untuk ukuran kecil.

Output: `<outdir>/premium-items.mcpack` dan `<outdir>/custom_mappings/premium.json`.
