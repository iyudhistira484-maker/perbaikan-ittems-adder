#!/usr/bin/env python3
"""Encrypt Actions artifacts to a per-request public key, never a shared secret.

RSA-OAEP/SHA-256 wraps a fresh AES-256 key; streaming AES-GCM authenticates the
header and payload. Private keys are generated locally, never committed or sent
to Actions. Decryption writes a bundle ZIP, not extracted server-controlled paths.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import tempfile

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from hotfix_client_shaders import publish_new, unique_json

MAGIC = b"IAPACK01\n"
MAX_HEADER = 8192
MAX_BUNDLE = 600 * 1024 * 1024
CHUNK = 1024 * 1024
HEADER_FIELDS = {"version", "request_id", "recipient_sha256", "wrapped_key", "nonce"}


def recipient(pem):
    if not isinstance(pem, str) or len(pem) > 8192:
        raise ValueError("Invalid recipient public key")
    try:
        key = serialization.load_pem_public_key(pem.encode("ascii"))
    except (ValueError, UnicodeError):
        raise ValueError("Expected a PEM public key, never a private key") from None
    if not isinstance(key, rsa.RSAPublicKey) or not 3072 <= key.key_size <= 4096:
        raise ValueError("Recipient must use a 3072-4096 bit RSA public key")
    der = key.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return key, hashlib.sha256(der).hexdigest()


def generate_recipient(private_path):
    private_path = Path(private_path)
    private_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    data = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                             serialization.NoEncryption())
    descriptor = os.open(private_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as output:
        output.write(data)
    return key.public_key().public_bytes(serialization.Encoding.PEM,
                                         serialization.PublicFormat.SubjectPublicKeyInfo).decode("ascii")


def oaep():
    return padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


def new_destination(source, output):
    source, output = Path(source), Path(output)
    if source.resolve() == output.resolve() or output.exists() or output.is_symlink():
        raise ValueError("Choose a new output path; no input or existing output is overwritten")
    output.parent.mkdir(parents=True, exist_ok=True)
    return source, output


def seal(source, output, public_pem, request_id):
    source, output = new_destination(source, output)
    if not re.fullmatch(r"[a-f0-9]{32}", request_id):
        raise ValueError("Invalid request identifier")
    if not source.is_file() or source.stat().st_size > MAX_BUNDLE:
        raise ValueError("Artifact bundle exceeds the safety limit or is not a file")
    public_key, fingerprint = recipient(public_pem)
    aes_key, nonce = os.urandom(32), os.urandom(12)
    header = {"version": 1, "request_id": request_id, "recipient_sha256": fingerprint,
              "wrapped_key": base64.b64encode(public_key.encrypt(aes_key, oaep())).decode("ascii"),
              "nonce": base64.b64encode(nonce).decode("ascii")}
    encoded = json.dumps(header, sort_keys=True, separators=(",", ":")).encode("ascii")
    aad = MAGIC + struct.pack(">I", len(encoded)) + encoded
    encryptor = Cipher(algorithms.AES(aes_key), modes.GCM(nonce)).encryptor()
    encryptor.authenticate_additional_data(aad)
    with tempfile.TemporaryDirectory(prefix=".pack-seal-", dir=output.parent) as temporary:
        staged = Path(temporary) / "encrypted"
        with source.open("rb") as reader, staged.open("xb") as writer:
            writer.write(aad)
            total = 0
            while data := reader.read(CHUNK):
                total += len(data)
                if total > MAX_BUNDLE:
                    raise ValueError("Artifact bundle grew beyond the safety limit")
                writer.write(encryptor.update(data))
            writer.write(encryptor.finalize())
            writer.write(encryptor.tag)
        publish_new(staged, output)
    return {"request_id": request_id, "recipient_sha256": fingerprint}


def unseal(source, output, private_path, expected_request_id):
    source, output = new_destination(source, output)
    if not re.fullmatch(r"[a-f0-9]{32}", expected_request_id):
        raise ValueError("Expected request identifier is required")
    if not source.is_file() or source.stat().st_size > MAX_BUNDLE + MAX_HEADER + 64:
        raise ValueError("Encrypted artifact exceeds the safety limit or is not a file")
    private_path = Path(private_path)
    if private_path.stat().st_size > 16384:
        raise ValueError("Invalid private key file")
    private_key = serialization.load_pem_private_key(private_path.read_bytes(), password=None)
    if not isinstance(private_key, rsa.RSAPrivateKey) or not 3072 <= private_key.key_size <= 4096:
        raise ValueError("Invalid private key type/size")
    pem = private_key.public_key().public_bytes(serialization.Encoding.PEM,
                                               serialization.PublicFormat.SubjectPublicKeyInfo).decode("ascii")
    _, fingerprint = recipient(pem)
    with source.open("rb") as reader:
        if reader.read(len(MAGIC)) != MAGIC:
            raise ValueError("Not a supported encrypted pack artifact")
        size_raw = reader.read(4)
        if len(size_raw) != 4:
            raise ValueError("Truncated artifact header")
        size = struct.unpack(">I", size_raw)[0]
        if not 0 < size <= MAX_HEADER:
            raise ValueError("Artifact header exceeds the safety limit")
        encoded = reader.read(size)
        try:
            header = json.loads(encoded, object_pairs_hook=unique_json)
            if (not isinstance(header, dict) or set(header) != HEADER_FIELDS
                    or type(header["version"]) is not int or header["version"] != 1
                    or header["request_id"] != expected_request_id
                    or header["recipient_sha256"] != fingerprint):
                raise ValueError()
            nonce = base64.b64decode(header["nonce"], validate=True)
            wrapped = base64.b64decode(header["wrapped_key"], validate=True)
            if len(nonce) != 12 or len(wrapped) != private_key.key_size // 8:
                raise ValueError()
            aes_key = private_key.decrypt(wrapped, oaep())
            if len(aes_key) != 32:
                raise ValueError()
        except (ValueError, KeyError, TypeError):
            raise ValueError("Artifact recipient/request/header verification failed") from None
        payload_start = reader.tell()
        payload_size = source.stat().st_size - payload_start - 16
        if not 0 <= payload_size <= MAX_BUNDLE:
            raise ValueError("Invalid artifact payload length")
        reader.seek(-16, os.SEEK_END)
        tag = reader.read(16)
        reader.seek(payload_start)
        decryptor = Cipher(algorithms.AES(aes_key), modes.GCM(nonce, tag)).decryptor()
        decryptor.authenticate_additional_data(MAGIC + size_raw + encoded)
        with tempfile.TemporaryDirectory(prefix=".pack-unseal-", dir=output.parent) as temporary:
            staged = Path(temporary) / "bundle.zip"
            with staged.open("xb") as writer:
                remaining = payload_size
                while remaining:
                    chunk = reader.read(min(CHUNK, remaining))
                    if not chunk:
                        raise ValueError("Truncated artifact payload")
                    remaining -= len(chunk)
                    writer.write(decryptor.update(chunk))
                try:
                    writer.write(decryptor.finalize())
                except InvalidTag:
                    raise ValueError("Artifact authentication failed; no plaintext output published") from None
            publish_new(staged, output)
    return {"request_id": expected_request_id, "recipient_sha256": fingerprint}
