# Eksekusi — ItemsAdder hanya untuk furniture

Keputusan 2026-12-12: **"pake itemadder aja deh"**

Oke. ItemsAdder tetap. Tidak ada plugin baru selain penerjemah Bedrock.
Ini yang tinggal dijalankan.

---

## Yang dipakai

| | barang | jenis | sudah ada? |
|---|---|---|---|
| 1 | **ItemsAdder** | plugin | ✅ |
| 2 | **BedrockBundler** | plugin | ❌ pasang |
| 3 | **BedrockBundlerExtension** | extension | ❌ pasang |
| 4 | **Furniture pack bertekstur** | addon | ❌ taruh |
| 5 | `scan_furniture.py` | skrip | ✅ **sudah saya buat & tes** |
| 6 | `apply_item_display.py` | skrip | ✅ **sudah saya buat & tes** |

ItemsAdder tetap memegang: armor, senjata, GUI, glyph, 49 pack.
**Tidak ada yang dibuang.**

---

## Pack bertekstur — pilih satu atau dua

Karena kamu mau tekstur custom (jawaban B), ini yang teksturnya asli:

| pack | isi | tekstur | harga |
|---|---|---|---|
| **Workshop Six sampler** | 5 model + 5 seri tema | **asli, kelas komersial** | **gratis** |
| **Furniture plus** (Yasss) | 6 koleksi warna | asli | **gratis** |
| Warehouse Furniture | 52 model + Blockbench | asli | $3.99 |
| FurniturePack | 94 model | asli | $6.99 |

**Mulai dari dua yang gratis.** Kalau kurang, baru beli.

```
https://www.planetminecraft.com/texture-pack/free-furniture-sample-pack/
https://www.spigotmc.org/resources/addon-furniture-plus-itemsadder-free-version.100212/
```

Ekstrak ke `plugins/ItemsAdder/contents/`.

---

## Dua skrip — sudah dites pada pack asli kamu

### 1. `scan_furniture.py` — cek dulu, tidak mengubah

```bash
python3 scan_furniture.py /path/plugins/ItemsAdder/contents
```

Hasil pada servermu **sekarang** (sudah saya jalankan):

```
Dipindai : 64 berkas .yml
Furniture: 3
  siap Bedrock (item_display) : 0
  PERLU diubah                : 3

[draculaset]  dracula_chest: armor_stand (default, entity tidak ditulis)
[starlight]   starlight_chest: item_frame
[vladimir]    vladimir_chest: armor_stand (default, entity tidak ditulis)
```

Jalankan lagi **setelah** mengekstrak pack baru — dia akan menunjukkan
pack mana yang belum `item_display`.

### 2. `apply_item_display.py` — perbaiki

```bash
python3 apply_item_display.py --dry-run /path/plugins/ItemsAdder/contents
python3 apply_item_display.py --apply   /path/plugins/ItemsAdder/contents
python3 apply_item_display.py --revert  /path/plugins/ItemsAdder/contents   # kalau salah
```

Setelah dijalankan, `scan_furniture.py` melaporkan:

```
siap Bedrock (item_display) : 3
PERLU diubah                : 0
```

Sudah saya buktikan di salinan pack kamu.

---

## Urutan eksekusi

```
STOP server
│
├─ 1. rename  plugins/FurnitureLib  ->  FurnitureLib-OFF
├─ 2. taruh   BedrockBundler-0.2.1.jar           ->  plugins/
├─ 3. taruh   BedrockBundlerExtension-0.2.1.jar  ->  plugins/Geyser-Spigot/extensions/
│
START   (config BedrockBundler dibuat otomatis)
│
├─ 4. edit plugins/BedrockBundler/config.yml
├─ 5. edit plugins/Geyser-Spigot/config.yml   (enable-custom-content: true)
├─ 6. rename premium.json -> premium.json.old   (cegah item dobel)
│
STOP + START
│
├─ 7. ekstrak pack furniture -> plugins/ItemsAdder/contents/
├─ 8. scan_furniture.py  contents/        <- lihat dulu
├─ 9. apply_item_display.py --apply contents/
├─10. /iazip
│
STOP + START
│
└─11. /bedrockbundler status   -> harus OK
   12. tes Java dulu, baru Bedrock
```

⚠️ Langkah 6, 10, dan START terakhir **wajib restart penuh**.
`/reload` tidak cukup — Geyser hanya baca konten saat start.

---

## Config yang diubah

```yaml
# plugins/Geyser-Spigot/config.yml
gameplay:
  enable-custom-content: true
```

```yaml
# plugins/BedrockBundler/config.yml
source: ITEMSADDER
auto-convert: true
furniture:
  enabled: true
  yaw-offset: 0
  y-offset: 0
pack-name: "PremiumSetup-Bedrock-v1"
```

---

## Jebakan yang sudah kita lewati bersama

| jebakan | status |
|---|---|
| FurnitureLib 2.522 armor stand | dimatikan (langkah 1) |
| Furniture `armor_stand` tak tampil di Bedrock | skrip item_display |
| Posisi model meleset setelah ganti entity | `adjust_legacy_model` |
| Item dobel (extension + premium.json 489 CMD) | rename .old |
| Furniture tidak muncul karena `/reload` | restart penuh |
| Tekstur vanilla, bukan custom | pack bertekstur asli |
| Furniture 3D tanpa tekstur (FurnitureLib) | mati |

---

## Yang belum bisa saya jamin

Saya tidak punya klien Minecraft di sini. Yang **sudah** terbukti:

- ✅ kedua skrip jalan pada `ItemsAdder/contents/` kamu yang asli
- ✅ semua link unduhan 302
- ✅ config sesuai dokumentasi BedrockBundler v0.2.1-beta

Yang **belum**: apakah furniture benar-benar muncul di klien Bedrock-mu.
Itu baru terjawab setelah kamu tes.

---

## Kalau gagal, kirim ini

1. hasil `scan_furniture.py`
2. hasil `/bedrockbundler status`
3. screenshot Bedrock (dan Java kalau bisa)

Dari tiga itu saya bisa tahu persis di langkah mana putusnya.
