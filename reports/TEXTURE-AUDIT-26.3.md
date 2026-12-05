# Audit tekstur Java 26.3 — BELUM LOLOS

**Kesimpulan: paket yang dibagikan belum dapat dinyatakan bebas ungu-pink/model hilang.**

Audit dilakukan langsung terhadap [`ItemsAdder-SERVER-FILES-26.3.zip`](../deliverables/ItemsAdder-SERVER-FILES-26.3.zip), **tanpa mengubah ZIP tersebut**. Ini paket sumber server; `generated.zip` hasil `/iazip` dan log Minecraft client belum tersedia.

SHA-256 input: `7197ef331cf10e7d35e0925ee51be43e3d808d7428b41ba9aaeeb5e4cb69b0f1`.

## Hasil utama

| Pemeriksaan | Hasil |
|---|---:|
| Item ItemsAdder yang ditelusuri | **1.055** |
| Item dengan model tidak ditemukan | **119** |
| Item dengan referensi texture tidak ditemukan | **22** |
| Item dengan face `#missing` tanpa slot texture | **4** |
| **Total item dengan dependensi rusak/hilang** | **145** |
| Item tanpa dependensi hilang yang ditemukan oleh audit ini | 910 — **belum berarti berhasil dirender** |
| File PNG yang berhasil diverifikasi dan didekode | **2.110** |
| PNG/metadata animasi yang rusak menurut pemeriksa | **0** |
| Set armor native, layer pakai di tubuh | **4/4 lengkap pada sumber** |
| Referensi `font_images` dari YAML | **55/55 tersedia pada sumber** |

Untuk paket ini, tiga kelompok item bermasalah di atas tidak tumpang tindih: 119 + 22 + 4 = 145. Temuan tersebut menunjukkan referensi yang dapat menyebabkan missing model/texture; **bukan hasil observasi 145 item di dalam game**.

PNG yang sehat tidak cukup: Minecraft tetap dapat menampilkan ungu-pink jika model menunjuk filename/slot texture yang tidak ada, atau texture tidak dimasukkan ke atlas yang sesuai.

## Contoh yang dapat ditelusuri

| Item | Masalah pada sumber |
|---|---|
| `paladin:icon_bound_seal` | Model `paladin_model/icon_bound_seal.json` tidak tersedia. |
| `druid:scratch_1` | Texture `druid:druid_texture/scratch1` tidak tersedia. |
| `druid:druid_staff_shiny` | Texture `druid:druid_texture/druid_staff_shiny` tidak tersedia. |
| `draculaset:draculahelmet` | Icon `armor/dracula_helmet_icon.png` tidak tersedia. Layer armor saat dipakai **ada**. |
| `starlight:starlighthelmet` | Icon `armor/starlight_helmet_icon.png` tidak tersedia. Layer armor saat dipakai **ada**. |
| `surthar:hellrider_slash_1` | Face pada model memakai `#missing`, tetapi slot `missing` tidak didefinisikan. |
| `doombringer_axe:doombringer_axe_ultimate` | Face memakai `#missing`. |
| `reaper:avarice_scythe_evo` | Face memakai `#missing`. |
| `magiccosmetics:true_leviathan` | Face memakai `#missing`. |

Sebagai pembanding, rujukan model/texture `paladin:holy_wings_clean_5` yang diperbaiki sebelumnya **lolos penelusuran dependensi**. Itu belum merupakan uji render di client.

## Temuan tambahan di luar 145 item IA

Audit seluruh model, termasuk sisa model yang tidak dirujuk item IA, menemukan:

- **133 path model yang tidak tersedia**, termasuk model untuk 119 item IA dan beberapa referensi addon raw/parent yang hilang.
- **27 path texture yang tidak tersedia**, termasuk 22 item terdampak, texture armor Flamos lama, dan `minecraft:item/base/blank` pada model auto-generated lama yang tidak dipakai oleh item IA hasil migrasi.
- **11 model mempunyai slot `#missing`**, yaitu 4 model item IA di atas dan 7 model portal pada mapping raw.
- **1 bitmap font yang tidak tersedia**: `assets/minecraft/textures/char/black.png`, dirujuk oleh dua provider di `_iainternal/font/gui.json`.
- **7 dari 10 definisi item addon raw** mempunyai setidaknya satu cabang rusak. Ini **tidak berarti semua vanilla PAPER/COAL/armor rusak**; cabang fallback/CustomModelData yang berbeda bisa berbeda hasil.

