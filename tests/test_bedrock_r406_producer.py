import base64
from copy import deepcopy
import contextlib
import io
import json
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import bedrock_r406_producer as producer


class R406ProducerContractTests(unittest.TestCase):
    def test_reference_pins_owner_file_and_both_compile_sdk_mirrors(self):
        ref = producer.references()
        self.assertEqual(ref['owner_jar']['sha256'], '5ace59c01bde6344feb8d5e244c3e73b0525c951a1a31b96c019df4eabd27ca0')
        self.assertEqual(ref['owner_jar']['commit'], '3b49fff2d72b73db331b1fbe063f55a5c3b571f5')
        self.assertEqual(len(ref['compile_only_sdks']), 2)
        self.assertEqual(len(ref['sdk_public_surface_crosscheck']), 9)
        self.assertIn('version=1.10.5', ref['compile_joml_metadata'])
        for row in ref['compile_only_sdks']:
            self.assertIn('third-party', row['origin'])
            self.assertEqual(len(row['commit']), 40)
        self.assertFalse(ref['policy']['owner_jar_redistributed'])
        self.assertFalse(ref['policy']['installed_runtime_identity_authenticated'])

    def test_changed_reference_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/'r406-producer-references.json').write_text('{}')
            with self.assertRaisesRegex(ValueError, 'identity'):
                producer.references(tmp)

    def test_version_specific_packet_adjustment_not_raw_tracker_equivalence(self):
        row = producer.references()['v1_20_R1_packet_target_facts']
        self.assertIn('v1_20_R1', row['class'])
        self.assertIn('post-multiplied', row['left_rotation'])
        self.assertIn('true writes duration 0', row['step'])
        self.assertEqual(len(row['method_fingerprints']), 2)
        self.assertIn('no bytecode/disassembly/implementation bodies redistributed', row['inspection'])
        for method in row['method_fingerprints']:
            self.assertEqual(len(method['code_sha256']), 64)
            self.assertNotIn('code', method)

    def test_producer_calls_the_public_modelengine_factory_with_its_decorated_renderer(self):
        source = (producer.ROOT/'bridge/r406/src/main/java/org/itemsadder/port/r406/R406ModelEngineProducer.java').read_text()
        self.assertIn('api.createActiveModel(blueprintId, rendererFactory(actualRendererFactory)', source)
        self.assertIn('api.createActiveModel(blueprint, rendererFactory(actualRendererFactory)', source)
        self.assertIn('actualAnimationFactory', source)
        self.assertIn('does not retrofit models made', source)
        self.assertNotIn('setModelRenderer', source)

    def test_contract_is_factory_only_no_global_registry_or_private_field_patch(self):
        row = producer.references()['callback_contract']
        self.assertTrue(row['factory_only'])
        self.assertFalse(row['private_field_reflection'])
        self.assertFalse(row['live_registry_rewritten'])
        self.assertFalse(row['capture_calls_poll_or_clears_dirty'])
        self.assertTrue(row['raw_target_not_client_time_sample'])
        self.assertTrue(row['step_is_boolean_not_duration'])
        self.assertIn('connection+world', row['viewer_lifetimes'])

    def test_genuine_geyser_sdk_attempt_not_misreported_as_downloaded(self):
        row = producer.references()['geyser_compile_sdk_attempt']
        self.assertEqual(row['head_sha'], 'dad26db885a0a5ef53f244a4e1b635b5f275d7a2')
        self.assertFalse(row['downloaded'])
        self.assertNotIn('sig=', json.dumps(row))

    def test_wrong_owner_jar_refused_before_loading_classes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'ModelEngine-4.0.6.jar'; path.write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError, 'fingerprint'):
                producer.owner_jar(path)
            linked = Path(tmp)/'link.jar'; linked.symlink_to(path)
            with self.assertRaisesRegex(ValueError, 'regular'):
                producer.owner_jar(linked)

    def test_missing_or_wrong_compile_sdk_is_not_replaced_with_stubs(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, 'regular'):
                producer.checked_sdks(tmp)
            row = producer.references()['compile_only_sdks'][0]
            (Path(tmp)/row['local']).write_bytes(b'bad SDK')
            with self.assertRaisesRegex(ValueError, 'fingerprint'):
                producer.checked_sdks(tmp)

    def test_prepare_refuses_wrong_blob_encoding_before_writing_dependency(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(producer.runtime, 'prepare'), patch.object(producer.runtime, 'fetch', return_value=b'{"encoding":"utf-8","content":"wrong"}'), patch.object(producer.subprocess, 'run', side_effect=AssertionError('no owner recovery on bad SDK')):
                with self.assertRaisesRegex(ValueError, 'encoding'):
                    producer.prepare(tmp)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_prepare_refuses_wrong_blob_bytes_not_just_github_json(self):
        body = json.dumps({'encoding':'base64','content':base64.b64encode(b'wrong').decode()}).encode()
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(producer.runtime, 'prepare'), patch.object(producer.runtime, 'fetch', return_value=body):
                with self.assertRaisesRegex(ValueError, 'fingerprint'):
                    producer.prepare(tmp)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_output_must_not_claim_plugin_or_full_pack(self):
        for name in ['full.mcpack', 'Geyser.jar', 'plugin.zip', 'x.runtime-library.jar']:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'r406-library'):
                producer.paths_for(name)

    def test_existing_library_or_sidecar_refused_before_expensive_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'test5.r406-library.jar'; paths = producer.paths_for(out)
            for p in paths.values():
                p.write_bytes(b'owner')
                with patch.object(producer, 'references', side_effect=AssertionError('must refuse first')):
                    with self.assertRaisesRegex(ValueError, 'exists'):
                        producer.build(out)
                self.assertEqual(p.read_bytes(), b'owner'); p.unlink()
            paths['report'].symlink_to(Path(tmp)/'absent')
            with self.assertRaisesRegex(ValueError, 'exists'):
                producer.build(out)

    def test_cli_internal_success_is_exit_two_not_full_port_pass(self):
        report = {'result':producer.RESULT,'summary':{},'compilation':{'self_test':{}},'release_gate':{'full_conversion_complete':False}}
        with patch.object(producer, 'build', return_value=report), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(producer.main(['build','--output','x.r406-library.jar']), 2)
        with patch.object(producer, 'build', side_effect=ValueError('refused')), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(producer.main(['build','--output','x.mcpack']), 1)
        with patch.object(producer, 'prepare', return_value={}), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(producer.main(['prepare']), 0)

    def test_compile_test_subprocess_has_no_inherited_credential_environment(self):
        class Result:
            returncode = 0
            stdout = b'{}'
            stderr = b''
        with tempfile.TemporaryDirectory() as tmp, patch.object(producer.subprocess, 'run', return_value=Result()) as run:
            self.assertEqual(producer.run(['java','-version'], tmp), b'{}')
            self.assertEqual(set(run.call_args.kwargs['env']), {'PATH','HOME','LANG','LC_ALL'})
            self.assertEqual(run.call_args.kwargs['env']['HOME'], tmp)

    def test_compile_failure_does_not_look_like_success(self):
        class Result:
            returncode = 1
            stdout = b'compile'
            stderr = b'failure'
        with tempfile.TemporaryDirectory() as tmp, patch.object(producer.subprocess, 'run', return_value=Result()):
            with self.assertRaisesRegex(ValueError, 'compilefailure'):
                producer.run(['java'], tmp)


