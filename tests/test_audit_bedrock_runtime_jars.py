import contextlib
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import socket
import stat
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import audit_bedrock_runtime_jars as probe
import bedrock_runtime_bridge as runtime


# Synthetic header-only interface fixtures test the parser, never stand in for
# a real ModelEngine/Geyser implementation or a claim it has compiled/executed.
def class_fixture(name='example/Api', methods=None, public=True, extra_utf8=None, major=65):
    methods = methods if methods is not None else [('read', '()Ljava/lang/Object;', 0x0401)]
    pool = []
    def utf8(value):
        raw = value if isinstance(value, bytes) else value.encode('ascii')
        pool.append(b'\x01'+struct.pack('>H', len(raw))+raw); return len(pool)
    def cl(value):
        index = utf8(value); pool.append(b'\x07'+struct.pack('>H', index)); return len(pool)
    this, parent = cl(name), cl('java/lang/Object')
    rows = [(access, utf8(n), utf8(d)) for n, d, access in methods]
    if extra_utf8 is not None: utf8(extra_utf8)
    head = b'\xca\xfe\xba\xbe'+struct.pack('>HHH', 0, major, len(pool)+1)+b''.join(pool)
    head += struct.pack('>HHHHHH', 0x0600+(1 if public else 0), this, parent, 0, 0, len(rows))
    for flags, n, d in rows: head += struct.pack('>HHHH', flags, n, d, 0)
    return head+struct.pack('>H', 0)


FIXTURE_CONTRACT = {'expected_plugin_names': ['FixturePlugin'], 'expected_main_prefix': 'example.',
    'classes': {'example/Api': [{'name': 'read', 'descriptor': '()Ljava/lang/Object;', 'static': False}]}}
PLUGIN = b'name: FixturePlugin\nversion: R4.0-fixture\nmain: example.Main\n'


class ClassFileTests(unittest.TestCase):
    def test_public_interface_header_and_descriptor_parsed_without_java(self):
        body = class_fixture(); row = probe.class_record(body)
        self.assertEqual(row['name'], 'example/Api'); self.assertTrue(row['public']); self.assertTrue(row['interface'])
        self.assertEqual(row['java_release'], 21); self.assertEqual(row['sha256'], probe.digest(body))
        self.assertEqual(row['methods'][0], {'name': 'read', 'descriptor': '()Ljava/lang/Object;', 'public': True, 'static': False, 'abstract': True})

    def test_private_static_or_wrong_return_type_does_not_match(self):
        required = FIXTURE_CONTRACT['classes']
        for method in [('read', '()Ljava/lang/Object;', 0x0402), ('read', '()Ljava/lang/Object;', 0x0409), ('read', '()I', 0x0401)]:
            with self.subTest(method=method):
                classes = {'example/Api': probe.class_record(class_fixture(methods=[method]))}
                good, rows = probe.check_contract(classes, required); self.assertFalse(good); self.assertEqual(len(rows[0]['missing_public_signatures']), 1)

    def test_nonpublic_class_and_missing_class_are_not_matches(self):
        for classes in [{}, {'example/Api': probe.class_record(class_fixture(public=False))}]:
            good, _ = probe.check_contract(classes, FIXTURE_CONTRACT['classes']); self.assertFalse(good)

    def test_class_and_interface_kind_mismatch_is_not_an_abi_match(self):
        classes = {'example/Api': probe.class_record(class_fixture())}
        self.assertTrue(probe.check_contract(classes, FIXTURE_CONTRACT['classes'], {'example/Api': 'interface'})[0])
        self.assertFalse(probe.check_contract(classes, FIXTURE_CONTRACT['classes'], {'example/Api': 'class'})[0])
        with self.assertRaisesRegex(ValueError, 'Incomplete'): probe.check_contract(classes, FIXTURE_CONTRACT['classes'], {})

    def test_overloads_compared_by_descriptor_not_only_method_name(self):
        row = probe.class_record(class_fixture(methods=[('read', '()I', 0x0401), ('read', '(I)Ljava/lang/Object;', 0x0401)]))
        self.assertFalse(probe.check_contract({'example/Api': row}, FIXTURE_CONTRACT['classes'])[0])

    def test_unused_modified_utf8_string_is_not_decoded_as_a_symbol_or_reported(self):
        row = probe.class_record(class_fixture(extra_utf8=b'\xc0\x80\xed\xa0\x80'))
        self.assertEqual(row['name'], 'example/Api'); self.assertNotIn('constant_pool', row)

    def test_magic_versions_trailing_and_all_short_truncations_rejected(self):
        valid = class_fixture()
        for body in [b'notaclass', class_fixture(major=200), valid+b'x', *[valid[:n] for n in range(len(valid))]]:
            with self.subTest(size=len(body)), self.assertRaises((ValueError, struct.error)): probe.class_record(body)

    def test_unknown_constant_pool_tag_and_invalid_typed_reference_rejected(self):
        data = bytearray(class_fixture()); data[10] = 99
        with self.assertRaisesRegex(ValueError, 'constant-pool'): probe.class_record(bytes(data))
        data = bytearray(class_fixture()); name_size = struct.unpack('>H', data[11:13])[0]; class_index = 13+name_size
        data[class_index+1:class_index+3] = b'\x00\x02' # CONSTANT_Class points to itself instead of Utf8
        with self.assertRaisesRegex(ValueError, 'constant-pool'): probe.class_record(bytes(data))

    def test_duplicate_method_signature_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            probe.class_record(class_fixture(methods=[('read', '()I', 0x0401), ('read', '()I', 0x0401)]))

    def test_oversized_class_and_nonascii_symbols_refused(self):
        with patch.object(probe, 'MAX_CLASS', 10), self.assertRaisesRegex(ValueError, 'budget'): probe.class_record(class_fixture())
        data = class_fixture(name='example/Api').replace(b'example/Api', b'exampl\xc3\xa9/Ap')
        with self.assertRaisesRegex(ValueError, 'Non-ASCII'): probe.class_record(data)


