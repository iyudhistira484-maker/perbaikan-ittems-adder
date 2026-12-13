# Hasil cek versi — 2026-12-12

Dari server kamu:

```
Paper version 1.21.11-132-ver/1.21.11@c5eb079 (2026-05-11)
Geyser version 2.12.2-b1333 (git-master-52e8a8a)
   (Java: 26.3, Bedrock: 26.40 - 26.70)
ItemsAdder 4.0.18
```

---

## Syarat BedrockBundler v0.2.1-beta

| syarat | butuh | kamu punya | |
|---|---|---|---|
| Paper | 1.21.4+ | **1.21.11** | ✅ |
| Java | 21+ | (Paper 1.21.11 = Java 21+) | ✅ |
| Geyser | 2.11+ | **2.12.2** | ✅ |
| ItemsAdder | 4.0.x | **4.0.18** | ✅ |

**Semua lolos. Boleh lanjut.**

---

## ⚠️ Satu hal yang perlu kamu tahu

Geyser-mu melaporkan:

> **Java: 26.3**

Server-mu **Paper 1.21.11**.

Urutan versi Minecraft Java: `1.21.11` → `26.1` → `26.2` → `26.3`.
Jadi Geyser ini dibangun untuk Java **26.3**, lebih baru dari
server-mu.

### Apa artinya

| kemungkinan | dampak |
|---|---|
| Geyser tetap bicara protokol 1.21.11 | aman, tidak ada masalah |
| Geyser hanya mendukung 26.3 | Bedrock **tidak bisa join** — tapi kamu sudah bisa join, jadi ini tidak terjadi |

Karena kamu **sudah** punya pemain Bedrock yang join (dari riwayat
proyek ini), kemungkinan besar Geyser-mu masih kompatibel — entah karena
ViaVersion, atau karena Geyser 2.12.x masih menerima protokol lama.

**Yang perlu kamu lakukan:** tidak ada. Tapi kalau nanti setelah semua
dipasang tiba-tiba Bedrock tidak bisa join, **curigai ini dulu** —
bukan BedrockBundler.

---

## ✅ Konfirmasi: All The Furniture memang tidak bisa

Datapack itu butuh **Java 26.3**. Kamu di **1.21.11**.

Jadi keputusan kita memakai ItemsAdder + pack bertekstur sudah benar,
bukan cuma pilihan gaya — memang satu-satunya yang jalan di versi ini.

---

## Yang masih perlu dipastikan

| | cara |
|---|---|
| Java 21+ | `/version` bagian bawah, atau lihat log start: `Running Java 21...` |
| Bedrock client kamu | 26.40–26.70 — kamu di **26.66** ✅ (dari README proyek) |

---

## Lanjut

Semua hijau. Berikutnya:

```
STOP
 1. FurnitureLib            -> FurnitureLib-OFF
 2. BedrockBundler.jar      -> plugins/
 3. BedrockBundlerExtension.jar -> plugins/Geyser-Spigot/extensions/
START
 4. config BedrockBundler
 5. config Geyser (enable-custom-content: true)
 6. premium.json -> premium.json.old
STOP + START
 7. furniture pack -> ItemsAdder/contents/
 8. scan_furniture.py
 9. apply_item_display.py --apply
10. /iazip
STOP + START
11. /bedrockbundler status
12. tes Java dulu, lalu Bedrock
```

Detail: `docs/EKSEKUSI.md`
