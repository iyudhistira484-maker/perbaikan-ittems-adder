#!/usr/bin/env python3
"""Package the corrected server files, NEVER masquerading as generated.zip."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import sys
import zipfile

from check_itemsadder import check_source

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "deliverables/ItemsAdder-SERVER-FILES-1.20.1.zip"


def package(root, output):
    root, output = Path(root), Path(output)
    report = check_source(root / "ItemsAdder")
    if report.errors:
        raise ValueError(f"Source audit failed with {len(report.errors)} errors; run check_itemsadder.py source first")
    files = [p for p in (root / "ItemsAdder").rglob("*") if p.is_file()
             and p.relative_to(root / "ItemsAdder").parts[0] not in ("storage", "output", "resource_pack")]
    files += [root / "README.md", root / "requirements-dev.txt"]
    files += list((root / "reports").glob("*.json"))
    files += list((root / "tools").glob("*.py"))
    output.parent.mkdir(parents=True, exist_ok=True)
    # Stable paths/timestamps make the same input produce byte-identical ZIPs.
    temporary = output.with_name(output.name + ".tmp")
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for file in sorted(files):
                name = file.relative_to(root).as_posix()
                info = zipfile.ZipInfo(name, date_time=(2026, 12, 3, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                archive.writestr(info, file.read_bytes())
        with zipfile.ZipFile(temporary) as archive:
            broken = archive.testzip()
            if broken:
                raise ValueError(f"ZIP CRC failure: {broken}")
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
    checksum = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_suffix(output.suffix + ".sha256").write_text(f"{checksum}  {output.name}\n", encoding="utf-8")
    return len(files), checksum


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    count, checksum = package(ROOT, args.output)
    print(f"{args.output}: {count} files; SHA256 {checksum}")
    print("SERVER FILES ONLY. Install on the server and run /iazip; do not host this bundle as a client resource pack.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
