# TEST5 native-fallback context and mapping hold audit

**Result: source and mapping hold audit complete; runtime acceptance remains pending.**

## Audited result

- Reviewed **75** non-authored vanilla item/block contexts: **1 delegated** (golden apple), **74 held**.
- Reviewed **178** unique Java-item/CMD keys: **3 exact legacy rows omitted**, **175 held**.
- Recomputed all 74 held contexts and all 175 held mapping-row records from the pinned source pack, attachable index, and base mapping; each held mapping row matches its exact base-row digest.
- All **26 held Java carriers** have at least one non-native/unsupported outcome in the complete source item graph and at least one legacy mapping row not represented by the source CMD context ledger. Under the current whole-item legacy rule, **no additional omission is authorized**.
- The 175 held rows are byte-for-byte unchanged from the base mapping in both static and native-fallback candidate sidecars.

This is a static/source-level audit, not Geyser parser execution, Paper runtime, or Bedrock-client acceptance.

## Context inventory

| Held category | Contexts | Finding |
|---|---:|---|
| Vanilla leather-trim models | 44 | 11 trim-material contexts each for helmet, chestplate, leggings, and boots; component/definition mapping rows remain in those carriers. |
| Other vanilla-reference models | 5 | Three bow-pulling states, fishing-rod-cast, and sea-lantern block model. |
| Generated leather armor base models | 4 | One each for helmet, chestplate, leggings, and boots; graph also contains custom armor outcomes. |
| Generated leather horse armor | 1 | Shares its carrier with other custom mappings; graph also has a non-native ModelEngine outcome. |
| Generated potion model | 1 | The vanilla potion model uses an unsupported potion-content tint; graph also contains custom outcomes. |
| Other generated vanilla models | 19 | Remaining pending generated-layer contexts after the categories above; golden apple is the one delegated context. |
| **Held total** | **74** | 49 prior `PENDING_VANILLA_REFERENCE_MODEL` + 25 prior `PENDING_GENERATED_LAYER_EXTRUSION_AND_GUI_ADAPTER`. |

The initial attachable index had 90 pending non-authored contexts. Equipment-stage updates promoted 15 `_iainternal`/`null_armor`/`darkness_armor` entries to experimental generated-icon candidates; they are not part of this 75-context vanilla-model audit. The separate 26 pending generated-vanilla contexts reconcile exactly with the equipment-stage inventory. Those 15 candidates remain unregistered/unloaded at runtime and are not accepted visually.

## Held mapping rows by Java carrier

`Held CMD` lists every source-indexed legacy row retained. `Other base legacy CMDs` lists mappings on the same Java carrier without a source CMD context; because Geyser's legacy predicate is `value >= threshold`, removing only the indexed rows can expose a lower threshold. `First complete-graph blocker` is a source witness that this carrier also has a non-native outcome.

