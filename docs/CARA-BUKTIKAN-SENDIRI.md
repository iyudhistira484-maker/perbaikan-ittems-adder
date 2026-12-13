# Cara Buktikan Sendiri: Item Mana yang Muncul di GUI

Screenshot terakhir: **battle axe + gembok emas**, bukan panah.

Dua-duanya **tidak mungkin** dari pack saya:

| Yang kamu lihat | Pack saya |
|---|---|
| Battle axe | 0 item pakai material AXE/SWORD |
| Gembok emas | 0 `permission:` sama sekali |

Gembok = ItemsAdder menandai **"kamu tidak punya izin pakai item ini"**. Pack saya tidak punya permission, jadi tidak ada yang bisa digembok.

---

## Cek 1 — Berapa namespace yang termuat?

```
/iainfo
```

**Kalau lebih dari 5**, berarti pack lama masih ada → `contents/` belum bersih.

Yang boleh muncul **hanya**:
```
iadeco
furnituresplusfree
draculaset
starlight
vladimir_pack
```

Kalau muncul `archmage`, `assassin`, `doombringer_axe`, `summoner`, `_iainternal`, dst → **pack lama masih ter-load**.

---

## Cek 2 — Server baca folder mana?

```
/iainfo
```

Lihat baris **"Contents folder"**. Harus menunjuk ke `plugins/ItemsAdder/contents/`.

Kalau menunjuk ke tempat lain (misal `plugins/ItemsAdder/custom/` atau path absolut lain) → itu folder yang kamu bersihkan, bukan yang saya maksud.

---

## Cek 3 — Berapa item total?

Di GUI, buka tab **All**. Hitung kasar:
- Pack saya: **88 item**, isinya kursi/meja/lampu/lukisan/peti.
- Kalau kamu lihat **ratusan kotak** → itu pack lama.

Server asli kamu punya **1.126 item** di 51 folder. Pack saya 88 item. Bedanya jauh banget.

---

## Cek 4 — Cari sumbernya langsung

Kalau masih ragu, cari nama item yang muncul di GUI, lalu grep di server:

```
grep -rn "Battle Axe" plugins/ItemsAdder/contents/
```

Kalau ketemu di path **selain** 5 namespace di atas → itu bukan dari pack saya.

Contoh nyata di repo ini:
```
ItemsAdder/contents/starlight/configs/starlight.yml
  starlight_battle_axe:
    display_name: Star Light Battle Axe
    permission: starlight.battle_axe
    material: IRON_SWORD
    model_path: battle_axe
```

Ini **sumber asli** gembok + axe. Ada 16 item di file itu, **semuanya** ber-permission.

---

## Kenapa gembok muncul

ItemsAdder menampilkan **gembok emas** di item yang punya `permission:` dan player tidak punya izinnya. Tujuannya biar player tahu item itu terkunci.

Pack saya **0 permission** → tidak ada gembok yang mungkin muncul.

Jadi kalau masih ada gembok → **pasti** pack lain yang membacanya.

---

## Yang harus dipastikan sebelum lapor "masih arrow"

1. `plugins/ItemsAdder/contents/` benar-benar **kosong** sebelum ekstrak ZIP.
2. Ekstrak menghasilkan `plugins/ItemsAdder/contents/iadeco/` (bukan `.../contents/ItemsAdder/contents/`).
3. `/iareload` **lalu** `/iazip`.
4. **Restart server** (bukan cuma reload).
5. Tutup Minecraft **penuh**, buka lagi, join.
6. `/iainfo` → cek jumlah namespace.

Kalau salah satu dilewat, client masih pakai resource pack lama.
