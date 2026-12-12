# "PL furniturenya apa?" — jawaban jujur

Ditulis 2026-12-12. Mengoreksi klaim saya sendiri di jawaban sebelumnya.

---

## Jawabannya: **tidak ada plugin baru yang perlu dibeli**

ItemsAdder **sudah** plugin furniture. Kamu tidak perlu menambah plugin.

Yang kamu butuhkan adalah **ISI** (model furniture) + **PENERJEMAH** Bedrock.
Itu bukan plugin, itu addon pack dan extension.

Tapi kamu minta plugin. Jadi ini perbandingan yang benar-benar plugin.

---

## ⚠️ Koreksi: CraftEngine TIDAK menjamin furniture di Bedrock

Jawaban saya sebelumnya terlalu cepat. Saya baca ulang dokumen resminya.

Di halaman CraftEngine, bagian Bedrock, kalimatnya:

> *"With Geyser and the CraftEngine Geyser extension, Bedrock players can
> see custom **items and blocks** on the same server as Java Edition
> players."*

**"items and blocks".** Furniture **tidak disebut**.
Dan halaman yang sama menulis: **"Custom entities are planned for 2027."**

Jadi:

| | Java | Bedrock |
|---|---|---|
| CraftEngine item | ✅ | ✅ extension resmi |
| CraftEngine block | ✅ | ✅ extension resmi |
| **CraftEngine furniture** | ✅ | ⚠️ **butuh kerja tambahan** |

Furniture CraftEngine = display entity. Bedrock tidak punya display entity.
Extension resmi CraftEngine **tidak** menanganinya.

Yang harus kamu tambah:
1. **GeyserDisplayEntity** (AGPL-3.0, 64 ⭐, terakhir push 1 Nov 2026)
   — komunitas, bukan resmi, tapi README-nya menyebut CraftEngine
2. **Converter** untuk membuat mapping-nya — Kafal (akun, hosted) atau
   `java2bedrockclient` (client-side, gratis)

Itu 3 komponen untuk satu fitur. Bisa jalan, tapi **bukan "install dan
selesai"**.

---

## Peringkat sebenarnya: plugin furniture Java + Bedrock

| # | plugin | furniture di Bedrock | harga | catatan |
|---|---|---|---|---|
| 1 | **Nexo + Scaffolding** | ✅ **resmi**, extension bawaan addon | ~$16 + addon | paling matang, tapi bayar |
| 2 | **CraftEngine** | ⚠️ lewat GeyserDisplayEntity + converter | gratis | item/block resmi, furniture tidak |
| 3 | **cutebear's furniture** | ✅ jalan, 6 langkah | gratis | cuma **13** furniture |
| 4 | **Hyengine** | ✅ native bridge | gratis | **2 ⭐, mati 3 bulan** |
| ❌ | **MyFurniture** | ❌ tidak didukung | — | 277 furniture, tak terpakai |
| ❌ | **ItemsAdder sendirian** | ❌ tanpa BedrockBundler/GDE | sudah lunas | plugin **sudah** ada |

---

## Yang sebenarnya saya sarankan

**Jangan tambah plugin.** Tambah tiga barang ini ke ItemsAdder-mu:

| barang | jenis | fungsi | harga |
|---|---|---|---|
| Furniture plus | addon pack | isi furniture (sofa, meja, lampu) | **gratis** |
| BedrockBundler | plugin + extension | terjemahkan pack ItemsAdder → Bedrock | **gratis** |
| — | — | — | **Rp0** |

BedrockBundler **bukan** plugin furniture. Dia penerjemah.
Tapi dia yang membuat furniture ItemsAdder-mu tampil di Bedrock —
sesuatu yang tidak dilakukan plugin mana pun di tabel atas.

---

## Kalau kamu tetap mau plugin terpisah yang paling aman

**Nexo + Scaffolding.** Ini satu-satunya yang Bedrock-nya resmi dan
didukung vendor, bukan komunitas.

- Nexo: https://modrinth.com/plugin/nexo
- Scaffolding: https://docs.nexomc.com/addons/scaffolding
- Nexo `v1.222.1` (9 Des 2026) · 759 ⭐

**Tapi:** Scaffolding masih **early access**, bayar, dan mengunggah pack-mu
ke layanan converter online. Dan kamu tetap harus tulis ulang 49 pack
ItemsAdder ke format Nexo.

Untuk kebutuhanmu — furniture bertekstur yang tampil di Java **dan**
Bedrock — itu jalan termahal dengan hasil yang sama seperti opsi gratis.

---

## Ringkas satu kalimat

> **Plugin furniture-mu sudah ada: ItemsAdder.**
> Yang belum ada cuma isinya (furniture pack, gratis) dan penerjemah
> Bedrock-nya (BedrockBundler, gratis).

Kalau kamu mau beli plugin furniture terpisah supaya "lebih beres",
satu-satunya yang beda kelas adalah **Nexo + Scaffolding** — dan kamu
harus siap menulis ulang semuanya.
