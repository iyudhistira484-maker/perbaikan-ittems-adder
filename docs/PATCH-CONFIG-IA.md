# File mana yang harus diubah?

**Bukan di repo ini.** Di **server**.

---

## ✅ Hasilnya sudah terlihat di log 15:26

Perbandingan startup ItemsAdder, baris per baris:

| 15:16 (sebelum) | 15:26 (sesudah) |
|---|---|
| `ERROR » Please check your config.yml and see if you have enabled multiple host types.` | **hilang** |
| `ERROR » You have multiple hosting methods enabled… Defaulting to simple_self_host.` | **hilang** |
| `WARN » Using default server address: 0.0.0.0` | **hilang** |
| `WARN » Using default server port: 25567` | **hilang** |

Sekarang blok ItemsAdder langsung:

```
[15:26:37] INFO [ItemsAdder] Enabling ItemsAdder v4.0.18
[15:26:37] INFO » InteractiveChat detected, disabling `cache_font_images_and_effects_replacements`.
[15:26:37] INFO » (banner ItemsAdder 4.0.18)
```

**Nol ERROR, nol WARN** soal hosting. Config-nya sekarang valid.

Yang tinggal satu langkah: **verifikasi URL-nya**.

---

## Path-nya

Dari log-mu sendiri:

```
ItemsAdder »  - Path: /container/plugins/ItemsAdder/output/generated.zip
```

Jadi foldernya `/container/plugins/ItemsAdder/`. File yang diubah:

```
plugins/ItemsAdder/config.yml
```

Di File Manager Pterodactyl:

```
plugins/
└── ItemsAdder/
    └── config.yml        <- klik dua kali, edit
```

Itu **bukan** `plugins/ItemsAdder/output/generated.zip` (itu hasil `/iazip`,
jangan disentuh), dan **bukan** `plugins/ItemsAdder/contents/`.

---

## ⛔ Jangan upload `ItemsAdder/config.yml` dari repo

Salinan di repo ini **versi lama**. Buktinya:

| tanda | repo | server (4.0.18) |
|---|---|---|
| `disable-plugin-loading-messages_DONT_ASK…` | ada | tidak ada |
| blok `server:` | **tidak ada** | ada |
| `simple_self_host` | **tidak ada** | ada |

Kalau kamu upload yang dari repo, kamu kehilangan blok `server:` dan
`simple_self_host` — dan masalahnya malah tambah.

**Edit file yang sudah ada di server. Jangan ganti.**

---

## Edit 1 — tambah blok `server:`

Cari baris ini di `config.yml`:

```yaml
resource-pack:
```

**Tepat di atasnya**, sisipkan:

```yaml
server:
  address: cp1.cipismp.my.id
  port: 25567
```

Hasilnya jadi:

```yaml
update-checker: true
server:
  address: cp1.cipismp.my.id
  port: 25567
resource-pack:
  ...
```

> Kalau blok `server:` **sudah ada** di file-mu, jangan tambah lagi —
> cukup ubah nilainya dari `auto` menjadi domain dan port di atas.

---

## Edit 2 — blok `hosting`

Masih di file yang sama, cari `hosting:`. Bentuknya kira-kira:

```yaml
resource-pack:
  hosting:
    no-host:
      enabled: false
    ...
```

Yang wajib benar:

| kunci | nilai |
|---|---|
| `hosting.no-host.enabled` | `false` |
| `hosting.simple_self_host.enabled` | **`true`** |
| `hosting.simple_self_host.server_address` | `'cp1.cipismp.my.id'` |
| `hosting.simple_self_host.optimization.block_non_game_requests` | `false` |
| `hosting.lobfile.enabled` | `false` |
| `hosting.external-host.enabled` | `false` |
| `hosting.self-host.enabled` | `false` |

**Hanya satu `enabled: true` di seluruh blok `hosting`.** Kalau ada dua,
ItemsAdder mengulang error yang sama.

Kalau `simple_self_host` belum ada sama sekali di file-mu, sisipkan
sebagai anak `hosting:`:

```yaml
    simple_self_host:
      enabled: true
      server_address: 'cp1.cipismp.my.id'
      optimization:
        block_non_game_requests: false
        max_downloads_per_ip: 5
        max_speed_in_megabyte_ps: 30
```

---

## Terapkan

```
/iazip
/iainfo
```

Yang harus berubah di output `/iainfo`:

```
sebelum:  ItemsAdder »  - Download: http://0.0.0.0:25567/resourcepack
sesudah:  ItemsAdder »  - Download: http://cp1.cipismp.my.id:25567/resourcepack
```

Lalu tes di browser (bukan di Minecraft):

```
http://cp1.cipismp.my.id:25567/resourcepack
```

Harus langsung mengunduh ZIP. Kalau unduh — beres.

---

## Kalau `/iazip` bilang sesuatu

| pesan | artinya |
|---|---|
| `Host type: simple-self-host` + domain | ✅ berhasil |
| masih `0.0.0.0` | `server.address` belum terbaca — cek posisinya, harus **top-level** (tanpa spasi di depan) |
| `You have multiple hosting methods…` | masih ada >1 `enabled: true` di blok `hosting` |
| `Simple self host won't work with a port other than your server port` | `server.port` tidak sama dengan port game (25567) |

---

## Alternatif kalau mengedit YAML terasa rawan

Pakai metode `self-host` dengan port terpisah — tidak menyentuh blok
`server:` sama sekali:

```yaml
    simple_self_host:
      enabled: false
    self-host:
      enabled: true
      server-ip: 140.245.99.8
      pack-port: 8163
```

Butuh alokasi port **8163** di panel dulu (Network → Allocate Port →
Restart container). URL-nya jadi:

```
http://140.245.99.8:8163/generated.zip
```

Perhatikan bedanya: `self-host` pakai `/generated.zip`, `simple_self_host`
pakai `/resourcepack`.
