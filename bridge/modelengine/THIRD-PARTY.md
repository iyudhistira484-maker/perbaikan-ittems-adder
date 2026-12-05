# Compile-only upstream references

Original bodies and license notices are retained inside [`runtime-api-sources.json.gz`](../../profiles/bedrock-geyser-full/runtime-api-sources.json.gz), under `repositories[].files`. Each file carries original text, byte count, SHA256 and Git blob; the containing source bundle and commits are pinned by [`runtime-bridge-references.json`](../../profiles/bedrock-geyser-full/runtime-bridge-references.json). These are build/reference inputs, not repackaged server implementations.

| Repository | Commit | Scope / license notice retained |
|---|---|---|
| [GeyserMC/Geyser](https://github.com/GeyserMC/Geyser/tree/dad26db885a0a5ef53f244a4e1b635b5f275d7a2) | `dad26db885a0a5ef53f244a4e1b635b5f275d7a2` | Public API and version template; MIT `LICENSE` |
| [GeyserMC/api](https://github.com/GeyserMC/api/tree/83fe35af518451896e9aa098b3fd05f2cb6c575d) | `83fe35af518451896e9aa098b3fd05f2cb6c575d` | Base API 1.0.3; MIT `LICENSE` |
| [GeyserMC/events](https://github.com/GeyserMC/events/tree/fdfc0a08820c18ea32fc89b78e52c0ca32e84b4a) | `fdfc0a08820c18ea32fc89b78e52c0ca32e84b4a` | Event interfaces, not Guava dispatcher implementation; MIT `LICENSE` |
| [GeyserMC/Cumulus](https://github.com/GeyserMC/Cumulus/tree/496d5572221037aff6682838d2678795dd0f0a22) | `496d5572221037aff6682838d2678795dd0f0a22` | API dependency 1.1.2; MIT `LICENSE` |
| [CloudburstMC/Math](https://github.com/CloudburstMC/Math/tree/aa0f810e3f1c12afbf0b6b30354d7cf8ed6ea0b3) | `aa0f810e3f1c12afbf0b6b30354d7cf8ed6ea0b3` | Math 2.0 original templates/implementation; MIT `LICENSE.txt` and `HEADER.txt` |
| [typetools/checker-framework](https://github.com/typetools/checker-framework/tree/7f30c4d0211a884ee76429b6a1c1aa90971823d3) | `7f30c4d0211a884ee76429b6a1c1aa90971823d3` | **checker-qual only**, 3.19.0, MIT `checker-qual/LICENSE.txt`; not the GPL checker implementation |
| [JetBrains/java-annotations](https://github.com/JetBrains/java-annotations/tree/503d198cb077c9ea344699466ba28d8bc8fe7fe7) | `503d198cb077c9ea344699466ba28d8bc8fe7fe7` | 24.0.0, Apache-2.0 `LICENSE.txt` |
| [jspecify/jspecify](https://github.com/jspecify/jspecify/tree/b2a10e14bb81c1b7cb6e488c112fe55cb2218d7d) | `b2a10e14bb81c1b7cb6e488c112fe55cb2218d7d` | 1.0.0, Apache-2.0 `LICENSE` |
| [google/gson](https://github.com/google/gson/tree/2ce6a6106c22bf0cce2e39f68b0da2f117d6e66b) | `2ce6a6106c22bf0cce2e39f68b0da2f117d6e66b` | 2.10.1, Apache-2.0 `LICENSE` and `gson/LICENSE` |

The builder expands version strings exactly as the upstream version templates specify and expands the original math type/replicated-content templates using their pinned POM values. Original source bodies in the bundle remain unchanged. No source stubs are substituted. Upstream classes remain in excluded build scratch, not in the output support JAR.

Build-only binaries are downloaded separately and stay in excluded cache: the Java runtime wheel, Eclipse compiler JAR (including its original notices/signature), and JSR305 annotation JAR. Their original archive/member and hash pins are in the manifest. None is included in the output support library. JSR305's source location/license is the pinned [FindBugs repository](https://github.com/findbugsproject/findbugs/tree/12e4730bbf2416c5736b031466f3cbe25f5d963a), `findbugs/lib/jsr305.jar` and `findbugs/licenses/LICENSE-jsr305.txt`.

The native-format converter's separate [format references](../../profiles/bedrock-geyser-full/modelengine-references.json) identify reviewed Blockbench/Mojang/bridge files. Their bodies/implementations are **not** copied into the converter or library. Source/project assets supplied by the owner remain the owner's retained inputs; preservation is not a license claim for redistributing someone else's artwork.
