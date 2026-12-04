# Pinned 1.21.11 atlas-consumer reference

`vanilla-consumers.json.gz` is a compact, **offline audit fixture**, not a resource pack or an executable. It holds the exact UTF-8 JSON bodies and per-body Git blob / SHA-256 identities of all files in five directories at mcmeta assets commit `c5b876288e0df01b5cd5798434b066ab97eff88c`:

- 1,168 blockstates;
- 3,673 models;
- 1,505 item definitions;
- 104 particle definitions;
- 15 atlas definitions.

Total **6,465 JSON bodies**. The complete membership is checked against the existing 1.21.11 `reference/vanilla-file-index.json`, not inferred from filenames. Every body was independently matched against the pinned upstream Git tree blob. `sources.json` records the compressed/uncompressed SHA-256s, complete-index identity and source URL. This fixture does not modify the earlier 93-reference recovery profile or 42-payload world-fix profile.

A bounded codeload download was stopped before its unnecessary archive tail. All selected JSON members had already been read; each was separately verified against the complete, untruncated Git tree. **No claim is made that the whole tarball was downloaded or that its trailer passed CRC.** No partial tarball is distributed here. The JSON fixture is deterministic gzip (`mtime=0`), with bounded decompression and per-member verification at load time.

The atlas optimizer traverses every variant/weighted/multipart application across the combined vanilla + pack blockstates, then all parent model dependencies. It conservatively protects literal texture references from all declarations and faces, the entire vanilla block-atlas registry, and the reviewed special-renderer base models. It never calls non-reached artwork globally unused. Block-only registrations are preserved even when no audited consumer is found.

The all-root dependency checker is **comparative**: vanilla special/builtin cases can produce findings in the generic static checker. Those are recorded before and after, never silently described as a globally clean rendering audit. The six explicitly repaired blockstate families retain their separate exhaustive 1,918-state test. Actual Minecraft reload time, GPU memory, particle effects and runtime rendering still require client acceptance.

## Runtime rule correction after the owner's client log

The historical optimizer's per-atlas existence checks missed cross-atlas ownership. The user log proves that normal models select items first, then blocks; blocks reject non-block quads, while each regular item leaf requires homogeneous quad atlases. Particle icons are a separate lookup, not a requirement to duplicate a particle into the block atlas. The old checksum/preservation tests were valid but insufficient for rendering acceptance.

[`runtime-rules.json`](runtime-rules.json) records the pinned third-party source mirror inspected to corroborate those rules and links the sanitized runtime regression fixture. It is not an authenticated Mojang binary or a client test. The new [ownership auditor](../../../tools/audit_atlas_ownership_1_21_11.py) uses all 15 atlas definitions and the full block/item graphs, detects 204 cross-atlas conflicts / 35 rejected roots / 2 mixed item leaves on v1, and none on [OPTIMIZED v2](../../../reports/CLIENT-OPTIMIZED-V2-1.21.11.md). Existing particle-slot warnings remain explicit. The original asset reference gzip/provenance are unchanged.