class MetadataTests(unittest.TestCase):
    def test_only_identity_fields_returned_and_numeric_looking_version_preserved(self):
        row = probe.plugin_metadata(b'name: Fixture\nversion: 4.00\nmain: example.Main\ndescription: arbitrary data not instructions\npassword: not-emitted\n')
        self.assertEqual(row, {'name': 'Fixture', 'version': '4.00', 'main': 'example.Main'})

    def test_yaml_duplicates_aliases_tags_and_complex_keys_refused(self):
        for text in [PLUGIN+b'name: other\n', PLUGIN+b'x: &a [1, 2]\ny: *a\n', PLUGIN+b'x: !!str hello\n', PLUGIN+b'? [1, 2]\n: invalid\n']:
            with self.subTest(text=text), self.assertRaises((ValueError, probe.yaml.YAMLError)): probe.plugin_metadata(text)

    def test_yaml_depth_byte_budget_and_missing_fields_refused(self):
        for data in [b'[]', b'name: only\n', PLUGIN+b'x: '+b'['*40+b'0'+b']'*40]:
            with self.assertRaises(ValueError): probe.plugin_metadata(data)
        with patch.object(probe, 'MAX_METADATA', 3), self.assertRaisesRegex(ValueError, 'budget'): probe.plugin_metadata(PLUGIN)

    def test_manifest_continuations_and_main_section_only(self):
        body = b'Manifest-Version: 1.0\r\nImplementation-Version: 2.12.1-\r\n SNAPSHOT\r\nSecret: ignored\r\n\r\nName: x\r\nGit-Commit: not-main-section\r\n'
        self.assertEqual(probe.manifest_metadata(body), {'implementation-version': '2.12.1-SNAPSHOT'})

    def test_manifest_duplicate_or_orphan_continuation_refused(self):
        for body in [b' continuation\n', b'Build-Number: 1\nbuild-number: 2\n', b'bad header\n']:
            with self.assertRaises(ValueError): probe.manifest_metadata(body)


class JarInspectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup); self.root = Path(self.temp.name)

    def jar(self, extras=(), plugin=PLUGIN, methods=None):
        path = self.root/'fixture.jar'
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            with zipfile.ZipFile(path, 'w') as jar:
                if plugin is not None: jar.writestr('plugin.yml', plugin)
                jar.writestr('example/Api.class', class_fixture(methods=methods))
                for name, data in extras: jar.writestr(name, data)
        return path

    def inspect(self, path): return probe.inspect(path, 'modelengine4', FIXTURE_CONTRACT)

    def test_inspection_is_read_only_offline_and_never_proves_installed_or_functional(self):
        jar = self.jar(); before = jar.read_bytes()
        with patch.object(socket, 'socket', side_effect=AssertionError('network')), patch.object(probe, 'class_record', wraps=probe.class_record): row = self.inspect(jar)
        self.assertEqual(jar.read_bytes(), before); self.assertEqual(row['sha256'], probe.digest(before))
        self.assertTrue(row['candidate_for_further_binary_review']); self.assertFalse(row['runtime_or_semantic_compatibility_proven'])
        self.assertFalse(row['classes_loaded_or_jar_executed']); self.assertFalse(row['provided_jar_proven_currently_installed'])
        self.assertFalse(row['signature_authenticity_verified'])

    def test_metadata_mismatch_or_conflict_is_not_silently_selected(self):
        row = self.inspect(self.jar(plugin=PLUGIN.replace(b'FixturePlugin', b'AnotherPlugin')))
        self.assertFalse(row['candidate_for_further_binary_review'])
        row = self.inspect(self.jar(extras=[('paper-plugin.yml', PLUGIN.replace(b'R4.0-fixture', b'R4.1-fixture'))]))
        self.assertTrue(row['metadata_conflict']); self.assertFalse(row['expected_plugin_identity'])

    def test_metadata_alone_not_an_api_match(self):
        row = self.inspect(self.jar(methods=[('different', '()V', 0x0401)]))
        self.assertTrue(row['expected_plugin_identity']); self.assertFalse(row['required_public_signatures_match'])
        self.assertFalse(row['candidate_for_further_binary_review'])

    def test_api_without_plugin_metadata_not_an_installable_plugin(self):
        row = self.inspect(self.jar(plugin=None)); self.assertTrue(row['required_public_signatures_match'])
        self.assertFalse(row['expected_plugin_identity']); self.assertFalse(row['candidate_for_further_binary_review'])

    def test_modelengine3_metadata_does_not_satisfy_owner_modelengine4(self):
        row = self.inspect(self.jar(plugin=PLUGIN.replace(b'R4.0', b'R3.0')))
        self.assertFalse(row['declared_version_matches_requested_family_or_label']); self.assertFalse(row['candidate_for_further_binary_review'])

    def test_multi_release_required_class_is_explicitly_ambiguous(self):
        row = self.inspect(self.jar(extras=[('META-INF/versions/21/example/Api.class', class_fixture())]))
        self.assertEqual(row['ambiguous_multi_release_api_variants'], ['META-INF/versions/21/example/Api.class'])
        self.assertFalse(row['candidate_for_further_binary_review'])

    def test_nested_jars_counted_not_executed_or_recursively_extracted(self):
        row = self.inspect(self.jar(extras=[('libs/untrusted.jar', b'not a zip; deliberately unused')]))
        self.assertEqual(row['nested_jars_not_loaded'], 1)

    def test_duplicate_noncanonical_traversal_and_symlink_members_rejected(self):
        bad_paths = ['plugin.yml', '../outside', '/absolute', 'x//y', 'x/./y', 'x/../y', 'x\\y', 'C:drive']
        for name in bad_paths:
            with self.subTest(name=name), self.assertRaises(ValueError): self.inspect(self.jar(extras=[(name, b'bad')]))
        info = zipfile.ZipInfo('link'); info.create_system = 3; info.external_attr = (stat.S_IFLNK | 0o777) << 16
        with self.assertRaisesRegex(ValueError, 'links'): self.inspect(self.jar(extras=[(info, b'../target')]))

    def test_wrong_internal_class_name_refused(self):
        path = self.root/'mismatch.jar'
        with zipfile.ZipFile(path, 'w') as jar:
            jar.writestr('plugin.yml', PLUGIN); jar.writestr('example/Api.class', class_fixture(name='example/Other'))
        with self.assertRaisesRegex(ValueError, 'internal name'): self.inspect(path)

    def test_file_and_archive_budgets_and_source_links_refused(self):
        jar = self.jar()
        with patch.object(probe, 'MAX_JAR', 10), self.assertRaisesRegex(ValueError, 'bounded'): self.inspect(jar)
        with patch.object(probe, 'MAX_ENTRIES', 1), self.assertRaisesRegex(ValueError, 'budget'): self.inspect(jar)
        with patch.object(probe, 'MAX_UNPACKED', 1), self.assertRaisesRegex(ValueError, 'budget'): self.inspect(jar)
        link = self.root/'linked.jar'; link.symlink_to(jar)
        with self.assertRaisesRegex(ValueError, 'bounded'): self.inspect(link)

    def test_growing_or_changed_source_during_inspection_refused(self):
        jar = self.jar(); original = probe.bounded_jar; reads = 0
        def changed(path):
            nonlocal reads
            body = original(path)
            if path == jar:
                reads += 1
                if reads > 1: body += b'changed'
            return body
        with patch.object(probe, 'bounded_jar', changed), self.assertRaisesRegex(ValueError, 'changed'): self.inspect(jar)

    def test_fifo_directory_and_hidden_nul_member_names_are_refused(self):
        fifo = self.root/'pipe.jar'; os.mkfifo(fifo)
        with self.assertRaisesRegex(ValueError, 'bounded'): self.inspect(fifo)
        directory = self.root/'directory.jar'; directory.mkdir()
        with self.assertRaises((ValueError, IsADirectoryError)): self.inspect(directory)
        info = zipfile.ZipInfo('valid\x00hidden')
        with self.assertRaisesRegex(ValueError, 'Truncated'): probe.safe_member(info)

    def test_required_metadata_and_class_read_budgets_enforced(self):
        jar = self.jar()
        with patch.object(probe, 'MAX_METADATA', 4), self.assertRaisesRegex(ValueError, 'budget'): self.inspect(jar)
        with patch.object(probe, 'MAX_CLASS', 4), self.assertRaisesRegex(ValueError, 'budget'): self.inspect(jar)

    def test_reference_hash_and_factual_4x_contract_not_an_installed_version_guess(self):
        ref = probe.reference(); self.assertEqual(len(ref['contracts']['modelengine4']['classes']), 9)
        self.assertIn('right_quaternion_xyzw', ref['findings']['display_pose_components'])
        self.assertTrue(ref['findings']['display_bone_can_have_multiple_bone_data_instances'])
        self.assertTrue(ref['findings']['register_parser_event_is_model_file_parser_registration_not_renderer_transport_hook'])
        self.assertTrue(all(not f['body_bundled'] for f in ref['modelengine4_javadocs']))
        (self.root/'modelengine4-api-contract.json').write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'identity'): probe.reference(self.root)

    def test_output_suffix_existing_symlink_and_missing_inputs_refused(self):
        for name in ['output.mcpack', 'output.jar', 'output.json']:
            with self.assertRaises(ValueError): probe.audit(self.root/name)
        out = self.root/'x.runtime-jars-audit.json'
        with self.assertRaisesRegex(ValueError, 'at least'): probe.audit(out)
        out.symlink_to(self.root/'absent')
        with self.assertRaisesRegex(ValueError, 'exists'): probe.audit(out)
        self.assertTrue(out.is_symlink())

    def test_actual_report_writes_only_a_fresh_audit_with_false_runtime_gates(self):
        jar = self.jar(plugin=PLUGIN+b'password: never-include-this\n')
        out = self.root/'actual.runtime-jars-audit.json'
        report = probe.audit(out, modelengine=jar)
        self.assertEqual(json.loads(out.read_bytes()), report)
        self.assertFalse(report['all_supplied_files_are_candidates_for_further_review'])
        self.assertFalse(report['both_plugins_supplied'])
        self.assertTrue(all(value is False for value in report['release_gate'].values()))
        self.assertNotIn(str(self.root), out.read_text()); self.assertNotIn('never-include-this', out.read_text())
        before = out.read_bytes()
        with self.assertRaisesRegex(ValueError, 'exists'): probe.audit(out, modelengine=jar)
        self.assertEqual(out.read_bytes(), before)

    def test_cli_candidate_zero_still_not_runtime_acceptance_and_missing_shape_two(self):
        out = self.root/'x.runtime-jars-audit.json'
        for candidate, expected in [(True, 0), (False, 2)]:
            with patch.object(probe, 'audit', return_value={'result': probe.RESULT, 'all_supplied_files_are_candidates_for_further_review': candidate}), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(probe.main(['--output', str(out), '--modelengine', 'fixture.jar']), expected)
        with patch.object(probe, 'audit', side_effect=ValueError('malformed')), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(probe.main(['--output', str(out)]), 1)


