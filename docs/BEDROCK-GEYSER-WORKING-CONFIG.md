# Geyser + Floodgate — Konfigurasi Terbukti Jalan

Status: **VERIFIED — Bedrock bisa masuk.** Terkonfirmasi 2026-12-11 setelah perbaikan:

1. `transport: nethernet` + port **25568** + Oracle Security List TCP/UDP 25568
2. **ViaVersion 5.13.0** (>= 5.12.0) supaya server menerima client Java 26.3 dari Geyser

Keduanya wajib. Tanpa salah satu, pemain Bedrock tidak bisa masuk.

Runtime yang dipakai:

| Komponen | Versi |
|---|---|
| Paper | 1.21.11-132-ver/1.21.11@c5eb079 |
| Java | Temurin 25.0.5.1+2-LTS |
| Geyser-Spigot | 2.12.2-SNAPSHOT (build 2.12.2-b1333, git-master-52e8a8a) |
| Floodgate | 2.2.5-SNAPSHOT (b141-81b65cc) |
| Bedrock client | 1.26.70 |

---

## Kenapa `transport: nethernet` wajib

Bedrock 26.60 (27 Okt 2026) **menghapus RakNet**. Geyser versi lama yang memakai
RakNet tidak akan bisa menerima koneksi dari client 26.x. Geyser 2.12.1+ memakai
**NetherNet/WebRTC** lewat `transport: nethernet`.

Bedrock 26.70 (target kita) hanya bicara NetherNet. Tidak ada opsi lain.

## Kenapa port harus 25568, bukan 19132

Allocation Pterodactyl server ini hanya **25567–25569**:

| Port | Dipakai oleh |
|---|---|
| 25567 | Paper (`server-port`, TCP) |
| 25568 | **Geyser NetherNet signaling (TCP) + media (UDP)** |
| 25569 | squaremap web map (TCP) |

Default Geyser 19132 **di luar allocation**, jadi paketnya tidak pernah sampai ke
container. Bedrock player akan "Connecting…" selamanya tanpa pesan error apa pun.

### Jangan pakai 25567 untuk Geyser

Built-in signaling Geyser butuh **TCP di port Bedrock**, dan port itu tidak boleh
sama dengan listener Java. Kalau dipaksa 25567, Geyser otomatis fallback ke NXS
(`https://agent.warden.cloud`) — hop ekstra, latensi naik, dan bergantung pada
layanan pihak ketiga. **25568 memisahkan keduanya dengan benar.**

## Ini yang terjadi kalau `stun-discovery: false` → salah

Percobaan pertama memakai port 19132 dan STUN melaporkan:

```
STUN maps this host to 140.245.99.8:36607, a different port than udp/19132
```

Port `36607` itu hasil NAT docker-proxy yang **berbeda** dari port yang benar-benar
di-forward. Kalau alamat itu yang dikirim ke client, client menembak port yang salah
→ gagal konek.

Setelah port dipindah ke 25568 (yang memang ada di allocation dan di Security List),
STUN jadi konsisten:

```
STUN discovery through stun.cloudflare.com:3478 maps this host to 140.245.99.8:25568
STUN discovery through stun.l.google.com:19302  maps this host to 140.245.99.8:25568
Built-in signaling started on http://0.0.0.0:25568
```

**Aturan:** STUN hanya bisa benar kalau port Bedrock = port yang di-forward 1:1 oleh
infrastruktur. Di sini itu 25568. Jangan matikan `stun-discovery` — justru log STUN
adalah alat verifikasi tercepat bahwa mapping port benar.

---

## `plugins/Geyser-Spigot/config.yml` — bagian yang penting

```yaml
bedrock:
  address: 0.0.0.0
  port: 25568
  transport: nethernet
  clone-remote-port: false

  # WAJIB untuk server di belakang NAT/docker (Oracle Cloud).
  # Tanpa ini, client diberi alamat privat container.
  broadcast-port: 25568

  # Hanya menerima client Bedrock terbaru; client lebih lama ditolak
  # dengan pesan jelas, bukan hang.
  # (opsional — hapus kalau ingin menerima versi lama juga)

  motd1: "CipisMP"
  motd2: "Bedrock 1.26.70"

  # JANGAN dimatikan. Lihat penjelasan STUN di atas.
  # stun-discovery: true  (default)

  server-name: "CipisMP"

  # Signaling NetherNet
  signaling:
    mode: builtin
    # advertise-addresses tidak perlu diisi manual selama stun-discovery
    # bekerja. Isi manual hanya kalau STUN gagal / IP publik statis.
    # advertise-addresses:
    #   - 140.245.99.8:25568
```

