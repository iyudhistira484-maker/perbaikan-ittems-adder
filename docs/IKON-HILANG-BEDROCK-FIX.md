# Ikon Scoreboard & NPC Hilang di BEDROCK — Perbaikan

Tanggal: 2026-12-13
Bukti: title bar "Minecraft" (Bedrock Windows), chat & HUD Bedrock.

---

## Gejala

Ikon di scoreboard dan NPC jadi **kotak abu-abu** tepat sebelum label:

```
[▓] Money:   $12,100
[▓] Coins:   9,300
[▓] Level:   (25XP)
[▓] Claim:   10.06k
[▓] Players: 1
[▓] World:   Spawn
```

Huruf dan angka **tetap normal**. Hanya karakter ikon yang jadi kotak.

---

## Penyebab

Ikon itu tersimpan di pack Bedrock lama:

```
PremiumSetup-Bedrock-GUI.mcpack
  font/glyph_E1.png ... glyph_F8.png   <- 12 halaman, 512x512
```

Sebelum `generate_bedrock_pack` diaktifkan, pack inilah yang dikirim ke
pemain Bedrock. Ikon muncul.

Setelah `bedrock.enable: true` (v8 ke atas), **CraftEngine mengirim pack
Bedrock-nya sendiri**. Satu client Bedrock hanya memakai satu pack utama,
jadi pack lama **tergantikan**.

Dan CraftEngine **tidak menyalin folder `font/`**. `BedrockPackGenerator`
hanya menulis ulang glyph yang **dikenalnya dari config `images:`**. File
`font/glyph_*.png` di folder resources diabaikan.

Maka: glyph hilang, teks biasa tetap.

---

## Bukti dari kode

`AbstractFontManager.ImageParser` — config `images:` CraftEngine:

```java
String file = section.getNonNullString("file");
// dicari di:  assets/<namespace>/textures/<file>
```

Lalu `BedrockFontGenerator` menerjemahkannya:

```java
JavaFontResolver fonts = new JavaFontResolver(resources, ...);
// setiap glyph dari images: -> halaman glyph Bedrock
```

Jadi jalur resminya: **daftarkan ikon sebagai `images:`**, bukan menaruh
PNG di `font/`.

Diverifikasi juga bahwa `chars` mendukung escape `\u`:

```java
if (character.startsWith("\\u")) {
    codepoints = CharacterUtils.charsToCodePoints(
                     CharacterUtils.decodeUnicodeToChars(character));
}
```

Artinya cukup tulis `- '\ue100'` (satu backslash). CraftEngine yang
mengurai.

---

## Perbaikan

Pack lama berisi 12 atlas 512x512 dengan grid **16x16 sel @ 32px**
(diverifikasi: 151/256 sel terisi di `glyph_E3`, cocok dengan
`docs/DELUXEMENUS-GLYPH-AUDIT.md` yang menyebut 150 kode di halaman E3).

Atlas itu dipecah jadi **567 file PNG 32x32**, lalu didaftarkan:

```
plugins/CraftEngine/resources/glyph-pribadi/
    pack.yml
    glyph.yml                              567 entri images:
    assets/glyph/textures/glyph/*.png      567 PNG
```

Unduh: **https://drive.google.com/file/d/1XLqw8MBBd7AiZNt8PG4GpC6tGrDhwc5F/view**

Sebaran ikon per halaman:

| Halaman | Ikon |
|---|---|
| E1 | 23 |
| E2 | 50 |
| E3 | 151 |
| E4 | 40 |
| E5 | 101 |
| E6 | 32 |
| F2 | 1 |
| F4 | 77 |
| F5 | 1 |
| F6 | 6 |
| F7 | 7 |
| F8 | 78 |
| **total** | **567** |

---

## Cara pasang

1. Salin seluruh isi ke `plugins/CraftEngine/resources/glyph-pribadi/`
2. `/ce reload all`
3. Cek log:
   ```
   Loaded images in ... (567)
   Loaded pack: glyph-pribadi
   ```
4. **`/stop` lalu start** — pack Bedrock hanya dibaca ulang saat Geyser mulai
5. Join Bedrock, cek scoreboard & NPC

---

## Kalau angka 567 tidak muncul

Berarti config tidak terbaca. Kirim **hanya** baris log yang mengandung
`image`, `glyph`, atau `font` — jangan seluruh log.

