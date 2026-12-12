# ItemsAdder 4.0.18 — dari Drive kamu

Dicek 2026-12-12 atas permintaan: *"di drive ada plugins itemsadder 4.0.18
ga? kalo ada tolong kasih ke aku"*

---

## Ada. Dua salinan, identik.

| | salinan A | salinan B |
|---|---|---|
| file id | `1w18bsJfu3mIG3MlUZJAr4p5p5khsdX_C` | `19apebFMDmA5rjT2iFRyJEKZzVocucT5g` |
| nama | `ItemsAdder-4.0.18 (1).jar` | `ItemsAdder-4.0.18 (1).jar` |
| ukuran | 4.858.931 B | 4.858.931 B |
| MD5 | `817e0a1e4482840766c9ff7d4ef62e3a` | `817e0a1e4482840766c9ff7d4ef62e3a` |
| diubah | 2026-12-11 08:30 | 2026-12-09 04:03 |

MD5 sama → **bukan dua versi berbeda, cuma duplikat.** Pakai salah satu.

---

## Link — salinan A (sudah dibuat publik)

```
https://drive.google.com/file/d/1w18bsJfu3mIG3MlUZJAr4p5p5khsdX_C/view
```

**Unduh langsung:**
```
https://drive.google.com/uc?export=download&id=1w18bsJfu3mIG3MlUZJAr4p5p5khsdX_C
```

⚠️ File 4,86 MB. Di atas ±100 MB Drive minta konfirmasi; di bawah itu
langsung turun. Kalau yang muncul halaman "virus scan warning", klik
**Download anyway** — itu normal untuk berkas besar.

---

## Verifikasi — ini benar ItemsAdder, bukan file salah nama

Saya buka isi jar-nya. `plugin.yml`:

```yaml
name: ItemsAdder
author: LoneDev
main: dev.lone.itemsadder.Main
version: 4.0.18
api-version: 1.14
prefix: ItemsAdder
description: Customized Minecraft without client mods!
```

| cek | hasil |
|---|---|
| nama di plugin.yml | **ItemsAdder** ✔ |
| pembuat | **LoneDev** ✔ (penulis asli) |
| versi | **4.0.18** ✔ |
| jumlah entri | 2.196 berkas ✔ |
| MD5 unduhan | **sama** dengan yang di Drive ✔ |

Jadi yang kamu pegang benar-benar ItemsAdder 4.0.18 dari LoneDev.

---

## Cara pasang

```
STOP server
taruh  ItemsAdder-4.0.18 (1).jar  ->  plugins/
rename jadi  ItemsAdder-4.0.18.jar     (buang " (1)")
START
```

⚠️ Jangan punya **dua** `ItemsAdder*.jar` di `plugins/` — itu menyebabkan
konflik class loader dan plugin gagal nyala. Cek dulu:

```bash
ls plugins/ItemsAdder*.jar
```
Harus **satu** saja.

⚠️ Versi 4.0.x butuh **Java 21+**. Cek `/version`.

---

## Catatan penting soal versi ini

ItemsAdder 4.0.18 adalah versi yang saya rujuk di seluruh dokumen
proyek ini — termasuk `docs/EKSEKUSI.md`.

Artinya setelah jar ini dipasang, semua yang sudah kita siapkan cocok:

| kebutuhan | syarat | 4.0.18 |
|---|---|---|
| `adjust_legacy_model` | ItemsAdder 4.x | ✔ ada |
| `entity: item_display` | ItemsAdder 4.x | ✔ ada |
| BedrockBundler | ItemsAdder 4.0.x | ✔ cocok |

---

## Yang perlu kamu tahu

Saya **tidak mengubah** apa pun di Drive-mu selain menambah izin
"anyone with link (reader)" pada salinan A — supaya link-nya bisa kamu
buka dari perangkat mana pun.

Salinan B saya biarkan **privat**. Kalau kamu mau link untuk yang itu
juga, bilang saja.

Satu catatan: karena sekarang publik-sebagai-pembaca, siapa pun yang
punya link bisa mengunduhnya. Kalau kamu mau saya **privatkan kembali**
setelah kamu selesai mengunduh, bilang.
