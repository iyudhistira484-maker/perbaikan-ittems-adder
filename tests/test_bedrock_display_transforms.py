import contextlib
from copy import deepcopy
import gzip
import io
import json
import math
from pathlib import Path
import socket
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import bedrock_display_transforms as display


def documents():
    cid = 'a'*32
    return {'entity': {'format_version': '1.10.0', 'minecraft:client_entity': {'description': {
        'identifier': 'ia_port:me_'+cid, 'geometry': {'p_0': 'geometry.ia_actor_'+cid+'_0'},
        'textures': {'original': 'textures/source'}, 'materials': {'p_0': 'ia_actor_cutout'},
        'animations': {'pose': display.actors.POSE_ANIMATION}, 'scripts': {'animate': ['pose'], 'pre_animation': ['variable.original_clock = 1;']},
        'render_controllers': [{'controller.render.ia_actor_'+cid+'_0': "query.property('ia_port:visible')"}]}}},
        'geometry': {'format_version': '1.21.0', 'minecraft:geometry': [{'description': {
            'identifier': 'geometry.ia_actor_'+cid+'_0', 'texture_width': 16, 'texture_height': 16,
            'visible_bounds_width': 500, 'visible_bounds_height': 500, 'visible_bounds_offset': [0,0,0]},
            'bones': [{'name': 'ia_pose', 'pivot': [0,0,0], 'cubes': [{'origin': [-1,2,3], 'size': [4,5,6],
                'pivot': [0,0,0], 'rotation': [0,0,22.5], 'uv': {'north': {'uv': [2,3], 'uv_size': [4,-5], 'uv_rotation': 270}}}]}]}]},
        'controllers': {'format_version': '1.8.0', 'render_controllers': {'controller.render.ia_actor_'+cid+'_0': {
            'geometry': 'geometry.p_0', 'materials': [{'*': 'material.p_0'}], 'textures': ['texture.original'],
            'color': {'r': "query.property('ia_port:red') / 255.0", 'g': 1, 'b': 1, 'a': 1}}}}}


