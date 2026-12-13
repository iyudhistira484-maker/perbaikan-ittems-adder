# Link untuk tes — 3 berkas

Dibuat 2026-12-12. Semua link publik (`anyone/reader`), bisa langsung klik.

---

## 1. Pack utama — WAJIB

**`PremiumSetup-Bedrock-GUI.mcpack`** · 3.663.723 byte

https://drive.google.com/file/d/1jDp7SOqWNlc4QbAu-BWWaZTDBWhA4WHI/view

Isi: 401 panel GUI (2 layar), 951 glyph, 394 ikon item, prefix/emote/tag.

**Cara pasang:** buka link → Download → jalankan berkas `.mcpack` → Minecraft
otomatis mengimpor. Aktifkan di **Settings → Global Resources**.

---

## 2. Mapping Geyser — WAJIB

**`premium.json`** · 124.444 byte

https://drive.google.com/file/d/1hCWGFZYaZv71NcHt9wL5bCfBw4qAMNLp/view

Simpan ke:

```
plugins/Geyser-Spigot/custom_mappings/premium.json
```

⚠️ Nama **harus** `premium.json` — jangan diubah.
Setelah itu **restart Geyser** (bukan reload).

Isi: 489 mapping item CMD, 15 material.

---

## 3. Furniture fix — OPSIONAL

**`Furniture-Invisible-Fix.mcpack`** · 845 byte

https://drive.google.com/file/d/13PromRwR_e2125DZxEQKSyFIFpEwHinD/view

Hanya kalau kamu ingin furniture tampil. **Pasang DI ATAS pack no.1**, dan di
atas GeyserIntegratedPack (kalau aktif).

Kalau furniture masih hilang, coba matikan integrated pack:

```yaml
# plugins/Geyser-Spigot/config.yml
enable-integrated-pack: false
```

---

## Jangan dipasang

| berkas | kenapa |
|---|---|
| `PremiumSetup-Glyphs-Bedrock-26.70*.mcpack` | **duplikat**, sudah ada di pack no.1 |
| `bedrock-items/premium-items.mcpack` | ikon sudah ada di pack no.1 |
| `uji/GUI-UJI-Shop.mcpack` | pack uji |

---

## Urutan pasang

```
1. PremiumSetup-Bedrock-GUI.mcpack        -> Global Resources (paling bawah)
2. Furniture-Invisible-Fix.mcpack         -> DI ATAS no.1 (kalau dipakai)
   ... GeyserIntegratedPack               -> di bawah keduanya
3. premium.json                           -> custom_mappings/, lalu restart Geyser
```

---

## Yang perlu dicek setelah tes

Kirim screenshot + sebut yang mana:

| # | yang dicek | menu contoh |
|---|---|---|
| 1 | panel muncul, judul hilang | `/warps` |
| 2 | menu 1-3 baris ada panel | `/ranks`, `/teams` |
| 3 | menu 5-6 baris ada panel | shop, geyser |
| 4 | item masih bisa diklik | shop |
| 5 | furniture tampil | dekat spawn |
| 6 | ikon item CMD benar | `/kit` atau toolskins |

Kalau ada yang gagal, screenshot-nya cukup satu — saya bisa lacak.
