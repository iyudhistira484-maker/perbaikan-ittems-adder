# Katalog 91 Furniture — yang kamu dapat

Lima namespace. **Semua model ada** (92/92 terverifikasi). **Semua tekstur
lokal ada** (15/15 untuk 3 chest, +17 untuk iadeco/fplus). 6 tekstur
vanilla (`block/*`) memang dari Minecraft, bukan dari pack.

---

# 1. `iadeco` — 64 furniture

## Kursi bar (16 warna) — `bar_chair`
```
white · orange · magenta · light_blue · yellow · lime · pink · gray
light_gray · cyan · purple · blue · brown · green · red · black
```

## Kursi kayu (16 warna) — `wood_chair`
```
white · orange · magenta · light_blue · yellow · lime · pink · gray
light_gray · cyan · purple · blue · brown · green · red · black
```

## Kursi khusus (5)
| nama | item ID |
|---|---|
| Kursi komputer | `iadeco:computer_chair` |
| Kursi sekolah | `iadeco:school_chair` |
| Kursi sekolah santai | `iadeco:school_chair_lazy` |
| Kursi sederhana | `iadeco:simple_chair` |
| Kursi putih | `iadeco:white_chair` |

## Meja & permukaan (4)
| nama | item ID |
|---|---|
| Meja | `iadeco:table` |
| Meja kaca | `iadeco:glass_table` |
| Meja komputer | `iadeco:computer_desk` |
| Tahta gelap | `iadeco:dark_throne` |

## Lampu (5)
| nama | item ID |
|---|---|
| Lampu | `iadeco:lamp` |
| Lava lamp | `iadeco:lava_lamp` |
| Lampu gantung putih | `iadeco:white_chandeliers` |
| Lampu gantung hitam | `iadeco:black_chandeliers` |
| Lampu gantung hitam-merah | `iadeco:black_and_red_chandeliers` |

## Elektronik (4)
| nama | item ID |
|---|---|
| TV | `iadeco:tv` |
| Monitor | `iadeco:monitor` |
| Kulkas mini | `iadeco:mini_fridge` |
| Mesin kopi | `iadeco:coffee_machine` |

## Mesin & dekorasi (6)
| nama | item ID |
|---|---|
| Mesin vending | `iadeco:vending_machine` |
| Jam kuno | `iadeco:old_clock` |
| Peti terbuka | `iadeco:opened_chest` |
| Api unggun menyala | `iadeco:lit_campfire` |
| Air mancur kecil | `iadeco:small_fountain` |
| Kategori mesin | `iadeco:machines` · `iadeco:furnitures` |

## Lukisan (9)
| nama | item ID |
|---|---|
| Burst | `iadeco:painting_burst` |
| Courbet | `iadeco:painting_courbet` |
| Graham | `iadeco:painting_graham` |
| Match | `iadeco:painting_match` |
| Pool | `iadeco:painting_pool` |
| Skull and Roses | `iadeco:painting_skull_and_roses` |
| Stage | `iadeco:painting_stage` |
| Void | `iadeco:painting_void` |
| Wanderer | `iadeco:painting_wanderer` |

---

# 2. `furnituresplusfree` — 24 furniture

4 koleksi × 6 item (sofa kiri, sofa kanan, meja rendah, lampu):

| koleksi | item ID |
|---|---|
| **Merah** (`redvibecollection`) | `furnituresplusfree:red_wooden_sofa_left` · `red_wooden_sofa_right` · `red_lowtable` · `red_wooden_lamp` |
| **Putih** (`blankacollection`) | `furnituresplusfree:white_wooden_sofa_left` · `white_wooden_sofa_right` · `white_wooden_lowtable` · `white_wooden_lamp` |
| **Cyan** (`summercollection`) | `furnituresplusfree:cyan_wooden_sofa_left` · `cyan_wooden_sofa_right` · `cyan_lowtable` · `cyan_wooden_lamp` |
| **Abu** (`graycollection`) | `furnituresplusfree:gray_wooden_sofa_left` · `gray_wooden_sofa_right` · `gray_wooden_lowtable` · `gray_wooden_lamp` |
| **Besi** (`ironcollection`) | `furnituresplusfree:iron_sofa_left` · `iron_sofa_right` · `iron_lowtable` · `iron_lamp` |
| **Amethyst** (`amethystcollection`) | `furnituresplusfree:amethyst_sofa_left` · `amethyst_sofa_right` · `amethyst_lowtable` · `amethyst_lamp` |

> Tabel di atas adalah 6 koleksi × 4 item = **24**. Nama koleksi di
> kurung adalah folder model aslinya.

---

# 3. Peti (3) — dari pack lain, diekstrak selektif

| nama | item ID | namespace asal |
|---|---|---|
| Dracula Chest | `draculaset:dracula_chest` | draculaset |
| Star Light Chest | `starlight:starlight_chest` | starlight |
| Vladimir Chest | `vladimir:vladimir_chest` | vladimir |

Ketiganya **model + tekstur lengkap** (6/6, 5/5, 4/4 — total 15/15
tekstur, nol hilang). Yang saya ambil hanya file peti itu sendiri;
armor, senjata, dan sisa pack-nya tidak ikut.

---

# Ringkasan

```
iadeco               64 furniture
furnituresplusfree   24 furniture
draculaset            1 furniture  (dracula_chest)
starlight             1 furniture  (starlight_chest)
vladimir              1 furniture  (vladimir_chest)
──────────────────────────────────
TOTAL                91 furniture
```

Semua memakai `item_display` (bukan armor stand) — tampil sebagai model
3D penuh, ada hitbox, dan **beberapa kursi bisa diduduki**
(`furniture_sit`, `sit_height: 0.5`).

---

# Cara ambil

Nol referensi lintas-namespace. Berdiri sendiri. Tidak butuh pack lain.

```
PLUGINS-ItemsAdder-FURNITURE-ONLY-v2.zip   <- PAKAI INI (91 furniture)
292.016 byte   1.523 KB isi   MD5 d1f965975ee0261dbe854db9fb81bce0
https://drive.google.com/uc?export=download&id=1UhQkuMkwbIZTU3sntcuVcCZ-U3rQIMml

PLUGINS-ItemsAdder-FURNITURE-ONLY.zip       <- versi lama (88, tanpa chest)
234.420 byte   MD5 5b4fac8afbed3d432f8bfefa7e8b685f
https://drive.google.com/uc?export=download&id=1zIGy2_KmrMzcmr8q99ll-0LVIfy5YnXb
```

Ambil satu:

```
/iagive NamaKamu iadeco:simple_chair 1
/iagive NamaKamu furnituresplusfree:red_wooden_sofa_left 1
```

Atau buka menu kategori:

```
/iainv
```
