# Native ModelEngine data + public Geyser pose library

> **Lanjutan R4.0.6:** [producer target/factory terkompilasi](../r406/README.md) sekarang membaca JAR pemilik, mempertahankan parser Java dan menambah FIFO/lifetime viewer. Dokumen ini tetap menjelaskan pose sink ABI 13 properti historis; transport/bootstrap Geyser dan full pack belum selesai.

**Internal integration code, not an installable plugin/extension or full `.mcpack`.** No server actions, panels, messages, listeners or scheduled tasks are activated by these files. TEST5 remains the visual baseline. No Java release is changed.

- [Whole-port status](../../reports/BEDROCK-FULL-PREFLIGHT.md)
- [Native rig/clip report](../../reports/bedrock-modelengine-stage.json) · [Model index](../../reports/bedrock-modelengine-index.json.gz)
- [Compiled-library report](../../reports/bedrock-runtime-bridge-stage.json) · [Verification receipt](../../reports/bedrock-modelengine-verification.json)
- [Format provenance](../../profiles/bedrock-geyser-full/modelengine-references.json) · [Public API/toolchain provenance](../../profiles/bedrock-geyser-full/runtime-bridge-references.json) · [Compile-only source bundle](../../profiles/bedrock-geyser-full/runtime-api-sources.json.gz)
- [Third-party sources/licenses](THIRD-PARTY.md)

## Newer TEST5 actor-data stage

The [new actor builder/catalog](../actors/README.md) now binds **1,075 TEST5 pieces** directly to native entity/geometry/material/property data and compiles an exact whole-CMD-graph selector. **49 whole actors remain held**, and the original blueprint rigs are still not inferred to be runtime-equivalent. The new module reuses this 13-property ABI without changing these three Java classes. It is also **not** an installable ModelEngine producer/plugin or a full pack. In particular, the reviewed Geyser source does **not** expose a working public spawn route for unsupported Java `item_display`; a supported carrier/translator and actual plugin lifecycle remain necessary. See the newer stage's separate 48-test receipt; the 927-test receipt below remains historical and unchanged.

## Actual native data conversion

[`tools/bedrock_modelengine.py`](../../tools/bedrock_modelengine.py) reads the retained owner archive and exact Java TEST5. It now produces real native skeletal geometry and eligible animation JSON, not just an inventory:

| Native data stage | Count |
|---|---:|
| Original projects / UUID-linked source bones | 312 / 1,737 |
| Per-texture native geometry parts / part cuboids | 430 / 4,306 |
| Source face declarations represented and checked | 24,231 |
| Complete native clip declarations / transform tracks | 782 / 7,350 |
| Original keyframes in those clips | 27,764 |
| Entire clips held / keyframes retained in held originals | 36 / 1,886 |
| Embedded PNG entries preserved / distinct original PNG bodies | 632 / 397 |
| Same-group TEST5 texture candidates, not accepted substitutions | 563 |

These counts do **not** mean 312 registered live entities or an increase in the previous 938 item candidates. Native parts retain source/editor/helper geometry; runtime utility-bone visibility, material and actual TEST5 piece correspondence are not inferred from names. Empty authored clips retain timing declarations, not invented movement.

UUID-derived native bone names avoid duplicate/sanitized-name collisions. Parent UUIDs, global source pivots, signed cuboid sizes, inflate, multi-axis rotation, signed UV sizes and quarter-turn UV rotations are retained. Logical UV dimensions come from each texture's authored UV size, not its animated sheet height. Source entity coordinates do not get the Java item-center offset.

PNG/project bytes are retained exactly, including unused artwork. Candidate matching never replaces repaired TEST5 art. The 22 face-referenced entries without a same-group match and the 59 orphan animator UUIDs/49 duplicate channel-time groups remain explicit.

Eligible clips retain once/loop/hold, override intent, channels, numeric timestamps, Catmull-Rom declarations and step pre/post discontinuities. No frame-rate baking, four-decimal time rounding, name retargeting or duplicate-key overwrite occurs. Distinct times that collide in float32 are rejected. The complete original clip is kept even when no native clip is emitted.

The **first blocking reason per held clip** is: 23 orphan-UUID, 5 beyond authored length, 4 runtime effect animators, 2 global/quaternion semantics, 1 Bezier, 1 step-to-Catmull boundary. These categories are **not** an exhaustive diagnostic count: duplicate times may occur in a clip already held for another reason. Full intake diagnostics are carried into the new ledger unchanged. Timeline `mm:` markers are data, never commands executed by this tool.

The CPU bounds cover bind pose and individual numeric-clip control envelopes, not arbitrary simultaneous layers/manual runtime transforms. Inverse numeric checks are not Bedrock schema-loader/GPU/curve/playback validation. Native override flags alone do not implement ModelEngine's per-bone/channel blending.

```sh
.venv/bin/python tools/bedrock_modelengine.py \
  --input build/bedrock-conversion/source/ItemsAdder-CLIENT-TEST5-26.3.zip \
  --output build/bedrock-work/rigs-clips.modelengine-stage.tar.gz

# Omit --input to reconstruct exact TEST5 offline from the retained v2 input.
```

Fresh outputs: internal `.modelengine-stage.tar.gz`, `.modelengine-stage.report.json`, `.modelengine-stage.index.json.gz`. There is deliberately no resource-pack manifest or client entity/controller binding. Exit **2** means the internal stage completed while the full port remains incomplete. `.mcpack`/`.zip` names and overwrites are refused.

