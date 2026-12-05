# Archived OPTIMIZED v1 receipts — known atlas routing defect

Use **[OPTIMIZED v2](../CLIENT-OPTIMIZED-V2-1.21.11.md)** for the next client test. These six v1 sidecars were moved from `deliverables/` **without changing a byte**. Their input/output paths, old findings and checksums describe that historical build, not v2.

The v1 ZIP is retained at immutable commit [`85951aea414608e906246fc6d4d38f79c0c5131c`](https://github.com/iyudhistira484-maker/perbaikan-ittems-adder/raw/85951aea414608e906246fc6d4d38f79c0c5131c/deliverables/ItemsAdder-CLIENT-OPTIMIZED-1.21.11.zip), rather than keeping another 20 MB copy in the latest tree:

```text
Bytes:   20428650
SHA-256: f9f95aa3781f747352e5ce9dec478b53af4108e8d41497317ab64167a49c2744
SHA-1:   4b8ec692c3baa9423f04b0932f864ca0e3f93613
```

`tests/client_stage_fixtures.py:optimized_v1()` reconstructs the same bytes offline from the retained recovery ZIP, through fallback and WORLDFIX. Historical tests preserve that identity; the new ownership tests separately **reject v1** and accept the v2 atlas rules. Do not interpret the old 360 passing tests as proof of correct rendering.

The owner's client log exposed item-first sprite selection, block-quad rejection and mixed-atlas item leaves. V1 retained nine block sprite IDs in the item atlas, plus noncanonical registrations in blocks. Its extra block registration of `item/empty` was also unnecessary: particle icons are not part of block-quad atlas validation. V2 corrects those registrations while preserving every other asset payload. The old receipts are forensic evidence, **not a known-good rendering rollback recommendation**.