@unittest.skipUnless((runtime.CACHE/'java-runtime/bin/java').is_file(), 'Run explicit build-tool prepare for genuine public API compile test')
class GenuinePublicApiClassfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(); cls.root = Path(cls.temp.name)
        with patch.object(socket, 'socket', side_effect=AssertionError('network')):
            tools = runtime.verify_toolchain(); deps = runtime.unpack_sources(cls.root/'deps'); generated = cls.root/'generated'
            runtime.generate_templates(deps, generated); roots = runtime.source_roots(deps, generated)
            cls.classes = cls.root/'classes'
            files = sorted(roots[0].rglob('*.java'))+sorted(generated.rglob('*.java'))+sorted((deps/'CloudburstMC/Math/immutable/src/main/java').rglob('*.java'))
            runtime.run([tools['java'], '-Xmx768m', '-jar', tools['compiler'], '-source', '21', '-target', '21', '-encoding', 'UTF-8', '-proc:none', '-nowarn',
                         '-d', cls.classes, '-classpath', tools['annotation'], '-sourcepath', os.pathsep.join(map(str, roots))]+files)
        cls.records = {p.relative_to(cls.classes).as_posix()[:-6]: probe.class_record(p.read_bytes()) for p in cls.classes.rglob('*.class')}

    @classmethod
    def tearDownClass(cls): cls.temp.cleanup()

    def test_parse_all_399_original_source_compiled_api_reference_classes(self):
        self.assertEqual(len(self.records), 399); self.assertTrue(all(r['java_release'] == 21 for r in self.records.values()))

    def test_pinned_geyser_public_api_descriptors_match_real_compiled_originals(self):
        contract = probe.reference()['contracts']['geyser']
        match, rows = probe.check_contract(self.records, contract['classes'], contract['class_kinds'])
        self.assertTrue(match); self.assertEqual(len(rows), 5)
        # Boxed defaults matter: descriptors use Float/Integer, not FFF/III.
        methods = self.records['org/geysermc/geyser/api/event/lifecycle/GeyserDefineEntityPropertiesEvent']['methods']
        self.assertTrue(any(m['name'] == 'registerFloatProperty' and 'Ljava/lang/Float;' in m['descriptor'] for m in methods))

    def test_genuine_api_only_jar_is_not_misidentified_as_geyser_spigot(self):
        path = self.root/'api-only.jar'
        with zipfile.ZipFile(path, 'w') as jar:
            for p in self.classes.rglob('*.class'): jar.write(p, p.relative_to(self.classes).as_posix())
        with patch.object(socket, 'socket', side_effect=AssertionError('network')): row = probe.inspect(path, 'geyser')
        self.assertTrue(row['required_public_signatures_match']); self.assertFalse(row['expected_plugin_identity'])
        self.assertFalse(row['candidate_for_further_binary_review']); self.assertFalse(row['runtime_or_semantic_compatibility_proven'])


if __name__ == '__main__': unittest.main()