Catatan: `server-port` global (di luar `bedrock:`) harus tetap **25567** (port Paper),
  bukan 25568. Geyser mengabaikannya, tapi salah isi bisa membingungkan.

---

## Oracle Cloud — Security List (INGRESS)

Wajib **dua baris**. Bedrock memakai keduanya sekaligus:

| Source | IP Protocol | Destination Port Range | Dipakai untuk |
|---|---|---|---|
| `0.0.0.0/0` | **TCP** | `25568` | NetherNet signaling (HTTP/WebSocket) |
| `0.0.0.0/0` | **UDP** | `25568` | media WebRTC (voice/data plane) |

Ini kesalahan paling umum: orang hanya membuka TCP, lalu bingung kenapa
"Trust on First Use" muncul tapi koneksi putus di tangan. `ufw`/`iptables` di dalam
VPS **tidak cukup** — Oracle Security List ada di lapisan sebelum instance.

## Port allocation Pterodactyl

Bedrock port harus **sudah ada di allocation** sebelum dipakai. Kalau nanti pindah
port, tambahkan dulu di panel (Admin → Allocations), baru ubah config Geyser.

---

## Floodgate

Server ini **offline mode** (`online-mode=false`), jadi Floodgate tidak wajib untuk
mengizinkan login. Tetapi Floodgate tetap dipakai karena:

1. Menandai pemain Bedrock dengan prefix `.` (contoh `.Budi`) → membedakan asal platform.
2. Plugin lain (InteractiveChat, Geyser) memakai hook Floodgate untuk menyesuaikan
   perilaku per-platform.
3. `auth-type: floodgate` di config Geyser mencegah pemain Bedrock ditanya password
   Java yang tidak mereka punya.

Tanda Floodgate bekerja: nama pemain Bedrock di chat dan tab list berawalan `.`.

> **Risiko yang perlu disadari:** `online-mode=false` berarti siapa pun bisa masuk
> dengan nama Java apa saja. Keamanan bergantung sepenuhnya pada whitelist /
> AdvancedBan / LuckPerms. Ini bukan masalah Geyser, tapi perlu diketahui.

---

## Cara pemain masuk (instruksi untuk pemain)

1. Bedrock → **Play** → **Servers** → **Add Server**
2. **Server Address**: `140.245.99.8`
3. **Port**: `25568`
4. Simpan, lalu join.
5. Muncul dialog **"Trust on First Use?"** → **Accept** / **Terima**.
   Ini adalah TOFU WebRTC: sertifikat signaling di-pin saat pertama kali. Wajar.
6. Nama pemain otomatis berawalan `.` di server.

Domain bisa dipakai sebagai alternatif address: `play.cipismp.my.id:25568`
(atau subdomain apa pun yang A-record-nya mengarah ke `140.245.99.8`).

---

## Verifikasi setelah restart

Console harus menampilkan tepat ini:

```
[Geyser-Spigot] Loading Geyser version 2.12.2-b1333 (git-master-52e8a8a)
[Geyser-Spigot] Built-in signaling started on http://0.0.0.0:25568
[Geyser-Spigot] Done (4.4s)! Run /geyser help for help!
```

Yang **tidak** boleh muncul:

| Log | Arti |
|---|---|
| `Built-in signaling started on http://0.0.0.0:19132` | config belum terbaca — cek file & namanya `config.yml` di `plugins/Geyser-Spigot/` |
| `Address already in use` | port 25568 dipakai plugin lain (cek `query.port` di `server.properties`) |
| `… a different port than udp/25568` | Security List / allocation belum cocok |
| `Falling back to NXS` | port Bedrock = port Java (25567) — pindahkan ke 25568 |

Cek di VPS:

```bash
sudo ss -tlnp | grep 25568     # harus ada, TCP
sudo ss -ulnp  | grep 25568    # harus ada, UDP
```

Dua-duanya muncul = server siap, sisa masalah pasti di jaringan luar VPS.

---

## Jebakan #1: ViaVersion harus ≥ 5.12.0 (bug 2026-12-11)

**Gejala.** Pemain Bedrock menerima layar:

```
Disconnected from cipismp
This server does not support Java Edition 26.3, which is required for Geyser to connect.
The server needs to update or have the ViaVersion plugin installed.
Original disconnect message: Outdated server! I'm still on 1.21.11
```

