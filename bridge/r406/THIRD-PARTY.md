# Third-party inputs — R4.0.6 producer

## Owner-supplied commercial ModelEngine

The exact owner-supplied `ModelEngine-4.0.6.jar` is a **local compile/test input**, recovered read-only from the previously supplied Git object at main commit `3b49fff2d72b73db331b1fbe063f55a5c3b571f5`. Its identity and source are in [the prior binary reference](../../profiles/bedrock-geyser-full/modelengine-r406-binary-reference.json). No plugin JAR, resource, implementation body, bytecode or disassembly is redistributed in this branch, the support library, or the evidence bundle.

Unlike the earlier header-only audit, the new tests **load and exercise selected genuine data-holder classes** (`BoneImpl`, `PivotImpl`, data trackers and `RenderParsers`) alongside our explicit test doubles. They do not instantiate the plugin entrypoint, a server, or an NMS parser. Selected parser interoperability facts are recorded as prose and method/class SHA256 fingerprints only; these do not authenticate the installed server. Owner upload is not a license to redistribute the plugin. The owner's main/history/repository visibility are not changed.

## Compile/test-only Spigot/Bukkit SDK mirrors

The sandbox cannot reach Spigot's Maven host. Two pre-existing GitHub mirrors of the 1.20.1 API were pinned:

- [FullIdle/maven-repository](https://github.com/FullIdle/maven-repository/tree/d971d1e3eafae07a9e32c4ef43d1d05b1103f94c/org/spigotmc/spigot-api/1.20.1-R0.1-SNAPSHOT): shaded API, Git blob `28f9eea6fe130e0b078d8d2e4a56d576dde82fe0`.
- [LianJordaan/Compiler-Site](https://github.com/LianJordaan/Compiler-Site/tree/5f9206c620e74ed92178ead5c14d91ff5b37a5d6/repo/org/spigotmc/spigot-api/1.20.1-R0.1-SNAPSHOT): comparison API, Git blob `05124781dec76aef0409841d76ebf4f65f82bed3`.

Exact byte sizes/SHA256 and nine matching public type/descriptor-set fingerprints are in [the producer reference](../../profiles/bedrock-geyser-full/r406-producer-references.json). Paths/blobs were checked at the pinned commits. These are **third-party mirrors**, not independently authenticated official downloads or owner-installed Paper binaries. No Bukkit/Spigot API declarations are invented to make the compiler pass.

The shaded SDK's own Maven metadata identifies JOML **1.10.5**; its actual `Quaternionf`/`Matrix4f` implementation is used for packet-target arithmetic and CPU tests. Bukkit/Spigot, JOML, Guava, Gson and other SDK dependencies remain third-party compile/test inputs in the ignored cache. None of their classes, manifests, licenses or resources is repackaged in the output support JAR. Runtime dependency/classloader compatibility still needs bootstrap qualification.

`prepare` verifies pinned bytes, downloads no runnable upstream project scripts, and never installs a server plugin. Compilation disables annotation processors with `-proc:none`. Java subprocesses receive a minimal environment without inherited user credential variables. This is not a claim that a fingerprint alone establishes third-party binary trust.

## Other project/reference inputs

The unchanged project-owned `DisplayPose` implementation is reused. Earlier [display math notices](../display/THIRD-PARTY.md) and [runtime/API notices](../modelengine/THIRD-PARTY.md) retain the licenses for their previously bundled reference sources. This new library does not include Geyser API/core classes or a replacement translator.

The official Geyser CI run/artifact metadata is recorded for provenance. Its redirected artifact download failed, so no Geyser CI binary is present in this module's compile/test classpath or distributed output. No signed download URL or credentials are retained in the source/evidence.