| Java carrier | Contexts | Held rows / base legacy rows | Held CMD | Other base legacy CMDs | Definitions | Base component CMDs | First complete-graph blocker |
|---|---:|---:|---|---|---:|---|---|
| `minecraft:bow` | 4 | 1/4 | `10003` | `10000–10002` | 0 | `—` | `minecraft:bow full graph entry 0: branch also selects a non-native model 'starlight:bow_1'` |
| `minecraft:coal` | 1 | 124/161 | `34, 2028–2039, 2052–2061, 2064–2069, 2076–2093, 2100–2112, 2132–2145, 2153–2166, 2179–2206, 2216–2223` | `1–22, 24–33, 35–36, 2009, 2062–2063` | 0 | `36` | `minecraft:coal full graph entry 0: branch also selects a non-native model 'magiccosmetics:item/topeng/ajul'` |
| `minecraft:diamond_axe` | 1 | 1/4 | `4` | `1–3` | 0 | `—` | `minecraft:diamond_axe full graph entry 0: branch also selects a non-native model 'doombringer_axe:doombringer_axe_model/doombringer_axe'` |
| `minecraft:diamond_hoe` | 1 | 2/6 | `3, 1525` | `1–2, 4, 1524` | 0 | `—` | `minecraft:diamond_hoe full graph entry 0: branch also selects a non-native model 'reaper:reaper_model/ancient_sky_scythe'` |
| `minecraft:diamond_pickaxe` | 1 | 1/2 | `10001` | `10000` | 0 | `—` | `minecraft:diamond_pickaxe full graph entry 0: branch also selects a non-native model 'vladimir_pack:vladimir_pack/vladimir_pickaxe'` |
| `minecraft:diamond_shovel` | 1 | 1/2 | `10001` | `10000` | 0 | `—` | `minecraft:diamond_shovel full graph entry 0: branch also selects a non-native model 'vladimir_pack:vladimir_pack/vladimir_shovel'` |
| `minecraft:diamond_sword` | 1 | 1/5 | `80321` | `1923, 2037, 80319–80320` | 0 | `—` | `minecraft:diamond_sword full graph entry 0: branch also selects a non-native model 'sympathy:sympathy_model/spear_of_light'` |
| `minecraft:feather` | 1 | 1/7 | `10006` | `10000–10005` | 0 | `—` | `minecraft:feather full graph entry 0: branch also selects a non-native model 'magiccosmetics:menu/back'` |
| `minecraft:fishing_rod` | 2 | 1/2 | `10001` | `10000` | 0 | `—` | `minecraft:fishing_rod full graph entry 0: branch also selects a non-native model 'draculaset:fishing_cast'` |
| `minecraft:iron_axe` | 1 | 1/3 | `10002` | `10000–10001` | 0 | `—` | `minecraft:iron_axe full graph entry 0: branch also selects a non-native model 'starlight:axe'` |
| `minecraft:iron_hoe` | 1 | 1/3 | `10002` | `10000–10001` | 0 | `—` | `minecraft:iron_hoe full graph entry 0: branch also selects a non-native model 'starlight:hoe'` |
| `minecraft:iron_pickaxe` | 1 | 1/3 | `10002` | `10000–10001` | 0 | `—` | `minecraft:iron_pickaxe full graph entry 0: branch also selects a non-native model 'starlight:pickaxe'` |
| `minecraft:iron_shovel` | 1 | 1/3 | `10002` | `10000–10001` | 0 | `—` | `minecraft:iron_shovel full graph entry 0: branch also selects a non-native model 'starlight:shovel'` |
| `minecraft:iron_sword` | 1 | 1/16 | `10015` | `10000–10014` | 0 | `—` | `minecraft:iron_sword full graph entry 0: branch also selects a non-native model 'starlight:battle_axe'` |
| `minecraft:leather_boots` | 12 | 3/5 | `2008, 10000–10001` | `2007, 8003` | 3 | `2007–2008, 8003, 10000–10001` | `minecraft:leather_boots full graph entry 0: branch also selects a non-native model 'null_armor:ia_auto_gen/null_boots'` |
| `minecraft:leather_chestplate` | 12 | 3/5 | `2008, 10000–10001` | `2007, 8001` | 3 | `2007–2008, 8001, 10000–10001` | `minecraft:leather_chestplate full graph entry 0: branch also selects a non-native model 'null_armor:ia_auto_gen/null_chestplate'` |
| `minecraft:leather_helmet` | 12 | 3/5 | `2008, 10000–10001` | `2007, 8000` | 3 | `2007–2008, 8000, 10000–10001` | `minecraft:leather_helmet full graph entry 0: branch also selects a non-native model 'null_armor:ia_auto_gen/null_helmet'` |
| `minecraft:leather_horse_armor` | 1 | 1/1135 | `10011` | `1–1124, 10000–10008, 10010` | 0 | `—` | `minecraft:leather_horse_armor full graph entry 0: branch also selects a non-native model 'modelengine:arcane_magic_circle/middle'` |
| `minecraft:leather_leggings` | 12 | 3/5 | `2008, 10000–10001` | `2007, 8002` | 3 | `2007–2008, 8002, 10000–10001` | `minecraft:leather_leggings full graph entry 0: branch also selects a non-native model 'null_armor:ia_auto_gen/null_leggings'` |
| `minecraft:netherite_axe` | 1 | 1/3 | `20332326` | `20332323–20332324` | 0 | `—` | `minecraft:netherite_axe full graph entry 0: branch also selects a non-native model 'summoner:summoner_model/nitirintou_himejima2'` |
| `minecraft:paper` | 1 | 15/859 | `2366–2378, 28577, 222957776` | `1, 3–10, 12–51, 521, 531, 541, 551, 561, 571, 1934–1938, 1940–1944, 2091–2133, 2177–2274, 2379–2460, 2500–2570, 2576–2583, 2647–2648, 2686–2768, 2840–2940, 3000–3009, 3011–3016, 7001–7008, 9930–9936, 19345–19347, 19356, 19367, 19378, 19389, 20024–20042, 20320–20365, 21136, 21147, 21158, 21169, 21822, 21833, 21844, 21855, 21866, 28588, 28599–28600, 28611, 28622, 28633, 28644, 31001–31007, 32001–32010, 32012–32033, 33001–33005, 50001–50003, 61011, 61021, 61031, 61041, 61051, 61061, 61071, 100019, 100026–100036, 222355, 222455, 222555, 222655, 222755, 551001–551047, 551082–551083, 551086–551091, 22235666, 22235776–22235777, 22245666, 22245776–22245777, 22255666, 22255776–22255777, 22256776–22256777, 22265666, 22265776–22265777, 22266776–22266777, 22275666, 22275776–22275777, 22277776–22277777, 22285776–22285777, 22295776–22295777, 222357776–222357777, 222457776–222457777, 222557776–222557777, 222567776–222567777, 222657776–222657777, 222667776–222667777, 222757776–222757777, 222777776–222777777, 222857776–222857777, 222957760, 222957767–222957768` | 0 | `—` | `minecraft:paper full graph entry 0: branch also selects a non-native model 'doombringer_axe:doombringer_axe_model/doombringer_axe_blaze_leap_1'` |
| `minecraft:potion` | 1 | 1/9 | `8390012` | `7990900–7990903, 8390008–8390011` | 0 | `—` | `minecraft:potion full graph entry 0: branch also selects a non-native model 'draculaset:wings_cosmetic'` |
| `minecraft:sea_lantern` | 1 | 1/3 | `10002` | `10000–10001` | 0 | `—` | `minecraft:sea_lantern full graph entry 0: branch also selects a non-native model 'starlight:chest'` |
| `minecraft:stick` | 1 | 1/21 | `77781728` | `2, 1518, 1945, 2007, 2043, 2045, 2055, 9011, 15555, 115044, 1005036, 1005042–1005045, 1005049, 5545454, 77781720, 77781723–77781724` | 0 | `—` | `minecraft:stick full graph entry 0: branch also selects a non-native model 'wrath:wrath_model/doombringer_axe_awakened'` |
| `minecraft:stone_sword` | 1 | 4/40 | `2028, 2061, 2063, 551005` | `1, 34, 130, 2009–2012, 2017–2022, 2025–2027, 2029–2030, 2033–2036, 2044, 2046, 2052, 2056–2059, 2062, 2068–2069, 5051, 551001–551002, 551004` | 0 | `—` | `minecraft:stone_sword full graph entry 0: branch also selects a non-native model 'flamos:flamos_model/flamos_scythe'` |
| `minecraft:wooden_sword` | 1 | 1/3 | `10003` | `10000, 10002` | 0 | `—` | `minecraft:wooden_sword full graph entry 0: branch also selects a non-native model 'vladimir_pack:vladimir_pack/vladimir_wings'` |

