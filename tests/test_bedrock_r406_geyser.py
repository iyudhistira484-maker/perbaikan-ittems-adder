from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path
import socket
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import bedrock_r406_geyser as geyser
import bedrock_r406_producer as producer
import bedrock_runtime_bridge as runtime


class GeyserRegistrationCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.refs, cls.before, cls.display, cls.generated, cls.vectors, cls.sources = geyser.sources()
        cls.raw, cls.manifest = geyser.registration_manifest(
            cls.display, runtime.references()['source_bundle'], cls.refs['repositories'])

    def test_pins_exact_geyser_source_and_preserves_complete_graph(self):
        upstream = next(row for row in self.refs['repositories'] if row['repository']=='GeyserMC/Geyser')
        self.assertEqual(upstream['commit'], 'dad26db885a0a5ef53f244a4e1b635b5f275d7a2')
        self.assertEqual(len(self.before['source_graph']['entries']), 1135)
        self.assertEqual(len(self.display['actors']), 1124)
        self.assertEqual(len(self.vectors.decode().splitlines()), 6823)
        self.assertFalse(self.manifest['gates']['installed_geyser_binary_tested'])
        self.assertFalse(self.manifest['gates']['full_mcpack'])
        event_contract=self.manifest['modelengine_event_contract']
        self.assertEqual(event_contract['owner_jar_sha256'],producer.references()['owner_jar']['sha256'])
        self.assertEqual(event_contract['priority'],'MONITOR')
        self.assertTrue(event_contract['ignore_cancelled'])
        self.assertTrue(event_contract['notification_only'])
        self.assertFalse(event_contract['renderer_factory_interception'])
        self.assertFalse(event_contract['server_plugin_manager_dispatch_tested'])
        self.assertFalse(self.manifest['gates']['modelengine_event_listener_bootstrapped'])
        self.assertFalse(self.manifest['gates']['modelengine_server_event_dispatch_tested'])
        self.assertFalse(self.manifest['gates']['existing_model_factories_intercepted'])
        transport=self.manifest['snapshot_transport_contract']
        self.assertEqual(transport['projector'],'R406GeyserSnapshotTransport')
        self.assertIn('bounded FIFO drain',transport['input'])
        self.assertIn('pre-spawn',transport['carrier_factory'])
        self.assertTrue(self.manifest['gates']['snapshot_transport_compiled'])
        self.assertTrue(self.manifest['gates']['supported_carrier_factory_implemented'])
        self.assertFalse(self.manifest['gates']['bukkit_carrier_factory_server_tested'])
        self.assertTrue(transport['carrier_spawner_included'])
        self.assertFalse(transport['carrier_factory_server_tested'])
        self.assertIn('R406BukkitArmorStandCarrierFactory', transport['carrier_factory'])
        subscription=self.manifest['geyser_api_subscription_contract']
        self.assertTrue(subscription['subscription_helper_included'])
        self.assertFalse(subscription['registered_during_build'])
        self.assertTrue(subscription['lifecycle_definition_subscription_must_precede_geyser_startup'])
        self.assertIn('SessionJoinEvent', subscription['subscribed_events'])
        self.assertIn('SessionDisconnectEvent', subscription['subscribed_events'])
        self.assertIn('stale connection identity', subscription['join_callback_thread'])

    def test_registration_lists_1075_exact_native_files_and_all_49_whole_holds(self):
        counts=self.manifest['counts']
        self.assertEqual(counts, {'source_graph_entries':1135,'source_pieces':1124,
            'native_custom_entity_definitions':1075,'whole_holds':49,'properties_per_definition':16,'registered_during_build':0})
        self.assertEqual(len(self.manifest['actors']),1124)
        by_id=[row for row in self.manifest['actors'] if row['bedrock_identifier']]
        held=[row for row in self.manifest['actors'] if row['held_reasons']]
        self.assertEqual(len(by_id),1075);self.assertEqual(len(held),49)
        self.assertEqual(len({row['bedrock_identifier'] for row in by_id}),1075)
        for row in by_id:
            self.assertEqual(row['bedrock_identifier'],'ia_port:me4_'+row['context_id'])
            self.assertEqual(set(row['resource_files']),{'controllers','entity','geometry'})
            for record in row['resource_files'].values():
                self.assertGreater(record['bytes'],0)
                self.assertRegex(record['sha256'],r'^[0-9a-f]{64}$')
        self.assertTrue(all(row['bedrock_identifier'] is None and not row['resource_files'] for row in held))

    def test_16_property_contract_is_exact_and_separate_from_old_13_abi(self):
        contract=self.manifest['property_contract']
        self.assertEqual(contract['float_names'], list(geyser.FLOAT_NAMES))
        self.assertEqual(contract['integer_rgb_names'], list(geyser.COLOR_NAMES))
        self.assertEqual(len(contract['float_names'])+len(contract['integer_rgb_names'])+1,16)
        self.assertEqual(contract['initial_visibility'],False)
        self.assertTrue(contract['no_clamping'])
        self.assertEqual(self.manifest['spawn_contract']['carrier_identifier'],'minecraft:armor_stand')
        self.assertTrue(self.manifest['spawn_contract']['carrier_selected'])
        self.assertTrue(self.manifest['spawn_contract']['carrier_factory_included'])
        self.assertFalse(self.manifest['spawn_contract']['carrier_factory_invoked_during_build'])
        self.assertEqual(set(self.manifest['spawn_contract']['unsupported_java_types']),
                         {'minecraft:item_display','minecraft:block_display','minecraft:marker'})
        self.assertFalse(self.manifest['spawn_contract']['carrier_created_by_this_build'])

    def test_held_actor_cannot_silently_acquire_resources_or_definition(self):
        actor=next(row for row in self.display['actors'] if row['held_reasons'])
        copied=json.loads(json.dumps(self.display));record=next(row for row in copied['actors'] if row['context_id']==actor['context_id'])
        record['native_identifier']='ia_port:me4_'+record['context_id']
        with self.assertRaisesRegex(ValueError,'partial/native file binding'):
            geyser.registration_manifest(copied,runtime.references()['source_bundle'],self.refs['repositories'])

    def test_no_plugin_or_mcpack_file_name_is_accepted(self):
        for name in ['pack.mcpack','geyser.jar','bridge.zip','support.runtime-library.jar']:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError,'r406-geyser-library'):
                geyser.paths_for(name)

    def test_environment_for_compiler_is_minimal_not_inherited(self):
        with patch.dict('os.environ',{'PTERODACTYL_API_KEY':'must-not-pass','GITHUB_TOKEN':'must-not-pass'},clear=False):
            env=geyser.clean_env(Path('/tmp/r406-geyser-test-home'))
        self.assertEqual(set(env),{'PATH','HOME','LANG','LC_ALL'})
        self.assertNotIn('PTERODACTYL_API_KEY',env);self.assertNotIn('GITHUB_TOKEN',env)


