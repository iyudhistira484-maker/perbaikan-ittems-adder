# TEST5 sound substitutions — approved approximations

The four original sound assets were absent from the verified TEST5 ZIP. The user approved replacing those events with the closest available clips already inside the converted pack. These are **approximations, not recovered original audio**.

| Missing event/path | Replacement clip | Why chosen |
|---|---|---|
| Doombringer Axe `ror` | `sounds/dragon_warrior/samus/dragon_warrior/dragon_roar_1.ogg` | Available roar-like clip |
| Surthar/CNS `dragon_arrow_hit` | `sounds/dragon_warrior/samus/dragon_warrior/dragon_impact.ogg` | Available dragon impact clip for a projectile-hit event |
| Sympathy `judgement_pierce` | `sounds/sympathy/brutal/sympathy/judgement_heaven_rage_pierce.ogg` | Same family and pierce effect |
| Warrior `judgement_smash1` | `sounds/warrior/samus/warrior/judgement_smash2.ogg` | Same Warrior judgement-smash family |

All 12 aliases for these four events now reference the selected clips. Static check: **292 audio files, 2,489 non-empty references, 0 empty sound events, 0 unresolved sound paths; ZIP CRC passed**. Runtime playback is not yet tested in Bedrock/Geyser.

Updated pack: `deliverables/ItemsAdder-TEST5-26.3.mcpack`

SHA-256: `ca4744ca392d43b0bb234e8c9dd11b22cf9f0b128131d3ab889156bdb92fcfe0`

Manifest version bumped to `[1, 58, 65]` so Bedrock clients can recognize the updated pack.

The machine-readable per-event and per-clip hash audit is `reports/bedrock-test5-sound-approximations.json`.