## Typed runtime support library

The three Java classes implement an **in-process, public-API-only pose sink**:

- `PoseFrame`: immutable complete pose, finite float32 X/Y/Z position, rotation and scale, full RGB bytes, visibility and monotonic revision. It does not evaluate source curves or convert ModelEngine coordinates.
- `PoseProperties`: **13 properties per independently transformed/tinted actor**: 9 floats, 3 integer color channels in 0–255, 1 boolean. It checks the total 32-property budget and identifier conflicts before registration. Limits reject a pose rather than clamp it. Initial visibility is false until an authoritative complete frame arrives.
- `PoseBridge`: explicit entity/property lifecycle, exact connection-object + Java ID + UUID + Java type routing, definition selection and `preSpawnConsumer`, full batched pose update, revision guards, bounded route state and close/disconnect cleanup. It does not hijack unrelated/cancelled/other-custom spawns. Deferred callbacks recheck current revision/lifetime on Geyser's session event loop.

**This layout is not one shared tint for a whole multi-bone model.** A verified actor catalog/mesh split or other suitable per-bone renderer is still needed. No dominant-color selection, 6-bit RGB packing, scale averaging or integer-hundredths transform encoding is used. Tests prove data transport within these Java API calls, **not** client lighting/tint interpolation or visual parity.

The producer must supply final **native actor-local** values: position in geometry pixels, rotation in native Euler degrees, scale as three factors, and correct actor/bone tint/visibility. Base entity movement remains owned by the Java server/Geyser. This library does not infer these values from `.bbmodel` names, replace all Java entities, enumerate ModelEngine internals or select the first active model.

### Explicitly missing integration

- A compatible authoritative R4.0.6 producer of final per-bone transforms, color, visibility, animation blend/phase/head state and utility-bone behavior. **The owner-supplied ModelEngine JAR from main has now been inspected for 18 selected API types / 361 methods / 91 generic signatures**: see the [actual R4.0.6 binary contract](../display/MODELENGINE-R406.md). Do not request that JAR, the version commands or blueprints again. Geyser remains owner-reported 2.12.1-b1318 / git-master-dad26db, matching the source prefix. Selected API shape is not complete method semantics or installed/native runtime acceptance.
- Verified live TEST5 actor catalog, source-piece/rig/UV/material mapping and client acceptance. The newer actor builder supplies TEST5 renderer/catalog **data**, not a working backend. The 312 blueprint rigs are not silently routed into this 13-property independent-actor layout.
- Lifecycle/spawn/disconnect/despawn wiring; a producer must announce routes **before** spawn and close them when tracking ends. Closing a route stops updates; it does not despawn a Java entity or retroactively change a spawned definition.
- Registration bootstrap, remaining custom items/states and full resource pack.
- Testing against the owner's installed Geyser snapshot and Bedrock client/device. Public source compilation is not installed-binary compatibility.

There is no `plugin.yml` or `extension.yml`, no backend network listener, and no custom-payload channel invented for a public API that does not expose one. Do not put this support library in `plugins/` or Geyser `extensions/` as a completed port.

### Reproducible compiler and library build

Python dependencies are the existing `requirements-dev.txt`. Build dependencies are separately pinned: Java runtime 21.0.8 from the original `jdk4py` wheel, Eclipse batch compiler 3.46.100 from the integrity-checked `coc-java` distribution, and compile-only JSR305 annotations. Preparation downloads/extracts verified files only; it runs no npm/pip package hooks or upstream build scripts. It does not upgrade the user's server Java.

```sh
# Explicit network preparation, Linux x86_64, all pins checked. Build cache only.
.venv/bin/python tools/bedrock_runtime_bridge.py prepare

# Offline thereafter. New output name required; expected exit code is 2.
.venv/bin/python tools/bedrock_runtime_bridge.py build \
  --output build/bedrock-work/pose-support.runtime-library.jar
```

The builder reconstructs **399 API/reference classes** from original source, with explicit upstream version/template substitutions and annotation processing disabled. These compile-only classes and the compiler/runtime are **not bundled** in the resulting library. It then compiles the support code plus the **unchanged 15 equipment item definitions** and runs **19 JVM self-test scenarios against API test doubles**. The library contains 11 Java-21 class files, not active registrations. No new item coverage is claimed.

The source bundle contains 802 original files across nine pinned repositories with licenses and individual Git-blob/SHA256 checks. No implementation stubs are used to pretend a missing Geyser API compiled. Only standard build-version constants and original math templates are expanded in scratch. The JAR is reproducible byte-for-byte; mock concurrent scheduling can change the test assertion counter without changing the library bytes.

## Executed verification

**927 repository tests passed, zero skips/errors/failures, 1,602.497 seconds.** This includes the historical 866 tests plus **47 native-stage and 14 runtime-build tests**, including actual compiler/JVM execution. A clean checkout without prepared build dependencies explicitly skips the three compiler integration tests; they were **not skipped in this run**.

An independent raw-source/archive/JAR audit (no new converter/builder imports) checked 312 project copies, 632 embedded PNG entries, 1,737 bones, 24,231 UV face declarations, 27,764 eligible keyframe values, all 36 held clips, 1,309 artifact hashes and 11 Java-21 library classes. Maximum inverse numeric error was **7.105427357601002e-15**, not a renderer error. The internal archive/library matched their earlier checked builds byte-for-byte. Native acceptance and automatic installation remain false.