class DisplayContractTests(unittest.TestCase):
    def test_reference_is_pinned_and_explicit_about_sample_and_native_limits(self):
        ref = display.references(); self.assertEqual(ref['native_contract']['property_count'], 16)
        self.assertEqual(ref['native_contract']['accepted_item_display_contexts'], ['NONE','FIXED'])
        self.assertFalse(ref['policy']['full_conversion_complete']); self.assertFalse(ref['policy']['installed_plugin_jars_tested'])
        self.assertFalse(ref['native_contract']['world_billboard_or_interpolation_inferred'])
        self.assertIn('not an installed ModelEngine producer', ref['scope'])
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/'display-references.json').write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'identity'): display.references(tmp)

    def test_original_math_bundle_retains_git_blob_identity_and_license(self):
        source = display.math_sources(); self.assertEqual(len(source['files']), 90)
        self.assertEqual(sum(p.endswith('.java') for p in source['files']), 88)
        self.assertIn('Permission is hereby granted', source['files']['LICENSE']['content'])
        self.assertIn('public Matrix4f rotate(Quaternionfc', source['files']['src/main/java/org/joml/Matrix4f.java']['content'])
        self.assertIn('build.gradle', source['files'])  # retained as data, never executed

    def test_source_preprocessor_respects_nested_conditions_and_else(self):
        text = 'a\n//#ifdef __HAS_NIO__\nb\n//#ifdef __HAS_JVMCI__\nno\n//#else\nc\n//#endif\n//#else\nno2\n//#endif\nd\n'
        self.assertEqual(display.preprocess(text), 'a\nb\nc\nd\n')
        self.assertEqual(display.preprocess('//#ifdef __HAS_JVMCI__\n//#ifdef __HAS_NIO__\nno\n//#endif\n//#endif\n'), '')

    def test_source_preprocessor_refuses_unknown_or_unbalanced_grammar(self):
        for text in ['//#include arbitrary\n', '//#ifdef UNKNOWN\n', '//#else\n', '//#endif\n', '//#ifdef __HAS_NIO__\n',
                     '//#ifdef __HAS_NIO__\n//#else\n//#else\n//#endif\n']:
            with self.subTest(text=text), self.assertRaises(ValueError): display.preprocess(text)

    def test_animation_uses_twelve_independent_float_channels_with_no_multi_axis_rotation(self):
        animation = display.pose_animation()['animations'][display.ANIMATION]
        self.assertTrue(animation['loop']); bones = animation['bones']; self.assertEqual(len(bones), 8)
        observed = []
        for name, row in bones.items():
            key = next(iter(row)); values = row[key]
            if key == 'rotation': self.assertEqual(sum(v != 0 for v in values), 1)
            observed.extend(v for v in values if isinstance(v,str))
        self.assertEqual(set(observed), {f"query.property('ia_port:{n}')" for n in display.FLOATS})
        self.assertEqual(len(observed),12)
        self.assertNotIn('ia_dp_item', bones)  # static inner Y basis is not overwritten

    def test_native_hierarchy_has_scale_between_two_separate_rotation_chains(self):
        result, count = display.transform_documents(documents(), 'a'*32); self.assertEqual(count,1)
        bones = result['geometry']['minecraft:geometry'][0]['bones']
        self.assertEqual([b['name'] for b in bones], list(display.BONES))
        self.assertEqual(bones[4]['name'], 'ia_dp_scale')
        self.assertEqual(bones[-1]['rotation'], [0,-180,0])
        for i,b in enumerate(bones):
            self.assertEqual(b['pivot'],[0,0,0]); self.assertEqual(b.get('parent'), display.BONES[i-1] if i else None)
        self.assertTrue(all('cubes' not in b for b in bones[:-1]))

    def test_all_mesh_uv_culling_materials_tints_and_texture_clocks_are_unchanged(self):
        source = documents(); snapshot = deepcopy(source); converted,_=display.transform_documents(source,'a'*32)
        self.assertEqual(source,snapshot)
        source_geo=source['geometry']['minecraft:geometry'][0]; new_geo=converted['geometry']['minecraft:geometry'][0]
        self.assertEqual(source_geo['bones'][0]['cubes'],new_geo['bones'][-1]['cubes'])
        self.assertEqual({k:v for k,v in source_geo['description'].items() if k!='identifier'},
                         {k:v for k,v in new_geo['description'].items() if k!='identifier'})
        a=source['entity']['minecraft:client_entity']['description']; b=converted['entity']['minecraft:client_entity']['description']
        for key in ['scripts','materials','textures']: self.assertEqual(a[key],b[key])
        self.assertEqual(list(source['controllers']['render_controllers'].values()),list(converted['controllers']['render_controllers'].values()))

    def test_distinct_actor_geometry_controller_and_animation_names_prevent_old_abi_alias(self):
        new,_=display.transform_documents(documents(),'a'*32); desc=new['entity']['minecraft:client_entity']['description']
        self.assertEqual(desc['identifier'],'ia_port:me4_'+'a'*32)
        self.assertEqual(desc['animations']['pose'],display.ANIMATION)
        self.assertTrue(all(v.startswith('geometry.ia_me4_') for v in desc['geometry'].values()))
        self.assertTrue(all(k.startswith('controller.render.ia_me4_') for k in new['controllers']['render_controllers']))

    def test_invalid_context_old_identifier_or_unreviewed_bone_shape_rejected(self):
        for cid in ['a'*31,'A'*32,'../'+'a'*29]:
            with self.assertRaises(ValueError): display.transform_documents(documents(),cid)
        for kind in ['id','pose','bone','pivot','extra']:
            src=documents(); desc=src['entity']['minecraft:client_entity']['description']; bone=src['geometry']['minecraft:geometry'][0]['bones'][0]
            if kind=='id': desc['identifier']='ia_port:other'
            if kind=='pose': desc['animations']['pose']='animation.unknown'
            if kind=='bone': bone['name']='other'
            if kind=='pivot': bone['pivot']=[0,8,0]
            if kind=='extra': bone['scale']=[1,1,1]
            with self.subTest(kind=kind), self.assertRaises(ValueError): display.transform_documents(src,'a'*32)

    def test_each_source_part_gets_its_own_full_hierarchy_not_merged_geometry(self):
        src=documents(); more=deepcopy(src['geometry']['minecraft:geometry'][0]); more['description']['identifier']+='b'
        src['geometry']['minecraft:geometry'].append(more)
        result,count=display.transform_documents(src,'a'*32)
        self.assertEqual(count,2); self.assertEqual(len(result['geometry']['minecraft:geometry']),2)
        self.assertTrue(all(len(g['bones'])==9 for g in result['geometry']['minecraft:geometry']))

    def test_output_suffix_and_existing_sidecars_refused_before_expensive_work(self):
        for name in ['full.mcpack','plugin.jar','full.zip','x.tar.gz']:
            with self.assertRaises(ValueError): display.paths_for(name)
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'x.display-stage.tar.gz'; paths=display.paths_for(out)
            for field in ['archive','report','index']:
                paths[field].write_bytes(b'owner')
                with patch.object(display,'references',side_effect=AssertionError('must refuse first')),self.assertRaisesRegex(ValueError,'exists'): display.build_stage(out)
                self.assertEqual(paths[field].read_bytes(),b'owner'); paths[field].unlink()
            paths['index'].symlink_to(Path(tmp)/'missing')
            with self.assertRaisesRegex(ValueError,'exists'): display.build_stage(out)

    def test_unpinned_parent_refused_without_extracting_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'fake.actor-stage.tar.gz'; path.write_bytes(b'not a tar')
            with self.assertRaisesRegex(ValueError,'exact regular'): display.read_parent(path)
            linked=Path(tmp)/'link.actor-stage.tar.gz'; linked.symlink_to(path)
            with self.assertRaisesRegex(ValueError,'exact regular'): display.read_parent(linked)

    def test_cli_distinguishes_successful_internal_stage_from_failed_build(self):
        receipt={'result':display.RESULT,'summary':{},'release_gate':{'full_conversion_complete':False}}
        with patch.object(display,'build_stage',return_value=receipt),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(display.main(['--output','x.display-stage.tar.gz']),2)
        with patch.object(display,'build_stage',side_effect=ValueError('refused')),contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(display.main(['--output','x.mcpack']),1)


