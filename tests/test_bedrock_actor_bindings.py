import contextlib
from copy import deepcopy
import gzip
import io
import json
import math
from pathlib import Path
import random
import socket
import struct
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import bedrock_actor_bindings as actor


def png(color):
    output = io.BytesIO(); Image.new('RGBA', (2, 2), color).save(output, format='PNG'); return output.getvalue()


def synthetic_graph():
    tint = [{'type': 'minecraft:dye', 'default': -6265536}]
    def leaf(model): return {'type': 'minecraft:model', 'model': model, 'tints': deepcopy(tint)}
    doc = {'model': {'type': 'minecraft:range_dispatch', 'property': 'minecraft:custom_model_data', 'index': 0,
        'fallback': leaf('minecraft:item/leather_horse_armor'), 'entries': [
            {'threshold': 1, 'model': leaf('modelengine:example/one')},
            {'threshold': 2, 'model': leaf('minecraft:item/leather_horse_armor')},
            {'threshold': 3, 'model': leaf('modelengine:example/two')},
            {'threshold': 4, 'model': leaf('magiccosmetics:item/brush')}]}}
    path = 'assets/minecraft/items/leather_horse_armor.json'; assets = {path: actor.encode(doc)}
    contexts, _ = actor.link.source_contexts(assets)
    contexts = [c for c in contexts if c['signature']['model'].startswith('modelengine:')]
    ref = {'input_graph': {'path': path, 'sha256': actor.digest(assets[path]), 'item_definition': 'minecraft:leather_horse_armor',
        'carrier': 'minecraft:leather_horse_armor', 'property': 'minecraft:custom_model_data', 'index': 0,
        'scale': 1, 'all_entries': 4, 'modelengine_pieces': 2}}
    return doc, assets, contexts, ref


