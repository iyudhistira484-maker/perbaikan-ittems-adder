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