_READY=(
    (runtime.CACHE/'java-runtime/bin/java').is_file()
    and (producer.CACHE/'spigot-api-1.20.1-compile-only.jar').is_file()
    and (producer.CACHE/'spigot-api-1.20.1-comparison.jar').is_file()
    and (producer.ROOT/producer.references()['owner_jar']['cache']).is_file()
)


@unittest.skipUnless(_READY,'Explicit pinned producer prepare required for genuine owner/API build tests')
class ActualGeyserPublicApiBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='bedrock-r406-geyser-test-')
        root=Path(cls.temp.name);cls.a=root/'a/test5.r406-geyser-library.jar';cls.b=root/'b/test5.r406-geyser-library.jar'
        cls.reg_a=root/'a/test5.registration.json';cls.reg_b=root/'b/test5.registration.json'
        # The public API source bundle, owner JAR, SDK mirrors, and compiler are
        # already cached and hash-pinned. No socket/network action is allowed.
        with patch.object(socket,'socket',side_effect=AssertionError('offline Geyser build attempted network')):
            cls.first=geyser.build(cls.a,cls.reg_a)
            cls.second=geyser.build(cls.b,cls.reg_b)
        cls.files={}
        with zipfile.ZipFile(cls.a) as archive:
            cls.files={name:archive.read(name) for name in archive.namelist()}

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_two_offline_builds_and_all_sidecars_are_byte_identical(self):
        self.assertEqual(self.first,self.second)
        for left,right in zip(geyser.paths_for(self.a,self.reg_a).values(),geyser.paths_for(self.b,self.reg_b).values()):
            self.assertEqual(left.read_bytes(),right.read_bytes())
        self.assertEqual(hashlib.sha256(self.a.read_bytes()).hexdigest(),self.first['library']['sha256'])

    def test_only_java17_project_classes_are_packaged(self):
        classes=[name for name in self.files if name.endswith('.class')]
        self.assertEqual(len(classes),76)
        self.assertEqual(len(classes),self.first['library']['class_count'])
        for name in classes:
            self.assertTrue(name.startswith('org/itemsadder/port/'))
            raw=self.files[name]
            self.assertEqual(raw[:4],b'\xca\xfe\xba\xbe')
            self.assertEqual(int.from_bytes(raw[6:8],'big'),61)
        self.assertFalse(any(name.startswith(('org/geysermc/','com/ticxo/','org/bukkit/','org/joml/')) for name in self.files))
        self.assertNotIn('plugin.yml',self.files);self.assertNotIn('extension.yml',self.files)
        self.assertIn('NOT-INSTALLABLE.txt',self.files)

    def test_real_pinned_source_api_compilation_and_16_property_transport_self_test(self):
        compilation=self.first['geyser_public_api_compilation']
        self.assertEqual(compilation['commit'],'dad26db885a0a5ef53f244a4e1b635b5f275d7a2')
        self.assertTrue(compilation['source_api_only_no_geyser_core_binary'])
        self.assertFalse(compilation['annotation_processors_enabled'])
        self.assertEqual(compilation['self_test']['cases'],7)
        self.assertEqual(compilation['self_test']['checks'],321)
        self.assertEqual(compilation['self_test']['native_actor_registrations'],1075)
        self.assertFalse(compilation['self_test']['server_or_client_started'])
        snapshot=compilation['snapshot_transport_self_test']
        self.assertEqual(snapshot['result'],'R406_FRAME_TO_GEYSER_CARRIER_ROUTE_PROJECTION_TESTS_PASSED_NOT_CARRIER_SPAWNER_OR_LIVE_SERVER')
        self.assertEqual(snapshot['cases'],7)
        self.assertEqual(snapshot['checks'],28)
        self.assertFalse(snapshot['server_or_client_started'])
        self.assertFalse(compilation['snapshot_transport_live_carrier_spawn_tested'])
        pipeline=compilation['modelengine_to_geyser_pipeline_self_test']
        self.assertEqual(pipeline['result'],'R406_MODELENGINE_PRODUCER_QUEUE_TO_GEYSER_CARRIER_PIPELINE_TESTS_PASSED_NOT_LIVE_SERVER_OR_CLIENT')
        self.assertEqual(pipeline['cases'],2)
        self.assertEqual(pipeline['checks'],13)
        self.assertFalse(pipeline['server_or_client_started'])
        self.assertTrue(compilation['modelengine_to_geyser_pipeline_carrier_factory_is_test_double'])
        self.assertFalse(compilation['modelengine_to_geyser_pipeline_live_carrier_spawn_tested'])
        carrier=compilation['bukkit_carrier_factory_self_test']
        self.assertEqual(carrier['result'],'R406_BUKKIT_ARMOR_STAND_CARRIER_FACTORY_CONTRACT_TESTS_PASSED_NOT_LIVE_BUKKIT_GEYSER_OR_BEDROCK')
        self.assertEqual(carrier['cases'],8)
        self.assertEqual(carrier['checks'],36)
        self.assertFalse(carrier['server_or_client_started'])
        self.assertFalse(compilation['bukkit_carrier_spawn_tested_with_server'])
        subscriptions=compilation['geyser_api_subscription_self_test']
        self.assertEqual(subscriptions['result'],'PINNED_GEYSER_PUBLIC_EVENT_SUBSCRIPTION_TESTS_PASSED_NOT_LIVE_GEYSER_STARTUP_OR_SERVER')
        self.assertEqual(subscriptions['cases'],3)
        self.assertEqual(subscriptions['checks'],24)
        self.assertFalse(subscriptions['server_or_client_started'])
        self.assertFalse(compilation['geyser_api_subscriptions_bootstrapped'])

    def test_registration_manifest_is_embedded_and_separate_sidecar_matches(self):
        embedded=self.files['META-INF/r406-geyser-registration.json']
        sidecar=geyser.paths_for(self.a,self.reg_a)['registration'].read_bytes()
        self.assertEqual(embedded,sidecar)
        manifest=json.loads(embedded)
        self.assertEqual(manifest['counts']['native_custom_entity_definitions'],1075)
        self.assertEqual(manifest['counts']['whole_holds'],49)
        self.assertEqual(manifest['counts']['registered_during_build'],0)
        self.assertTrue(manifest['snapshot_transport_contract']['carrier_spawner_included'])
        self.assertFalse(manifest['snapshot_transport_contract']['carrier_factory_server_tested'])
        self.assertTrue(manifest['geyser_api_subscription_contract']['subscription_helper_included'])
        self.assertFalse(manifest['geyser_api_subscription_contract']['host_bootstrap_included'])
        self.assertFalse(manifest['gates']['full_mcpack'])
        self.assertTrue(manifest['gates']['supported_carrier_factory_implemented'])
        self.assertFalse(manifest['gates']['bukkit_carrier_factory_server_tested'])

    def test_actual_r406_add_remove_event_adapter_is_tested_without_server_dispatch(self):
        compilation=self.first['geyser_public_api_compilation']
        result=compilation['modelengine_event_self_test']
        self.assertEqual(result['result'],'PINNED_R406_MODELENGINE_ADD_REMOVE_EVENT_ADAPTER_TESTS_PASSED_NOT_SERVER_FACTORY_OR_GEYSER_RUNTIME')
        self.assertEqual(result['cases'],6)
        self.assertEqual(result['checks'],44)
        self.assertFalse(compilation['modelengine_server_event_dispatch_tested'])
        event_contract=json.loads(self.files['META-INF/r406-geyser-registration.json'])['modelengine_event_contract']
        self.assertEqual(event_contract['add_event'],'com.ticxo.modelengine.api.events.AddModelEvent')
        self.assertEqual(event_contract['remove_event'],'com.ticxo.modelengine.api.events.RemoveModelEvent')
        self.assertTrue(self.first['release_gate']['modelengine_add_remove_event_observer_compiled'])
        self.assertFalse(self.first['release_gate']['modelengine_event_listener_bootstrapped'])
        self.assertFalse(self.first['release_gate']['existing_model_factories_intercepted'])

    def test_stage_and_server_gates_remain_closed(self):
        gate=self.first['release_gate']
        self.assertFalse(gate['full_conversion_complete']);self.assertFalse(gate['mcpack_created'])
        self.assertFalse(gate['installable_plugin_or_extension']);self.assertFalse(gate['live_geyser_registered'])
        self.assertFalse(gate['server_modified']);self.assertFalse(gate['native_client_tested'])
        self.assertTrue(gate['modelengine_add_remove_event_observer_compiled'])
        self.assertTrue(gate['snapshot_transport_compiled'])
        self.assertTrue(gate['supported_carrier_factory_implemented'])
        self.assertFalse(gate['bukkit_carrier_factory_server_tested'])
        self.assertTrue(gate['geyser_api_subscriptions_compiled'])
        self.assertFalse(gate['geyser_api_subscriptions_bootstrapped'])
        self.assertFalse(gate['server_carrier_created_or_spawned'])
        self.assertFalse(gate['modelengine_event_listener_bootstrapped'])
        self.assertFalse(gate['modelengine_server_event_dispatch_tested'])
        self.assertFalse(gate['existing_model_factories_intercepted'])
        self.assertEqual(gate['active_registrations'],0)


if __name__=='__main__':
    unittest.main()