class R406GraphGenerationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before, cls.display = producer.inputs()
        cls.source, cls.vectors = producer.generated_catalog()

    def test_full_source_graph_and_separate_16_property_identifiers(self):
        text = self.source.decode()
        self.assertEqual(text.count('entries.add('), 1135)
        self.assertNotIn('"ia_port:me_', text)
        self.assertEqual(text.count('"ia_port:me4_'), 1075)
        self.assertIn('new DisplayPose.Limits(128f, 16f)', text)
        self.assertIn('10011.0f', text)
        self.assertNotIn('register', text.lower())

    def test_source_identity_and_all_whole_holds_are_written_without_loss(self):
        text = self.source.decode()
        for row in self.display['actors']:
            self.assertIn(json.dumps(row['source_model']), text)
            self.assertIn(json.dumps(row['source_model_sha256']), text)
            for reason in row['held_reasons']:
                self.assertIn(json.dumps(reason), text)
        self.assertEqual(sum(bool(row['held_reasons']) for row in self.display['actors']), 49)

    def test_independent_boundary_vectors_retain_all_float_bits_and_default_rgb(self):
        old = producer.actors.boundary_vectors(self.before['source_graph'], self.before['actors'])
        self.assertEqual(self.vectors, old.replace(b'ia_port:me_', b'ia_port:me4_'))
        lines = self.vectors.decode().splitlines()
        self.assertEqual(len(lines), 6823)
        self.assertTrue(any(row.startswith('7fc00000\t') for row in lines))
        self.assertTrue(any(row.startswith('7f800000\t') for row in lines))
        self.assertTrue(any(row.startswith('ff800000\t') for row in lines))

    def test_duplicate_missing_or_different_actor_inventory_refused(self):
        for change in ['duplicate','missing','context']:
            before, display = deepcopy(self.before), deepcopy(self.display)
            if change == 'duplicate': display['actors'].append(deepcopy(display['actors'][0]))
            elif change == 'missing': display['actors'].pop()
            else: display['actors'][0]['context_id'] = 'f'*32
            with self.subTest(change=change), patch.object(producer, 'inputs', return_value=(before, display)):
                with self.assertRaisesRegex(ValueError, 'inventory'):
                    producer.generated_catalog()

    def test_changed_source_name_hash_or_held_reason_refused(self):
        for key, value in [('source_model','modelengine:other'),('source_model_sha256','a'*64),('held_reasons',['changed'])]:
            display = deepcopy(self.display); display['actors'][0][key] = value
            with self.subTest(key=key), patch.object(producer, 'inputs', return_value=(self.before, display)):
                with self.assertRaisesRegex(ValueError, 'identity/holds'):
                    producer.generated_catalog()

    def test_old_actor_abi_or_wrong_property_envelope_refused(self):
        display = deepcopy(self.display); display['actors'][0]['native_identifier'] = 'ia_port:me_'+display['actors'][0]['context_id']
        with patch.object(producer, 'inputs', return_value=(self.before, display)):
            with self.assertRaisesRegex(ValueError, 'actor ABI'):
                producer.generated_catalog()
        for key, value in [('property_count',13),('position_pixels_limit',129.0),('accepted_item_display_contexts',['GUI'])]:
            display = deepcopy(self.display); display['native_contract'][key] = value
            with self.subTest(key=key), patch.object(producer, 'inputs', return_value=(self.before, display)):
                with self.assertRaisesRegex(ValueError, 'contract'):
                    producer.generated_catalog()