**Penyebab.** Geyser 2.12.x mengaku sebagai **client Java 26.3** (protocol **777**).
Paper 1.21.11 berbicara protocol **774**. Tanpa penerjemah, Java menolak login
sebelum dunia dikirim. Yang menerjemahkan adalah **ViaVersion**.

Server ini punya ViaVersion **5.7.0**, dirilis sebelum 26.3 ada. Log-nya sendiri
mengakui batas kemampuannya:

```
[ViaVersion] ViaVersion detected server version: 1.21.11 (774)
[ViaVersion] ViaVersion does not have any compatible versions for this server version!
```

Baris kedua itu adalah gejala persisnya: 5.7.0 tidak punya versi client di atas 774,
jadi ia tidak bisa menerima client 777 dari Geyser.

**Perbaikan.** ViaVersion **5.12.0** (18 Sep 2026) adalah rilis pertama yang mengenal
protocol 777 / 26.3. Pakai **5.13.0** (11 Des 2026, terbaru saat ditulis) yang juga
menambah dukungan client 26.4:

```
https://github.com/ViaVersion/ViaVersion/releases/download/5.13.0/ViaVersion-5.13.0.jar
```

Syarat: **≥ 5.12.0**. Jangan pakai < 5.12.0 — pasti gagal dengan pesan di atas.

**Cara pasang.** Hapus/timpa `plugins/ViaVersion-5.7.0.jar` dengan jar baru, lalu
restart. Tidak ada konfigurasi yang perlu diubah.

**Verifikasi setelah restart.** Console harus berhenti mengeluh:

```
[ViaVersion] ViaVersion detected server version: 1.21.11 (774)
```

dan **tidak** lagi muncul `does not have any compatible versions`.
Warning Geyser `You are using an outdated version of ViaVersion` juga hilang.

**Kenapa jangan upgrade Paper ke 26.3 saja?** Itu jalan lain (tanpa ViaVersion),
tapi jauh lebih berisiko: 26.3 menaikkan data-pack format ke 121, mengubah loot
table/predicate/field worldgen, dan **mengaktifkan whitelist secara default**.
Dengan 60+ plugin, sebagian besar belum tentu punya build 26.3. Naik ViaVersion
jauh lebih murah dan tidak menyentuh dunia sama sekali.

---

## Jebakan #2: ForcePack kick pemain Bedrock (bug 2026-12-11)

**Gejala.** Pemain Bedrock berhasil masuk, bisa main beberapa detik, lalu:

```
[packetevents] forcepack.libs.pe.api.exception.PacketProcessException:
  Failed to map the Packet ID 67 to a PacketType constant.
  Bound: SERVER, Connection state: PLAY, Server version: 1.21.11
[Geyser-Spigot] PiuPiwuu has disconnected from the Java server because of Invalid packet
```

Kadang tidak muncul sama sekali, hanya `End of stream` di sisi Bedrock.

**Bukti bahwa ini ForcePack, bukan plugin lain.** Namespace package pada log:

```
forcepack.libs.pe.api.exception.PacketProcessException
```

`pe` = PacketEvents yang **di-shade di dalam ForcePack**. Jadi yang crash adalah
PacketEvents bawaan ForcePack (`com.convallyria.forcepack.spigot.libs.pe`), bukan
PacketEvents standalone dan bukan ProtocolLib.

**Penyebab.** ForcePack (SNAPSHOT 1.3.74) memakai fork PacketEvents yang mengenali
protocol **774 (1.21.11)**, tetapi Geyser mengirim paket dengan protocol **777 (26.3)**
karena ViaVersion menerjemahkannya. Kombinasi *ViaVersion + Geyser + ForcePack* ini
sudah dilaporkan berulang di thread ForcePack (Packet ID 11/63/67, berbagai versi).

**Perbaikan — UJI DENGAN URUTAN INI.** Hentikan server sebelum memindahkan jar.

### Langkah 1: buktikan penyebabnya
Pindahkan `ForcePack.jar` keluar dari `plugins/`, start, lalu masuk dari Bedrock.

- **Berhasil main normal** → terbukti ForcePack penyebabnya. Lanjut langkah 2.
- **Masih putus** → bukan ForcePack; cek bagian "Jebakan #3" di bawah.