class ActorGraphTests(unittest.TestCase):
    def setUp(self): self.doc, self.assets, self.contexts, self.ref = synthetic_graph()

    def compile(self): return actor.graph_contract(self.assets, self.contexts, self.ref)

    def changed(self):
        path = self.ref['input_graph']['path']; self.assets[path] = actor.encode(self.doc)
        self.ref['input_graph']['sha256'] = actor.digest(self.assets[path])

    def test_complete_graph_keeps_other_plugin_leaves_and_vanilla_holes(self):
        graph = self.compile(); self.assertEqual(len(graph['entries']), 4)
        self.assertIsNone(graph['entries'][1]['context_id']); self.assertIsNone(graph['entries'][3]['context_id'])
        self.assertEqual(graph['entries'][3]['source_model'], 'magiccosmetics:item/brush')
        self.assertEqual(graph['fallback']['default_rgb'], 0xA06540)

    def test_fractional_cmd_and_exclusive_upper_bound_not_integer_rounding(self):
        graph = self.compile()
        for value in [1, 1.25, 1.5, actor.f32_neighbors(2)[0]]:
            self.assertEqual(actor.select_row(graph, value)['source_model'], 'modelengine:example/one')
        for value in [2, 2.01, 2.999]: self.assertEqual(actor.select_row(graph, value)['source_model'], 'minecraft:item/leather_horse_armor')
        self.assertEqual(actor.select_row(graph, 3.125)['source_model'], 'modelengine:example/two')
        self.assertEqual(actor.select_row(graph, 4)['source_model'], 'magiccosmetics:item/brush')

    def test_ieee_special_values_and_absent_index_follow_java(self):
        graph = self.compile()
        for value in [None, 0., -0., -1., -math.inf, math.nan]:
            self.assertEqual(actor.select_row(graph, value), graph['fallback'])
        self.assertEqual(actor.select_row(graph, math.inf), graph['entries'][-1])
        self.assertTrue(math.isnan(actor.input_f32(math.nan)))
        with self.assertRaises(ValueError): actor.input_f32(True)

    def test_wrong_graph_hash_refused_before_guessing(self):
        self.assets[self.ref['input_graph']['path']] += b' '
        with self.assertRaisesRegex(ValueError, 'identity'): self.compile()

    def test_duplicate_and_float32_colliding_thresholds_refused(self):
        for value in [1, 1+2**-30, math.nan, math.inf, True]:
            with self.subTest(value=value):
                self.doc['model']['entries'][1]['threshold'] = value
                if type(value) is float and not math.isfinite(value):
                    # Deliberately malformed input JSON; the normal encoder
                    # already refuses these values before the parser is reached.
                    path = self.ref['input_graph']['path']; self.assets[path] = json.dumps(self.doc).encode()
                    self.ref['input_graph']['sha256'] = actor.digest(self.assets[path])
                else:
                    self.changed()
                with self.assertRaises(ValueError): self.compile()

    def test_extra_node_fields_or_wrong_property_never_ignored(self):
        self.doc['model']['scale'] = 2; self.changed()
        with self.assertRaisesRegex(ValueError, 'graph'): self.compile()
        del self.doc['model']['scale']; self.doc['model']['property'] = 'minecraft:damage'; self.changed()
        with self.assertRaisesRegex(ValueError, 'graph'): self.compile()

    def test_index_bool_or_nonzero_refused(self):
        for value in [True, 1, -1]:
            self.doc['model']['index'] = value; self.changed()
            with self.assertRaises(ValueError): self.compile()

    def test_unreviewed_item_definition_settings_refused(self):
        self.doc['hand_animation_on_swap'] = False; self.changed()
        with self.assertRaisesRegex(ValueError, 'settings'): self.compile()

    def test_nested_states_and_changed_tints_refused_whole(self):
        self.doc['model']['entries'][0]['model']['type'] = 'minecraft:condition'; self.changed()
        with self.assertRaisesRegex(ValueError, 'state or tint'): self.compile()
        self.doc['model']['entries'][0]['model']['type'] = 'minecraft:model'
        self.doc['model']['entries'][0]['model']['tints'][0]['default'] = -1; self.changed()
        with self.assertRaisesRegex(ValueError, 'state or tint'): self.compile()

    def test_context_occurrence_hash_and_pointer_must_match(self):
        for key, value in [('pointer', '/model/entries/77/model'), ('node_sha256', '0'*64), ('graph', 'other.json')]:
            contexts = deepcopy(self.contexts); contexts[0]['occurrences'][0][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'one-to-one'):
                actor.graph_contract(self.assets, contexts, self.ref)

    def test_context_tint_and_duplicate_contexts_refused(self):
        contexts = deepcopy(self.contexts); contexts[0]['signature']['tints'] = []
        with self.assertRaisesRegex(ValueError, 'tint'): actor.graph_contract(self.assets, contexts, self.ref)
        with self.assertRaisesRegex(ValueError, 'Ambiguous'): actor.graph_contract(self.assets, self.contexts+self.contexts, self.ref)

    def test_missing_context_cannot_retarget_from_another_bone_name(self):
        with self.assertRaisesRegex(ValueError, 'one-to-one'): actor.graph_contract(self.assets, self.contexts[:-1], self.ref)

    def test_new_custom_fallback_refused(self):
        self.doc['model']['fallback']['model'] = 'modelengine:example/one'; self.changed()
        with self.assertRaisesRegex(ValueError, 'fallback'): self.compile()

    def test_complete_entry_count_pinned_not_only_modelengine_subset(self):
        self.doc['model']['entries'].pop(); self.changed()
        with self.assertRaisesRegex(ValueError, 'Incomplete'): self.compile()

    def test_generated_java_chunks_and_ids_use_full_graph_not_name_aliases(self):
        graph = self.compile(); rows = []
        for c in self.contexts:
            rows.append({'context_id': c['id'], 'source_model_sha256': 'a'*64,
                         'native_identifier': actor.actor_id(c), 'held_reasons': []})
        body = actor.java_source(graph, rows, {'position_pixels': 128., 'rotation_degrees': 32768., 'scale_factor': 16.})
        self.assertEqual(body.count(b'entries.add(new ActorCatalog.Entry'), 4)
        self.assertIn(b'magiccosmetics:item/brush', body); self.assertIn(b'new PoseProperties.Limits(128.0f, 32768.0f, 16.0f)', body)
        rows[0]['native_identifier'] = None; rows[0]['held_reasons'] = ['HELD']
        self.assertIn(b'null, "HELD"', actor.java_source(graph, rows, {'position_pixels': 128., 'rotation_degrees': 32768., 'scale_factor': 16.}))

    def test_boundary_vectors_include_both_neighbors_nan_infinities_and_other_leaves(self):
        graph = self.compile(); rows = [{'context_id': c['id'], 'native_identifier': actor.actor_id(c)} for c in self.contexts]
        data = actor.boundary_vectors(graph, rows).decode()
        self.assertIn('7fc00000\t', data); self.assertIn('7f800000\tmagiccosmetics:', data)
        self.assertIn('ff800000\tminecraft:', data); self.assertIn('3f7fffff\tminecraft:', data)
        self.assertIn('3f800000\tmodelengine:', data); self.assertIn('3f800001\tmodelengine:', data)


class ActorGeometryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup); self.root = Path(self.temp.name)
        self.context = {'id': 'a'*32, 'signature': {'model': 'modelengine:sample/bone',
                        'tints': [{'type': 'minecraft:dye', 'default': -6265536}]}}
        self.document = {'textures': {'one': 'test:one', 'two': 'test:two'}, 'elements': [
            {'from': [0, 0, 0], 'to': [16, 16, 16], 'rotation': {'axis': 'y', 'angle': 22.5, 'origin': [8, 8, 8]},
             'faces': {'north': {'texture': '#one', 'uv': [0, 16, 16, 0], 'rotation': 90, 'tintindex': 0},
                       'up': {'texture': '#two', 'uv': [16, 0, 0, 16], 'rotation': 270}}}]}
        self.assets = {'assets/modelengine/models/sample/bone.json': actor.encode(self.document),
                       'assets/test/textures/one.png': png((60, 90, 120, 255)), 'assets/test/textures/two.png': png((20, 40, 80, 128))}
        self.artifacts = actor.tx.Artifacts(self.root/'artifacts')
        self.sprites = {f'test:{key}': {'source_png': f'assets/test/textures/{key}.png'} for key in ('one', 'two')}
        self.limits = {'position_pixels': 128., 'rotation_degrees': 32768., 'scale_factor': 16.}

    def prepare(self):
        self.assets['assets/modelengine/models/sample/bone.json'] = actor.encode(self.document)
        self.model = actor.geo.convert_model(self.context['signature']['model'], actor.geo.bake.GeometryResolver(self.assets, {}))
        self.textures = {p: actor.tx.convert_texture(p, self.assets, self.artifacts) for p in sorted(self.assets) if p.endswith('.png')}
        self.refined = actor.link.split_materials(self.model, actor.link.AlphaSampler(self.assets, self.textures, self.sprites))
        return actor.actor_documents(self.context, self.refined, self.textures, self.sprites, self.limits)

    def test_native_actor_has_real_mesh_texture_controller_and_pose_links(self):
        documents, _ = self.prepare(); desc = documents['entity']['minecraft:client_entity']['description']
        self.assertEqual(desc['identifier'], 'ia_port:me_'+'a'*32)
        self.assertEqual(desc['animations'], {'pose': actor.POSE_ANIMATION}); self.assertEqual(desc['scripts']['animate'], ['pose'])
        self.assertEqual(len(desc['render_controllers']), 2); self.assertEqual(len(desc['geometry']), 2)
        self.assertTrue(all('resource_pack/'+p+'.png' in self.artifacts.files for p in desc['textures'].values()))
        audit, _ = actor.audit_actor(documents, self.refined, self.context, self.textures, self.sprites, self.artifacts, self.limits)
        self.assertEqual(audit['faces_checked'], 2); self.assertEqual(audit['maximum_center_roundtrip_error'], 0)

    def test_center_offset_not_blueprint_pivot_or_hand_anchor(self):
        documents, _ = self.prepare()
        for geometry in documents['geometry']['minecraft:geometry']:
            bone = geometry['bones'][0]; self.assertEqual(bone['name'], 'ia_pose'); self.assertEqual(bone['pivot'], [0, 0, 0])
            self.assertNotIn('binding', bone); cube = bone['cubes'][0]
            self.assertEqual(cube['origin'], [-8, -8, -8]); self.assertEqual(cube['pivot'], [0, 0, 0]); self.assertEqual(cube['size'], [16, 16, 16])
            self.assertEqual(cube['rotation'], [0, -22.5, 0])

    def test_uv_signed_size_and_quarter_turn_rotation_unchanged(self):
        documents, _ = self.prepare()
        for target, original in zip(documents['geometry']['minecraft:geometry'], self.refined):
            self.assertEqual(target['bones'][0]['cubes'][0]['uv'], original['cubes'][0]['uv'])
        self.assertEqual({c['uv_rotation'] for g in documents['geometry']['minecraft:geometry'] for cube in g['bones'][0]['cubes'] for c in cube['uv'].values()}, {90, 270})

    def test_dynamic_tint_only_on_correct_part_and_untinted_part_stays_untinted(self):
        documents, witnesses = self.prepare(); controllers = list(documents['controllers']['render_controllers'].values())
        colors = [c['color'] for c in controllers]
        self.assertIn({'r': "query.property('ia_port:red') / 255.0", 'g': "query.property('ia_port:green') / 255.0", 'b': "query.property('ia_port:blue') / 255.0", 'a': 1.0}, colors)
        self.assertIn({'r': 1., 'g': 1., 'b': 1., 'a': 1.}, colors)
        self.assertEqual({w['tint']['resolved'] for w in witnesses}, {True, False})
        self.assertEqual(self.artifacts.read(self.textures['assets/test/textures/one.png']['original_copy']), self.assets['assets/test/textures/one.png'])

    def test_shader_material_is_multiply_not_fullbright_mask_or_single_blend(self):
        documents, witnesses = self.prepare(); text = actor.encode(actor.MATERIAL_DOCUMENT).decode()
        self.assertIn('COLOR_BASED', text); self.assertNotIn('USE_COLOR_MASK', text); self.assertNotIn('EMISSIVE', text)
        self.assertNotIn('DisableLighting', text); self.assertNotIn('ignore_lighting', actor.encode(documents).decode())
        self.assertEqual({w['render_class'] for w in witnesses}, {'cutout', 'translucent'})
        self.assertEqual(set(documents['entity']['minecraft:client_entity']['description']['materials'].values()), set(actor.MATERIALS.values()))

    def test_pose_abi_preserves_nine_float_components_and_three_color_properties(self):
        animation = actor.pose_animation()['animations'][actor.POSE_ANIMATION]['bones']['ia_pose']
        self.assertEqual(animation['scale'], [f"query.property('ia_port:s{axis}')" for axis in 'xyz'])
        self.assertEqual(sum(len(v) for v in animation.values()), 9)
        self.assertNotIn('math.floor', actor.encode(animation).decode()); self.assertNotIn('/ 100', actor.encode(animation).decode())
        documents, _ = self.prepare()
        self.assertTrue(all(list(r.values()) == ["query.property('ia_port:visible')"] for r in documents['entity']['minecraft:client_entity']['description']['render_controllers']))

    def test_zero_alpha_original_not_replaced_with_white_and_draw_disabled(self):
        self.assets['assets/test/textures/two.png'] = png((20, 40, 80, 0))
        documents, witnesses = self.prepare(); disabled = [w for w in witnesses if w['draw_disabled_all_source_pixels_alpha_zero']]
        self.assertEqual(len(disabled), 1); self.assertEqual(disabled[0]['source_png'], 'assets/test/textures/two.png')
        self.assertEqual(self.artifacts.read(self.textures['assets/test/textures/two.png']['original_copy']), self.assets['assets/test/textures/two.png'])
        self.assertIn({disabled[0]['native_controller']: '0.0'}, documents['entity']['minecraft:client_entity']['description']['render_controllers'])

    def test_mutating_native_uv_or_color_detected(self):
        documents, _ = self.prepare()
        for kind in ['geometry', 'controllers']:
            changed = deepcopy(documents)
            if kind == 'geometry': changed[kind]['minecraft:geometry'][0]['bones'][0]['cubes'][0]['uv'].clear()
            else: next(iter(changed[kind]['render_controllers'].values()))['color']['r'] = 1
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, 'changed'):
                actor.audit_actor(changed, self.refined, self.context, self.textures, self.sprites, self.artifacts, self.limits)

    def test_missing_png_link_refused(self):
        documents, _ = self.prepare(); self.artifacts.files.clear()
        with self.assertRaisesRegex(ValueError, 'missing'): actor.audit_actor(documents, self.refined, self.context, self.textures, self.sprites, self.artifacts, self.limits)

    def test_signed_source_extents_are_whole_hold_not_abs_normalized(self):
        self.document['elements'][0]['to'][0] = -2; self.prepare()
        self.assertIn('PENDING_SIGNED_CUBE_NATIVE_VALIDATION', actor.held_reasons(self.model, self.context))
        self.assertEqual(self.model['bedrock_document']['minecraft:geometry'][0]['bones'][0]['cubes'][0]['size'][0], -2)

    def test_overscan_source_uv_is_whole_hold_not_clamped(self):
        self.document['elements'][0]['faces']['north']['uv'][0] = 17; self.prepare()
        self.assertIn('PENDING_OUTSIDE_SPRITE_SAMPLING', actor.held_reasons(self.model, self.context))
        self.assertTrue(any(17 in f['source_uv'] for f in self.model['faces']))

    def test_shade_false_and_potion_not_replaced_with_fullbright_or_default_dye(self):
        self.document['elements'][0]['shade'] = False
        with self.assertRaisesRegex(ValueError, 'whole actor'): self.prepare()
        self.assertIn('PENDING_SHADE_FALSE_LIGHTING', actor.held_reasons(self.model, self.context))
        self.context['signature']['tints'][0]['type'] = 'minecraft:potion'
        self.assertIn('PENDING_NON_DYE_ACTOR_TINT', actor.held_reasons(self.model, self.context))
        with self.assertRaisesRegex(ValueError, 'whole actor'):
            actor.actor_documents(self.context, self.refined, self.textures, self.sprites, self.limits)

    def test_centering_is_nondestructive(self):
        _, _ = self.prepare(); original = deepcopy(self.refined[0]['cubes'])
        result = actor.centered(original); self.assertEqual(original, self.refined[0]['cubes'])
        self.assertEqual(result[0]['origin'][1]+8, original[0]['origin'][1])
        self.assertEqual(result[0]['uv'], original[0]['uv'])

    def test_bounds_cover_signed_nonuniform_scale_rotation_and_translation_extremes(self):
        documents, _ = self.prepare(); randomizer = random.Random(563)
        for geometry in documents['geometry']['minecraft:geometry']:
            half = geometry['description']['visible_bounds_width']*8
            for cube in geometry['bones'][0]['cubes']:
                for _ in range(150):
                    point = [o+s*randomizer.choice([0, 1]) for o, s in zip(cube['origin'], cube['size'])]
                    local = [v-p for v, p in zip(point, cube['pivot'])]
                    for axis in (2, 1, 0): local = actor.link.rotate(local, axis, cube['rotation'][axis])
                    point = [v+p for v, p in zip(local, cube['pivot'])]
                    point = [v*randomizer.choice([-16, .125, 16]) for v in point]
                    for axis in (2, 1, 0): point = actor.link.rotate(point, axis, randomizer.uniform(-32768, 32768))
                    point = [v+randomizer.choice([-128, 128]) for v in point]
                    self.assertTrue(all(abs(v) <= half for v in point))

    def test_bounds_round_outward_and_envelope_rejects_nonfinite_or_rounded_values(self):
        for n in [1., 1+2**-30, 127.99999999, .001]: self.assertGreaterEqual(actor.outward_f32(n), n)
        for n in [math.inf, -1]:
            with self.assertRaises((ValueError, OverflowError)): actor.outward_f32(n)
        for n in [math.nan, math.inf, 0, True, 1+2**-30]:
            with self.subTest(n=n), self.assertRaises(ValueError):
                actor.envelope({'explicit_build_pose_envelope': {'position_pixels': n, 'rotation_degrees': 1., 'scale_factor': 1.}})


class ActorSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup); self.root = Path(self.temp.name)

    def test_reference_and_original_pose_abi_verified_offline(self):
        with patch.object(socket, 'socket', side_effect=AssertionError('network')): ref = actor.references()
        self.assertEqual(ref['native_contract']['property_count'], 13)
        self.assertFalse(ref['public_api_limit']['item_display_and_block_display_and_marker_supported_in_reviewed_geyser'])
        self.assertEqual(len(ref['pose_library_abi_source_sha256']), 3)

    def test_tampered_actor_manifest_refused(self):
        (self.root/'actor-references.json').write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'identity'): actor.references(self.root)

    def test_output_suffix_never_mcpack_zip_or_plain_tar(self):
        for filename in ['full.mcpack', 'full.zip', 'full.tar.gz']:
            with self.subTest(filename=filename), self.assertRaises(ValueError): actor.paths_for(self.root/filename)

    def test_existing_output_sidecar_or_symlink_not_overwritten(self):
        for kind in ['archive', 'report', 'index']:
            output = self.root/(kind+'.actor-stage.tar.gz'); paths = actor.paths_for(output); paths[kind].write_bytes(b'owner')
            with self.assertRaisesRegex(ValueError, 'exists'): actor.build_stage(output)
            self.assertEqual(paths[kind].read_bytes(), b'owner')
        output = self.root/'link.actor-stage.tar.gz'; output.symlink_to(self.root/'missing')
        with self.assertRaisesRegex(ValueError, 'exists'): actor.build_stage(output)
        self.assertTrue(output.is_symlink())

    def stage(self):
        paths = actor.paths_for(self.root/'published.actor-stage.tar.gz'); folder = self.root/'staged'; folder.mkdir()
        staged = {k: folder/p.name for k, p in paths.items()}
        for key, path in staged.items(): path.write_bytes(key.encode())
        return staged, paths

    def test_exclusive_publication_and_ordinary_rollback(self):
        staged, paths = self.stage(); paths['report'].write_bytes(b'owner')
        with self.assertRaises(FileExistsError): actor.publish(staged, paths)
        self.assertFalse(paths['archive'].exists()); self.assertEqual(paths['report'].read_bytes(), b'owner')
        self.assertFalse(paths['index'].exists())

    def test_partial_copy_failure_removes_only_new_files(self):
        staged, paths = self.stage()
        def failed(reader, writer, chunk): writer.write(b'partial'); raise OSError('copy failed')
        with patch.object(actor.shutil, 'copyfileobj', side_effect=failed), self.assertRaisesRegex(OSError, 'copy failed'):
            actor.publish(staged, paths)
        self.assertFalse(any(p.exists() for p in paths.values()))

    def test_concurrent_owner_replacement_not_deleted_during_rollback(self):
        staged, paths = self.stage(); original_copy = actor.shutil.copyfileobj
        def replace(reader, writer, chunk):
            original_copy(reader, writer, chunk)
            paths['archive'].unlink(); paths['archive'].write_bytes(b'owner replacement')
        with patch.object(actor.shutil, 'copyfileobj', side_effect=replace), self.assertRaisesRegex(ValueError, 'owner file'):
            actor.publish(staged, paths)
        self.assertEqual(paths['archive'].read_bytes(), b'owner replacement')
        self.assertFalse(paths['report'].exists())

    def test_native_data_builder_exit_two_not_full_pack_success(self):
        report = {'result': actor.RESULT, 'summary': {}, 'held_reason_counts_overlapping': {}, 'release_gate': {'full_conversion_complete': False}}
        with patch.object(actor, 'build_stage', return_value=report), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(actor.main(['--output', 'test.actor-stage.tar.gz']), 2)

    def test_rejection_returns_one_and_does_not_label_partial_a_pack(self):
        with patch.object(actor, 'build_stage', side_effect=ValueError('held')), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(actor.main(['--output', 'test.actor-stage.tar.gz']), 1)