_READY = ((producer.runtime.CACHE/'java-runtime/bin/java').is_file()
          and (producer.CACHE/'spigot-api-1.20.1-compile-only.jar').is_file()
          and (producer.CACHE/'spigot-api-1.20.1-comparison.jar').is_file()
          and (producer.ROOT/producer.references()['owner_jar']['cache']).is_file())


@unittest.skipUnless(_READY, 'Explicit producer prepare required for actual-owner-JAR/compile-SDK tests')
class ActualR406ProducerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(); cls.root = Path(cls.temp.name)
        cls.one = cls.root/'explicit/test5.r406-library.jar'; cls.two = cls.root/'offline/test5.r406-library.jar'
        # Network patch covers Python preparation paths. The JVM runs only the
        # stated API/data-holder self tests; no server/client bootstrap occurs.
        with patch.object(socket, 'socket', side_effect=AssertionError('offline build must not download')):
            cls.report = producer.build(cls.one)
            cls.second = producer.build(cls.two, producer.owner_jar())
        with zipfile.ZipFile(cls.one) as jar:
            cls.files = {name:jar.read(name) for name in jar.namelist()}

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_two_offline_compiles_and_reports_are_byte_identical(self):
        self.assertEqual(self.report, self.second)
        for key, path in producer.paths_for(self.one).items():
            self.assertEqual(path.read_bytes(), producer.paths_for(self.two)[key].read_bytes())

    def test_actual_r406_and_bukkit_classes_compile_without_stubs(self):
        row = self.report['compilation']
        self.assertTrue(row['actual_owner_jar_compiled_against'])
        self.assertTrue(row['actual_owner_data_holders_exercised'])
        self.assertFalse(row['modelengine_or_bukkit_api_stubs'])
        self.assertFalse(row['plugin_entrypoint_or_nms_parser_started'])
        self.assertFalse(row['installed_runtime_or_client_tested'])
        self.assertEqual(row['self_test']['cases'], 45)
        self.assertEqual(row['self_test']['checks'], 28637)
        self.assertEqual(row['self_test']['boundary_vectors'], 6823)

    def test_only_own_release_17_classes_no_premium_or_sdk_redistribution(self):
        classes = [(name, raw) for name, raw in self.files.items() if name.endswith('.class')]
        self.assertEqual(len(classes), self.report['compilation']['library_classes'])
        self.assertGreater(len(classes), 34)
        for name, raw in classes:
            self.assertTrue(name.startswith('org/itemsadder/port/'))
            self.assertEqual(producer.headers.class_record(raw)['major'], 61)
        self.assertFalse(any('SelfTest' in name or name.startswith(('com/ticxo/','org/bukkit/','org/joml/','org/geysermc/')) for name in self.files))
        self.assertNotIn('plugin.yml', self.files)
        self.assertNotIn('extension.yml', self.files)
        self.assertIn('NOT-INSTALLABLE.txt', self.files)

    def test_new_producer_does_not_claim_full_item_or_native_coverage(self):
        report = self.report
        self.assertEqual(report['summary'], {'source_graph_entries':1135,'source_pieces':1124,'native_target_bindings':1075,'whole_actor_holds':49,'property_abi':16,'active_registrations':0})
        for key in ['full_conversion_complete','installable_plugin','mcpack_created','server_modified','existing_model_factories_intercepted','java_assets_modified','native_client_tested']:
            self.assertFalse(report['release_gate'][key])
        self.assertGreaterEqual(len(report['release_gate']['remaining']), 5)

    def test_both_sdk_public_surfaces_actually_cross_checked(self):
        self.assertEqual(len(producer.checked_sdks()), 2)
        self.assertEqual(producer.owner_jar().stat().st_size, 2333728)

    def test_live_sources_match_compiled_receipt(self):
        for name, sha256 in self.report['compilation']['source_hashes'].items():
            self.assertEqual(producer.digest((producer.ROOT/name).read_bytes()), sha256)
        body, vectors = producer.generated_catalog()
        self.assertEqual(producer.digest(body), self.report['compilation']['generated_catalog_sha256'])
        self.assertEqual(producer.digest(vectors), self.report['compilation']['boundary_vectors_sha256'])


if __name__ == '__main__':
    unittest.main()