Total **172 temuan unik**. Jumlah ini bukan jumlah PNG rusak dan bukan jumlah item. Beberapa temuan berasal dari model sisa/template; laporan memisahkan item IA terdampak, mapping raw, dan temuan tanpa pemakai item IA.

Sebagian file utilitas bisa dibuat/diganti ItemsAdder saat `/iazip`. Audit ini tidak mengasumsikan file itu pasti muncul; hasil build final harus diperiksa.

## Mengapa tes sebelumnya bisa lulus?

Laporan sebelumnya memeriksa format/struktur dan menempatkan aset hilang sebagai warning. **“0 error struktural” dan “tes otomatis lulus” bukan berarti semua texture lengkap atau sudah keload.**

Audit baru lebih ketat:

1. Mengikuti item definition → seluruh state → model → parent → texture/alias → PNG.
2. Mendeteksi `#missing`, alias siklik, parent hilang, dan nama resource dengan extension yang salah.
3. Memeriksa equipment native, font bitmap, dan `font_images`.
4. Membandingkan resource vanilla dengan index **Java 26.3** yang dipin, bukan menganggap setiap `minecraft:item/...` adalah vanilla.
5. Mengenali sprite trim hasil paletted atlas, sehingga texture vanilla yang memang dibuat dinamis tidak salah dilaporkan hilang.
6. **Menghasilkan exit code 1** bila ditemukan dependensi rusak; hasil audit tidak lagi tampak “lulus” hanya karena JSON valid.

**108 tes checker/migrator lulus. Audit asset paket tetap FAIL.** Tes ini memastikan alat mendeteksi kasus rusak, bukan menghapus kebutuhan uji Minecraft.

## File rincian

- [Daftar 145 item terdampak — CSV](affected-items-26.3.csv)
- [Daftar path/slot bermasalah — CSV](missing-assets-26.3.csv)
- [Laporan lengkap, termasuk seluruh 1.055 item — JSON](texture-audit-26.3.json)

## Apa yang masih diperlukan untuk menyatakan selesai?

1. Lengkapi model/texture asli yang hilang, serta perbaiki face `#missing` memakai texture yang benar. Jangan menggantinya dengan placeholder atau menghapus item hanya agar hasil pemeriksa terlihat hijau.
2. Build melalui `/iazip` pada runtime yang mendukung 26.3. Paket sumber ini tidak menyertakan atlas custom; atlas/font/shader final dapat dihasilkan atau diubah plugin.
3. Periksa **`generated.zip` yang benar-benar dikirim ke pemain**, bukan hanya ZIP file server. Pastikan file host sama dengan hasil build baru.
4. Uji dengan Java 26.3: reload pack, cek icon/item/state bow/shield/fishing/armor, lalu baca `.minecraft/logs/latest.log` untuk error resource, atlas, dan shader.

**Kirim `generated.zip` dari server dan `latest.log` client setelah mencoba.** Untuk memulihkan aset yang memang tidak disertakan, diperlukan source pack/backup lengkap yang memiliki file-file pada CSV.

## Mengulang audit

Dari checkout repository, dengan dependency `requirements-dev.txt` terpasang:

```bash
.venv/bin/python tools/audit_texture_links.py \
  deliverables/ItemsAdder-SERVER-FILES-26.3.zip \
  --output-dir reports
```

Exit code **1 saat ini adalah hasil verifikasi gagal yang disengaja**, bukan crash tool. Tool ini khusus paket sumber server 26.3 yang dibagikan; bukan pengganti Minecraft dan bukan pembaca generik hasil `/iazip`.

Referensi vanilla: [misode/mcmeta, tag 26.3-assets](https://github.com/misode/mcmeta/tree/26.3-assets), tree `79962f2b091fb6213b425b277a8725d737f3def8`. Index dan model parent kecil disimpan lokal agar audit dapat diulang tanpa internet.