@unittest.skipUnless((actor.runtime.CACHE/'java-runtime/bin/java').is_file(), 'Run explicit runtime bridge prepare for compiler integration tests')
class ActorFullSourceIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(); cls.root = Path(cls.temp.name)
        cls.source = cls.root/'TEST5.zip'; cls.output = cls.root/'explicit'/'verified.actor-stage.tar.gz'
        with patch.object(socket, 'socket', side_effect=AssertionError('network forbidden')):
            actor.geo.armor.build_pack(cls.source, '26.3')
            cls.report = actor.build_stage(cls.output, cls.source)
        with tarfile.open(cls.output) as archive:
            cls.files = {m.name: archive.extractfile(m).read() for m in archive if m.isfile()}
        cls.ledger = json.loads(cls.files['actor-stage.json'])

    @classmethod
    def tearDownClass(cls): cls.temp.cleanup()

    def test_entire_test5_piece_coverage_partition_with_no_partial_actors(self):
        s = self.report['summary']; self.assertEqual(s['source_item_pieces'], 1124)
        self.assertEqual(s['native_actor_definitions'], 1075); self.assertEqual(s['whole_actor_holds'], 49)
        self.assertEqual(s['native_bound_faces'], 14923); self.assertEqual(s['held_source_faces'], 2752)
        self.assertEqual(s['source_faces'], 17675); self.assertEqual(s['native_material_parts'], 1185)
        for row in self.ledger['actors']:
            self.assertTrue(row['files'] if row['native_identifier'] else not row['files'])
            self.assertIn(row['source_model_copy'], self.files)
        self.assertEqual(self.report['held_reason_counts_overlapping'], {'PENDING_OUTSIDE_SPRITE_SAMPLING': 2, 'PENDING_SIGNED_CUBE_NATIVE_VALIDATION': 47})

    def test_compiler_and_exact_float_graph_jvm_tests_really_executed(self):
        r = self.report['compilation']; self.assertEqual(r['api_reference_classes'], 399)
        self.assertEqual(r['library_classes'], 15); self.assertEqual(r['self_test']['cases'], 13)
        self.assertEqual(r['self_test']['boundary_vectors'], 6823); self.assertGreater(r['self_test']['checks'], 228000)
        self.assertFalse(r['live_runtime_tested']); self.assertFalse(r['installable_plugin_or_extension'])
        graph = self.ledger['source_graph']; self.assertEqual(len(graph['entries']), 1135)
        self.assertEqual(sum(e['context_id'] is not None for e in graph['entries']), 1124)

    def test_compiled_library_has_only_own_java21_classes_not_fake_api_or_plugin(self):
        body = self.files['runtime/actor-catalog.runtime-library.jar']
        self.assertEqual(actor.digest(body), self.report['compilation']['jar_sha256'])
        with zipfile.ZipFile(io.BytesIO(body)) as library:
            self.assertNotIn('plugin.yml', library.namelist()); self.assertNotIn('extension.yml', library.namelist())
            classes = [n for n in library.namelist() if n.endswith('.class')]; self.assertEqual(len(classes), 15)
            for name in classes:
                self.assertTrue(name.startswith('org/itemsadder/port/')); self.assertNotIn('SelfTest', name)
                data = library.read(name); self.assertEqual(data[:4], b'\xca\xfe\xba\xbe'); self.assertEqual(struct.unpack('>H', data[6:8])[0], 65)

    def test_test5_original_pngs_models_graph_and_existing_frame_derivatives_identical(self):
        with zipfile.ZipFile(self.source) as source:
            for row in self.ledger['actors']:
                path = actor.geo.resource(row['source_model'], 'models', '.json')
                self.assertEqual(self.files[row['source_model_copy']], source.read(path))
            for row in self.ledger['textures']:
                self.assertEqual(self.files[row['original_copy']], source.read(row['source_path']))
                self.assertEqual(actor.digest(source.read(row['source_path'])), row['source_sha256'])
                if row['metadata_copy']: self.assertEqual(self.files[row['metadata_copy']], source.read(row['source_metadata_path']))
        prior = {r['source_path']: r for r in actor.link.texture_index()['textures']}
        self.assertEqual(len(self.ledger['textures']), 359)
        for row in self.ledger['textures']: self.assertEqual(row, prior[row['source_path']])
        self.assertEqual(self.report['summary']['test5_animated_texture_schedules_preserved'], 41)
        self.assertEqual(self.report['summary']['test5_authored_frame_slots_preserved'], 558)

    def test_known_test5_scythe_fix_not_replaced_by_blueprint_art_or_uv(self):
        row = next(r for r in self.ledger['actors'] if r['source_model'] == 'modelengine:envy_evo_chain/scythe')
        self.assertIsNotNone(row['native_identifier']); self.assertFalse(row['blueprint_name_retarget_or_texture_substitution'])
        self.assertEqual(row['source_model_sha256'], '23ccdb04b26713cc880d56b716ed133118195c8fa2967fad55079247c881adf7')
        self.assertTrue(all(p['source_png'].startswith('assets/') for p in row['part_bindings']))
        self.assertFalse(any(p.startswith('source_assets/modelengine/png/') for p in self.files))

    def test_all_artifact_hashes_and_client_entity_png_references_exist(self):
        for path, row in self.ledger['artifacts_excluding_this_ledger'].items():
            self.assertEqual(len(self.files[path]), row['bytes']); self.assertEqual(actor.digest(self.files[path]), row['sha256'])
        for row in self.ledger['actors']:
            if not row['files']: continue
            entity = json.loads(self.files[row['files']['entity']['path']])['minecraft:client_entity']['description']
            self.assertEqual(entity['identifier'], row['native_identifier'])
            for path in entity['textures'].values(): self.assertIn('resource_pack/'+path+'.png', self.files)

    def test_no_manifest_live_changes_or_item_coverage_increase_from_entity_data(self):
        self.assertFalse(any(p.endswith(('manifest.json', 'plugin.yml', 'extension.yml')) for p in self.files))
        gate = self.report['release_gate']; self.assertFalse(gate['full_conversion_complete']); self.assertFalse(gate['server_modified'])
        self.assertFalse(gate['native_client_tested']); self.assertEqual(gate['registered_item_or_entity_instances'], 0)
        self.assertEqual(gate['prior_item_candidates_unchanged'], 938); self.assertEqual(gate['prior_pending_regular_unchanged'], 1270)
        self.assertEqual(gate['new_item_coverage'], 0)

    def test_offline_reconstruction_build_is_byte_identical_to_explicit_input(self):
        second = self.root/'offline'/'verified.actor-stage.tar.gz'
        with patch.object(socket, 'socket', side_effect=AssertionError('network forbidden')): actor.build_stage(second)
        self.assertEqual(self.output.read_bytes(), second.read_bytes())
        a, b = actor.paths_for(self.output), actor.paths_for(second)
        self.assertEqual(a['index'].read_bytes(), b['index'].read_bytes())
        self.assertEqual(a['report'].read_bytes(), b['report'].read_bytes())


if __name__ == '__main__': unittest.main()
