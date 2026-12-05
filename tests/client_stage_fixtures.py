"""Rebuild immutable historical client stages offline, once per test process.

The current tree ships the latest complete pack, not a growing pile of 20 MB ZIPs.
Recovery remains the checked-in input; fallback v1 and WORLDFIX have fixed public
historical hashes. This fixture never relies on build/, Git history or a network.
"""
from __future__ import annotations

import atexit
from functools import lru_cache
import hashlib
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fallback_client_1_21_11 as fallback
import fix_world_blocks_1_21_11 as world

FALLBACK_SHA256 = "a4771db56b6a613cad3de706feb43bebba5bf890c922319e7abce554d58d1f53"
WORLDFIX_SHA256 = "5306baf8fdbf0c83650f695883de6f8e0d1f5a2bc2ded11d8fa9b9ef6570c6b4"
OPTIMIZED_V1_SHA256 = "f9f95aa3781f747352e5ce9dec478b53af4108e8d41497317ab64167a49c2744"


@lru_cache(maxsize=1)
def optimized_v1():
    """Reproduce the now-superseded v1 artifact, including its atlas bug."""
    import optimize_atlases_1_21_11 as opt
    stages = historical_stages()
    path = stages["worldfix"].parent / "ItemsAdder-CLIENT-OPTIMIZED-1.21.11.zip"
    opt.optimize_pack(stages["worldfix"], path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != OPTIMIZED_V1_SHA256:
        raise AssertionError("Rebuilt OPTIMIZED v1 differs from the published historical ZIP")
    return path


@lru_cache(maxsize=1)
def historical_stages():
    temporary = tempfile.TemporaryDirectory(prefix="itemsadder-historical-stages-")
    folder = Path(temporary.name)
    fallback_path = folder / "ItemsAdder-CLIENT-FALLBACK-1.21.11.zip"
    worldfix_path = folder / "ItemsAdder-CLIENT-WORLDFIX-1.21.11.zip"
    try:
        fallback.create_fallback(ROOT / "deliverables/ItemsAdder-CLIENT-RECOVERY-1.21.11.zip",
                                 fallback_path, accept_vanilla_fallback=True)
        if hashlib.sha256(fallback_path.read_bytes()).hexdigest() != FALLBACK_SHA256:
            raise AssertionError("Rebuilt fallback differs from the original public v1 ZIP")
        world.fix_world_pack(fallback_path, worldfix_path)
        if hashlib.sha256(worldfix_path.read_bytes()).hexdigest() != WORLDFIX_SHA256:
            raise AssertionError("Rebuilt WORLDFIX differs from the original public ZIP")
    except BaseException:
        temporary.cleanup()
        raise
    atexit.register(temporary.cleanup)
    return {"temporary": temporary, "fallback": fallback_path, "worldfix": worldfix_path}
