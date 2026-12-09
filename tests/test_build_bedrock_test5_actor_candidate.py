from __future__ import annotations

import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_bedrock_test5_actor_candidate as candidate  # noqa: E402


class ActorCandidateBuilderTests(unittest.TestCase):
    def test_descriptor_is_valid_and_all_fields_are_pinned(self):
        descriptor = candidate.EXTENSION_DESCRIPTOR.read_bytes()
        fields = candidate.validate_descriptor(descriptor)
        self.assertEqual(fields["name"], "ItemsAdder-TEST-Actor-Catalog")
        for name in (
            "ItemsAdder TEST Actor Catalog",
            "ItemsAdder-TEST5-Actor-Catalog",
            "ItemsAdder/TEST-Actor-Catalog",
        ):
            invalid = descriptor.replace(fields["name"].encode(), name.encode())
            with self.assertRaisesRegex(ValueError, "Invalid Geyser extension name"):
                candidate.validate_descriptor(invalid)
        changed = descriptor.replace(fields["name"].encode(), b"Other-Actor-Catalog")
        with self.assertRaisesRegex(ValueError, "reviewed actor-candidate contract"):
            candidate.validate_descriptor(changed)

    def test_output_paths_are_explicit_distinct_candidate_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = candidate.output_paths(
                root / "actors.mcpack",
                root / "test-geyser-actor-candidate-extension.jar",
                root / "report.json",
            )
            self.assertEqual(set(result), {"pack", "extension", "report"})
            with self.assertRaisesRegex(ValueError, r"\.mcpack"):
                candidate.output_paths(root / "actors.zip", root / "test-geyser-actor-candidate-extension.jar", root / "report.json")
            with self.assertRaisesRegex(ValueError, "clearly named"):
                candidate.output_paths(root / "actors.mcpack", root / "extension.jar", root / "report.json")
            alias = root / "alias-geyser-actor-candidate-extension.jar"
            alias.symlink_to(result["pack"])
            with self.assertRaisesRegex(ValueError, "distinct"):
                candidate.output_paths(result["pack"], alias, result["report"])

    def test_pinned_existing_geyser_item_mapping_is_validated_without_overwrite(self):
        report = candidate.validate_base_mapping(candidate.BASE_MAPPING)
        self.assertEqual(report["java_carriers"], 30)
        self.assertEqual(report["mapped_entries"], 2350)
        self.assertEqual(report["mapping_types"], {"definition": 12, "legacy": 2338})
        with tempfile.TemporaryDirectory() as temporary:
            altered = Path(temporary) / "mapping.json"
            altered.write_bytes(candidate.BASE_MAPPING.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "fingerprint differs"):
                candidate.validate_base_mapping(altered)

    def _synthetic_base(self):
        manifest = {
            "format_version": 2,
            "header": {"name": "TEST5", "description": "base", "uuid": "143730c1-c43f-5637-98e2-906090a67d1a",
                       "version": [1, 58, 65], "min_engine_version": [1, 21, 0]},
            "modules": [{"type": "resources", "description": "base", "uuid": "af87da8b-ece0-524b-9625-e7569fc1735a",
                         "version": [1, 58, 65]}],
        }
        entries = {"manifest.json": candidate.encode(manifest), "textures/base.png": b"base-payload"}
        report = {"bytes": 100, "sha256": "a" * 64, "file": "base.mcpack", "entry_count": 2,
                  "uuid": "143730c1-c43f-5637-98e2-906090a67d1a",
                  "module_uuid": "af87da8b-ece0-524b-9625-e7569fc1735a", "version": [1, 58, 65]}
        return entries, report

    def test_combined_pack_merges_additions_and_only_bumps_manifest(self):
        base_entries, base_report = self._synthetic_base()
        with patch.object(candidate, "_base_pack_entries", return_value=(base_entries, base_report)):
            pack, report = candidate.build_combined_pack(Path("ignored.mcpack"), {
                "entity/ia_port/example.entity.json": b'{"ok":true}',
                "textures/ia_port/example.png": b"new-texture",
                "textures/base.png": b"base-payload",
            })
        self.assertEqual(report["new_resource_entries"], 2)
        self.assertEqual(report["identical_path_collisions"], ["textures/base.png"])
        with zipfile.ZipFile(io.BytesIO(pack)) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(archive.read("textures/base.png"), b"base-payload")
            self.assertEqual(archive.read("entity/ia_port/example.entity.json"), b'{"ok":true}')
            manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(manifest["header"]["version"], list(candidate.PACK_VERSION))
            self.assertEqual(manifest["modules"][0]["version"], list(candidate.PACK_VERSION))
            self.assertEqual(manifest["header"]["uuid"], base_report["uuid"])

    def test_combined_pack_refuses_different_byte_path_collision(self):
        base_entries, base_report = self._synthetic_base()
        with patch.object(candidate, "_base_pack_entries", return_value=(base_entries, base_report)):
            with self.assertRaisesRegex(ValueError, "different-byte resource-path collision"):
                candidate.build_combined_pack(Path("ignored.mcpack"), {"textures/base.png": b"other"})

    def test_pack_zip_builder_rejects_traversal_and_is_deterministic(self):
        with self.assertRaises(ValueError):
            candidate.zip_bytes({"../outside": b"bad"})
        first = candidate.zip_bytes({"z.txt": b"z", "a.txt": b"a"})
        second = candidate.zip_bytes({"a.txt": b"a", "z.txt": b"z"})
        self.assertEqual(first, second)
        with zipfile.ZipFile(io.BytesIO(first)) as archive:
            self.assertEqual(archive.namelist(), ["a.txt", "z.txt"])
            self.assertIsNone(archive.testzip())

    def test_stage_member_reader_checks_exact_size_and_hash(self):
        body = b'{"format_version":"1.0.0"}'
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            info = tarfile.TarInfo("resource_pack/test.json")
            info.size = len(body)
            archive.addfile(info, io.BytesIO(body))
        buffer.seek(0)
        with tarfile.open(fileobj=buffer, mode="r:gz") as archive:
            members = {member.name: member for member in archive.getmembers()}
            artifacts = {"resource_pack/test.json": {"bytes": len(body), "sha256": candidate.sha256(body)}}
            self.assertEqual(candidate._read_stage_member(archive, members, artifacts, "resource_pack/test.json"), body)
            with self.assertRaisesRegex(ValueError, "stage artifact ledger"):
                candidate._read_stage_member(archive, members, artifacts, "resource_pack/test.json",
                                             {"bytes": len(body) + 1, "sha256": candidate.sha256(body)})
            with self.assertRaises(ValueError):
                candidate._read_stage_member(archive, members, artifacts, "../escape")

    def test_path_counts_are_stable(self):
        self.assertEqual(candidate._path_counts({"entity/a.json": b"", "textures/a.png": b"", "textures/b.png": b""}),
                         {"entity": 1, "textures": 2})

    def test_successful_publication_does_not_overwrite_an_existing_owner_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            pack = root / "actor.mcpack"
            extension = root / "test-geyser-actor-candidate-extension.jar"
            report = root / "report.json"
            extension.write_bytes(b"existing-user-file")
            with self.assertRaises(FileExistsError):
                candidate._publish_fresh(
                    {"pack": pack, "extension": extension, "report": report},
                    {"pack": b"pack", "extension": b"extension", "report": b"{}"},
                )
            self.assertFalse(pack.exists())
            self.assertEqual(extension.read_bytes(), b"existing-user-file")
            self.assertFalse(report.exists())


if __name__ == "__main__":
    unittest.main()