---

## Kenapa bukan yang lain

| Tuduhan | Kenapa salah |
|---|---|
| Pack furniture | 0 file font, tidak mungkin hapus ikon |
| Panel shop | tidak pernah dipasang |
| ItemsAdder / shader | itu jalur Java, gejala ini di Bedrock |
| `font.exclude` di config | nilainya `[]`, tidak mengecualikan apa pun |

---

## Catatan: pack Java tetap perlu

 Perbaikan ini hanya untuk **Bedrock**. Kalau pemain **Java** juga
 kehilangan ikon, penyebabnya terpisah: font ItemsAdder
 (`assets/minecraft/font/default.json`, 84 provider) harus ikut terkirim
 di pack Java.

---

## Percobaan 1 GAGAL — 2026-12-13 03:19

Log kamu:

```
Loaded pack: glyph-ce. Default namespace: glyph-ce      <- pack TERBACA
Loaded images in 1.94ms (55)                            <- TAPI 0 gambar
```

`55` itu jumlah gambar bawaan CraftEngine. Milik kita **567**, jadi
seharusnya `622`. Angka 55 membuktikan: **file yml-nya tidak pernah dibaca.**

### Kesalahan saya

Saya taruh `glyph.yml` di **root** folder pack. CraftEngine tidak mencari
di sana.

Buktinya ada di pack furniture yang sudah berhasil:

```
furniture/
    configuration/items/*.yml      <- config di SINI
    resourcepack/assets/...        <- aset di SINI
    pack.yml                       <- namespace
```

Dua folder terpisah. `glyph.yml` saya di root = diabaikan tanpa pesan
error apa pun.

### Perbaikan v2

```
glyph-ce/
    pack.yml                                   namespace: glyph
    configuration/glyph.yml                    567 entri images:
    resourcepack/assets/glyph/textures/glyph/  567 PNG 32x32
```

Kunci katalog juga wajib ber-namespace: `glyph:glyph_e100`.

### Verifikasi format `chars`

Sempat ragu karena PyYAML membaca `'\ue100'` sebagai **6 karakter**,
bukan 1. Ternyata itu justru yang benar. Dari sumber:

```java
// CharacterUtils.decodeUnicodeToChars
if (unicodeString.length() % 6 != 0) throw ...   // WAJIB 6
String hex = unicodeString.substring(i + 2, i + 6);
chars[j] = (char) Integer.parseInt(hex, 16);
```

`"\ue100"` = tepat 6 karakter, `substring(2,6)` = `e100` -> U+E100.
Kalau ditulis escape ganda jadi 7 karakter -> **error**.

### Unduh v2

**https://drive.google.com/file/d/1G_0Gfno3j5e9Glacj2xoaAaDgFqNRTmP/view**

### Cek yang menentukan

```
Loaded images in ... (622)      <- 55 + 567
```

Kalau masih `55`, jangan lanjut — kirim log-nya.

---

## Percobaan 2: BERHASIL TERBACA — 2026-12-13 03:22

```
Loaded pack: glyph-ce. Default namespace: glyph     <- namespace BENAR
Loaded images in 26.02ms (615)                      <- 55 + 567 - 7
```

**Config terbaca.** Struktur `configuration/` + `resourcepack/` sudah benar.

### 7 yang ditolak — dan ini penting

```
[1] glyph:glyph_f841 - '' has been occupied by 'internal:pos_48:0:0'
[2] glyph:glyph_f840 - '' has been occupied by 'internal:pos_32:0:0'
[3] glyph:glyph_f839 - '' has been occupied by 'internal:pos_10:0:0'
[4] glyph:glyph_f843 - '' has been occupied by 'internal:pos_128:0:0'
[5] glyph:glyph_f834 - '' has been occupied by 'internal:pos_5:0:0'
[6] glyph:glyph_f842 - '' has been occupied by 'internal:pos_64:0:0'
[7] glyph:glyph_f844 - '' has been occupied by 'internal:pos_256:0:0'

Total 7, semua di U+F834..U+F844.
```

`internal:pos_N` adalah **karakter spasi** CraftEngine untuk menggeser teks.
Angka `5, 10, 32, 48, 64, 128, 256` = lebar geseran dalam pixel.

**Tidak bisa dipakai.** CraftEngine butuh codepoint itu. Dan justru
mekanisme geser inilah yang dulu menaruh ikon scoreboard di posisi yang
benar:

```
Money:     <- geser 7 karakter (uint8)
Level:     <- geser 4
Claim:     <- geser 5
```

Sekarang geseran itu **ada**, ikonnya **tidak**.

### Yang hilang di halaman F8

`glyph_F8.png` kehilangan **7 dari 78** ikon:

| Codepoint | Isi di atlas lama |
|---|---|
| U+F834 | kotak penuh 32x32 |
| U+F839 | kotak penuh 32x32 |
| U+F840..F844 | 5 sel membentuk health/XP bar (tile merah & hijau) |

Sisa **71 ikon F8 tetap masuk** — termasuk kemungkinan ikon scoreboard
yang bukan bar.

### Belum diuji di client

Log berhenti di `Generated ... 2330 ms`. **Belum ada `/stop` + start**,
jadi client Bedrock masih memakai pack lama.

Ini langkah yang wajib, dan belum pernah dilakukan sejak v8:

```
/stop
```

lalu start. Kalau direct `reload`, `.cedata` lama yang dipakai.

### Kalau setelah restart ikon tetap kotak

Kemungkinan besar codepoint-nya **bergeser**. Dulu pack lama + CE
bersama-sama di client, sekarang hanya CE. Kalau plugin scoreboard
memakai `\uF8xx` literal (bukan lewat CE), setelah CE mengambil alih
halaman `F8` untuk keperluan internal, codepoint itu berubah arti.

Jalan keluarnya ada dua, dan pilihannya bergantung pada **plugin apa
yang membuat scoreboard**. CraftEngine punya fitur resmi untuk ini:

```yaml
bedrock:
  scoreboard:
    use-java-layout: true
    profiles:
      - title-contains: "Earth Survival"
        elements:
          - id: panel
            texture: myserver:sidebar/panel
            width: 200
            height: 180
            anchor: top_right
```

Itu menggambar dekorasi sidebar langsung dari PNG, tanpa glyph sama
sekali. Tapi butuh tahu dulu: sidebar-nya milik plugin apa.

---

## BENTROK TERBUKTI — 2026-12-13 03:28

Kecurigaanmu benar: ini bentrok dengan CraftEngine, dan buktinya **7
lawan 7, tidak ada yang meleset**.

### Tabel bentrok

| Codepoint yang ditolak | Dipakai CraftEngine untuk |
|---|---|
| `U+F834` | geser **+5 px** |
| `U+F839` | geser **+10 px** |
| `U+F840` | geser **+32 px** |
| `U+F841` | geser **+48 px** |
| `U+F842` | geser **+64 px** |
| `U+F843` | geser **+128 px** |
| `U+F844` | geser **+256 px** |

Ketujuh angka itu **persis** isi blok `image.offset-characters` di
config CraftEngine sendiri:

```yaml
image:
  offset-characters:
    enable: true
    font: minecraft:default
    5:   '\uf834'
    10:  '\uf839'
    32:  '\uf840'
    48:  '\uf841'
    64:  '\uf842'
    128: '\uf843'
    256: '\uf844'
```

Nol tabrakan di luar ketujuh itu. Jadi bukan kebetulan — ini blok yang
sama.

### Sumber kode

`AbstractFontManager`:

```java
this.offsetFont = Optional.ofNullable(...getSection("image.offset-characters"))
        .map(YamlUtils::reader)
        .filter(section -> section.getBoolean("enable", true))   // <- sakelarnya
```

Kalau `enable: false`, seluruh blok diabaikan dan ketujuh codepoint itu
**tidak lagi dipesan** CraftEngine.

### Perbaikan — 2 baris config

```yaml
image:
  offset-characters:
    enable: false          # bebaskan U+F834..U+F844

bedrock:
  font:
    exclude: [ 'minecraft:default' ]   # pakai glyph native Bedrock
```

`bedrock.font.exclude` berisi **regex** (`Config.getPatterns`), jadi titik
wajib di-escape. Sudah diuji:

| Font | Dikecualikan |
|---|---|
| `minecraft:default` | ya |
| `minecraft:uniform` | tidak |
| `glyph:default` | tidak |
| `nameplates:shift_0` | tidak |

Kalau di-exclude, `GlyphAtlas.nativeFont()` dipakai — artinya CraftEngine
memakai glyph **native Bedrock** dan mempertahankan *advance* Java, bukan
mengalokasikan codepoint baru. Ini yang mencegah pergeseran arti codepoint.

