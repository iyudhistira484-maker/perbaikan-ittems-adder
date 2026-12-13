# Furniture di Bedrock — Langkah Konkret

Status: **jalurnya ada dan sudah terbukti di kode.** Belum diuji di klien
kita karena sandbox ini tidak punya Minecraft.

---

## Koreksi dokumen lama

`docs/STATUS-FURNITURE-BEDROCK.md` menyimpulkan **"tidak bisa"**.

Kesimpulan itu **benar untuk FurnitureLib, salah untuk CraftEngine.**

| | FurnitureLib (yang lama) | CraftEngine (yang sekarang) |
|---|---|---|
| Entitas | `armor_stand` | `item_display` |
| Jumlah | 2.522 armor stand | 80 furniture |
| Wujud di Bedrock | model armor stand ikut terlihat / hilang total | ditangani ekstensi Geyser |
| `Invisible` | tidak ada di Bedrock → gagal | tidak dipakai |

Bukti dari data kita sendiri:

```
80 / 80 furniture pakai type: item_display
 0 / 80 pakai armor_stand
```

Jadi seluruh argumen `SCALE` / `Invisible` / "armor stand tak berbadan" di
dokumen lama **tidak berlaku lagi**.

### Bukti dari kode ekstensi

`bedrock/geyser-extension/.../display/GeyserModelDisplayManager.java`
mendaftarkan entitas Bedrock buatan:

```java
private ModelDisplayProperties registerCarrier(GeyserDefineEntitiesEvent event,
                                               String identifier) {
    Identifier id = Identifier.of(identifier);
    event.register(CustomEntityDefinition.of(id));   // entitas kustom Bedrock
    ModelDisplayProperties carrier = new ModelDisplayProperties(id);
    this.carriers.put(id, carrier);
    return carrier;
}
```

Lalu `displays.get("items")` memetakan tiap ID item → model yang dirender
entitas itu. Itu **persis** cara furniture kita dikirim ke Bedrock.

Untuk duduk: `TextPassengerSeats.java` ada di folder yang sama — penumpang
(seat) juga ditangani.

---

## Yang harus kamu lakukan

### 1. Pastikan ekstensi ada di tempat yang benar

```
plugins/Geyser-Spigot/extensions/craft-engine-geyser-extension-<versi>.jar
```

Bukan di `plugins/`, bukan di subfolder lain.

⚠️ **Versi harus cocok dengan CraftEngine core kamu.**

| CraftEngine core | Ekstensi |
|---|---|
| 26.11 | `...-26.11-1130.jar` |
| 26.9 | `...-26.9-*.jar` |

Kalau beda, `.cedata` bisa ditolak saat dimuat.

Cek versi core kamu: `/ce version` atau lihat nama `CraftEngine-*.jar`.

### 2. Tambahkan langkah `generate_bedrock_pack`

Di `plugins/CraftEngine/config.yml`, cari bagian:

```yaml
resource-pack:
  workflows:
    default:
      steps:
        ...
        - type: zip
          path: ./generated/resource_pack.zip
```

Tambahkan **di baris terakhir**, sejajar dengan `zip`:

```yaml
        - type: generate_bedrock_pack
          input: ./generated/resource_pack.zip
          output: ../Geyser-Spigot/extensions/craftengine/data/craftengine.cedata
          protection: false
```

Kedua field `input` dan `output` **wajib**.

### 3. Generate

```
/ce reload all
```

Workflow `default` sekarang menulis pack Java **dan** `.cedata` sekaligus.

Kalau tidak mau setiap reload menulis ulang (agak lambat), pakai workflow
terpisah:

```yaml
resource-pack:
  workflows:
    default:
      steps:
        ...            # punyamu, jangan diubah
    bedrock:
      steps:
        - type: generate
        - type: zip
          path: ./generated/resource_pack.zip
        - type: generate_bedrock_pack
          input: ./generated/resource_pack.zip
          output: ../Geyser-Spigot/extensions/craftengine/data/craftengine.cedata
          protection: false
```

lalu `/ce reload all` → `/ce workflow bedrock`.

### 4. Cek file-nya ada

```
plugins/Geyser-Spigot/extensions/craftengine/data/craftengine.cedata
```

Kalau ada dan ukurannya ratusan KB → berhasil.

### 5. Restart penuh

```
/stop
```

lalu start. `.cedata` dibaca **saat Geyser mulai**, bukan saat reload.
Reload saja tidak cukup.

### 6. Uji dari Bedrock

Join → terima resource pack → `/ce item get iadeco:white_bar_chair` →
pasang → lihat.

---

## Nama folder Geyser

Path `../Geyser-Spigot/...` dihitung dari `plugins/CraftEngine/`.

```
plugins/CraftEngine/../Geyser-Spigot/extensions/...
= plugins/Geyser-Spigot/extensions/...
```

Kalau folder Geyser kamu bernama lain (`Geyser`), sesuaikan:

```yaml
          output: ../Geyser/extensions/craftengine/data/craftengine.cedata
```

Folder `extensions/craftengine/data/` dibuat sendiri oleh CraftEngine.

---

## Yang perlu diperhatikan

| Hal | Status |
|---|---|
| Model 3D furniture | ✅ ekstensi mendukung (`GeyserModelDisplayEntity`) |
| Duduk di kursi | ✅ `TextPassengerSeats` ada |
| Rotasi furniture | ✅ `DisplayPose` + `ModelDisplayInterpolation` |
| Tiny/small display | ✅ `GeyserHeldItemTypes` |
| Teks / papan nama | ✅ `GeyserTextDisplayEntity` |

**Yang tidak dapat dipastikan tanpa uji klien:**

1. Apakah model 3D ter-render sempurna di Bedrock
2. Apakah posisi/tinggi furniture sama persis dengan Java
3. Apakah seat menyambung tepat saat diklik

Saya tidak akan bilang "sudah pasti bisa" — saya hanya bisa memastikan
**jalurnya ada dan kodenya lengkap**.

---

## Kalau gagal — gejala & sebab

| Gejala | Penyebab | Perbaikan |
|---|---|---|
| Bedrock tidak terima pack | `.cedata` belum ada | langkah 2–3 |
| `.cedata` ada tapi tak dipakai | server belum restart | langkah 5 |
| Furniture hilang total | versi ekstensi ≠ core | samakan versi |
| Error `craftengine` di log Geyser | ekstensi gagal muat | cek versi, restart |
| Furniture muncul tapi kotak ungu | tekstur tidak terekspor | pastikan `generate_bedrock_pack` dijalankan **setelah** `zip` |
| Bisa dilihat tapi tidak bisa dipasang | item tidak dikirim ke Bedrock | cek `bedrock.item.creative-inventory-packet.enable: true` |
| Duduk tapi posisi ngawur | seat offset | kirim item mana, saya sesuaikan per item |

---

## Ringkas

```
1. ekstensi di plugins/Geyser-Spigot/extensions/  (versi = core)
2. tambah step generate_bedrock_pack di config.yml
3. /ce reload all
4. cek craftengine.cedata
5. /stop lalu start
6. join Bedrock, terima pack, tes
```
