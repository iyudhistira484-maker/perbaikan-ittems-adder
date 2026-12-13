# Peta Plugin → File (server CipisMP, 64 plugin)

Referensi cepat: plugin mana yang menyimpan apa, dan di mana mencarinya.
Path relatif terhadap volume Pterodactyl:
`/var/lib/pterodactyl/volumes/1d699c46-4b56-4c6e-8db5-95c39642dfc4/`

## Terkait Bedrock / Geyser

| Plugin | File | Kunci |
|---|---|---|
| Geyser-Spigot | `plugins/Geyser-Spigot/config.yml` | `bedrock.port: 25568`, `transport: nethernet`, `gameplay.enable-custom-content: true` |
| Geyser-Spigot | `plugins/Geyser-Spigot/custom_mappings/premium.json` | 493 definisi CMD |
| Geyser-Spigot | `plugins/Geyser-Spigot/packs/*.mcpack` | resource pack Bedrock |
| floodgate | `plugins/floodgate/config.yml` | `auth-type`, prefix nama pemain |
| ForcePack | `plugins/ForcePack/config.yml` | `geyser: true` (lewati pemain Bedrock) |
| ViaVersion | `plugins/ViaVersion/config.yml` | harus ≥ 5.12.0 |

## Terkait glyph / teks

| Plugin | File | Kunci |
|---|---|---|
| ChatEmojis | `plugins/ChatEmojis/config.yml` | mapping `:emoji:` → karakter PUA. **Ini yang mengirim glyph ke chat** |
| DeluxeMenus | `plugins/DeluxeMenus/gui_menus/*.yml` | 315 menu; panel besar digambar sebagai glyph |

## Terkait item custom

| Plugin | File | Kunci |
|---|---|---|
| SetModelData | `plugins/SetModelData/config.yml` | sumber `custom_model_data` |
| DeluxeMenus | `plugins/DeluxeMenus/gui_menus/*.yml` | ikon item memakai CMD |
| ExcellentCrates | `plugins/ExcellentCrates/` | ikon crate |
| PlayerAuctions | `plugins/PlayerAuctions/` | ikon auction (CMD 2001+) |

## Terkait furniture

| Plugin | File | Kunci |
|---|---|---|
| FurnitureLib | `plugins/FurnitureLib/` | library ArmorStand + `Marker:1b` |
| DiceFurniture | `plugins/DiceFurniture/` | 66 model schematic |

## Terkait error yang muncul di log

| Gejala | Plugin | File |
|---|---|---|
| `getGameMode ... temporary players` | ExcellentEnchants | `config.yml` → `tooltip.handler` |
| `Packet ID 67 ... invalid packet` | ForcePack | `config.yml` → `geyser: true` |
| `categories_rewards missing` | ODailyQuests | `config.yml` |
| `NMS hook` warning | DeluxeMenus | kosmetik, abaikan |

## Perintah cek cepat

```bash
cd /var/lib/pterodactyl/volumes/1d699c46-4b56-4c6e-8db5-95c39642dfc4/plugins

ls -la Geyser-Spigot/packs/ Geyser-Spigot/custom_mappings/
grep -c '\\uE' ChatEmojis/config.yml
grep -rlP '[\x{E000}-\x{F8FF}]' DeluxeMenus/gui_menus/ 2>/dev/null | wc -l
```
