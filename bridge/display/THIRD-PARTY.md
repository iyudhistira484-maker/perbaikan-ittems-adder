# Third-party reference sources

Production `DisplayPose` / `DisplayProperties` are project source. The output library does **not** package JOML, ModelEngine, Geyser API/reference classes, annotations or test doubles.

## JOML numerical test oracle

- Repository: https://github.com/JOML-CI/JOML
- Commit: `c3dd86042d17773622c940f9175a4ccdc6093e35` (version label 1.10.8).
- Original 88 Java files, upstream `build.gradle` (data only, never executed), and license are retained with Git-blob/SHA256 identities in [`display-math-sources.json.gz`](../../profiles/bedrock-geyser-full/display-math-sources.json.gz).
- Tests use the upstream default `__HAS_NIO__` / `__HAS_UNSAFE__` preprocessor selections; JVMCI/vector experiments are excluded. The test JVM sets `joml.nounsafe=true`. Preprocessing is explicit/strict; no upstream build helper, Gradle plugin or download hook is executed.
- Original JetBrains `MagicConstant` / `NonNls` annotations are compiled from the already-retained API dependency bundle, not replaced with invented stubs.
- This reference version does **not** identify the JOML binary in the owner's server or establish native rendering compatibility.

### Original JOML license

```
The MIT License (MIT)

Copyright (c) 2015-2024 JOML

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Geyser API and compilation dependencies

Reuse the pinned originals and notices documented in [the existing runtime notice](../modelengine/THIRD-PARTY.md). These classes are compile/test references only and are not shipped in the new six-class library.

## ModelEngine documentation and Java renderer reference

The official ModelEngine Javadoc snapshot and Java renderer sources listed in [`display-references.json`](../../profiles/bedrock-geyser-full/display-references.json) / [`modelengine4-api-contract.json`](../../profiles/bedrock-geyser-full/modelengine4-api-contract.json) are consulted for API facts and transform ordering. Their bodies, commercial ModelEngine implementation and plugin binaries are **not** bundled. No ModelEngine API stub is compiled as proof of actual plugin compatibility. The JAR inspector reads metadata/classfiles without loading or executing them.

## Exact-runtime qualifier sources

[`runtime-qualification-sources.json.gz`](../../profiles/bedrock-geyser-full/runtime-qualification-sources.json.gz) retains **six original MIT files** from GeyserMC/Geyser at `dad26db885a0a5ef53f244a4e1b635b5f275d7a2`: `LICENSE`, `core/build.gradle.kts`, `build-logic/src/main/kotlin/extensions.kt`, the core `BuildData.java` template, `GeyserImpl.java`, and `VersionCommand.java`. Copyright belongs to their original GeyserMC contributors; the complete upstream MIT notice is included in the bundle. Individual Git-blob/SHA256 fingerprints and the bundle pin are in [`runtime-compatibility-references.json`](../../profiles/bedrock-geyser-full/runtime-compatibility-references.json). Build scripts are retained as data only and never executed. The original BuildData template alone is locally compiled for a classfile-parser test, not packaged as a replacement Geyser class/plugin.

The same reference manifest records **12 Javadoc fingerprints**, not bodies, from Ticxo/Model-Engine-4.0-JavaDocs at `3f75a2fbdc091cfc2368dc8b3ad696be4fa7b62a` (**R4.0.4**), plus metadata from the reviewed main history. Neither this older layout nor the existing R4.1.0 documentation is asserted to be the owner's **R4.0.6** binary. Tests use explicitly synthetic classfile headers to verify classification, not counterfeit or executable ModelEngine implementations.

## Subsequently supplied ModelEngine R4.0.6 input

The owner uploaded `ModelEngine-4.0.6.jar` to their repository's main commit `3b49fff2d72b73db331b1fbe063f55a5c3b571f5` and explicitly requested inspection. That commercial plugin is **not redistributed in this working branch or its reports**. Its only working-file copy is an ignored local build input. The [binary reference](../../profiles/bedrock-geyser-full/modelengine-r406-binary-reference.json) and [inspection report](../../reports/bedrock-modelengine.r406-binary-audit.json) contain provenance/hashes and selected public API header/signature facts, not bytecode, method bodies, resources, private fields or a replacement implementation. In that historical header-only audit, no plugin class was loaded or executed. The metadata's author/version identity is not independent vendor authentication. No rights to redistribute the original plugin are implied by the owner's upload.

## Subsequent compiled producer tests

The [R4.0.6 producer notices](../r406/THIRD-PARTY.md) describe the new, separate compile/test step. It uses two pinned compile-only Spigot/Bukkit SDK mirrors and exercises genuine owner-JAR data holders. No plugin entrypoint/server/NMS parser is started and no SDK or premium classes/bodies are redistributed. This does not change the scope of the historical header audit above.