@unittest.skipUnless((display.runtime.CACHE/'java-runtime/bin/java').is_file(), 'Explicit runtime prepare required for genuine compile/build integration')
class FullSourceDisplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(); cls.root=Path(cls.temp.name)
        # A verified cache avoids rebuilding the expensive historical baseline
        # twice. The SECOND display build below always reconstructs it offline,
        # so both paths remain exercised even when this cache is available.
        cached=display.ROOT/'build/bedrock-conversion/final/test5-native-actors.actor-stage.tar.gz'
        cls.parent=cached if cached.exists() else cls.root/'source/test5-native-actors.actor-stage.tar.gz'
        with patch.object(socket,'socket',side_effect=AssertionError('offline build must not connect')):
            if cls.parent != cached: display.actors.build_stage(cls.parent)
            cls.contents,cls.parent_ledger=display.read_parent(cls.parent)
            cls.first=cls.root/'explicit/sample.display-stage.tar.gz'; cls.second=cls.root/'rebuilt/sample.display-stage.tar.gz'
            cls.report=display.build_stage(cls.first,cls.parent)
            cls.rebuilt_report=display.build_stage(cls.second)
        cls.paths=display.paths_for(cls.first)
        cls.output={}
        with tarfile.open(cls.first,'r:gz') as tar:
            for m in tar: cls.output[m.name]=tar.extractfile(m).read()
        cls.ledger=json.loads(cls.output['display-stage.json'])

    @classmethod
    def tearDownClass(cls): cls.temp.cleanup()

    def test_explicit_parent_and_offline_reconstruction_are_byte_identical(self):
        for key,path in self.paths.items():
            self.assertEqual(path.read_bytes(),display.paths_for(self.second)[key].read_bytes(),key)
        self.assertEqual(self.report,self.rebuilt_report)

    def test_real_compiler_joml_reference_and_public_api_tests_pass(self):
        row=self.report['compilation']; result=row['self_test']
        self.assertEqual(row['api_reference_classes'],399); self.assertEqual(row['math_reference_classes'],118)
        self.assertEqual(row['library_classes'],6); self.assertEqual(result['cases'],11)
        self.assertEqual(result['samples'],20042); self.assertEqual(result['points'],160336)
        self.assertLess(result['maximum_pixel_error_on_test_points'],.003)
        self.assertLess(result['maximum_linear_coefficient_error'],.00002)
        self.assertFalse(row['modelengine_api_stubs_compiled']); self.assertFalse(row['installed_modelengine_or_geyser_tested'])

    def test_all_1075_hierarchies_keep_each_cube_and_uv_byte_numeric_identical(self):
        before={r['context_id']:r for r in self.parent_ledger['actors']}; faces=0; parts=0
        for row in self.ledger['actors']:
            if not row['native_identifier']: continue
            original=json.loads(self.contents[before[row['context_id']]['files']['geometry']['path']])['minecraft:geometry']
            converted=json.loads(self.output[row['files']['geometry']['path']])['minecraft:geometry']
            self.assertEqual(len(original),len(converted))
            for a,b in zip(original,converted):
                self.assertEqual(a['bones'][0]['cubes'],b['bones'][-1]['cubes'])
                self.assertEqual([bone['name'] for bone in b['bones']],list(display.BONES))
                faces+=sum(len(c['uv']) for c in b['bones'][-1]['cubes']); parts+=1
        self.assertEqual(faces,14923); self.assertEqual(parts,1185)

    def test_all_49_whole_holds_and_all_source_graph_leaves_preserved(self):
        before={r['context_id']:r for r in self.parent_ledger['actors']}; holds=0
        self.assertEqual(len(self.ledger['actors']),1124)
        for row in self.ledger['actors']:
            old=before[row['context_id']]; self.assertEqual(row['held_reasons'],old['held_reasons'])
            if row['held_reasons']:
                holds+=1; self.assertIsNone(row['native_identifier']); self.assertEqual(row['files'],{})
        self.assertEqual(holds,49)
        bindings=json.loads(self.output['runtime/display-bindings.json'])
        self.assertEqual(bindings['complete_source_graph'],self.parent_ledger['source_graph'])
        self.assertEqual(len(bindings['complete_source_graph']['entries']),1135)
        self.assertTrue(bindings['not_a_live_registration'])

    def test_every_carried_original_texture_frame_model_and_runtime_file_identical(self):
        for name,record in self.ledger['preserved_prior_files'].items():
            self.assertEqual(self.output[name],self.contents[name],name)
            self.assertEqual(display.digest(self.output[name]),record['sha256'])
        self.assertEqual(sum(n.startswith('source_models/') for n in self.output),1124)
        for texture in self.parent_ledger['textures']:
            self.assertEqual(display.digest(self.output[texture['original_copy']]),texture['source_sha256'])

    def test_renderer_links_resolve_without_claiming_global_texture_clock_parity(self):
        for row in self.ledger['actors']:
            if not row['native_identifier']: continue
            entity=json.loads(self.output[row['files']['entity']['path']])['minecraft:client_entity']['description']
            geometries=json.loads(self.output[row['files']['geometry']['path']])['minecraft:geometry']
            controllers=json.loads(self.output[row['files']['controllers']['path']])['render_controllers']
            self.assertEqual(set(entity['geometry'].values()),{g['description']['identifier'] for g in geometries})
            self.assertEqual({k for v in entity['render_controllers'] for k in v},set(controllers))
            for texture in entity['textures'].values(): self.assertIn('resource_pack/'+texture+'.png',self.output)
            self.assertEqual(entity['animations']['pose'],display.ANIMATION)
        self.assertTrue(any('texture' in text for text in self.report['release_gate']['remaining']))

    def test_jar_has_only_own_six_classes_no_modelengine_joml_or_api_doubles(self):
        with zipfile.ZipFile(io.BytesIO(self.output['runtime/display-sample.runtime-library.jar'])) as jar:
            classes=[p for p in jar.namelist() if p.endswith('.class')]
            self.assertEqual(len(classes),6); self.assertTrue(all(p.startswith('org/itemsadder/port/display/') for p in classes))
            for name in classes:
                raw=jar.read(name); self.assertEqual(raw[:4],b'\xca\xfe\xba\xbe'); self.assertEqual(int.from_bytes(raw[6:8],'big'),65)
                self.assertNotIn(b'org/joml',raw); self.assertNotIn(b'com/ticxo',raw); self.assertNotIn('SelfTest',name)
            self.assertNotIn('plugin.yml',jar.namelist()); self.assertNotIn('extension.yml',jar.namelist())
            self.assertIn('NOT-INSTALLABLE.txt',jar.namelist())

    def test_exact_artifact_ledger_and_release_gates_are_not_pack_acceptance(self):
        hashes=self.ledger['artifacts_excluding_this_ledger']; self.assertEqual(set(hashes)|{'display-stage.json'},set(self.output))
        for name,row in hashes.items(): self.assertEqual(row,{'bytes':len(self.output[name]),'sha256':display.digest(self.output[name])})
        gate=self.report['release_gate']
        for key in ['full_conversion_complete','mcpack_created','modelengine_producer_complete','native_client_tested','server_modified','java_interpolation_timing_implemented']:
            self.assertFalse(gate[key],key)
        self.assertTrue(gate['display_sample_adapter_implemented']); self.assertEqual(gate['new_item_coverage'],0)
        self.assertEqual(gate['registered_item_or_entity_instances'],0)
        self.assertNotIn('resource_pack/manifest.json',self.output)


if __name__ == '__main__': unittest.main()
