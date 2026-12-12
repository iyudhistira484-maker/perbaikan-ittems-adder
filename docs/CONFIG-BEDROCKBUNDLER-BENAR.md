# Config BedrockBundler yang benar

Ditanya 2026-12-12 setelah mengirim potongan:

```yaml
sync:
  http:
    token: c3a9ca028ca8777532af296a8d3dfdb403a242be88ad8fe9
```

---

## 🔴 DULUAN: token itu sudah bocor

Token itu **shared secret** antara plugin dan extension. Sekarang sudah
terkirim di chat, jadi anggap **tidak rahasia lagi**.

**Perbaiki:** buka `plugins/BedrockBundler/config.yml`, kosongkan:

```yaml
sync:
  http:
    token: ""
```

Simpan, restart. Plugin membuat token baru sendiri saat start
(komentar di source: *"Generated on first start"*).

**Atau lebih baik — jangan pakai HTTP sama sekali.** Lihat bagian
"Jangan pakai HTTP" di bawah.

---

## 🔴 Kedua: potongan itu tidak akan jalan

Ada **dua** masalah.

### 1. Strukturnya bukan berkas utuh

`sync.http.token` itu **satu bagian** dari
`plugins/BedrockBundler/config.yml`. Kalau kamu taruh potongan itu
sebagai isi berkas, semua key lain hilang dan plugin pakai default —
termasuk `source: AUTO`, padahal kamu butuh `ITEMSADDER`.

### 2. Extension TIDAK membaca YAML

Saya periksa source-nya. Extension membaca:

```
plugins/Geyser-Spigot/extensions/bedrockbundler/config.properties
```

**`.properties`**, bukan `.yml`. Key yang dibaca:

| key | arti |
|---|---|
| `source` | `LOCAL` / `FOLDER` / `HTTP` (default `LOCAL`) |
| `url` | alamat bundle (hanya untuk HTTP) |
| `token` | shared secret (hanya untuk HTTP) |
| `folder` | path (hanya untuk FOLDER) |
| `timeout-seconds` | batas waktu (default 30) |

Jadi `sync: http: token:` dalam bentuk YAML **tidak akan dibaca
extension sama sekali**.

---

## ✅ Config yang benar untuk server kamu

Server kamu punya **Geyser-Spigot di mesin yang sama**. Untuk kasus itu
plugin-nya sudah punya jalur otomatis — tanpa token, tanpa port, tanpa
rahasia.

### `plugins/BedrockBundler/config.yml`

```yaml
# Sumber konten. Kamu pakai ItemsAdder, bukan Nexo.
source: ITEMSADDER

# Konversi ulang otomatis tiap /iazip atau /iareload.
auto-convert: true

# Nama pack yang dikirim ke pemain Bedrock.
pack-name: "PremiumSetup-Bedrock-v1"

# Ukuran ikon inventori untuk model 3D (16-256).
icon-size: 64

fonts:
  enabled: true
  cell-size: 32
  gui-offset-x: -16

furniture:
  # Ini yang bikin furniture tampil di Bedrock.
  enabled: true
  yaw-offset: 0
  y-offset: 0

sync:
  # AUTO = LOCAL kalau Geyser-Spigot ada di server ini. Itu kasus kamu.
  # Tidak perlu http block sama sekali.
  type: AUTO
```

**Itu saja.** Tidak ada `http:`, tidak ada `token:`.

### Extension

Karena `sync.type: AUTO` dan Geyser-Spigot ada di server yang sama,
plugin menulis langsung ke folder Geyser dan memasang extension-nya
sendiri. Kamu **tidak perlu membuat** `config.properties`.

---

## Kapan `sync.http` dipakai

Hanya kalau **Geyser berjalan di mesin/proxy lain** (Velocity,
BungeeCord, atau Standalone terpisah). Baru saat itu:

`plugins/BedrockBundler/config.yml`
```yaml
sync:
  type: HTTP
  http:
    bind: "0.0.0.0"
    port: 8765
    token: "biarkan kosong, plugin isi sendiri"
```

`plugins/Geyser-Spigot/extensions/bedrockbundler/config.properties`
```properties
source=HTTP
url=http://IP-PAPER-KAMU:8765
token=<token yang sama dengan di atas>
timeout-seconds=30
```

⚠️ Perhatikan: **`.properties`, pakai `=`, bukan `:`**. Dan `source`
harus `HTTP` di **kedua** sisi.

---

## Ringkas

| | kamu kirim | yang benar |
|---|---|---|
| berkas | potongan YAML | `plugins/BedrockBundler/config.yml` utuh |
| format extension | YAML | **`.properties`** |
| token | terkirim di chat | **kosongkan, biarkan regenerate** |
| `sync` | `http` | **`type: AUTO`** (Geyser satu mesin) |

Server kamu: Geyser-Spigot di mesin yang sama → **jangan pakai HTTP.**
Lebih sederhana, tanpa rahasia, tanpa port terbuka.
