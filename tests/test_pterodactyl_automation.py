from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta
import io
import json
import os
from pathlib import Path
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import uuid
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import pterodactyl_client as client
import pterodactyl_pack as automation
import private_pack_artifact as crypto

# All values and HTTP responses below are synthetic. No real panel is contacted.
ENV = {
    "PTERODACTYL_PANEL_URL": "https://panel.example.test",
    "PTERODACTYL_CLIENT_API_KEY": "ptlc_UnitTestOnlyNotARealCredential",
    "PTERODACTYL_SERVER_ID": "a1b2c3d4",
    "PTERODACTYL_NODE_ORIGINS": '["https://node.example.test:8443"]',
}
SIGNED_URL = "https://node.example.test:8443/download/file?token=unit-test-only-signed-token"
TEXT_SHADER = "assets/minecraft/shaders/core/rendertype_text.fsh"


def zip_payload(*, shared_import=False):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("pack.mcmeta", '{"pack":{"pack_format":15,"description":"synthetic test"}}')
        archive.writestr(TEXT_SHADER, "#version 150\n// legacy test shader")
        archive.writestr("assets/test/models/item/example.json", '{"parent":"minecraft:item/generated"}')
        if shared_import:
            archive.writestr("assets/minecraft/shaders/include/fog.glsl", "// requires manual review")
    return output.getvalue()


def listing(data):
    return {"data": [{"object": "file_object", "attributes": {
        "name": "generated.zip", "is_file": True, "is_symlink": False,
        "size": len(data), "modified_at": "2026-12-03T17:00:00Z",
    }}]}


class Response(io.BytesIO):
    def __init__(self, data, headers=None):
        super().__init__(data)
        self.headers = {} if headers is None else headers


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def open(self, url, headers):
        self.calls.append((url, headers))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def transport_for(data, *, first=None, last=None, signed_url=SIGNED_URL, headers=None):
    return FakeTransport([
        Response(json.dumps(listing(data) if first is None else first).encode()),
        Response(json.dumps({"object": "signed_url", "attributes": {"url": signed_url}}).encode()),
        Response(data, {"Content-Length": str(len(data))} if headers is None else headers),
        Response(json.dumps(listing(data) if last is None else last).encode()),
    ])


class PanelConfigTests(unittest.TestCase):
    def test_minimal_configuration_and_full_server_uuid(self):
        config = client.PanelConfig.from_environ(ENV)
        self.assertEqual(config.pack_path, client.DEFAULT_PACK_PATH)
        self.assertEqual(config.node_origins, ("https://node.example.test:8443",))
        config = client.PanelConfig.from_environ(dict(ENV, PTERODACTYL_SERVER_ID=str(uuid.uuid4())))
        self.assertEqual(len(config.server_id), 36)

    def test_missing_secrets_are_names_only(self):
        with self.assertRaises(client.PanelError) as raised:
            client.PanelConfig.from_environ({})
        self.assertIn("PTERODACTYL_CLIENT_API_KEY", str(raised.exception))
        self.assertNotIn(ENV["PTERODACTYL_CLIENT_API_KEY"], str(raised.exception))

    def test_admin_keys_and_bad_server_identifiers_are_rejected(self):
        for change in ({"PTERODACTYL_CLIENT_API_KEY": "ptla_DoNotUseAnAdminKey"},
                       {"PTERODACTYL_CLIENT_API_KEY": "ptlc_bad\nheader"},
                       {"PTERODACTYL_CLIENT_API_KEY": "ptlc_bad\x00header"},
                       {"PTERODACTYL_SERVER_ID": "id/../../secrets"},
                       {"PTERODACTYL_SERVER_ID": "https://panel.example.test/server/a1b2c3d4"}):
            with self.subTest(change=list(change)), self.assertRaises(client.PanelError):
                client.PanelConfig.from_environ(dict(ENV, **change))

    def test_https_origins_must_not_embed_credentials_or_paths(self):
        for value in ("http://panel.example.test", "https://user:password@panel.example.test",
                      "https://panel.example.test/api", "https://panel.example.test/?secret=do-not-log",
                      "https://panel.example.test/#fragment", "https://127.0.0.1", "https://169.254.169.254",
                      "https://[::1]", "https://panel.example.test:99999", "https://panel.example.test\n"):
            with self.subTest(value=value), self.assertRaises(client.PanelError) as raised:
                client.PanelConfig.from_environ(dict(ENV, PTERODACTYL_PANEL_URL=value))
            self.assertNotIn("do-not-log", str(raised.exception))

    def test_explicit_node_allowlist_is_required(self):
        for value in ("[]", '"https://node.example.test"', "not-json", '["http://node.example.test"]'):
            with self.subTest(value=value), self.assertRaises(client.PanelError):
                client.PanelConfig.from_environ(dict(ENV, PTERODACTYL_NODE_ORIGINS=value))

    def test_custom_path_cannot_read_arbitrary_server_files(self):
        for value in ("/.env", "/plugins/ItemsAdder/../secret/generated.zip",
                      "/plugins/ItemsAdder/output/server.properties", "/plugins/ItemsAdder//generated.zip",
                      "/plugins/OtherPlugin/output/generated.zip"):
            with self.subTest(value=value), self.assertRaises(client.PanelError):
                client.PanelConfig.from_environ(dict(ENV, PTERODACTYL_PACK_PATH=value))
        configured = client.PanelConfig.from_environ(dict(ENV, PTERODACTYL_PACK_PATH="/plugins/ItemsAdder/new-output/generated.zip"))
        self.assertIn("new-output", configured.pack_path)


class PanelDownloadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.destination = Path(self.temp.name) / "generated.zip"
        self.config = client.PanelConfig.from_environ(ENV)

    def tearDown(self):
        self.temp.cleanup()

    def test_download_is_readonly_and_api_key_never_goes_to_wings(self):
        data = zip_payload()
        transport = transport_for(data)
        report = client.PanelClient(self.config, transport).download(self.destination)
        self.assertEqual(self.destination.read_bytes(), data)
        self.assertEqual(len(transport.calls), 4)
        for index in (0, 1, 3):
            url, headers = transport.calls[index]
            self.assertTrue(url.startswith(self.config.panel + "/api/client/servers/a1b2c3d4/files/"))
            self.assertEqual(headers["Authorization"], "Bearer " + self.config.api_key)
        url, headers = transport.calls[2]
        self.assertEqual(url, SIGNED_URL)
        self.assertNotIn("Authorization", headers)
        self.assertNotIn("Cookie", headers)
        self.assertFalse(report["server_files_modified"])
        self.assertFalse(report["hosting_updated"])
        for private in (SIGNED_URL, self.config.api_key, self.config.panel, self.config.server_id):
            self.assertNotIn(private, json.dumps(report))

    def test_unlisted_node_and_redirect_style_urls_are_rejected(self):
        for value in ("https://elsewhere.example.test/download/file?token=secret",
                      "http://node.example.test:8443/download/file?token=secret",
                      "https://node.example.test:8443/other?token=secret",
                      "https://user:password@node.example.test:8443/download/file?token=secret",
                      "https://node.example.test:8443/download/file?token=secret&next=other"):
            transport = transport_for(zip_payload(), signed_url=value)
            with self.subTest(value=value), self.assertRaises(client.PanelError) as raised:
                client.PanelClient(self.config, transport).download(self.destination)
            self.assertEqual(len(transport.calls), 2)
            self.assertNotIn("secret", str(raised.exception))
            self.assertFalse(self.destination.exists())

    def test_missing_symlink_nonfile_oversized_or_bad_metadata_rejected(self):
        data = zip_payload()
        changes = ({"is_symlink": True}, {"is_file": False}, {"size": client.MAX_ZIP + 1},
                   {"size": True}, {"modified_at": None}, {"name": "not-generated.zip"})
        for change in changes:
            first = listing(data)
            first["data"][0]["attributes"].update(change)
            transport = transport_for(data, first=first)
            with self.subTest(change=change), self.assertRaises(client.PanelError):
                client.PanelClient(self.config, transport).download(self.destination)
            self.assertEqual(len(transport.calls), 1)
        self.assertFalse(self.destination.exists())

    def test_duplicate_listing_entries_are_not_guessed(self):
        data = zip_payload()
        first = listing(data)
        first["data"] *= 2
        with self.assertRaises(client.PanelError):
            client.PanelClient(self.config, transport_for(data, first=first)).download(self.destination)
        self.assertFalse(self.destination.exists())

    def test_html_and_content_length_mismatch_leave_no_file(self):
        for data, headers in ((b"<html>not a pack</html>", {}),
                              (zip_payload(), {"Content-Length": "1"}),
                              (zip_payload(), {"Content-Encoding": "gzip"})):
            with self.subTest(headers=headers), self.assertRaises(client.PanelError):
                client.PanelClient(self.config, transport_for(data, headers=headers)).download(self.destination)
            self.assertFalse(self.destination.exists())

    def test_modified_during_download_is_rejected_and_removed(self):
        data = zip_payload()
        last = listing(data)
        last["data"][0]["attributes"]["modified_at"] = "2026-12-03T17:01:00Z"
        with self.assertRaisesRegex(client.PanelError, "changed during download"):
            client.PanelClient(self.config, transport_for(data, last=last)).download(self.destination)
        self.assertFalse(self.destination.exists())

    def test_incomplete_and_oversized_body_are_removed(self):
        data = zip_payload()
        for body in (data[:-4], data + b"extra"):
            transport = transport_for(data)
            transport.responses[2] = Response(body)
            with self.subTest(length=len(body)), self.assertRaises(client.PanelError):
                client.PanelClient(self.config, transport).download(self.destination)
            self.assertFalse(self.destination.exists())

    def test_existing_destination_is_never_overwritten(self):
        self.destination.write_bytes(b"original")
        transport = transport_for(zip_payload())
        with self.assertRaises(client.PanelError):
            client.PanelClient(self.config, transport).download(self.destination)
        self.assertEqual(self.destination.read_bytes(), b"original")
        self.assertEqual(transport.calls, [])

    def test_non_readonly_operation_is_not_implemented(self):
        transport = FakeTransport([])
        with self.assertRaises(client.PanelError):
            client.PanelClient(self.config, transport).api("write", {"file": "anything"})
        self.assertEqual(transport.calls, [])

    def test_invalid_and_oversized_json_does_not_echo_response_body(self):
        for body in (b"<html>private-response-body</html>", b"[]", b"x" * 100):
            transport = FakeTransport([Response(body)])
            with patch.object(client, "MAX_JSON", 64), self.assertRaises(client.PanelError) as raised:
                client.PanelClient(self.config, transport).snapshot()
            self.assertNotIn("private-response-body", str(raised.exception))

    def test_transport_sanitizes_http_errors_and_disables_redirects(self):
        transport = client.Transport()
        public_dns = [(2, 1, 6, "", ("93.184.216.34", 443))]
        private_url = "https://panel.example.test/path?token=private-link"
        failure = urllib.error.HTTPError(private_url, 403, "private-response-body", {}, None)
        with patch.object(client.socket, "getaddrinfo", return_value=public_dns), patch.object(transport.opener, "open", side_effect=failure), self.assertRaises(client.PanelError) as raised:
            transport.open(private_url, {"Authorization": "Bearer private-key"})
        self.assertIn("403", str(raised.exception))
        self.assertNotIn("private", str(raised.exception))
        self.assertIsNone(client.NoRedirect().redirect_request(None, None, 302, "", {}, "https://elsewhere.example.test"))
        self.assertTrue(any(isinstance(handler, client.NoRedirect) for handler in transport.opener.handlers))

    def test_transport_rejects_private_dns_before_any_request(self):
        transport = client.Transport()
        private_dns = [(2, 1, 6, "", ("127.0.0.1", 443))]
        with patch.object(client.socket, "getaddrinfo", return_value=private_dns), patch.object(transport.opener, "open") as opened, self.assertRaises(client.PanelError):
            transport.open("https://panel.example.test/path", {})
        opened.assert_not_called()


class EncryptedArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keys = tempfile.TemporaryDirectory()
        cls.key = Path(cls.keys.name) / "first.pem"
        cls.other_key = Path(cls.keys.name) / "second.pem"
        cls.public = crypto.generate_recipient(cls.key)
        crypto.generate_recipient(cls.other_key)

    @classmethod
    def tearDownClass(cls):
        cls.keys.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        self.source = self.folder / "bundle.zip"
        self.encrypted = self.folder / "result.enc"
        self.output = self.folder / "decrypted.zip"
        self.identifier = uuid.uuid4().hex
        self.source.write_bytes(zip_payload() + b"confidential-pack-sentinel")

    def tearDown(self):
        self.temp.cleanup()

    def seal(self):
        return crypto.seal(self.source, self.encrypted, self.public, self.identifier)

    def test_authenticated_round_trip_and_no_plaintext_artifact(self):
        self.seal()
        self.assertNotIn(b"confidential-pack-sentinel", self.encrypted.read_bytes())
        crypto.unseal(self.encrypted, self.output, self.key, self.identifier)
        self.assertEqual(self.output.read_bytes(), self.source.read_bytes())
        self.assertEqual(stat.S_IMODE(self.key.stat().st_mode), 0o600)

    def test_each_encryption_is_randomized(self):
        self.seal()
        other = self.folder / "other.enc"
        crypto.seal(self.source, other, self.public, self.identifier)
        self.assertNotEqual(self.encrypted.read_bytes(), other.read_bytes())

    def test_wrong_key_and_wrong_request_never_publish_plaintext(self):
        self.seal()
        for key, identifier in ((self.other_key, self.identifier), (self.key, uuid.uuid4().hex)):
            with self.subTest(identifier=identifier), self.assertRaises(ValueError):
                crypto.unseal(self.encrypted, self.output, key, identifier)
            self.assertFalse(self.output.exists())

    def test_ciphertext_and_tag_tampering_are_detected(self):
        self.seal()
        original = self.encrypted.read_bytes()
        for position in (-1, -20):
            data = bytearray(original)
            data[position] ^= 1
            self.encrypted.write_bytes(data)
            with self.subTest(position=position), self.assertRaises(ValueError):
                crypto.unseal(self.encrypted, self.output, self.key, self.identifier)
            self.assertFalse(self.output.exists())
            self.assertFalse(list(self.folder.glob(".pack-unseal-*")))

    def test_truncated_and_unbounded_headers_fail(self):
        for data in (b"not encrypted", crypto.MAGIC + b"\x00", crypto.MAGIC + struct.pack(">I", crypto.MAX_HEADER + 1)):
            self.encrypted.write_bytes(data)
            with self.subTest(length=len(data)), self.assertRaises(ValueError):
                crypto.unseal(self.encrypted, self.output, self.key, self.identifier)
            self.assertFalse(self.output.exists())

    def test_payload_size_limits(self):
        with patch.object(crypto, "MAX_BUNDLE", 1), self.assertRaises(ValueError):
            self.seal()
        self.assertFalse(self.encrypted.exists())

    def test_existing_files_and_private_keys_are_not_overwritten(self):
        before = self.key.read_bytes()
        with self.assertRaises(FileExistsError):
            crypto.generate_recipient(self.key)
        self.assertEqual(self.key.read_bytes(), before)
        self.encrypted.write_bytes(b"existing")
        with self.assertRaises(ValueError):
            self.seal()
        self.assertEqual(self.encrypted.read_bytes(), b"existing")

    def test_recipient_rejects_private_or_small_keys(self):
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        small = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        small_pem = small.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        for pem in (self.key.read_text(), small_pem, "not a key"):
            with self.subTest(length=len(pem)), self.assertRaises(ValueError):
                crypto.recipient(pem)


class RecoveryAndWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        self.request_path = self.folder / "requests/request.json"
        self.request, self.key = automation.prepare_request(self.request_path, self.folder / "keys")
        self.work = self.folder / "work"
        self.envelope = self.folder / "result.enc"
        self.config = client.PanelConfig.from_environ(ENV)

    def tearDown(self):
        self.temp.cleanup()

    def decrypt(self):
        output = self.folder / "bundle.zip"
        crypto.unseal(self.envelope, output, self.key, self.request["request_id"])
        return zipfile.ZipFile(output)

    def test_request_contains_public_key_only_and_has_short_lifetime(self):
        request = automation.read_request(self.request_path)
        self.assertIn("BEGIN PUBLIC KEY", request["recipient_public_key"])
        self.assertNotIn("PRIVATE KEY", self.request_path.read_text())
        for hours in (-1, 25):
            now = datetime.fromisoformat(request["created_at"]) + timedelta(hours=hours)
            with self.subTest(hours=hours), self.assertRaises(ValueError):
                automation.read_request(self.request_path, now=now)

    def test_request_cannot_supply_paths_hosts_secrets_or_write_operations(self):
        for change in ({"pack_path": "/server.properties"}, {"api_key": "do-not-commit"},
                       {"operation": "deploy"}, {"enabled": "true"}, {"request_id": "bad"}):
            self.request_path.write_text(json.dumps(dict(self.request, **change)))
            with self.subTest(change=list(change)), self.assertRaises(ValueError):
                automation.read_request(self.request_path)

    def test_disabled_request_never_accesses_panel(self):
        self.request_path.write_text(json.dumps({"enabled": False, "operation": automation.OPERATION,
                                                "request_id": None, "created_at": None,
                                                "recipient_public_key": None}))
        disabled = automation.read_request(self.request_path)
        self.assertFalse(disabled["enabled"])
        with self.assertRaises(ValueError):
            automation.recover(disabled, self.work, self.envelope, self.config)
        self.assertFalse(self.work.exists())

    def test_key_directory_cannot_be_committed_source(self):
        with self.assertRaises(ValueError):
            automation.prepare_request(self.request_path, ROOT / "tools/private-keys")
        result = subprocess.run(["git", "check-ignore", ".local/pterodactyl-keys/example/private-key.pem"],
                                cwd=ROOT, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0)

    def test_full_readonly_mock_workflow_keeps_original_and_patches_copy(self):
        data = zip_payload()
        panel = client.PanelClient(self.config, transport_for(data))
        report = automation.recover(self.request, self.work, self.envelope, self.config, client=panel)
        self.assertEqual(report["status"], "hotfix_created")
        self.assertFalse(report["server_files_modified"])
        self.assertFalse(report["minecraft_client_tested"])
        with self.decrypt() as archive:
            self.assertEqual(archive.read("generated.zip"), data)
            self.assertEqual(set(archive.namelist()), set(automation.BUNDLE_FILES))
            with zipfile.ZipFile(io.BytesIO(archive.read("generated-shader-hotfix.zip"))) as patched:
                self.assertNotIn(TEXT_SHADER, patched.namelist())
                self.assertIsNone(patched.testzip())

    def test_rejected_hotfix_preserves_encrypted_input_for_manual_review(self):
        data = zip_payload(shared_import=True)
        panel = client.PanelClient(self.config, transport_for(data))
        report = automation.recover(self.request, self.work, self.envelope, self.config, client=panel)
        self.assertEqual(report["status"], "hotfix_rejected")
        with self.decrypt() as archive:
            self.assertIn("generated.zip", archive.namelist())
            self.assertNotIn("generated-shader-hotfix.zip", archive.namelist())
            self.assertIn("manual review", json.loads(archive.read("run-report.json"))["detail"])

    def test_network_error_diagnostics_do_not_record_signed_url_or_secret(self):
        panel = unittest.mock.Mock()
        panel.download.side_effect = RuntimeError(SIGNED_URL + ENV["PTERODACTYL_CLIENT_API_KEY"])
        report = automation.recover(self.request, self.work, self.envelope, self.config, client=panel)
        self.assertEqual(report["status"], "download_failed")
        with self.decrypt() as archive:
            self.assertEqual(archive.namelist(), ["run-report.json"])
            document = archive.read("run-report.json").decode()
            self.assertNotIn(SIGNED_URL, document)
            self.assertNotIn(ENV["PTERODACTYL_CLIENT_API_KEY"], document)

    def test_existing_recovery_outputs_are_not_overwritten(self):
        self.work.mkdir()
        sentinel = self.work / "keep"
        sentinel.write_bytes(b"original")
        with self.assertRaises(ValueError):
            automation.recover(self.request, self.work, self.envelope, self.config)
        self.assertEqual(sentinel.read_bytes(), b"original")

    def test_cli_returns_failure_without_logging_secret_values(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, {}, clear=True), redirect_stdout(stdout), redirect_stderr(stderr):
            result = automation.main(["run", "--request-file", str(self.request_path),
                                      "--work", str(self.work), "--envelope", str(self.envelope)])
        self.assertEqual(result, 1)
        self.assertIn("Secrets", stderr.getvalue())
        self.assertNotIn(ENV["PTERODACTYL_CLIENT_API_KEY"], stdout.getvalue() + stderr.getvalue())

    def test_workflow_is_branch_scoped_readonly_and_uploads_only_ciphertext(self):
        workflow = (ROOT / ".github/workflows/pterodactyl-pack.yml").read_text()
        self.assertIn("refs/heads/arena/e44025bc-perbaikan-ittems-adder", workflow)
        self.assertIn(".github/requests/pterodactyl-pack.json", workflow)
        self.assertNotIn("pull_request", workflow)
        self.assertNotIn("schedule:", workflow)
        self.assertNotIn("self-hosted", workflow)
        self.assertNotIn("contents: write", workflow)
        self.assertEqual(workflow.count("persist-credentials: false"), 2)
        self.assertIn("environment: pterodactyl-readonly", workflow)
        self.assertIn("path: build/pterodactyl-result.enc", workflow)
        self.assertNotIn("path: build/pterodactyl-private", workflow)
        self.assertIn("retention-days: 1", workflow)
        self.assertIn("--require-hashes", workflow)
        for line in workflow.splitlines():
            if "uses:" in line:
                self.assertRegex(line, r"@[a-f0-9]{40}(?:\s|$)")


if __name__ == "__main__":
    unittest.main()
