from __future__ import annotations

from contextlib import contextmanager, redirect_stdout
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import threading
import unittest
from unittest.mock import patch
import warnings
import zipfile

from PIL import Image
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_itemsadder as check
import package_server_files as packaging


def png_bytes(width=16, height=16):
    output = io.BytesIO()
    Image.new("RGBA", (width, height), (50, 100, 150, 255)).save(output, format="PNG")
    return output.getvalue()


def pack_entries():
    return {
        "pack.mcmeta": json.dumps({"pack": {"pack_format": 15, "description": "test"}}).encode(),
        "assets/test/models/item/example.json": json.dumps({
            "parent": "minecraft:item/generated", "textures": {"layer0": "test:item/example"}
        }).encode(),
        "assets/test/textures/item/example.png": png_bytes(),
    }


def zip_bytes(entries):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return output.getvalue()


@contextmanager
def http_fixture(body, redirect=False):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append((self.command, self.path))
            if redirect and self.path == "/redirect":
                self.send_response(302)
                self.send_header("Location", "/pack")
                self.end_headers()
                return
            self.send_response(200)
            # Intentionally lie about the MIME type: actual bytes must be checked.
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


class SchemaTests(unittest.TestCase):
    def test_yaml_duplicate_keys_are_not_silently_overwritten(self):
        with self.assertRaisesRegex(ValueError, "duplicate YAML key"):
            check.load_yaml("resource:\n  model_id: 1\n  model_id: 2\n")

    def test_json_duplicate_keys_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            check.load_json('{"textures": {}, "textures": {}}')

    def test_non_finite_json_is_rejected(self):
        with self.assertRaises(ValueError):
            check.load_json('{"value": NaN}')

    def test_resource_location_rejects_reported_suffix(self):
        with self.assertRaises(ValueError):
            check.resource_location("paladin:paladin_model/holy_wings_clean_5#_MzK2MjSzsDC2NDEzswQA")

    def test_resource_location_rejects_traversal_and_caps(self):
        for value in ("test:../secret", "test:foo//bar", "Test:model", "test:Sacred Slice/model"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                check.resource_location(value)

    def test_armor_material_is_inferred_without_false_collision(self):
        expected = {"head": "LEATHER_HELMET", "chest": "LEATHER_CHESTPLATE",
                    "legs": "LEATHER_LEGGINGS", "feet": "LEATHER_BOOTS"}
        for slot, material in expected.items():
            self.assertEqual(check.material_for({"resource": {"model_id": 2007},
                             "specific_properties": {"armor": {"slot": slot}}}), material)

    def test_resource_typo_is_not_a_valid_material(self):
        self.assertIsNone(check.material_for({"resourcr": {"material": "PAPER"}}))

    def test_animation_frames_are_not_stitched_as_one_tall_sprite(self):
        self.assertEqual(check.animation_size(128, 128 * 5, {"animation": {"frametime": 2}}), (128, 128))

    def test_animation_one_dimension_rule(self):
        self.assertEqual(check.animation_size(64, 128, {"animation": {"width": 32}}), (32, 128))
        self.assertEqual(check.animation_size(64, 128, {"animation": {"height": 32}}), (64, 32))

    def test_invalid_animation_frames(self):
        for animation in ({"frametime": 1.5}, {"frametime": 0}, {"frames": [2]},
                          {"width": 0}, {"height": 3}, {"frames": [{"index": 0, "time": -1}]}):
            with self.subTest(animation=animation), self.assertRaises(ValueError):
                check.animation_size(16, 32, {"animation": animation})


class ZipTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "pack.zip"

    def tearDown(self):
        self.temp.cleanup()

    def validate(self, entries):
        self.path.write_bytes(zip_bytes(entries))
        return check.check_zip(self.path)

    def codes(self, report):
        return {error["code"] for error in report.errors}

    def test_valid_pack_passes_but_never_claims_client_test(self):
        report = self.validate(pack_entries())
        self.assertEqual(report.errors, [])
        self.assertFalse(report.as_dict()["minecraft_client_tested"])
        self.assertEqual(report.stats["sha1"], hashlib.sha1(self.path.read_bytes()).hexdigest())

    def test_wrong_minecraft_format(self):
        entries = pack_entries()
        entries["pack.mcmeta"] = b'{"pack":{"pack_format":34,"description":"wrong version"}}'
        self.assertIn("pack_format", self.codes(self.validate(entries)))

    def test_format_must_be_an_integer(self):
        entries = pack_entries()
        entries["pack.mcmeta"] = b'{"pack":{"pack_format":15.0,"description":"not int"}}'
        self.assertIn("pack_format", self.codes(self.validate(entries)))

    def test_invalid_metadata_schema_does_not_crash(self):
        entries = pack_entries()
        entries["pack.mcmeta"] = b'{"pack":[]}'
        self.assertIn("pack_metadata", self.codes(self.validate(entries)))

    def test_server_files_archive_is_not_a_client_pack(self):
        entries = {"ItemsAdder/" + name: data for name, data in pack_entries().items()}
        self.assertIn("zip_root", self.codes(self.validate(entries)))

    def test_html_download_is_not_a_pack(self):
        self.path.write_bytes(b"<!DOCTYPE html><title>Preview instead of file</title>")
        self.assertIn("invalid_zip", self.codes(check.check_zip(self.path)))

    def test_unsafe_zip_path(self):
        entries = pack_entries()
        entries["../outside.txt"] = b"unsafe"
        self.assertIn("unsafe_zip_path", self.codes(self.validate(entries)))

    def test_duplicate_entries(self):
        self.path.write_bytes(zip_bytes(pack_entries()))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(self.path, "a") as archive:
                archive.writestr("pack.mcmeta", pack_entries()["pack.mcmeta"])
        self.assertIn("duplicate_zip_entries", self.codes(check.check_zip(self.path)))

    def test_invalid_asset_filename(self):
        entries = pack_entries()
        entries["assets/test/textures/impact_5 _e.png"] = png_bytes()
        self.assertIn("invalid_asset_path", self.codes(self.validate(entries)))

    def test_corrupted_png(self):
        entries = pack_entries()
        entries["assets/test/textures/item/example.png"] = b"not a PNG"
        self.assertIn("invalid_texture", self.codes(self.validate(entries)))

    def test_animation_metadata_schema(self):
        entries = pack_entries()
        entries["assets/test/textures/item/example.png.mcmeta"] = b"[]"
        self.assertIn("invalid_texture", self.codes(self.validate(entries)))

    def test_crc_corruption_is_detected(self):
        self.path.write_bytes(zip_bytes(pack_entries()))
        with zipfile.ZipFile(self.path) as archive:
            entry = archive.getinfo("assets/test/textures/item/example.png")
            data_start = entry.header_offset + 30 + len(entry.filename.encode()) + len(entry.extra)
        data = bytearray(self.path.read_bytes())
        data[data_start + 10] ^= 1
        self.path.write_bytes(data)
        self.assertIn("invalid_zip", self.codes(check.check_zip(self.path)))

    def test_missing_artwork_is_visible_as_warning_not_silently_faked(self):
        entries = pack_entries()
        entries.pop("assets/test/textures/item/example.png")
        report = self.validate(entries)
        self.assertTrue(any(warning["code"] == "missing_model_dependency" for warning in report.warnings))

    def test_download_size_limit_is_enforced(self):
        self.path.write_bytes(zip_bytes(pack_entries()))
        with patch.object(check, "MAX_DOWNLOAD", 16):
            self.assertIn("pack_too_large", self.codes(check.check_zip(self.path)))


class HostingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_get_and_redirect_download_the_actual_zip(self):
        with http_fixture(zip_bytes(pack_entries()), redirect=True) as (url, requests):
            path = check.download_pack(url + "/redirect", self.root / "hosted.zip")
            self.assertEqual(check.check_zip(path).errors, [])
        self.assertEqual(requests, [("GET", "/redirect"), ("GET", "/pack")])

    def test_html_with_zip_mime_is_rejected(self):
        with http_fixture(b"<html>download preview</html>") as (url, _):
            path = check.download_pack(url, self.root / "hosted.zip")
            self.assertTrue(check.check_zip(path).errors)

    def test_existing_download_is_never_overwritten(self):
        path = self.root / "keep.zip"
        path.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            check.download_pack("https://example.invalid/pack", path)
        self.assertEqual(path.read_bytes(), b"keep")

    def test_non_http_download_is_rejected(self):
        with self.assertRaises(ValueError):
            check.download_pack("file:///etc/passwd", self.root / "nope")

    def test_oversized_download_is_removed(self):
        target = self.root / "huge.zip"
        with http_fixture(b"0123456789") as (url, _), patch.object(check, "MAX_DOWNLOAD", 5):
            with self.assertRaises(ValueError):
                check.download_pack(url, target)
        self.assertFalse(target.exists())

    def test_stale_hosted_pack_fails_hash_comparison(self):
        expected = self.root / "expected.zip"
        expected.write_bytes(b"new generated pack")
        report_path = self.root / "report.json"
        with http_fixture(zip_bytes(pack_entries())) as (url, _), redirect_stdout(io.StringIO()):
            code = check.main(["url", url, "--download", str(self.root / "hosted.zip"),
                               "--expected", str(expected), "--report", str(report_path)])
        self.assertEqual(code, 1)
        report = json.loads(report_path.read_text())
        self.assertTrue(any(error["code"] == "hosted_pack_mismatch" for error in report["errors"]))
        self.assertFalse(report["minecraft_client_tested"])


class PackagingTests(unittest.TestCase):
    def test_server_bundle_is_deterministic_and_preserves_runtime_exclusion(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "ItemsAdder"
            resources = source / "contents/test/resourcepack"
            resources.mkdir(parents=True)
            for name, data in pack_entries().items():
                path = resources / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            (source / "config.yml").write_text(yaml.safe_dump({"resource-pack": {
                "zip": {"protect-file-from-unzip": {"protection_1": False, "protection_2": False}},
                "hosting": {"no-host": {"enabled": True}}
            }}))
            (source / "storage").mkdir()
            (source / "storage/players.nbt").write_bytes(b"do not ship old player data")
            (source / "output").mkdir()
            (source / "output/generated.zip").write_bytes(b"do not ship stale output")
            (root / "README.md").write_text("Server files, not a client resource pack.")
            (root / "requirements-dev.txt").write_text("")
            first = root / "one.zip"
            second = root / "two.zip"
            count, checksum = packaging.package(root, first)
            second_count, second_checksum = packaging.package(root, second)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            self.assertEqual((count, checksum), (second_count, second_checksum))
            with zipfile.ZipFile(first) as archive:
                names = archive.namelist()
                self.assertIn("ItemsAdder/config.yml", names)
                self.assertFalse(any(name.startswith(("ItemsAdder/storage/", "ItemsAdder/output/")) for name in names))
                self.assertNotIn("pack.mcmeta", names)
                self.assertIsNone(archive.testzip())


class RepairedSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = ROOT / "ItemsAdder"
        cls.report = check.check_source(cls.root)
        cls.items = {}
        for path in (cls.root / "contents").rglob("*.yml"):
            document = check.load_yaml(path.read_text()) or {}
            namespace = document.get("info", {}).get("namespace")
            for name, value in document.get("items", {}).items():
                cls.items[f"{namespace}:{name}"] = value
        cls.migrations = json.loads((ROOT / "reports/model-id-migrations.json").read_text())

    def test_source_has_no_hard_validation_errors(self):
        self.assertEqual(self.report.errors, [])
        self.assertEqual(self.report.stats["unique_items"], 1055)

    def test_missing_artwork_and_runtime_limits_are_disclosed(self):
        codes = {warning["code"] for warning in self.report.warnings}
        self.assertIn("missing_item_model", codes)
        self.assertIn("external_host_not_verified", codes)
        self.assertIn("shader_runtime_test", codes)
        self.assertFalse(self.report.as_dict()["minecraft_client_tested"])

    def test_broken_resource_key_restored(self):
        resource = self.items["surthar:hellrider_slash_5"]["resource"]
        self.assertEqual(resource["material"], "PAPER")
        self.assertEqual(resource["model_id"], 28611)

    def test_paladin_model_path_points_to_existing_file(self):
        resource = self.items["paladin:holy_wings_clean_5"]["resource"]
        self.assertEqual(resource["model_path"], "paladin_model/holy_wings_clean_5")
        self.assertTrue((self.root / "contents/paladin/resourcepack/assets/paladin/models/paladin_model/holy_wings_clean_5.json").is_file())

    def test_all_44_migrations_have_unique_free_ids(self):
        self.assertEqual(len(self.migrations), 44)
        self.assertEqual(len({entry["new_model_id"] for entry in self.migrations}), 44)
        original = ROOT / "archive-2026-12-03T153809Z.tar.gz"
        with tarfile.open(original) as archive:
            cache = yaml.safe_load(archive.extractfile("ItemsAdder/storage/items_ids_cache.yml").read())
            for entry in self.migrations:
                document = yaml.safe_load(archive.extractfile("ItemsAdder/" + entry["file"]).read())
                item_name = entry["item"].split(":", 1)[1]
                self.assertEqual(document["items"][item_name]["resource"]["model_id"], entry["old_model_id"])
                self.assertNotIn(entry["new_model_id"], cache["PAPER"].values())
                self.assertEqual(self.items[entry["item"]]["resource"]["model_id"], entry["new_model_id"])

    def test_non_conflicting_explicit_ids_are_preserved(self):
        remapped = {entry["item"] for entry in self.migrations}
        with tarfile.open(ROOT / "archive-2026-12-03T153809Z.tar.gz") as archive:
            for member in archive.getmembers():
                if not member.name.startswith("ItemsAdder/contents/") or not member.name.endswith(".yml"):
                    continue
                document = yaml.safe_load(archive.extractfile(member).read()) or {}
                namespace = document.get("info", {}).get("namespace")
                for key, item in document.get("items", {}).items():
                    name = f"{namespace}:{key}"
                    resource = item.get("resource", {})
                    if "model_id" in resource and name not in remapped:
                        self.assertEqual(self.items[name]["resource"]["model_id"], resource["model_id"], name)

    def test_old_cache_owners_are_untouched(self):
        self.assertEqual(self.items["reaper:blood_cut_1"]["resource"]["model_id"], 2873)
        self.assertEqual(self.items["doombringer_axe:doombringer_axe_blaze_leap_1"]["resource"]["model_id"], 1)
        self.assertEqual(self.items["wrath:wrath_of_satan_1"]["resource"]["model_id"], 2223)

    def test_runtime_player_and_world_data_not_shipped(self):
        self.assertFalse((self.root / "storage").exists())
        self.assertFalse((self.root / "output").exists())

    def test_nested_dragon_texture_restored(self):
        texture = self.root / "contents/dragon_warrior/resourcepack/assets/dragon_warrior/textures/dragon_warrior_texture/dragon_dash_pierce1_2.png"
        self.assertTrue(texture.is_file())
        self.assertFalse((texture.parent / "dragon_warrior_texture").exists())

    def test_duplicate_mage_config_removed_but_active_copy_retained(self):
        mage = self.root / "contents/mage"
        self.assertFalse((mage / "config").exists())
        self.assertFalse((mage / "resourcepacks").exists())
        self.assertTrue((mage / "configs/mage/mage.yml").is_file())
        self.assertTrue((mage / "resourcepack/assets/mage").is_dir())


if __name__ == "__main__":
    unittest.main()
