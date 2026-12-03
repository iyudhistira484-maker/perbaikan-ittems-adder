from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import hotfix_client_shaders as hotfix

# A synthetic reproduction of the OLD interface, not the user's generated.zip.
OLD_FRAGMENT = b"""#version 150
#moj_import <fog.glsl>
uniform vec4 FogColor;
void main() { fragColor = linear_fog(vertexColor, vertexDistance, FogStart, FogEnd, FogColor); }
"""
TEXT = "assets/minecraft/shaders/core/rendertype_text"
LEASH = "assets/minecraft/shaders/core/rendertype_leash"
OTHER = "assets/minecraft/shaders/core/rendertype_entity_cutout.fsh"
MODEL = "assets/test/models/item/example.json"


def fixture():
    entries = {
        "pack.mcmeta": b'{ "pack": {"pack_format": 15, "description": "test"} }\n',
        MODEL: b'{"parent":"minecraft:item/generated","textures":{"layer0":"test:item/example"}}',
        "assets/test/font/default.json": b'{"providers":[]}',
        "assets/test/textures/item/example.png": b"fixture texture payload; unchanged, not render-tested",
        "README.txt": b"Unrelated file, retained exactly.\r\n",
        OTHER: b"// a different shader; not silently removed\n",
    }
    for stem in (TEXT, LEASH):
        entries[stem + ".fsh"] = OLD_FRAGMENT
        entries[stem + ".vsh"] = b"#version 150\n// legacy vertex interface\n"
        entries[stem + ".json"] = b'{"vertex":"old","fragment":"old"}'
    return entries


def make_zip(path, entries, *, compression=zipfile.ZIP_STORED):
    with zipfile.ZipFile(path, "w", compression=compression) as archive:
        archive.comment = b"preserve the archive comment"
        for name, data in entries.items():
            archive.writestr(name, data)


class ShaderHotfixTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.folder = Path(self.temporary.name)
        self.source = self.folder / "generated.zip"
        self.output = self.folder / "generated-shader-hotfix.zip"
        self.receipt = self.folder / "generated-shader-hotfix.zip.report.json"

    def tearDown(self):
        self.temporary.cleanup()

    def run_hotfix(self, entries=None):
        make_zip(self.source, fixture() if entries is None else entries)
        return hotfix.hotfix_pack(self.source, self.output)

    def assert_no_output(self):
        self.assertFalse(self.output.exists())
        self.assertFalse(self.receipt.exists())
        self.assertFalse(list(self.folder.glob(".shader-hotfix-*")))

    def test_only_the_six_exact_overrides_are_removed(self):
        entries = fixture()
        entries[TEXT + "_see_through.fsh"] = b"must not match by substring"
        entries["assets/another/shaders/core/rendertype_text.fsh"] = b"different namespace"
        report = self.run_hotfix(entries)
        self.assertEqual({item["path"] for item in report["removed"]}, hotfix.TARGETS)
        with zipfile.ZipFile(self.output) as archive:
            self.assertEqual(set(archive.namelist()), set(entries) - hotfix.TARGETS)
            self.assertEqual(archive.comment, b"preserve the archive comment")
            self.assertIsNone(archive.testzip())
            for name in archive.namelist():
                self.assertEqual(archive.read(name), entries[name], name)
        self.assertIn(OTHER, report["remaining_minecraft_shader_files"])

    def test_original_zip_is_never_modified(self):
        make_zip(self.source, fixture())
        before = self.source.read_bytes()
        hotfix.hotfix_pack(self.source, self.output)
        self.assertEqual(self.source.read_bytes(), before)

    def test_receipt_has_actual_hashes_and_no_renderer_success_claim(self):
        report = self.run_hotfix()
        self.assertEqual(json.loads(self.receipt.read_text()), report)
        self.assertEqual(report["input"]["sha256"], hashlib.sha256(self.source.read_bytes()).hexdigest())
        self.assertEqual(report["output"]["sha1"], hashlib.sha1(self.output.read_bytes()).hexdigest())
        self.assertEqual(report["output"]["sha256"], hashlib.sha256(self.output.read_bytes()).hexdigest())
        self.assertTrue(report["preserved_member_bytes_verified"])
        self.assertTrue(report["zip_crc_checked"])
        self.assertFalse(report["minecraft_client_tested"])
        self.assertFalse(report["full_1_21_11_compatibility_certified"])
        self.assertFalse(report["missing_artwork_repaired"])
        for item in report["removed"]:
            self.assertEqual(item["sha256"], hashlib.sha256(fixture()[item["path"]]).hexdigest())

    def test_metadata_is_not_bumped_or_reformatted(self):
        for pack in ({"pack_format": 15, "description": "legacy"},
                     {"min_format": [75, 0], "max_format": [75, 0], "description": "modern"}):
            with self.subTest(pack=pack):
                entries = fixture()
                entries["pack.mcmeta"] = json.dumps({"pack": pack}, indent=4).encode()
                report = self.run_hotfix(entries)
                with zipfile.ZipFile(self.output) as archive:
                    self.assertEqual(archive.read("pack.mcmeta"), entries["pack.mcmeta"])
                self.assertEqual(report["original_pack_metadata"], pack)
                self.output.unlink()
                self.receipt.unlink()

    def test_same_input_produces_byte_identical_output_archives(self):
        self.run_hotfix()
        second = self.folder / "second.zip"
        hotfix.hotfix_pack(self.source, second)
        self.assertEqual(self.output.read_bytes(), second.read_bytes())

    def test_a_single_shader_family_is_enough(self):
        entries = {name: data for name, data in fixture().items() if not name.startswith(TEXT)}
        report = self.run_hotfix(entries)
        self.assertEqual(len(report["removed"]), 3)
        self.assertEqual(report["target_shader_families_not_found"], ["rendertype_text"])

    def test_removes_declared_overlay_targets_but_not_an_unregistered_folder(self):
        entries = fixture()
        metadata = json.loads(entries["pack.mcmeta"])
        metadata["overlays"] = {"entries": [
            {"directory": "old", "formats": {"min_inclusive": 15, "max_inclusive": 64}},
            {"directory": "client_1_21_11", "min_format": [75, 0], "max_format": [75, 0]},
        ]}
        entries["pack.mcmeta"] = json.dumps(metadata).encode()
        for prefix in ("old/", "client_1_21_11/", "unused/"):
            entries[prefix + TEXT + ".fsh"] = OLD_FRAGMENT
            entries[prefix + MODEL] = b"overlay model must survive"
        report = self.run_hotfix(entries)
        self.assertEqual(len(report["removed"]), 8)
        self.assertEqual(report["overlay_directories_in_scope"], ["old", "client_1_21_11"])
        with zipfile.ZipFile(self.output) as archive:
            self.assertIn("unused/" + TEXT + ".fsh", archive.namelist())
            for prefix in ("old/", "client_1_21_11/", "unused/"):
                self.assertEqual(archive.read(prefix + MODEL), b"overlay model must survive")

    def test_target_only_inside_overlay_is_removed(self):
        entries = {name: data for name, data in fixture().items() if name not in hotfix.TARGETS}
        metadata = json.loads(entries["pack.mcmeta"])
        metadata["overlays"] = {"entries": [{"directory": "modern", "min_format": 75, "max_format": 75}]}
        entries["pack.mcmeta"] = json.dumps(metadata).encode()
        entries["modern/" + TEXT + ".fsh"] = OLD_FRAGMENT
        report = self.run_hotfix(entries)
        self.assertEqual([item["path"] for item in report["removed"]], ["modern/" + TEXT + ".fsh"])

    def test_preserves_directory_entries_and_deflate_members(self):
        entries = fixture()
        entries["assets/"] = b""
        make_zip(self.source, entries, compression=zipfile.ZIP_DEFLATED)
        hotfix.hotfix_pack(self.source, self.output)
        with zipfile.ZipFile(self.output) as archive:
            self.assertTrue(archive.getinfo("assets/").is_dir())
            self.assertEqual(archive.read(MODEL), entries[MODEL])
            self.assertIsNone(archive.testzip())

    def test_actual_server_bundles_are_rejected(self):
        for name in ("ItemsAdder-SERVER-FILES-1.20.1.zip", "ItemsAdder-SERVER-FILES-26.3.zip"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "actual /iazip generated.zip"):
                hotfix.hotfix_pack(ROOT / "deliverables" / name, self.output)
        self.assert_no_output()

    def test_missing_root_metadata_or_assets_is_rejected(self):
        for entries in ({TEXT + ".fsh": OLD_FRAGMENT}, {"pack.mcmeta": fixture()["pack.mcmeta"]}):
            with self.subTest(entries=list(entries)), self.assertRaisesRegex(ValueError, "at root"):
                self.run_hotfix(entries)
        self.assert_no_output()

    def test_no_target_is_an_error_not_a_fake_success(self):
        entries = {name: data for name, data in fixture().items() if name not in hotfix.TARGETS}
        with self.assertRaisesRegex(ValueError, "No targeted"):
            self.run_hotfix(entries)
        self.assert_no_output()

    def test_refuses_in_place_edit(self):
        make_zip(self.source, fixture())
        before = self.source.read_bytes()
        with self.assertRaisesRegex(ValueError, "must be different"):
            hotfix.hotfix_pack(self.source, self.source)
        self.assertEqual(self.source.read_bytes(), before)

    def test_existing_output_or_receipt_is_not_overwritten(self):
        make_zip(self.source, fixture())
        for path in (self.output, self.receipt):
            path.write_bytes(b"already present")
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Refusing to overwrite"):
                hotfix.hotfix_pack(self.source, self.output)
            self.assertEqual(path.read_bytes(), b"already present")
            path.unlink()
        self.assert_no_output()

    def test_dangling_output_symlink_is_not_followed(self):
        make_zip(self.source, fixture())
        target = self.folder / "do-not-create"
        self.output.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "Refusing to overwrite"):
            hotfix.hotfix_pack(self.source, self.output)
        self.assertTrue(self.output.is_symlink())
        self.assertFalse(target.exists())

    def test_duplicate_members_are_rejected(self):
        make_zip(self.source, fixture())
        with warnings.catch_warnings(), zipfile.ZipFile(self.source, "a") as archive:
            warnings.simplefilter("ignore", UserWarning)
            archive.writestr(TEXT + ".fsh", OLD_FRAGMENT)
        with self.assertRaisesRegex(ValueError, "Duplicate ZIP entry"):
            hotfix.hotfix_pack(self.source, self.output)
        self.assert_no_output()

    def test_unsafe_member_paths_are_rejected(self):
        for name in ("../outside", "/absolute", "assets/../bad", "assets//bad", "C:/bad", "assets\\bad", "./bad", "bad\nname"):
            entries = fixture()
            entries[name] = b"bad"
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Unsafe"):
                self.run_hotfix(entries)
        self.assert_no_output()

    def test_symlink_members_are_rejected(self):
        make_zip(self.source, fixture())
        with zipfile.ZipFile(self.source, "a") as archive:
            info = zipfile.ZipInfo("link")
            info.create_system = 3
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(info, "../outside")
        with self.assertRaisesRegex(ValueError, "Non-regular"):
            hotfix.hotfix_pack(self.source, self.output)
        self.assert_no_output()

    def test_non_minecraft_compression_is_rejected(self):
        make_zip(self.source, fixture(), compression=zipfile.ZIP_BZIP2)
        with self.assertRaisesRegex(ValueError, "Unsupported Minecraft ZIP compression"):
            hotfix.hotfix_pack(self.source, self.output)
        self.assert_no_output()

    def test_encrypted_flag_is_rejected(self):
        make_zip(self.source, fixture())
        data = bytearray(self.source.read_bytes())
        offset = data.index(b"PK\x01\x02")
        flags = struct.unpack_from("<H", data, offset + 8)[0]
        struct.pack_into("<H", data, offset + 8, flags | 1)
        self.source.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "Encrypted"):
            hotfix.hotfix_pack(self.source, self.output)
        self.assert_no_output()

    def test_invalid_metadata_is_rejected(self):
        for data in (b"{broken", b"[]", b'{"pack":[]}', b'{"pack":{},"pack":{}}', b'{"pack":{"x":NaN}}'):
            entries = fixture()
            entries["pack.mcmeta"] = data
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.run_hotfix(entries)
        self.assert_no_output()

    def test_invalid_overlay_declarations_are_rejected(self):
        for overlays in ([], {"entries": {}}, {"entries": [None]},
                         {"entries": [{"directory": "../escape"}]},
                         {"entries": [{"directory": "trailing/"}]},
                         {"entries": [{"directory": "same"}, {"directory": "same"}]}):
            entries = fixture()
            metadata = json.loads(entries["pack.mcmeta"])
            metadata["overlays"] = overlays
            entries["pack.mcmeta"] = json.dumps(metadata).encode()
            with self.subTest(overlays=overlays), self.assertRaises(ValueError):
                self.run_hotfix(entries)
        self.assert_no_output()

    def test_shared_shader_imports_require_manual_review(self):
        for name in hotfix.VANILLA_IMPORTS:
            entries = fixture()
            entries[name] = b"custom shared include"
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Shared vanilla shader imports"):
                self.run_hotfix(entries)
        self.assert_no_output()

    def test_shared_import_in_overlay_also_requires_review(self):
        entries = fixture()
        metadata = json.loads(entries["pack.mcmeta"])
        metadata["overlays"] = {"entries": [{"directory": "modern", "min_format": 75, "max_format": 75}]}
        entries["pack.mcmeta"] = json.dumps(metadata).encode()
        entries["modern/assets/minecraft/shaders/include/fog.glsl"] = OLD_FRAGMENT
        with self.assertRaisesRegex(ValueError, "Shared vanilla shader imports"):
            self.run_hotfix(entries)
        self.assert_no_output()

    def test_resource_filters_cannot_silently_block_the_vanilla_fallback(self):
        entries = fixture()
        metadata = json.loads(entries["pack.mcmeta"])
        metadata["filter"] = {"block": [{"namespace": "minecraft", "path": "shaders/.*"}]}
        entries["pack.mcmeta"] = json.dumps(metadata).encode()
        with self.assertRaisesRegex(ValueError, "Resource filters"):
            self.run_hotfix(entries)
        self.assert_no_output()

    def test_empty_resource_filter_is_allowed(self):
        entries = fixture()
        metadata = json.loads(entries["pack.mcmeta"])
        metadata["filter"] = {"block": []}
        entries["pack.mcmeta"] = json.dumps(metadata).encode()
        self.run_hotfix(entries)
        self.assertTrue(self.output.exists())

    def corrupt_payload(self, member):
        with zipfile.ZipFile(self.source) as archive:
            offset = archive.getinfo(member).header_offset
        data = bytearray(self.source.read_bytes())
        name_size, extra_size = struct.unpack_from("<HH", data, offset + 26)
        data[offset + 30 + name_size + extra_size] ^= 1
        self.source.write_bytes(data)

    def test_corrupt_kept_member_aborts_without_partial_output(self):
        make_zip(self.source, fixture())
        self.corrupt_payload(MODEL)
        with self.assertRaises(zipfile.BadZipFile):
            hotfix.hotfix_pack(self.source, self.output)
        self.assert_no_output()

    def test_corrupt_removed_shader_is_not_silently_discarded(self):
        make_zip(self.source, fixture())
        self.corrupt_payload(TEXT + ".fsh")
        with self.assertRaises(zipfile.BadZipFile):
            hotfix.hotfix_pack(self.source, self.output)
        self.assert_no_output()

    def test_size_and_entry_limits(self):
        for constant, limit in (("MAX_ZIP", 10), ("MAX_UNPACKED", 10), ("MAX_ENTRY", 10),
                                ("MAX_ENTRIES", 1), ("MAX_METADATA", 10)):
            with self.subTest(constant=constant), patch.object(hotfix, constant, limit), self.assertRaises(ValueError):
                self.run_hotfix()
            self.assert_no_output()

    def test_source_change_during_patch_aborts(self):
        make_zip(self.source, fixture())
        hashes = hotfix.sha_file(self.source)
        with patch.object(hotfix, "sha_file", side_effect=[hashes, {"sha256": "changed"}]), self.assertRaisesRegex(ValueError, "Input changed"):
            hotfix.hotfix_pack(self.source, self.output)
        self.assert_no_output()

    def test_failed_report_publication_cleans_up_new_output(self):
        make_zip(self.source, fixture())
        real_publish = hotfix.publish_new

        def fail_receipt(source, destination):
            if Path(destination) == self.receipt:
                raise OSError("simulated disk failure")
            return real_publish(source, destination)

        with patch.object(hotfix, "publish_new", side_effect=fail_receipt), self.assertRaises(OSError):
            hotfix.hotfix_pack(self.source, self.output)
        self.assert_no_output()

    def test_partial_file_publication_is_cleaned_up(self):
        source = self.folder / "staged"
        source.write_bytes(b"payload")

        def fail_copy(reader, writer, size):
            writer.write(b"partial")
            raise OSError("simulated disk failure")

        with patch.object(hotfix.shutil, "copyfileobj", side_effect=fail_copy), self.assertRaises(OSError):
            hotfix.publish_new(source, self.output)
        self.assert_no_output()
        self.assertEqual(source.read_bytes(), b"payload")

    def test_standalone_cli_needs_no_repo_helpers_or_third_party_modules(self):
        make_zip(self.source, fixture())
        script = self.folder / "hotfix_client_shaders.py"
        shutil.copyfile(ROOT / "tools" / script.name, script)
        result = subprocess.run([sys.executable, "-I", "-S", str(script), str(self.source),
                                 "--output", str(self.output)], cwd=self.folder,
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("compatibility is NOT certified", result.stdout)
        self.assertTrue(self.receipt.exists())

    def test_cli_error_returns_nonzero_with_no_success_message(self):
        make_zip(self.source, {"pack.mcmeta": fixture()["pack.mcmeta"]})
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = hotfix.main([str(self.source), "--output", str(self.output)])
        self.assertEqual(result, 1)
        self.assertIn("ERROR:", stderr.getvalue())
        self.assertEqual(stdout.getvalue(), "")
        self.assert_no_output()


if __name__ == "__main__":
    unittest.main()
