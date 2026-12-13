# Setup Geyser — Biar Player Bedrock Bisa Masuk

Panduan ini **bukan** tebakan. Isinya config yang sudah terbukti jalan di server
ini (Paper 1.21.11, Oracle Cloud, Pterodactyl), terverifikasi 2026-12-11.

---

## Yang dibutuhkan

| # | Komponen | Versi | Wajib? |
|---|---|---|---|
| 1 | Geyser-Spigot | **2.12.2+** | ✅ |
| 2 | Floodgate | 2.2.5+ | ✅ (untuk prefix `.` & auth) |
| 3 | **ViaVersion** | **≥ 5.12.0** | ✅ **WAJIB** |
| 4 | Port 25568 di firewall | TCP + UDP | ✅ |

**Nomor 3 paling sering kelewat.** Tanpa ViaVersion 5.12.0+, player Bedrock
ditolak dengan pesan:

```
This server does not support Java Edition 26.3, which is required for
Geyser to connect. The server needs to update or have the ViaVersion
plugin installed.
```

Kenapa? Geyser 2.12+ mengaku sebagai **client Java 26.3** (protocol 777).
Paper 1.21.11 cuma bicara protocol **774**. ViaVersion yang menerjemahkan.
Versi lama (5.7.0) tidak punya versi di atas 774, jadi gagal.

---

## Langkah 1 — Upload plugin

Taruh di `plugins/`:

```
Geyser-Spigot.jar
floodgate-spigot.jar
ViaVersion.jar          <- versi >= 5.12.0
```

Link download:

- Geyser: https://geysermc.org/download
- Floodgate: https://geysermc.org/download (tab Floodgate)
- ViaVersion: https://modrinth.com/plugin/viaversion

**Cek versi ViaVersion sebelum lanjut.** Kalau di bawah 5.12.0, player
Bedrock tidak akan bisa masuk — ini bukan masalah konfigurasi.

---

## Langkah 2 — Port Geyser

Di Pterodactyl, allocation server cuma **25567–25569**:

| Port | Dipakai |
|---|---|
| 25567 | Paper (Java) |
| **25568** | **Geyser (Bedrock)** |
| 25569 | squaremap |

Default Geyser `19132` **di luar allocation** → tidak akan pernah sampai.

Buka **Oracle Cloud → VCN → Security List** dan tambahkan:

```
Ingress  TCP  0.0.0.0/0  port 25568
Ingress  UDP  0.0.0.0/0  port 25568
```

Tanpa dua baris ini, client Bedrock akan "Connecting…" selamanya tanpa error.

Kalau Pterodactyl panel menampilkan allocation, pastikan **25568** memang ada.

---

## Langkah 3 — config.yml Geyser

Ini config yang terbukti jalan:

```yaml
bedrock:
  address: 0.0.0.0
  port: 25568
  transport: nethernet
  clone-remote-port: false

  # WAJIB kalau server di belakang NAT/docker (Oracle Cloud).
  # Tanpa ini, client dikirimi alamat privat container.
  broadcast-port: 25568

  motd1: "Namamu"
  motd2: "Bedrock 1.26.70"

  server-name: "Namamu"

  signaling:
    mode: builtin
```

### Jangan ubah `stun-discovery`

Biarkan `true` (default). Kalau dimatikan, STUN tidak memetakan port publik
dan client ditembak ke port yang salah:

```
STUN maps this host to 140.245.99.8:36607, a different port than udp/19132
```

Kalau STUN sukses, log akan menampilkan:

```
STUN discovery ... maps this host to <IP>:25568
Built-in signaling started on http://0.0.0.0:25568
```

Itu tanda port-nya benar.

### Kenapa `transport: nethernet`, bukan RakNet

Bedrock **26.60** (27 Okt 2026) menghapus RakNet. Geyser lama pakai RakNet →
tidak bisa menerima client 26.x. Geyser 2.12.1+ pakai **NetherNet/WebRTC**.

Bedrock 26.70 hanya bicara NetherNet. Tidak ada pilihan lain.

---

## Langkah 4 — auth-type

Di `config.yml` Geyser:

```yaml
auth-type: floodgate
```

Tanpa ini, pemain Bedrock akan diminta password Java yang mereka tidak punya.

---

## Langkah 5 — Start & verifikasi

Start server, lalu cek console:

```
[Geyser-Spigot] Started Geyser on 0.0.0.0:25568
[Geyser-Spigot] Done (12.3s)!
[Floodgate] Floodgate 2.x enabled
[ViaVersion] ViaVersion detected server version: 1.21.11 (774)
```

Kalau baris ViaVersion bilang:

```
[ViaVersion] ViaVersion does not have any compatible versions for this server version!
```

→ **Versi ViaVersion terlalu lama.** Upgrade ke ≥ 5.12.0.

---

## Cara player masuk

Di Minecraft Bedrock:

```
Server Address : 140.245.99.8
Port           : 25568
```

Tanda berhasil: nama pemain di chat berawalan **`.`** (contoh `.Budi`).
Itu artinya Floodgate jalan dan pemain dikenali sebagai Bedrock.

---

## Resource pack furniture untuk Bedrock

Setelah Geyser jalan, furniture CraftEngine **belum otomatis tampil** di
Bedrock. Perlu ekstensi:

1. Download `craft-engine-geyser-extension-<versi>.jar` dari
   https://github.com/Xiao-MoMi/craft-engine/releases
2. Taruh di `plugins/Geyser-Spigot/extensions/`
3. Tambah di `plugins/CraftEngine/config.yml`, di akhir
   `resource-pack.workflows.default.steps`:

```yaml
- type: generate_bedrock_pack
  input: ./generated/resource_pack.zip
  output: ../Geyser-Spigot/extensions/craftengine/data/craftengine.cedata
  protection: false
```

4. `/ce reload all`
5. Restart server

Detail lengkap: `docs/CRAFTENGINE-GRATIS-BEDROCK.md`

---

## Kalau gagal — gejala & penyebab

| Gejala | Penyebab | Perbaikan |
|---|---|---|
| "Connecting…" selamanya, tanpa error | Port 25568 tidak di Security List / tidak di allocation | Buka TCP+UDP 25568 |
| "This server does not support Java Edition 26.3" | ViaVersion < 5.12.0 | Upgrade ViaVersion |
| Diminta password Java | `auth-type` bukan `floodgate` | Ubah ke `floodgate` |
| Geyser start tapi port beda | `broadcast-port` tidak diisi | Isi `broadcast-port: 25568` |
| Nama player tanpa titik | Floodgate tidak jalan | Cek `plugins/floodgate/` ada |
| Furniture tidak muncul di Bedrock | Ekstensi Geyser belum ada | Langkah "Resource pack furniture" di atas |
