# AKAR MASALAH: URL resource pack kehilangan port

**Status: TERBUKTI dari bytecode, bukan dugaan.**

---

## Hasil tes browser kamu — semuanya masuk akal

Kamu membuka dua URL:

```
A.  http://cp1.cipismp.my.id/resourcepack         -> 404
B.  http://cp1.cipismp.my.id:25567/resourcepack   -> Unauthorized
```

### 404 di URL A

Port 80 di VPS-mu **bukan** server Minecraft. Itu **panel Pterodactyl**.
Panel itu menjawab request yang tidak dikenal dengan halaman
`404 — The requested resource was not found.`

Saya sudah cek: string `requested resource` **tidak ada** di dalam
`ItemsAdder-4.0.18.jar` sama sekali. Jadi 404 itu **bukan** dari
ItemsAdder. Itu panel.

### Unauthorized di URL B

Ini justru **kabar bagus**. `Unauthorized` (HTTP 401) **ada** di dalam jar,
di kelas `itemsadder/m/bam.class` — handler Netty milik
`simple_self_host`.

Artinya:

> **ItemsAdder BENAR-BENAR mendengarkan di port 25567 dan menyajikan
> pack-mu di sana.**

Kenapa browser ditolak? Class `bam` memeriksa header `User-Agent`, lalu
mencari salah satu dari:

```
Minecraft Java
Minecraft
```

Browser mengirim `Mozilla/5.0...` → tidak cocok → `401 Unauthorized`.
Ini memang **by design** dari `block_non_game_requests: true`.
Client Minecraft asli mengirim `User-Agent: Minecraft Java/1.21.x` →
lolos.

Jadi port bukan masalah. **Host di URL-nya yang salah.**

---

## Bukti bytecode: `simple_self_host` tidak pernah menambah port

Saya bongkar `itemsadder/m/ae.class`, method `an()V` (yang menyusun URL
resource pack). Urutan instruksinya:

### Cabang `self-host` — punya `append-port`

```
1620  ldc_w   resource-pack.hosting.self-host.append-port
1624  invokevirtual  z(String;Z)Z          <- baca boolean append-port
1627  ifne                 <skip>
1643  ldc_w   "%s:%s"                      <- format host:port
1653  ldc_w   resource-pack.hosting.self-host.server-ip
1663  ldc_w   resource-pack.hosting.self-host.pack-port
1670  invokestatic  String.format
```

### Cabang `simple_self_host` — TIDAK ADA port

```
1852  iconst_0
1853  putstatic ae.cn                      <- aktif
1857  ldc_w   resource-pack.hosting.simple_self_host.server_address
1863  invokevirtual  az(String;String)String   <- baca nilainya apa adanya
1866  putstatic ae.co

1869  getstatic ae.co
1872  ldc_w   "http://"
1875  invokevirtual startsWith          <- kalau diawali http://
...                                     <- potong skema (replaceFirst)
1905  ldc_w   "https://"
...                                     <- potong skema

1917  getstatic ae.co
1920  ldc_w   "auto"
1923  invokevirtual equals
1926  ifeq                 <skip>        <- kalau BUKAN "auto", lompat
1929  aload_2                            <- IP server
1930  getServer().getPort()
1941  invokedynamic (String;I)String     <- <<< DI SINI port ditambahkan
1946  putstatic ae.co

1949  getstatic ae.co
1952  ldc_w   "/"
1955  invokevirtual endsWith
1961  ... substring(0, length-1)         <- buang "/" di akhir

1979  getstatic ae.co
1982  ldc_w   "resourcepack"
1985  invokevirtual endsWith
1988  ifne                 <skip>
1991  ... append "/resourcepack"
```

### Baca apa yang terjadi

| nilai `server_address` | hasil |
|---|---|
| `auto` | masuk cabang `1926 ifeq` → `getServer().getPort()` → **`ip:25567/resourcepack`** |
| `cp1.cipismp.my.id` | **skip** cabang port → langsung `+ "/resourcepack"` → **`cp1.cipismp.my.id/resourcepack`** |

