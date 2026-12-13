# Rombak Scoreboard + Hologram

Status: **DELIVERED** — paket siap pakai, semua YAML tervalidasi, 0 field asing.

## Keputusan desain

Pakai plugin yang **sudah terpasang**. Tidak ada plugin baru, tidak ada
tambahan beban client.

| Kebutuhan | Plugin | Sudah ada? |
|---|---|---|
| Scoreboard sidebar | TAB 6.2.1 | ✅ |
| Hologram di dunia | DecentHolograms 2.9.9 | ✅ |
| Placeholder | PlaceholderAPI 2.11.6 | ✅ |

Ditolak: plugin scoreboard baru (RealScoreboard, AnimatedScoreboard, dll)
— semuanya bergantung pada konversi scoreboard Java→Bedrock yang justru
punya bug di Geyser (issue #5304, #5353).

## Schema diverifikasi dari source

### TAB — `plugins/TAB/config.yml`
Sumber: `NEZNAMY/TAB` → `shared/src/main/resources/config/config.yml`

```yaml
scoreboard:
  enabled: true
  toggle-command: /sb
  remember-toggle-choice: true
  hidden-by-default: false
  delay-on-join-milliseconds: 400
  scoreboards:
    <nama>:
      display-condition: "%bedrock%=true"
      title: "..."
      lines: [ "...", "..." ]
```

Sintaks baris: `<kiri>||<kanan>` atau `<kiri>||<kanan>||<score>`.
Baris yang isinya placeholder kosong **otomatis hilang** (desain TAB).

### DecentHolograms — `plugins/DecentHolograms/holograms/<nama>.yml`
Sumber: `DecentSoftware-eu/DecentHolograms` → `Hologram.save()` +
`HologramPage.serializeToMap()` + `HologramLine.serializeToMap()`

Key level atas:
```yaml
location: world,x,y,z
enabled: true
display-range: 48
update-range: 48
update-interval: 20
facing: 0.0
down-origin: false
pages:
  - lines:
      - content: "..."
        height: 0.30
    actions: {}
```

Field valid per baris HANYA: `content`, `height`, `flags`, `permission`,
`offsetX`, `offsetZ`, `facing`.

## Placeholder — diverifikasi dari source

| Placeholder | Sumber verifikasi |
|---|---|
| `%ajlb_lb_<board>_<pos>_<type>_name%` | `ajLeaderboards` → `placeholders/placeholders/lb/Name.java`, regex `lb_(.*)_([1-9][0-9]*)_(.*)_name` |
| `%ajlb_lb_<board>_<pos>_<type>_rawvalue%` | `RawValue.java` |
| type | `TimedType.java`: `ALLTIME, HOURLY, DAILY, WEEKLY, MONTHLY, YEARLY` |
| identifier | `PlaceholderExpansion.getIdentifier()` → `"ajlb"` |
| `%coinsengine_balance_[currency]%` | CoinsEngine wiki + NitroSetups docs |
| `%coinsengine_balance_rounded_[currency]%` | CoinsEngine 2.0.5 changelog |
| `%coinsengine_balance_raw_[currency]%` | UltimateCoinflip docs |
| `%auraskills_power%`, `%auraskills_average_1%`, `%auraskills_rank%` | `AuraSkills/wiki/placeholders.md` |
| `%auraskills_lb_power_[place]_name%` / `_value%` | idem |

## Isi paket

```
rombak-scoreboard-hologram.zip  (6.552 B, md5 d1d9ebe10ae0f1d8099b395fb1140f9a)
├── scoreboard-TAB.yml
├── DecentHolograms/holograms/earth-spawn.yml
├── DecentHolograms/holograms/earth-top.yml
├── DecentHolograms/holograms/earth-top-power.yml
├── DecentHolograms/holograms/earth-info.yml
└── BACA-INI.txt
```

Drive: `1mZG6_yEWVP3eqt3XUeOMjBfB5N3T5iKC` (public)

## Scoreboard: dua profil

| Profil | Kondisi | Baris |
|---|---|---|
| `earth-bedrock` | `%bedrock%=true` | 19 — ringkas, untuk layar HP |
| `earth-java` | `%bedrock%=false` | 23 — lengkap + Top 3 Coins |

Alasan dipisah: layar Bedrock mobile lebih sempit, jadi baris panjang
dipotong. TAB hanya bisa 15 baris tampil di client.

## Risiko yang didokumentasikan

1. **Scoreboard Bedrock bisa tidak muncul** — bug Geyser #5304/#5353
   (dikonfirmasi NEZNAMY di wiki TAB). Bukan salah config.
   Mitigasi: hologram jalan 100% di Bedrock; atau pakai
   `bedrock.scoreboard.profiles` milik CraftEngine.

2. **Nama board/currency/world bisa beda** di server user.
   Semua harus dicek dengan `/papi parse me <placeholder>`.

3. **`%coinsengine_balance_coins%`** — currency harus bernama `coins`.
   Kalau bukan, ganti akhiran nama currency-nya.

4. **`%jobs_job_1_name%`** — slot job bisa beda, cek `/jobs browse`.