### Yang perlu kamu tahu soal risikonya

`offset-characters` dipakai untuk `<shift:...>` di MiniMessage, dan
PlaceholderAPI `%shift_raw_N%` / `%shift_mini_N%`.

**Kalau tidak ada yang memakai `<shift:...>` di servermu, tidak ada
dampak.** Kalau ada, tag itu akan mengembalikan string kosong. Yang perlu
dicek cuma satu: pakai `grep` di folder config plugin untuk `<shift`.

Fitur CraftEngine sendiri (furniture, item, GUI) **tidak** memakai
`<shift:...>` untuk layout Bedrock — layout Bedrock dihitung oleh
`BedrockSidebarGenerator` / `ContainerTitleLayout`, bukan lewat karakter
spasi.

### Unduh config siap pakai

**https://drive.google.com/file/d/1B9xCnPmy7FXbh9NGxeA-JLjI2rMSBZ-t/view**

Isinya config kamu, dengan **3** perubahan:

1. step `generate_bedrock_pack` aktif (baris 38-41)
2. `image.offset-characters.enable: false`
3. `bedrock.font.exclude: [ 'minecraft:default' ]`

Semua divalidasi: `steps` = 6 termasuk `generate_bedrock_pack`,
`bedrock.enable: true`, regex exclude tepat sasaran.

### Hasil yang diharapkan

```
Loaded images in ... (622)      <- 55 + 567, NOL tabrakan
```

Lalu:
```
/stop
```
lalu start. Join Bedrock.

---

## ⛔ JANGAN `enable: false` — ITU CRASH

Percobaan 03:31:

```
Failed to reload
java.lang.NullPointerException:
  Cannot read field "font" because "offsetFont" is null

at NetworkTagDataSerializer.writeOffsetFont(NetworkTagDataSerializer.java:15)
at ProxyboundNetworkTagDataPacket.serializeTagData(...:43)
at AbstractProxyMessageManager.delayedLoad(...:35)
```

`enable: false` membuat `offsetFont` **null**, tapi jalur proxy packet tetap
memanggil `NetworkTagDataSerializer.writeOffsetFont()` **tanpa cek null**.
Hasilnya NPE dan reload gagal.

Jadi mematikan `offset-characters` **bukan pilihan**. Itu bug di
CraftEngine 26.11, bukan salah konfigurasimu.

## ✅ Yang benar: PINDAHKAN, jangan matikan

`offset-characters` tetap `enable: true`, tapi 7 codepoint yang bentrok
dipindah ke area yang tidak dipakai siapa pun:

| Lebar | Codepoint lama (bentrok) | Codepoint baru |
|---|---|---|
| +5 px | `U+F834` | `U+F900` |
| +10 px | `U+F839` | `U+F901` |
| +32 px | `U+F840` | `U+F902` |
| +48 px | `U+F841` | `U+F903` |
| +64 px | `U+F842` | `U+F904` |
| +128 px | `U+F843` | `U+F905` |
| +256 px | `U+F844` | `U+F906` |

Diambil dari 143 codepoint yang **tidak terisi di atlas lama** dan **tidak
dipakai CraftEngine**. `U+F900..U+F906` termasuk di antaranya.

### Kenapa ini aman

- CraftEngine tetap punya `offsetFont` -> **tidak NPE**
- Ketujuh codepoint lama **bebas** -> 7 ikon F8 masuk
- Offset negatif (`U+F800..U+F814`) **tidak disentuh** sama sekali
- Tidak ada codepoint atlas yang tertimpa (dipilih dari yang kosong)

### Unduh v2

**https://drive.google.com/file/d/13gmowTijOpAOvSptc2l5ngp-6U2DS2lp/view**

Isi: config kamu + 4 perubahan
1. step `generate_bedrock_pack` aktif
2. `bedrock.font.exclude: [ 'minecraft:default' ]`
3. 7 codepoint offset dipindah ke `U+F900..F906`
4. `offset-characters.enable` **tetap `true`**

Divalidasi: `steps` = 6, `enable: true`, **0** codepoint bentrok sisa.

### Hasil yang diharapkan

```
Loaded images in ... (622)      <- 55 + 567, tanpa tabrakan
```

Lalu `/stop` + start.