Jadi:

- **Tidak ada** kode yang menambahkan port untuk domain.
- **Tidak ada** pemotongan port dari domain (yang di-`replaceFirst` hanya
  `http://` dan `https://`).
- `simple_self_host` **tidak punya** opsi `append-port`. Opsi itu hanya
  ada di `self-host`.

Ini persis cocok dengan dua log-mu:

```
15:16  server_address: auto                -> http://0.0.0.0:25567/resourcepack
15:27  server_address: 'cp1.cipismp.my.id' -> http://cp1.cipismp.my.id/resourcepack
```

---

## Perbaikannya: satu baris

Karena port tidak dipotong, **taruh port langsung di nilainya**:

**File:** `plugins/ItemsAdder/config.yml` (di server, File Manager Pterodactyl)

```yaml
resource-pack:
  hosting:
    simple_self_host:
      enabled: true
      server_address: 'cp1.cipismp.my.id:25567'
```

Perhatikan: `https://` **tidak** ditulis. Plugin yang menambahkannya
sendiri (lihat `1872 ldc_w "http://"` — kalau tidak diawali `http://` atau
`https://`, plugin menambahkan `http://`).

Hasil yang diharapkan:

```
Download: http://cp1.cipismp.my.id:25567/resourcepack
```

---

## Kenapa BUKAN `self-host` / port 8163

Saya sempat menyarankan pindah ke `self-host` + port 8163 di pesan
sebelumnya. **Itu tidak perlu** — dan sekarang saya tahu alasannya.

Admin panel Pterodactyl-mu hanya mengalokasikan **25567, 25568, 25569**.
Port 8163 **tidak ada** di daftar allocation, jadi `self-host` akan gagal
bind. `simple_self_host` lebih baik karena memakai port game yang sudah
terbuka lewat Netty — **tanpa allocation tambahan**.

Syaratnya cuma satu: port-nya harus benar-benar ditulis di URL.

---

## Setelah config diubah

```
1. Simpan plugins/ItemsAdder/config.yml
2. /iareload
3. /iainfo
```

Lihat baris `Download:`. Harus muncul `:25567`.

Kalau sudah muncul:

```
4. /iazip
5. Tunggu "Done (xxs)!" di log
6. Baru join Java
```

Kalau `/iainfo` masih belum menampilkan `:25567`, berarti nilai YAML-nya
belum terbaca — kirim potongan config `simple_self_host`-nya.

---

## Cara pakai tes browser dengan benar

Karena `block_non_game_requests: true`, browser **tidak akan pernah**
bisa mengunduh pack — selalu `401`. Jadi jangan pakai "berhasil unduh"
sebagai patokan. Pakai **jenis responsnya**:

| respon browser | artinya |
|---|---|
| **404** / halaman panel | yang menjawab panel, **port salah** |
| **401 Unauthorized** | yang menjawab ItemsAdder, **port benar** ✅ |
| tidak bisa connect / timeout | tidak ada yang mendengar di port itu |

Dengan tabel ini, hasil tesmu kemarin:

```
A.  :80     -> 404   -> panel
B.  :25567  -> 401   -> ItemsAdder  ✅  (port sudah benar!)
```

Port-nya sudah sehat. Tinggal URL-nya yang harus menyebut port itu.

---

## Ringkasan status

| komponen | status |
|---|---|
| Config hosting (`server:` + 1 hosting) | ✅ benar, 4 warning hilang |
| ItemsAdder listen di 25567 | ✅ terbukti (401 dari `bam.class`) |
| Port di URL resource pack | ❌ **ini yang diperbaiki** |
| Pack terbangun | ✅ 17 MB / 6% |
| Bedrock bundle | ✅ 1.204 item |
| Furniture | ✅ 91 item |
| Resep `iasurvival` | ⏳ ZIP v3 belum di-deploy |
