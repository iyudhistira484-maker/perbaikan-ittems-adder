from __future__ import annotations

import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_bedrock_probe_extension as probe  # noqa: E402


class ProbeExtensionBuilderTests(unittest.TestCase):
    def test_catalog_pin_selects_one_known_test5_actor_and_color(self):
        probe._verify_single_actor_catalog()
        self.assertEqual(probe.ACTOR_IDENTIFIER, "ia_port:me4_8afbbeee9a77f19a312ba7e02617c744")
        self.assertEqual(probe.ACTOR_DEFAULT_RGB, 10_511_680)

    def test_extension_descriptor_name_obeys_geyser_pattern_and_is_pinned(self):
        descriptor = probe.EXTENSION_DESCRIPTOR.read_bytes()
        probe._validate_extension_descriptor(descriptor)
        self.assertEqual(probe.EXTENSION_NAME, "ItemsAdder-TEST-Runtime-Probe")

        for replacement in (
            b"name: ItemsAdder TEST Runtime Probe",
            b"name: ItemsAdder-TEST5-Runtime-Probe",
            b"name: ItemsAdder/TEST-Runtime-Probe",
        ):
            invalid_name = descriptor.replace(b"name: ItemsAdder-TEST-Runtime-Probe", replacement)
            with self.assertRaisesRegex(ValueError, "Invalid Geyser extension name"):
                probe._validate_extension_descriptor(invalid_name)

        changed_name = descriptor.replace(
            b"name: ItemsAdder-TEST-Runtime-Probe",
            b"name: Other-Probe-Name",
        )
        with self.assertRaisesRegex(ValueError, "pinned probe contract"):
            probe._validate_extension_descriptor(changed_name)

    def test_extension_bootstraps_only_the_bounded_paper_carrier_probe(self):
        source = probe.EXTENSION_SOURCE.read_text()
        for required in (
            "onSessionJoin(SessionJoinEvent event)",
            "onDisconnect(SessionDisconnectEvent event)",
            "PlayerChangedWorldEvent",
            "R406GeyserSnapshotTransport",
            "R406BukkitArmorStandCarrierFactory",
            "runCarrierProbe(GeyserConnection connection)",
            "moveCarrierProbe(GeyserConnection connection)",
            "clearCarrierProbe(GeyserConnection connection)",
            "synthetic single-bone frame",
        ):
            with self.subTest(required=required):
                self.assertIn(required, source)
        self.assertNotIn("ModelEngineAPI", source)
        self.assertEqual(probe.EXTENSION_VERSION, "0.2.1")

    def test_predeclared_carrier_routes_are_dispatched_before_legacy_probe_lookup(self):
        source = probe.EXTENSION_SOURCE.read_text()
        start = source.index("public void onServerSpawnEntity(ServerSpawnEntityEvent event)")
        end = source.index("public void onDisconnect(SessionDisconnectEvent event)", start)
        handler = source[start:end]
        dispatch = handler.index("if (bridge.onSpawn(event)) return;")
        fallback = handler.index("probe = probes.get(connection);")
        self.assertLess(dispatch, fallback)
        self.assertIn("Could not apply a predeclared TEST5 carrier route.", handler)

    def test_output_names_are_explicit_and_paths_must_be_distinct(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paths = probe.output_paths(
                root / "actor.mcpack",
                root / "runtime-geyser-probe-extension.jar",
                root / "build.json",
            )
            self.assertEqual(set(paths), {"pack", "extension", "report"})
            with self.assertRaisesRegex(ValueError, r"\.mcpack"):
                probe.output_paths(root / "full.zip", root / "probe-geyser-probe-extension.jar", root / "report.json")
            with self.assertRaisesRegex(ValueError, "Geyser probe extension"):
                probe.output_paths(root / "full.mcpack", root / "probe.jar", root / "report.json")
            pack = root / "same.mcpack"
            extension_alias = root / "alias-geyser-probe-extension.jar"
            try:
                extension_alias.symlink_to(pack)
            except OSError:
                self.skipTest("Symlinks are not available on this filesystem")
            with self.assertRaisesRegex(ValueError, "distinct"):
                probe.output_paths(pack, extension_alias, root / "report.json")

    def test_probe_pack_is_deterministic_and_contains_versioned_manifest(self):
        pack, report = probe._resource_pack({
            "payloads": {
                "animations/ia_port/displays/pose.animation.json": b'{"format_version":"1.8.0"}',
                "probe-only.txt": b"not a full pack",
            },
        })
        again, again_report = probe._resource_pack({
            "payloads": {
                "animations/ia_port/displays/pose.animation.json": b'{"format_version":"1.8.0"}',
                "probe-only.txt": b"not a full pack",
            },
        })
        self.assertEqual(pack, again)
        self.assertEqual(report, again_report)
        self.assertEqual(report["bytes"], len(pack))
        self.assertEqual(report["entry_count"], 3)
        with zipfile.ZipFile(io.BytesIO(pack)) as archive:
            self.assertIsNone(archive.testzip())
            manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(manifest["format_version"], 2)
            self.assertEqual(manifest["header"]["min_engine_version"], [1, 21, 0])
            self.assertEqual(set(archive.namelist()), {
                "animations/ia_port/displays/pose.animation.json", "manifest.json", "probe-only.txt"})

    def test_pack_builder_rejects_traversal_paths(self):
        with self.assertRaises(ValueError):
            probe._resource_pack({"payloads": {"../outside.txt": b"not allowed"}})

    def test_fresh_publication_rolls_back_only_its_own_partial_outputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            pack = root / "pack.mcpack"
            extension = root / "probe-geyser-probe-extension.jar"
            report = root / "report.json"
            extension.write_bytes(b"user-owned")
            with self.assertRaises(FileExistsError):
                probe._publish_fresh(
                    {"pack": pack, "extension": extension, "report": report},
                    {"pack": b"new-pack", "extension": b"new-extension", "report": b"new-report"},
                )
            self.assertFalse(pack.exists())
            self.assertEqual(extension.read_bytes(), b"user-owned")
            self.assertFalse(report.exists())

    def test_partial_write_failure_removes_only_the_new_inode(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            pack = root / "pack.mcpack"
            extension = root / "probe-geyser-probe-extension.jar"
            report = root / "report.json"
            original_open = Path.open

            class ShortWriter:
                def __init__(self, file):
                    self.file = file

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return self.file.__exit__(*args)

                def fileno(self):
                    return self.file.fileno()

                def write(self, body):
                    self.file.write(body[:1])
                    return 1

                def flush(self):
                    return self.file.flush()

            def injected_open(path, *args, **kwargs):
                file = original_open(path, *args, **kwargs)
                return ShortWriter(file) if path == pack else file

            with patch.object(Path, "open", new=injected_open):
                with self.assertRaisesRegex(OSError, "Short write"):
                    probe._publish_fresh(
                        {"pack": pack, "extension": extension, "report": report},
                        {"pack": b"long-pack-body", "extension": b"jar", "report": b"{}"},
                    )
            self.assertFalse(pack.exists())
            self.assertFalse(extension.exists())
            self.assertFalse(report.exists())

    def test_builder_will_not_target_existing_original_test5_pack(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            extension = root / "probe-geyser-probe-extension.jar"
            report = root / "report.json"
            with self.assertRaisesRegex(ValueError, "never overwrites"):
                probe.build(
                    input_path=root / "missing-pinned-input.zip",
                    pack_output=ROOT / "deliverables/ItemsAdder-TEST5-26.3.mcpack",
                    extension_output=extension,
                    report_output=report,
                )
            self.assertFalse(extension.exists())
            self.assertFalse(report.exists())


if __name__ == "__main__":
    unittest.main()
