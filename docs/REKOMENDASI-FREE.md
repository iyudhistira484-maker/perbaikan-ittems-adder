# Rekomendasi versi GRATIS

Diminta 2026-12-12: *"rekomen yg free"*

Semua di bawah Rp0. Tidak ada yang perlu dibeli.

---

## Yang saya pilih

| # | barang | jenis | fungsi | ukuran |
|---|---|---|---|---|
| 1 | **Furniture plus** | addon pack | isi furniture (sofa, meja, lampu, 6–9 koleksi warna) | 85,1 KB |
| 2 | **BedrockBundler** | plugin | terjemahkan pack ItemsAdder → Bedrock | 677.367 B |
| 3 | **BedrockBundlerExtension** | Geyser extension | daftarkan konten ke Geyser | 495.628 B |
| 4 | `apply_item_display.py` | skrip (sudah saya buat) | ubah 3 furniture lama ke `item_display` | 5 KB |

**Total: Rp0.**

Kenapa bukan yang lain:

| kandidat | alasan tidak dipilih |
|---|---|
| CraftEngine | bagus, tapi kamu **sudah** punya ItemsAdder — dua engine = 2 pack berebut |
| Hyengine | 2 ⭐, mati 3 bulan |
| cutebear's furniture | cuma 13 furniture, butuh 6 langkah manual |
| MyFurniture | Bedrock **tidak didukung** |
| Nexo | berbayar |

---

## Link — semuanya terverifikasi 302

**Furniture plus** (85,1 KB, gratis, addon ItemsAdder)
```
https://www.spigotmc.org/resources/addon-furniture-plus-itemsadder-free-version.100212/
```

**BedrockBundler plugin** → `plugins/`
```
https://github.com/al2wastaken/BedrockBundler/releases/download/v0.2.1-beta/BedrockBundler-0.2.1.jar
```

**BedrockBundlerExtension** → `plugins/Geyser-Spigot/extensions/`
```
https://github.com/al2wastaken/BedrockBundler/releases/download/v0.2.1-beta/BedrockBundlerExtension-0.2.1.jar
```

---

## Urutan pasang (jangan dibalik)

```
 1. STOP server
 2. Backup  plugins/ItemsAdder/  plugins/Geyser-Spigot/
 3. FurnitureLib -> rename "FurnitureLib-off"     (2.522 armor stand, mati di Bedrock)
 4. Taruh BedrockBundler-0.2.1.jar              -> plugins/
 5. Taruh BedrockBundlerExtension-0.2.1.jar     -> plugins/Geyser-Spigot/extensions/
 6. START server  (config.yml BedrockBundler dibuat)
 7. STOP, edit config.yml  (lihat deliverables/bedrock-free/config/)
 8. START
 9. Ekstrak Furniture plus ke  plugins/ItemsAdder/contents/
10. /iazip
11. Jalankan skrip item_display  (lihat bawah)
12. /iazip   lagi
13. /bedrockbundler status     -> harus OK
14. RESTART PENUH              -> Geyser hanya baca konten saat start
15. Tes
```

⚠️ **Langkah 14 tidak boleh dilewat.** Kalau cuma `/reload`, furniture tetap
tidak muncul dan kamu akan mengira ini gagal.

---

## Skrip: 3 furniture lama ikut tampil

Sudah saya buat dan **sudah dites** di salinan `ItemsAdder/contents/` kamu:

```
dracula_chest    armor_stand  (default)  -> item_display
vladimir_chest   armor_stand  (default)  -> item_display
starlight_chest  item_frame              -> item_display
```

Berkas: `deliverables/bedrock-free/scripts/apply_item_display.py`

Cara pakai:
```bash
# 1. lihat dulu, tidak mengubah apa pun
python3 apply_item_display.py --dry-run /path/ke/plugins/ItemsAdder/contents

# 2. terapkan (membuat .bak)
python3 apply_item_display.py --apply   /path/ke/plugins/ItemsAdder/contents

# 3. kalau ada yang salah
python3 apply_item_display.py --revert  /path/ke/plugins/ItemsAdder/contents
```

Hasil yang diuji:

```yaml
  dracula_chest:
    behaviours:
      furniture:
        entity: item_display
        fixed_rotation: true
        adjust_legacy_model: armor_stand   # <-- penjaga posisi model
```

- **Idempoten** — dijalankan 2x, jalankan kedua = 0 berkas diubah
- **Revert bekerja** — `item_display` diganti balik jadi `armor_stand`/`item_frame`
- **Tanpa PyYAML** — tidak perlu `pip install`
- **`.bak`** otomatis sebelum menulis

`adjust_legacy_model` itu yang mencegah furniture melayang saat entity
dipindah (bug resmi ItemsAdder #3821).

---

## Jebakan yang harus kamu tahu

### 1. Extension vs `premium.json` — pilih satu

Kamu punya `custom_mappings/premium.json` (489 CMD, 124.444 B).

Kalau **extension dipasang DAN** `premium.json` tetap ada, Geyser
mendaftarkan item **dua kali** → item duplikat/rusak.

```
Untuk furniture: extension DIPASANG, premium.json -> rename jadi .old
```

### 2. Furniture plus mungkin masih `armor_stand`

Pack itu dibuat 2022. Setelah ekstrak, cek satu `.yml`:

```bash
grep -rn "entity:" plugins/ItemsAdder/contents/<folder-furniture-plus>/
```

- Kalau `item_display` → aman
- Kalau kosong / `armor_stand` → jalankan skrip yang sama ke folder itu

### 3. FurnitureLib jangan dihapus dulu

Rename jadi `FurnitureLib-off`. `furniture.db` menyimpan semua furniture
yang sudah diletakkan pemain. Kalau plugin hilang total dan kamu perlu
membersihkan, datanya masih ada.

---

## Yang akan kamu lihat kalau berhasil

| | sebelum | sesudah |
|---|---|---|
| FurnitureLib | 2.522 armor stand, tak terlihat di Bedrock | dimatikan |
| Furniture baru | tidak ada | sofa/meja/lampu, **Java + Bedrock** |
| `dracula_chest` dkk | Java saja | **Java + Bedrock** |
| Biaya | — | **Rp0** |

---

## Kalau gagal

Yang paling sering:

| gejala | sebab | obat |
|---|---|---|
| furniture tidak muncul sama sekali | langkah 14 dilewat | restart penuh, bukan reload |
| muncul tapi melayang | `y-offset` salah | `furniture.y-offset` di config |
| muncul tapi menghadap salah | `yaw-offset` | `furniture.yaw-offset` |
| item dobel di inventori | extension + `premium.json` | rename `premium.json` |
| `/bedrockbundler status` error | locale Turki | tambah `-Duser.language=en` |

---

## Satu catatan jujur

Saya belum bisa tes ini di server kamu — sandbox saya tidak punya
Minecraft. Yang sudah saya buktikan:

- Semua link HTTP **302** (valid, bisa diunduh)
- Skrip **dites** pada salinan pack kamu yang asli: apply, idempoten, revert
- Config sesuai dokumentasi BedrockBundler v0.2.1-beta

Yang belum: apakah furniture benar-benar muncul di klien Bedrock-mu.
Itu baru bisa dijawab setelah kamu screenshot.

Kalau kamu jalankan dan hasilnya beda dari tabel "berhasil" di atas,
kirim screenshot-nya — saya sesuaikan.