Konsekuensi sementara: pemain Java tidak lagi dipaksa memakai resource pack, jadi
tekstur custom mereka hilang sampai ForcePack dipasang kembali untuk pemain Java saja.

### Langkah 2: pasang lagi HANYA untuk pemain Java
Kalau tujuan ForcePack adalah memaksa pemain Java memakai pack:
Matikan integrasi Geyser, lalu **kecualikan pemain Bedrock** lewat permission.
Cek `plugins/ForcePack/config.yml` untuk opsi bypass/permission berbasis Floodgate
(ForcePack sudah mendeteksi Floodgate — lihat baris log `Geyser is installed but
Geyser support is not enabled`). Cari kunci seperti `bypass-permission` atau
`ignored-permission`, lalu berikan permission itu ke grup Bedrock di LuckPerms.

### Langkah 3: kalau ForcePack dibutuhkan untuk Bedrock juga
Ganti mekanismenya ke jalur resmi Geyser:

1. Taruh pack sebagai `plugins/Geyser-Spigot/packs/PremiumSetupTexturepack.mcpack`
   (Geyser mengirimkannya ke pemain Bedrock, tanpa ForcePack).
2. Pemain Java tetap dilayani ForcePack.
3. Pastikan `force-resource-packs` di `server.properties` sesuai kebutuhan.

Dengan cara ini pemain Bedrock **tidak lagi melewati pipeline ForcePack**, sehingga
crash PacketEvents tidak terpicu.

**Jangan** sekadar menaikkan versi ForcePack sebagai satu-satunya perbaikan — bug ini
ada di kode paketnya, dan laporan yang sama berulang di beberapa versi.

---

## Jebakan #3: `ExcellentEnchants` + `getGameMode` temporary player

**Gejala** (ERROR berulang tiap pemain join, **tidak** memutus koneksi):

```
[ExcellentEnchants] Unhandled exception occurred in onPacketSending(PacketEvent)
java.lang.UnsupportedOperationException:
  The method getGameMode is not supported for temporary players.
  at ...temporary.TemporaryPlayerFactory$1.delegate(TemporaryPlayerFactory.java:150)
  at ...excellentenchants.tooltip.TooltipManager.isReadyForTooltipUpdate
```

**Penyebab.** ProtocolLib membuat objek `Player` sementara saat paket pertama dikirim
(sebelum pemain benar-benar ada). ExcellentEnchants memanggil `getGameMode()` pada
objek itu, dan ProtocolLib melempar `UnsupportedOperationException` untuk method tersebut.

**Dampak.** Hanya spam log. Tooltip enchant tidak diperbarui pada paket awal; pemain
tetap masuk dan bermain normal. Bukan penyebab kick.

**Pilihan penanganan.**

1. **Biarkan** (paling aman) — kosmetik, tidak merusak.
2. Kurangi spam: `su.nightexpress.excellentenchants.tooltip.handler` → set ke `AUTO`
   atau matikan tooltip bila tidak dipakai.
3. Laporkan ke nightexpress (ExcellentEnchants) — ini bug mereka memanggil API
   yang tidak boleh dipakai pada temporary player.

---

## Catatan startup time

Geyser mengunduh JAR Minecraft 1.21.11 saat pertama kali untuk ekstraksi aset
(blok, item, translation). Di VPS ini butuh ~4–7 detik dan hasilnya di-cache.

Setelah cache ada, startup total ~71 detik (dari ~77 detik saat cache belum ada).
Kalau ingin menghindari unduhan ulang di masa depan, JAR vanilla bisa disalin ke
`plugins/Geyser-Spigot/cache/`.

---

## ForcePack + Geyser (opsional, belum diaktifkan)

ForcePack punya integrasi Geyser yang memungkinkan resource pack Java ikut
dikirim ke client Bedrock. Saat ini **nonaktif** — log menampilkan:

```
[ForcePack] Geyser is installed but Geyser support is not enabled.
```

Kalau diaktifkan, pack `PremiumSetupTexturepack` akan dikonversi dan dikirim ke
pemain Bedrock. Tetapi karena server ini **tidak memakai ItemsAdder**, 267
`custom_model_data` di pack tersebut tidak pernah dikirim oleh server, sehingga
toolskin / GUI prison / RPG tidak akan muncul di Bedrock sekalipun pack terkirim.

Yang tetap bisa tampil: tekstur vanilla yang namanya cocok (9 PNG item) dan
glyph font. Jadi nilainya kecil — aman dibiarkan mati.
