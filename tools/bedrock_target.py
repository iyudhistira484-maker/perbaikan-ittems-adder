#!/usr/bin/env python3
"""Pinned owner target and offline Geyser protocol/reference checks.

The owner reported Bedrock 26.66 / Geyser-Spigot 2.12.1-SNAPSHOT. A shared
SNAPSHOT version label does not identify the installed JAR's commit. This tool
reviews source witnesses, never interrogates or changes the live server.
"""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path
import re

from recover_client_1_21_11 import load

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "profiles/bedrock-geyser-full"
TARGET_SHA256 = "f3443f4cf1c2607f563573dfe510a928eea4f73867460445e4f2d32640a83afe"
REFERENCES_SHA256 = "264cb374a6e57fdb9de7572f6e26e9a5e4619f5fadb9b98e27b35d21ecfca8ba"
GEYSER = "GeyserMC/Geyser/"
PROTOCOL_PATH = GEYSER + "core/src/main/java/org/geysermc/geyser/network/bedrock/GameProtocol.java"


def digest(body):
    return hashlib.sha256(body).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def read_profile(directory=PROFILE):
    raw = (Path(directory) / "target.json").read_bytes()
    if digest(raw) != TARGET_SHA256:
        raise ValueError("Owner target changed; explicit review is required")
    return load(raw)


def references(directory=PROFILE):
    directory = Path(directory)
    raw = (directory / "references.json").read_bytes()
    if digest(raw) != REFERENCES_SHA256:
        raise ValueError("Target reference manifest identity changed")
    manifest = load(raw)
    bundle = directory / manifest["bundle"]["path"]
    packed = bundle.read_bytes()
    if len(packed) != manifest["bundle"]["bytes"] or digest(packed) != manifest["bundle"]["sha256"]:
        raise ValueError("Target reference bundle identity changed")
    texts = load(gzip.decompress(packed))
    expected = {r["key"]: r for r in manifest["files"] if r["body_bundled"]}
    if set(texts) != set(expected):
        raise ValueError("Reference body inventory differs")
    for key, text in texts.items():
        body = text.encode()
        row = expected[key]
        blob = hashlib.sha1(b"blob " + str(len(body)).encode() + b"\0" + body).hexdigest()
        if len(body) != row["bytes"] or digest(body) != row["sha256"] or blob != row["git_blob"]:
            raise ValueError("Reference body differs: " + key)
    return manifest, texts


def protocol_versions(text):
    """Read explicit version registration calls, not substrings in comments.

    Deliberately narrow to the pinned source's declaration pattern. No guessing
    that all versions in a numerical interval are supported.
    """
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
    rows = re.findall(r"register\(\s*(Bedrock_v[\w]+)\.CODEC\s*,\s*((?:\"[\d.]+\"\s*,?\s*)+)\);", text)
    result = {}
    for codec, group in rows:
        for version in re.findall(r'"([\d.]+)"', group):
            if version in result:
                raise ValueError("Duplicate supported version registration")
            result[version] = codec
    if not result:
        raise ValueError("Supported-version registration pattern not found")
    return result


def verify_target(directory=PROFILE):
    target = read_profile(directory)
    manifest, texts = references(directory)
    owner = target["owner_reported"]
    versions = protocol_versions(texts[PROTOCOL_PATH])
    label = re.findall(r"^version=(.+)$", texts[GEYSER + "gradle.properties"], re.M)
    if len(label) != 1 or label[0].strip() != owner["geyser_version_label"]:
        raise ValueError("Reviewed Geyser source version differs from owner label")
    if owner["bedrock_client_version"] not in versions:
        raise ValueError("Owner Bedrock version is absent from reviewed protocol registry")
    if manifest["bedrock_format_facts"]["geometry_format"] != target["reference_target"]["bedrock_geometry_format"]:
        raise ValueError("Reviewed geometry format differs")
    return {"result": "REFERENCE_SOURCE_MATCHES_OWNER_VERSION_LABEL_CLIENT_SUPPORTED",
            "owner_reported": owner, "geyser_reference_commit": target["reference_target"]["geyser_commit"],
            "reviewed_source_version_label": label[0].strip(),
            "bedrock_version_explicitly_registered": owner["bedrock_client_version"],
            "codec_class": versions[owner["bedrock_client_version"]],
            "geometry_format": manifest["bedrock_format_facts"]["geometry_format"],
            "sample_min_engine_version": manifest["bedrock_format_facts"]["sample_manifest_min_engine_version"],
            "installed_jar_identity_verified": False, "client_login_tested": False,
            "full_conversion_complete": False, "server_modified": False,
            "reference_manifest_sha256": REFERENCES_SHA256,
            "limitations": ["The installed SNAPSHOT commit/build number and JAR hash are still unknown; this is source compatibility, not binary verification.",
                            "A supported network protocol is not a working resource-pack conversion or visual acceptance.",
                            "Device/graphics details were not provided; they are not needed to continue this offline geometry stage, but remain part of later client acceptance."]}


if __name__ == "__main__":
    print(encode(verify_target()).decode(), end="")
