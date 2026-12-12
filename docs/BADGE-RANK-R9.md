# Badge Rank Tidak Sejajar — r9

Tanggal: 2026-12-12
Keluhan: "rank prefixnya aja yang terlalu kebawah tidak sejajar dengan
username, perbaiki yang kaya gitu, ku liat2 hampir semuanya terlalu kebawah"

---

## Yang sebelumnya saya salah pahami

Saya sempat mengira badge amber di name tag = glyph `⊦⊧⊨⊩⊪`
(`knightrank.png` 176×75). **Itu salah.** Badge rank sebenarnya ada di
`guis/badges/*.png` dan sudah ada di pack kita sebagai PUA `U+E400`–`U+E40F`
(MEMBER, KNIGHT, LORD, PALADIN, DUKE, KING, YOUTUBER, STREAMER, HELPER,
BUILDER, MOD, SRMOD, ADMIN, DEV, CODER, MANAGER, OWNER).

## Bug sebenarnya: badge panjang menyusut tingginya

Semua badge sumbernya **14 px tinggi**, dengan `height: 7` di font Java
(≈ lebar teks biasa). Tapi lebarnya beda-beda — MEMBER 56 px, YOUTUBER 72 px.

Rumus lama memaksa lebar jadi 1 sel (32 px) lalu **tinggi ikut terkunci**:

```python
if tw > sw: tw = sw
if th > sh: th = sh      # <-- tinggi ikut menyusut
```

Akibatnya badge yang lebih panjang justru lebih pendek:

| Badge | Lebar sumber | Tinggi seharusnya | Hasil r8 |
|---|---|---|---|
| MEMBER | 56 px | 14 | **8** (−43%) |
| PALADIN | 63 px | 14 | **7** (−50%) |
| YOUTUBER | 72 px | 14 | **6** (−57%) |

Karena badge-nya lebih pendek, ia berhenti jauh di atas dasar sel dan
terlihat "turun / tidak sejajar" dibanding baris teks di sebelahnya.
**198 glyph** terdampak pola ini.

## Perbaikan r9

Tinggi mengikuti `height` Java apa adanya, tidak lagi dikorbankan untuk
mengecilkan lebar. Lebar tetap dipotong ke 1 sel (karena itu batas sistem),
tapi tingginya utuh.

Hasil — semua badge seragam:

| Badge | bbox di sel | tinggi | dasar |
|---|---|---|---|
| MEMBER … ADMIN (16 badge) | `(0, 15, 32, 29)` | **14** | 29 = baseline |

**Tinggi seragam: YA.** Semua duduk tepat di baseline.

## Verifikasi regresi

- 2.693 sel glyph **identik** dengan r8 (tidak ada yang rusak)
- 379 sel berubah — **semuanya jadi lebih tinggi**, 0 jadi lebih pendek
- Halaman tetap **512 px** (12 halaman) → ukuran tampil tidak berubah
- Ikon item tetap 315×16 + 78×32 + 1×64
- 0 path ≥ 80, 0 tekstur menggantung, 145 panel, 394 item_texture

Pack: 2.751.635 byte, sha256 `83bba59e0a389dc4032adbbd2d115a4fd1bdf51197371141bdbc85e132a09bab`

## Batas yang tidak bisa dilewati

**Satu glyph Bedrock = satu sel.** Badge "MEMBER" butuh 56 px lebar,
sel hanya 32 px. Jadi badge **tidak bisa utuh** — sekarang dipotong di
32 px (teks "MEM" terlihat), tapi tingginya benar dan sejajar.

Kalau ingin badge utuh, jalurnya bukan glyph: pakai JSON UI, atau ganti
badge jadi teks berwarna (mis. `§6[MEMBER]`).

## Belum diuji

r9 **belum diverifikasi di klien.**
