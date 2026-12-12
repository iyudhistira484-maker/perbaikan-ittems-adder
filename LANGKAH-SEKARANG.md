# Lakukan ini sekarang

---

## 1. Ambil 2 jar ini

```
https://github.com/al2wastaken/BedrockBundler/releases/download/v0.2.1-beta/BedrockBundler-0.2.1.jar
https://github.com/al2wastaken/BedrockBundler/releases/download/v0.2.1-beta/BedrockBundlerExtension-0.2.1.jar
```

## 2. Stop server

## 3. Taruh

```
BedrockBundler-0.2.1.jar            ->  plugins/
BedrockBundlerExtension-0.2.1.jar   ->  plugins/Geyser-Spigot/extensions/
```

## 4. Rename

```
plugins/FurnitureLib                ->  FurnitureLib-OFF
plugins/Geyser-Spigot/custom_mappings/premium.json  ->  premium.json.old
```

## 5. Start server, lalu stop lagi

Ini supaya `plugins/BedrockBundler/config.yml` dibuat.

## 6. Buka `plugins/BedrockBundler/config.yml`

**Hapus semua isinya**, ganti dengan ini:

```yaml
source: ITEMSADDER
auto-convert: true
pack-name: "PremiumSetup-Bedrock-v1"
icon-size: 64

fonts:
  enabled: true
  cell-size: 32
  gui-offset-x: -16

furniture:
  enabled: true
  yaw-offset: 0
  y-offset: 0

sync:
  type: AUTO
```

## 7. Buka `plugins/Geyser-Spigot/config.yml`

Cari `enable-custom-content`, pastikan `true`:

```yaml
gameplay:
  enable-custom-content: true
```

## 8. Start server

## 9. Cek

```
/bedrockbundler status
```

Kalau bukan error merah → **berhasil**.

## 10. Masuk dari Bedrock

Bedrock akan minta download pack (`PremiumSetup-Bedrock-v1`). Terima.

Cari `dracula_chest` atau `vladimir_chest` di world.

---

# Kalau gagal

Kirim **satu** dari ini:

| gejala | kirim |
|---|---|
| `/bedrockbundler status` error | isi layar command-nya |
| pack tidak muncul di Bedrock | log Geyser saat start (cari "bedrockbundler") |
| furniture tetap tak terlihat | hasil `/bedrockbundler status` |

---

# Sisa satu hal nanti

Furniture pack bertekstur (Workshop Six / Furniture plus) **belum**
dipasang. Itu langkah berikutnya setelah yang di atas jalan.

Pakai yang sudah ada dulu: `dracula_chest` + `vladimir_chest` sudah
`armor_stand` → akan jadi `item_display` lewat skrip nanti.

**Jangan pasang pack baru sebelum langkah 1–10 ini berhasil.**