## Hold reasons and mapping-contract checks

- **12 / 175** source-linked rows themselves add components (the leather armor `minecraft:equippable` rows).
- **136 / 175** source-linked rows are held by an item-level component contract: coal has a separate component-bearing CMD row, and four leather armor carriers have component-bearing rows across their mapping arrays.
- **12** `definition` rows on leather armor carriers are not part of the legacy deletion allowlist and need individual predicate/runtime review.
- All **26 / 26** held carriers have other legacy CMD rows without source-context coverage; all 175 held rows are reviewed for lower-bound leakage.
- The potion context's selected `minecraft:item/potion` model has an unsupported potion-content tint in this static proof; the source item graph also includes custom model outcomes.
- No held key overlaps the three exact `minecraft:golden_apple` omissions. No held row was deleted or rewritten.

## Input identities

| Input | Bytes | SHA-256 |
|---|---:|---|
| `bedrock-test5-geyser-native-fallback-candidate.json` (native_fallback_build_report) | 836786 | `aa64b9ca95af9b82a0afbe42c5fdef3417ae4dad199cf586e0001d54ecb12a53` |
| `ItemsAdder-CLIENT-TEST5-26.3.zip` (source_archive) | 20467595 | `0465dd190079ea6d9547f7edd697ed06a5d7fa8c85cbc8e8416c8f66e9f68d81` |
| `bedrock-attachable-index.json.gz` (attachable_index) | 754116 | `ae112c73465a9fe1022e4898da5eecbbdc130b3f32dd795e81b532a31bea01b2` |
| `ItemsAdder-TEST5-26.3-items_v2.json` (base_mapping) | 780495 | `17baf000fdd589dcfacb0a11fef4f03b2f4f8fc825536c08262f70b394770ad4` |
| `ItemsAdder-TEST5-26.3-items_v2-static-assets-candidate.json` (static_mapping) | 773385 | `018140e2be6460b5886f0d227d81eb348c6e8fdc4203b9c68316b74bf11435ce` |
| `ItemsAdder-TEST5-26.3-geyser-static-assets-candidate.mcpack` (resource_pack) | 72151423 | `2609f6086c94e98f0c4246703b1e6611be9362ae7e4c6cfff0a4e779d2d7bdc3` |
| `ItemsAdder-TEST5-26.3-geyser-static-assets-candidate-extension.jar` (extension) | 211511 | `9b39a8729b268fbd44b690f3af96c0c1fec1821200f3ab5303c87da45683e9c3` |
| `ItemsAdder-TEST5-26.3-items_v2-static-assets-native-fallback-candidate.json` (candidate_mapping) | 772511 | `1f052831715402914ec4c71e4a41a49540a639c8d04de58234e00876e604d5a3` |
| `geyser_source_revision` | — | `dad26db885a0a5ef53f244a4e1b635b5f275d7a2` |

The build report's `vanilla_delegation.held_contexts` and `mapping_rows_held` arrays remain the full machine-readable ledger, including context IDs, source pointers, graph hashes, exact Java CMD keys, base-row hashes, and hold reasons. This audit adds per-carrier complete-graph blocker witnesses and checks that every held row is unchanged in both candidate sidecars.

**Runtime gate remains closed:** the replacement sidecar is not loaded in Geyser; the Java reader/parser, Paper/ItemsAdder host integration, Bedrock import/visual behavior, and full conversion are not verified.
