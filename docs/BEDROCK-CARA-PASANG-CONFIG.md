# Cara pasang `generate_bedrock_pack` — jangan tulis ulang

## Snippet yang kamu kirim salah indentasi

```yaml
   - type: generate_bedrock_pack
      input: ...
```

Dua masalah:

1. **Kurang 2 spasi.** `- type:` harus **8 spasi**, `input:` harus **10 spasi**.
   Yang kamu tulis 7 dan 10 → YAML menolak, atau `input` dianggap
   bukan milik step itu.
2. **Barisnya sudah ada di config kamu.** Tidak perlu ditulis ulang.

---

## Yang benar: cuma hapus tanda `#`

Buka `plugins/CraftEngine/config.yml`. Cari bagian ini
(ada di sekitar baris 38–41):

```yaml
      # - type: generate_bedrock_pack
      #   input: "./generated/resource_pack.zip"
      #   output: "../Geyser-Spigot/extensions/craftengine/data/craftengine.cedata"
      #   protection: false  # requires premium version
```

Hapus **`# `** di depan keempat baris — **jangan geser spasi apa pun**.

Hasilnya:

```yaml
        - type: generate_bedrock_pack
          input: "./generated/resource_pack.zip"
          output: "../Geyser-Spigot/extensions/craftengine/data/craftengine.cedata"
          protection: false
```

---

## Patokan indentasi

```
resource-pack:                0 spasi
  workflows:                  2
    default:                  4
      steps:                  6
        - type: generate      8   <- "-" di kolom 8
          path: ...          10   <- isi step, 10
        - type: zip           8
          path: ...          10
        - type: upload        8
        - type: send_pack     8
        - type: generate_bedrock_pack   8   <- taruh di sini
          input: ...                    10
          output: ...                   10
          protection: false             10
```

Aturan: **tanda `-` sejajar dengan step lain**, isinya **2 spasi lebih dalam**.

---

## Kalau config kamu berbeda dari contoh

Bukan masalah. Yang penting: baris `- type: generate_bedrock_pack`
**sejajar** dengan `- type: send_pack` di atasnya.

Kalau `- type: send_pack` ada di 8 spasi, yang baru juga 8.
Kalau di 10, yang baru juga 10.

---

## Cara cek indentasi tanpa menebak

Kalau ragu, jalankan ini di server (atau kirim outputnya ke saya):

```bash
sed -n '/workflows:/,/packs:/p' plugins/CraftEngine/config.yml | cat -A | grep -n "type:"
```

`cat -A` menampilkan spasi sebagai apa adanya, dan `$` di akhir baris.

---

## Setelah itu

```
/ce reload all
```

Lihat console. Kalau berhasil, muncul file:

```
plugins/Geyser-Spigot/extensions/craftengine/data/craftengine.cedata
```

Cek ukurannya:

```bash
ls -lh plugins/Geyser-Spigot/extensions/craftengine/data/craftengine.cedata
```

Ratusan KB sampai beberapa MB = wajar.

Lalu **`/stop` dan start lagi** — `.cedata` dibaca saat Geyser mulai.

---

## Kalau `output` error / folder tidak ada

Path dihitung dari `plugins/CraftEngine/`. Jadi:

```
plugins/CraftEngine/../Geyser-Spigot/extensions/...
= plugins/Geyser-Spigot/extensions/...
```

Kalau folder Geyser kamu bernama `Geyser` (bukan `Geyser-Spigot`),
ganti `output`-nya:

```yaml
          output: "../Geyser/extensions/craftengine/data/craftengine.cedata"
```

Folder `extensions/craftengine/data/` dibuat otomatis.

---

## Kalau muncul error YAML saat reload

Gejalanya: `/ce reload all` menolak config, atau fitur lain mati.

Penyebab tersering: **campur tab dan spasi**. YAML tidak mengizinkan tab
untuk indentasi — harus spasi semua.

Cek:

```bash
grep -Pn "\t" plugins/CraftEngine/config.yml
```

Kalau ada hasil, ganti tab jadi spasi.
