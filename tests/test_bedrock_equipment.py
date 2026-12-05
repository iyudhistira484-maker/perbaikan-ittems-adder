import contextlib
from copy import deepcopy
import gzip
import io
import itertools
import json
import math
from pathlib import Path
import random
import shutil
import socket
import struct
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import bedrock_equipment as eq

gen = eq.gen


def png(image):
    data=io.BytesIO();image.save(data,format='PNG');return data.getvalue()


def display():
    return eq.link.resolve_display('demo:m',{'assets/demo/models/m.json':{}})


def adjacent_float32(value, delta):
    bits=struct.unpack('I',struct.pack('f',value))[0]
    return struct.unpack('f',struct.pack('I',bits+delta))[0]


class EquipmentReferenceTests(unittest.TestCase):
    def test_reused_source_pins_and_native_facts_load_without_network(self):
        with patch.object(socket,'socket',side_effect=AssertionError('network')):
            refs=eq.references();prior=eq.prior_index()
        self.assertEqual(len(refs['files']),32)
        self.assertEqual(refs['armor_facts']['custom_dyeable_attachable_format'],gen.DYEABLE_ATTACHABLE_FORMAT)
        self.assertEqual(len(refs['engine_texture_allowlist']),3)
        self.assertIn('not proof',refs['geyser_facts']['dyed_icon_fallback'])
        self.assertEqual(refs['java_generated_facts']['z_range'],[7.5,8.5])
        self.assertTrue(refs['java_generated_facts']['stop_at_first_missing_layer'])
        self.assertFalse(refs['geyser_facts']['json_reader_negates_range_predicate'])
        self.assertFalse(refs['policy']['native_client_tested'])
        self.assertEqual(prior['summary']['experimental_attachable_candidates'],923)

    def test_changed_equipment_manifest_or_prior_index_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);path=root/'equipment-references.json'
            path.write_bytes((eq.tx.target.PROFILE/path.name).read_bytes()+b' ')
            with self.assertRaisesRegex(ValueError,'reference identity'):eq.references(root)
            p=root/'index.json.gz';p.write_bytes(eq.PRIOR_INDEX.read_bytes()+b' ')
            with self.assertRaisesRegex(ValueError,'coverage identity'):eq.prior_index(p)


class GeneratedExtrusionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.store=eq.tx.Artifacts(self.temp.name)
        self.path='assets/demo/textures/pixels.png'

    def record(self, image, animation=None):
        assets={self.path:png(image)}
        if animation is not None:assets[self.path+'.mcmeta']=eq.encode({'animation':animation})
        record=eq.tx.convert_texture(self.path,assets,self.store)
        layer={'index':0,'slot':'layer0','sprite':'demo:pixels','atlas':'items','source_png':self.path,'source_force_translucent':False}
        return assets,record,layer

    def test_single_pixel_has_two_surfaces_and_four_unmerged_side_quads(self):
        assets,r,l=self.record(Image.new('RGBA',(1,1),(30,60,90,255)))
        c=gen.convert_generated('demo:m',[l],assets,{self.path:r})
        self.assertEqual(c['side_face_count'],4);self.assertEqual(len(c['quads']),6)
        self.assertEqual({q['side'] for q in c['quads']},set(gen.CORNERS))
        self.assertTrue(all(gen.audit_quad(q) for q in c['quads']))
        self.assertTrue(all(all(n>=0 for n in cube['size']) for p in c['refined'] for cube in p['cubes']))

    def test_two_adjacent_pixels_keep_six_edges_not_four_legacy_merged_spans(self):
        assets,r,l=self.record(Image.new('RGBA',(2,1),(1,2,3,255)))
        edges=gen.source_edges(assets[self.path],r['plan'])
        self.assertEqual(len(edges),6)
        self.assertEqual([e for e in edges if e[0]=='up'],[('up',0,0),('up',1,0)])
        self.assertNotIn(('right',0,0),edges);self.assertNotIn(('left',1,0),edges)

    def test_hole_boundary_is_extruded_not_filled_or_only_outer_contour(self):
        image=Image.new('RGBA',(3,3),(1,2,3,255));image.putpixel((1,1),(1,2,3,0))
        assets,r,l=self.record(image);edges=gen.source_edges(assets[self.path],r['plan'])
        self.assertEqual(len(edges),16)
        self.assertIn(('right',0,1),edges);self.assertIn(('left',2,1),edges)
        self.assertIn(('down',1,0),edges);self.assertIn(('up',1,2),edges)

    def test_fractional_alpha_one_still_counts_as_source_solid_pixel(self):
        image=Image.new('RGBA',(2,1),(12,24,36,0));image.putpixel((0,0),(12,24,36,1))
        assets,r,l=self.record(image)
        self.assertEqual(len(gen.source_edges(assets[self.path],r['plan'])),4)
        c=gen.convert_generated('demo:m',[l],assets,{self.path:r})
        self.assertEqual(c['layers'][0]['render_class'],'translucent')

    def test_animation_edges_union_authored_active_frames_not_intermediates(self):
        image=Image.new('RGBA',(2,4),(1,2,3,0));image.putpixel((0,0),(1,2,3,255));image.putpixel((1,3),(1,2,3,255))
        assets,r,l=self.record(image,{'width':2,'height':2,'frames':[0,1],'interpolate':True,'frametime':3})
        edges=gen.source_edges(assets[self.path],r['plan'])
        self.assertEqual(len(edges),8)
        self.assertEqual({(x,y) for _,x,y in edges},{(0,0),(1,1)})
        self.assertTrue(r['intermediate_frames'])

    def test_unused_animated_frame_does_not_add_edges_but_can_select_full_sheet_material(self):
        image=Image.new('RGBA',(2,4),(1,2,3,0));image.putpixel((0,0),(1,2,3,255));image.putpixel((1,3),(1,2,3,128))
        assets,r,l=self.record(image,{'width':2,'height':2,'frames':[0,0]})
        c=gen.convert_generated('demo:m',[l],assets,{self.path:r})
        self.assertEqual(c['side_face_count'],4);self.assertEqual(c['layers'][0]['render_class'],'translucent')
        self.assertEqual(c['layers'][0]['unique_frame_indices'],[0])

    def test_single_entry_schedule_named_frame_one_still_uses_origin_geometry(self):
        image=Image.new('RGBA',(2,4),(1,2,3,0));image.putpixel((0,0),(1,2,3,255));image.putpixel((1,3),(1,2,3,255))
        assets,r,l=self.record(image,{'width':2,'height':2,'frames':[1]})
        edges=gen.source_edges(assets[self.path],r['plan'])
        self.assertEqual({(x,y) for _,x,y in edges},{(0,0)})

    def test_fully_transparent_source_retains_surface_geometry_and_disables_only_its_draw(self):
        assets,r,l=self.record(Image.new('RGBA',(2,2),(67,123,201,0)))
        c=gen.convert_generated('demo:m',[l],assets,{self.path:r})
        context={'id':'empty','signature':{'model':'demo:m','tints':[{'type':'minecraft:dye','default':-6265536}]}}
        docs,plans=gen.make_candidate(context,c,display(),{self.path:r},{'demo:pixels':{'source_png':self.path}})
        self.assertEqual(len(c['quads']),2);self.assertEqual(c['side_face_count'],0)
        self.assertEqual(plans[0]['draw_disabled'],'source_whole_sheet_alpha_zero')
        self.assertFalse(plans[0]['source_tint']['resolved'])
        desc=docs['attachable']['minecraft:attachable']['description']
        self.assertEqual(desc['render_controllers'],[{'controller.render.ia_link_empty_0':'0.0'}])
        self.assertEqual(self.store.read(r['original_copy']),assets[self.path])
        self.assertEqual(c['geometry']['parts'][0]['tintindex'],0)

    def test_visible_live_tint_is_never_changed_to_white(self):
        assets,r,l=self.record(Image.new('RGBA',(2,2),(67,123,201,255)))
        c=gen.convert_generated('demo:m',[l],assets,{self.path:r})
        context={'id':'live','signature':{'model':'demo:m','tints':[{'type':'minecraft:dye','default':-6265536}]}}
        with self.assertRaisesRegex(ValueError,'runtime tint'):
            gen.make_candidate(context,c,display(),{self.path:r},{'demo:pixels':{'source_png':self.path}})
        with self.assertRaisesRegex(ValueError,'live tint'):gen.direct_icon(c,display(),context['signature']['tints'],{self.path:r})

    def test_generated_material_ignores_force_translucent_like_source_layer_key(self):
        assets,r,l=self.record(Image.new('RGBA',(2,2),(1,2,3,255)));l['source_force_translucent']=True
        c=gen.convert_generated('demo:m',[l],assets,{self.path:r})
        self.assertEqual(c['layers'][0]['render_class'],'cutout')
        self.assertTrue(c['layers'][0]['source_force_translucent'])
        self.assertTrue(c['layers'][0]['force_translucent_ignored_like_java_generator'])
        self.assertTrue(all(p['render_class']=='cutout' for p in c['refined']))

    def test_reversed_y_left_right_preserve_every_vertex_uv_and_final_outward_normal(self):
        for direction, expected in (('left',[-1,0,0]),('right',[1,0,0])):
            q=gen.side_quad((direction,2,1),(4,4))
            self.assertGreater(q['source_from'][1],q['source_to'][1])
            self.assertLess(q['from'][1],q['to'][1]);self.assertEqual(q['final_normal'],expected)
            self.assertTrue(gen.audit_quad(q))
            target=dict(zip(gen.vertices(q['from'],q['to'],q['side']),gen.uv_vertices(q['uv'],q['rotation'])))
            source=dict(zip(map(tuple,q['source_vertices']),map(tuple,q['source_vertex_uv'])))
            self.assertEqual(source,target)

    def test_side_uv_point_one_texel_inset_and_source_float32_rounding(self):
        q=gen.side_quad(('up',0,0),(16,16))
        self.assertEqual(q['source_uv'],[gen.F32(.1),gen.F32(.1),gen.F32(1-gen.F32(.1)),gen.F32(1-gen.F32(.1))])
        q=gen.side_quad(('down',17,11),(31,23))
        self.assertEqual(q['source_uv'][0],gen.F32(gen.F32(17+gen.F32(.1))*gen.F32(16/31)))
        self.assertTrue(gen.audit_quad(q))

    def test_normalization_tampering_and_degenerate_faces_are_refused(self):
        q=gen.side_quad(('left',0,0),(2,2));q['uv'][0]+=.1
        with self.assertRaisesRegex(ValueError,'position or UV'):gen.audit_quad(q)
        q=gen.side_quad(('right',0,0),(2,2));q['final_normal']=[-1,0,0]
        with self.assertRaisesRegex(ValueError,'winding'):gen.audit_quad(q)
        with self.assertRaisesRegex(ValueError,'nondegenerate'):gen.normalize_quad([0,0,0],[0,0,0],'up',[0,0,16,16])
        with self.assertRaisesRegex(ValueError,'edge direction'):gen.side_quad(('diagonal',0,0),(2,2))

    def test_generated_budget_or_high_bit_alpha_is_refused_not_simplified(self):
        assets,r,l=self.record(Image.new('RGBA',(2,2),(1,2,3,255)))
        with patch.object(gen,'MAX_SIDE_FACES',2),self.assertRaisesRegex(ValueError,'budget'):gen.source_edges(assets[self.path],r['plan'])
        r['source_png_bit_depth']=16
        with self.assertRaisesRegex(ValueError,'lossless decoder'):gen.convert_generated('demo:m',[l],assets,{self.path:r})

    def test_gui_only_accepts_unchanged_static_single_visible_square_original(self):
        assets,r,l=self.record(Image.new('RGBA',(2,2),(1,2,3,255)));c=gen.convert_generated('demo:m',[l],assets,{self.path:r})
        result=gen.direct_icon(c,display(),[],{self.path:r})
        self.assertTrue(result['bitmap_unchanged']);self.assertEqual(result['original_size'],[2,2])
        d=display();d['gui']['rotation']=[0,45,0]
        with self.assertRaisesRegex(ValueError,'GUI transform'):gen.direct_icon(c,d,[],{self.path:r})
        multi=deepcopy(c);multi['layers']+=deepcopy(multi['layers'])
        with self.assertRaisesRegex(ValueError,'multi-layer'):gen.direct_icon(multi,display(),[],{self.path:r})
        r['plan']['has_animation_metadata']=True
        with self.assertRaisesRegex(ValueError,'frozen'):gen.direct_icon(c,display(),[],{self.path:r})
        r['plan']['has_animation_metadata']=False;r['source_size']=[2,3]
        with self.assertRaisesRegex(ValueError,'aspect ratio'):gen.direct_icon(c,display(),[],{self.path:r})

    def test_layer_gap_stops_and_never_flattens_authored_geometry(self):
        assets,r,l=self.record(Image.new('RGBA',(2,2),(1,2,3,255)))
        docs={'assets/demo/models/m.json':eq.encode({'parent':'builtin/generated','textures':{'layer0':'demo:pixels','layer2':'demo:other'}})}
        resolver=eq.geo.bake.GeometryResolver(docs,{})
        with patch.object(eq.geo.java,'model_atlas',return_value='items'):
            layers,missing=gen.resolve_layers('demo:m',resolver,{'items':{'demo:pixels':{self.path}}},assets,{self.path:r})
        self.assertEqual(len(layers),1);self.assertEqual(missing,[])
        resolver=eq.geo.bake.GeometryResolver({'assets/demo/models/m.json':eq.encode({'elements':[]})},{})
        with self.assertRaisesRegex(ValueError,'must not flatten'):gen.resolve_layers('demo:m',resolver,{},assets,{self.path:r})

    def test_custom_missing_or_ambiguous_generated_art_not_replaced_by_vanilla(self):
        docs={'assets/demo/models/m.json':eq.encode({'parent':'builtin/generated','textures':{'layer0':'demo:pixels'}})}
        resolver=eq.geo.bake.GeometryResolver(docs,{})
        with patch.object(eq.geo.java,'model_atlas',return_value='items'):
            with self.assertRaisesRegex(ValueError,'Custom generated artwork missing'):
                gen.resolve_layers('demo:m',resolver,{'items':{'demo:pixels':{self.path}}},{},{})
            with self.assertRaisesRegex(ValueError,'ambiguous'):
                gen.resolve_layers('demo:m',resolver,{'items':{'demo:pixels':{self.path,'another.png'}}},{},{})


class WornArmorTests(unittest.TestCase):
    def setUp(self):
        self.review=eq.geo.armor.load_review();self.sets=self.review['sets']
        self.tiles=[{'set':r['namespace'],'layer':layer,'texture':f'textures/ia_port/worn/{r["namespace"]}_{layer}'} for r in self.sets for layer in (1,2)]

    def test_four_source_reserved_rgb_values_and_all_adjacent_colors(self):
        for index,row in enumerate(self.sets,1):
            self.assertEqual(eq.select_reserved_color([gen.F32(v/255) for v in row['rgb']],self.sets),index)
            for channel,delta in itertools.product(range(3),(-1,1)):
                rgb=list(row['rgb']);rgb[channel]+=delta
                if all(0<=v<=255 for v in rgb):self.assertEqual(eq.select_reserved_color([v/255 for v in rgb],self.sets),0)
        rng=random.Random(43)
        colors={tuple(r['rgb']) for r in self.sets}
        for _ in range(1000):
            rgb=tuple(rng.randrange(256) for _ in range(3))
            if rgb not in colors:self.assertEqual(eq.select_reserved_color([v/255 for v in rgb],self.sets),0)

    def test_armor_color_invalid_channels_and_duplicate_selectors_refused(self):
        for rgb in ([0,0],[-.1,0,0],[0,1.1,0],[float('nan'),0,0],[True,0,0]):
            with self.subTest(rgb=rgb),self.assertRaises(ValueError):eq.select_reserved_color(rgb,self.sets)
        with self.assertRaisesRegex(ValueError,'Ambiguous'):
            eq.select_reserved_color([v/255 for v in self.sets[0]['rgb']],self.sets+[self.sets[0]])

    def test_source_inflation_not_target_vanilla_torso_or_leg_sizes(self):
        for slot,leg,body in (('chestplate',None,1.0),('leggings',gen.F32(.5+gen.F32(-.1)),.5),('boots',gen.F32(1+gen.F32(-.1)),None)):
            bones={b['name']:b for b in eq.armor_geometry(slot)['minecraft:geometry'][0]['bones']}
            if body is not None:self.assertEqual(bones['body']['cubes'][0]['inflate'],body)
            if leg is not None:
                self.assertEqual(bones['leftLeg']['cubes'][0]['inflate'],leg)
                self.assertTrue(bones['leftLeg']['cubes'][0]['mirror'])
                self.assertEqual(bones['rightLeg']['cubes'][0]['inflate'],leg)
        helmet={b['name']:b for b in eq.armor_geometry('helmet')['minecraft:geometry'][0]['bones']}
        self.assertEqual(helmet['head']['cubes'][0]['inflate'],1);self.assertEqual(helmet['hat']['cubes'][0]['inflate'],1.5)

    def test_each_slot_keeps_only_its_source_parts_and_correct_native_parents(self):
        faces=0
        for slot,(_,_,_,names) in eq.SLOTS.items():
            d=eq.armor_geometry(slot);g=d['minecraft:geometry'][0];bones={b['name']:b for b in g['bones']}
            self.assertEqual(g['description']['texture_width'],64);self.assertEqual(g['description']['texture_height'],32)
            self.assertEqual({k for k,b in bones.items() if b.get('cubes')},set(names))
            self.assertEqual(bones['body']['parent'],'waist');self.assertEqual(bones['hat']['parent'],'head')
            self.assertEqual(bones['leftArm']['pivot'],[5,22,0]);self.assertEqual(bones['rightLeg']['pivot'],[-1.9,12,0])
            faces+=6*sum(len(b.get('cubes',[])) for b in bones.values())
        self.assertEqual(faces,60)
        with self.assertRaises(ValueError):eq.armor_geometry('horse')

    def test_material_and_texture_branch_preserves_normal_leather_and_native_trim(self):
        docs=eq.armor_documents('helmet',self.sets,self.tiles,['ia_port:a_test'])
        self.assertEqual(docs['attachable']['format_version'],'1.21.30')
        d=docs['attachable']['minecraft:attachable']['description'];c=docs['controllers']['render_controllers']['controller.render.ia_worn_helmet']
        self.assertEqual(d['identifier'],'minecraft:leather_helmet.player')
        self.assertEqual(set(d['item']),{'minecraft:leather_helmet','ia_port:a_test'})
        self.assertTrue(all("query.owner_identifier == 'minecraft:player'" in v for v in d['item'].values()))
        self.assertTrue(all("context.item_slot != 'main_hand'" in v for v in d['item'].values()))
        self.assertEqual(d['materials']['default'],'armor_leather');self.assertEqual(d['materials']['custom'],'armor')
        self.assertEqual(d['textures']['default'],'textures/models/armor/leather_1')
        self.assertEqual(c['arrays']['textures']['array.ia_worn_helmet'][0],'texture.default')
        self.assertIn('variable.has_trim ? variable.trim_path',c['textures'][0])
        self.assertIn('!variable.has_trim',c['materials'][0]['*'])
        self.assertIn('geometry.custom : geometry.default',c['geometry'])

    def test_color_query_uses_each_equipment_slot_channel_not_arbitrary_held_color(self):
        for slot,(index,layer,visibility,_) in eq.SLOTS.items():
            d=eq.armor_documents(slot,self.sets,self.tiles)['attachable']['minecraft:attachable']['description']
            pre=d['scripts']['pre_animation']
            self.assertEqual(len(pre),4)
            for channel in range(3):self.assertIn(f'query.armor_color_slot({index}, {channel})',pre[channel])
            self.assertEqual(d['scripts']['parent_setup'],f'variable.{visibility} = 0.0;')
            self.assertEqual(d['animations']['offset'],f'animation.armor.{slot}.offset')
            self.assertNotIn('custom_model_data',' '.join(pre))
            for row in self.sets:self.assertEqual(d['textures'][row['namespace']],f'textures/ia_port/worn/{row["namespace"]}_{layer}')


class BoundedRegistrationTests(unittest.TestCase):
    def setUp(self):
        self.leaf={'type':'minecraft:model','model':'demo:m'}
        self.graph={'type':'minecraft:range_dispatch','property':'minecraft:custom_model_data',
                    'entries':[{'threshold':2,'model':self.leaf},{'threshold':3,'model':{'type':'minecraft:model','model':'minecraft:item/diamond_hoe'}}],
                    'fallback':{'type':'minecraft:model','model':'minecraft:item/diamond_hoe'}}
        self.path='assets/minecraft/items/diamond_hoe.json'
        self.context={'id':'test','native_identifier_candidate':'ia_port:a_test','signature':{'model':'demo:m','tints':[]},
                      'occurrences':[{'graph':self.path,'pointer':'/model/entries/0/model','node_sha256':eq.digest(eq.encode(self.leaf))}]}
        self.assets={self.path:eq.encode({'model':self.graph})};self.icon={'key':'ia_port.icon_test'}

    def test_exact_float32_boundaries_including_return_to_vanilla(self):
        c=eq.registration_contract(self.context,self.assets,self.icon)
        self.assertEqual((c['lower_inclusive'],c['upper_exclusive']),(2,3))
        for value,expected in ((adjacent_float32(2,-1),False),(2,True),(2.5,True),(adjacent_float32(3,-1),True),(3,False),(adjacent_float32(3,1),False),(100,False),(-1,False),(float('nan'),False),(float('inf'),False)):
            self.assertEqual(eq.registration_matches(c,'minecraft:diamond_hoe','minecraft:diamond_hoe',value),expected,(value,expected))
        self.assertFalse(eq.registration_matches(c,'minecraft:paper','minecraft:diamond_hoe',2))
        self.assertFalse(eq.registration_matches(c,'minecraft:diamond_hoe','reaper:avarice',2))
        with self.assertRaises(ValueError):eq.registration_matches(c,'minecraft:diamond_hoe','minecraft:diamond_hoe',True)

    def test_api_source_contains_lower_and_negated_upper_not_fake_json_keys(self):
        c=eq.registration_contract(self.context,self.assets,self.icon);java=eq.registration_java([c]).decode()
        self.assertIn('ItemRangeDispatchPredicate.customModelData(0, lower)',java)
        self.assertIn('ItemRangeDispatchPredicate.customModelData(0, upper).negate()',java)
        self.assertIn('Identifier.of(id), Identifier.of(base)',java)
        self.assertIn('event.register(Identifier.of(base), definition)',java)
        self.assertIn('not a compiled or installed',java)
        self.assertNotIn('upper_bound',java)
        self.assertEqual(java.count('        add(event,'),1)

    def test_changed_leaf_nested_state_or_duplicate_occurrence_refused(self):
        c=deepcopy(self.context);c['occurrences'][0]['node_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'original leaf'):eq.registration_contract(c,self.assets,self.icon)
        c=deepcopy(self.context);c['occurrences'][0]['pointer']+='/on_true'
        with self.assertRaisesRegex(ValueError,'direct CMD'):eq.registration_contract(c,self.assets,self.icon)
        c=deepcopy(self.context);c['occurrences']*=2
        with self.assertRaisesRegex(ValueError,'explicit registration group'):eq.registration_contract(c,self.assets,self.icon)
        graph=deepcopy(self.graph);node=graph['entries'][0]['model'];node['type']='minecraft:special'
        c=deepcopy(self.context);c['occurrences'][0]['node_sha256']=eq.digest(eq.encode(node))
        with self.assertRaisesRegex(ValueError,'original leaf'):eq.registration_contract(c,{self.path:eq.encode({'model':graph})},self.icon)

    def test_nondefault_scale_index_nonfinite_unbounded_and_boolean_thresholds_refused(self):
        for patcher in (lambda d:d.update(scale=.5),lambda d:d.update(index=1),lambda d:d.update(index=False),lambda d:d.update(scale=True),
                        lambda d:d['entries'][1].update(threshold=2),lambda d:d['entries'][1].update(threshold=float('inf')),
                        lambda d:d['entries'][0].update(threshold=True),lambda d:d['entries'].pop()):
            d=deepcopy(self.graph);patcher(d)
            with self.assertRaises((ValueError,OverflowError)):eq.registration_contract(self.context,{self.path:eq.encode({'model':d})},self.icon)

    def test_api_source_refuses_identifier_injection_and_duplicate_ids(self):
        c=eq.registration_contract(self.context,self.assets,self.icon)
        with self.assertRaisesRegex(ValueError,'Duplicate'):eq.registration_java([c,c])
        c['icon']='"; malicious();'
        with self.assertRaisesRegex(ValueError,'literal'):eq.registration_java([c])

    def test_api_source_does_not_silently_round_bounds_or_change_dye_contract(self):
        for changes in ({'lower_inclusive':True},{'upper_exclusive':3.1},{'upper_exclusive':float('nan')},
                        {'cmd_float_index':False},{'dyeable_default_color':0xFFFFFF},{'predicate_strategy':'OR'}):
            c=eq.registration_contract(self.context,self.assets,self.icon);c.update(changes)
            with self.subTest(changes=changes),self.assertRaises(ValueError):eq.registration_java([c])

    def test_api_source_refuses_overlap_but_allows_exact_adjacent_intervals(self):
        c=eq.registration_contract(self.context,self.assets,self.icon)
        second=deepcopy(c);second.update(bedrock_identifier='ia_port:a_second',lower_inclusive=2.5,upper_exclusive=4)
        with self.assertRaisesRegex(ValueError,'Overlapping'):eq.registration_java([c,second])
        second['lower_inclusive']=3
        self.assertEqual(eq.registration_java([c,second]).decode().count('        add(event,'),2)


class EquipmentSafetyTests(unittest.TestCase):
    def test_installable_extension_names_refused(self):
        for p in ('a.mcpack','a.zip','a.jar','a.tar.gz'):
            with self.assertRaises(ValueError):eq.paths_for(p)

    def test_any_existing_sidecar_or_symlink_blocks_publication(self):
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/'a.equipment-stage.tar.gz'
            for p in eq.paths_for(output).values():
                p.write_bytes(b'owner')
                with self.assertRaisesRegex(ValueError,'exists'):eq.build_stage(output)
                self.assertEqual(p.read_bytes(),b'owner');p.unlink()
            output.symlink_to(Path(temp)/'not_there')
            with self.assertRaisesRegex(ValueError,'exists'):eq.build_stage(output)

    def test_wrong_or_symlink_source_refused_without_output(self):
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)/'bad.zip';source.write_bytes(b'bad');output=Path(temp)/'a.equipment-stage.tar.gz'
            with self.assertRaisesRegex(ValueError,'exact TEST5'):eq.build_stage(output,source)
            linked=Path(temp)/'linked.zip';linked.symlink_to(source)
            with self.assertRaisesRegex(ValueError,'regular source'):eq.build_stage(output,linked)
            self.assertTrue(all(not p.exists() for p in eq.paths_for(output).values()))

    def test_cli_two_is_stage_pending_not_full_success(self):
        report={'result':eq.STAGE,'summary':{},'release_gate':{'full_conversion_complete':False}}
        with patch.object(eq,'build_stage',return_value=report),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(eq.main(['--output','a.equipment-stage.tar.gz']),2)
        with patch.object(eq,'build_stage',side_effect=ValueError('bad')),contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(eq.main(['--output','a.mcpack']),1)


class ActualEquipmentStageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='bedrock-equipment-tests-');cls.addClassCleanup(cls.temp.cleanup);cls.root=Path(cls.temp.name)
        cls.source=cls.root/'TEST5.zip';cls.output=cls.root/'offline/gear.equipment-stage.tar.gz';cls.second=cls.root/'explicit/gear.equipment-stage.tar.gz'
        real=eq.geo.armor.build_pack
        def capture(output,version,source=None):
            result=real(output,version,source);shutil.copyfile(output,cls.source);return result
        with patch.object(socket,'socket',side_effect=AssertionError('network')),patch.object(eq.geo.armor,'build_pack',side_effect=capture):
            cls.report=eq.build_stage(cls.output);cls.report2=eq.build_stage(cls.second,cls.source)
        with tarfile.open(cls.output,'r:gz') as tar:
            cls.files={m.name:tar.extractfile(m).read() for m in tar}
        cls.ledger=eq.load(cls.files['equipment-stage.json']);cls.assets=eq.tx.read_pack(cls.source)
        cls.updates=cls.ledger['context_updates'];cls.review=eq.geo.armor.load_review()

    def test_explicit_and_offline_outputs_identical_without_network(self):
        self.assertEqual(eq.tx.sha_file(self.source)['sha256'],eq.tx.target.read_profile()['source']['sha256'])
        self.assertEqual(self.output.read_bytes(),self.second.read_bytes());self.assertEqual(self.report,self.report2)
        for key in ('report','index'):self.assertEqual(eq.paths_for(self.output)[key].read_bytes(),eq.paths_for(self.second)[key].read_bytes())
        self.assertEqual(eq.tx.sha_file(self.output)['sha256'],self.report['internal_archive']['sha256'])

    def test_all_8055_prior_artifacts_and_source_payloads_are_unchanged(self):
        prior=self.ledger['prior_artifacts_retained'];self.assertEqual(len(prior),8055)
        for path,info in prior.items():self.assertEqual(info,{'bytes':len(self.files[path]),'sha256':eq.digest(self.files[path])})
        self.assertEqual(eq.digest(eq.encode(eq.link.compact_index(eq.load(self.files['stage.json'])))),eq.digest(eq.encode(eq.prior_index())))
        self.assertEqual(self.ledger['source_payload_sha256'],{p:eq.digest(b) for p,b in self.assets.items()})
        for r in eq.link.texture_index()['textures']:self.assertEqual(self.files[r['original_copy']],self.assets[r['source_path']])

    def test_15_generated_contexts_add_1212_edges_and_46_surface_faces(self):
        self.assertEqual(len(self.updates),15);self.assertEqual(len(self.ledger['generated_models']),15)
        self.assertEqual(sum(r['side_faces'] for r in self.updates),1212)
        self.assertEqual(sum(r['source_faces'] for r in self.updates),1258)
        self.assertEqual(self.report['summary']['generated_surface_faces'],46)
        self.assertEqual(self.report['summary']['combined_regular_attachable_candidates'],938)
        self.assertEqual(self.report['summary']['combined_authored_and_generated_source_faces'],67940)
        for r in self.ledger['generated_models']:
            self.assertTrue(all(gen.audit_quad(q) for q in r['quads']))
            self.assertTrue(r['arbitrary_authored_signed_sizes_not_modified'])
            layer_counts={layer['index']:layer['side_faces']+2 for layer in r['layers']}
            for layer,count in layer_counts.items():self.assertEqual(sum(q['layer']==layer for q in r['quads']),count)

    def test_15_icon_atlas_entries_point_to_original_16_or_32_pixel_png_not_worn_crop(self):
        atlas=eq.load(self.files['resource_pack/textures/item_texture.json'])
        self.assertEqual(atlas['texture_name'],'atlas.items');self.assertEqual(len(atlas['texture_data']),15)
        for row in self.updates:
            icon=row['icon'];path=atlas['texture_data'][icon['key']]['textures']
            self.assertEqual(path,icon['texture']);self.assertEqual(self.files['resource_pack/'+path+'.png'],self.assets[icon['source_png']])
            self.assertIn(icon['original_size'],([16,16],[32,32]));self.assertNotIn('/worn/',path)
            self.assertTrue(icon['bitmap_unchanged'])

    def test_original_8_null_darkness_icons_link_without_whitening_visible_layers(self):
        armor=[r for r in self.updates if r['worn_slot'] is not None];self.assertEqual(len(armor),8)
        for row in armor:
            self.assertEqual(row['icon']['visible_layer'],1)
            plans=row['effective_render_tints'];self.assertEqual(sum(bool(p['draw_disabled']) for p in plans),1)
            self.assertTrue(any(not p['source_tint']['resolved'] and p['draw_disabled']=='source_whole_sheet_alpha_zero' for p in plans))
            self.assertTrue(all(p['draw_disabled'] or p['source_tint']['resolved'] for p in plans))
            docs=eq.load(self.files[row['files']['attachable']['path']])['minecraft:attachable']['description']
            self.assertEqual(sum(next(iter(p.values()))=='0.0' for p in docs['render_controllers']),1)
            self.assertIn("context.item_slot == 'main_hand'",docs['item'][row['native_identifier_candidate']])
            self.assertNotIn("context.item_slot == 'head'",docs['item'][row['native_identifier_candidate']])

    def test_dyeable_custom_attachable_format_and_gui_color_gate_are_explicit(self):
        self.assertFalse(self.ledger['release_gate']['native_dyeable_gui_color_parity_verified'])
        self.assertEqual(self.report['summary']['dyeable_registration_gui_color_acceptance_pending'],8)
        for c in self.ledger['registration_contracts']:
            self.assertFalse(c['dyed_gui_color_behavior_verified'])
            self.assertEqual(c['gui_component_color_acceptance_required'],c['dyeable_default_color'] is not None)
        for row in self.updates:
            doc=eq.load(self.files[row['files']['attachable']['path']])
            self.assertEqual(doc['format_version'],'1.21.30' if row['worn_slot'] else '1.10.0')
        for row in self.ledger['worn_slots']:
            doc=eq.load(self.files[row['files']['attachable']['path']])
            self.assertEqual(doc['format_version'],'1.21.30')
            for texture in doc['minecraft:attachable']['description']['textures'].values():
                self.assertTrue('resource_pack/'+texture+'.png' in self.files or texture in eq.references()['engine_texture_allowlist'])

    def test_all_new_geometry_and_controller_animation_texture_links_resolve(self):
        parts=animations=0
        for row in self.updates:
            docs={k:eq.load(self.files[v['path']]) for k,v in row['files'].items()}
            d=docs['attachable']['minecraft:attachable']['description']
            self.assertEqual(set(d['geometry'].values()),{g['description']['identifier'] for g in docs['geometry']['minecraft:geometry']})
            self.assertEqual({next(iter(r)) for r in d['render_controllers']},set(docs['controllers']['render_controllers']))
            self.assertEqual(set(d['animations'].values()),set(docs['animations']['animations']))
            for path in d['textures'].values():
                if path!=eq.link.GLINT_TEXTURE:self.assertIn('resource_pack/'+path+'.png',self.files)
            for g in docs['geometry']['minecraft:geometry']:
                for b in g['bones']:
                    for cube in b.get('cubes',[]):self.assertTrue(all(n>=0 for n in cube['size']))
            parts+=len(d['render_controllers']);animations+=len(d['animations'])
        self.assertEqual(parts,23);self.assertEqual(animations,75)

    def test_26_vanilla_generated_contexts_and_23_specials_not_falsely_converted(self):
        self.assertEqual(len(self.ledger['pending_generated_contexts']),26)
        self.assertEqual(self.report['summary']['pending_regular_contexts'],1270)
        self.assertEqual(self.report['summary']['special_occurrences_pending'],23)
        for row in self.ledger['pending_generated_contexts']:
            self.assertTrue(row['model'].startswith('minecraft:'));self.assertTrue(row['missing_from_pack_not_missing_vanilla'])
            self.assertNotIn(f"resource_pack/attachables/ia_port/{row['context_id']}.json",self.files)
        prior=eq.prior_index();updates={r['id'] for r in self.updates}
        self.assertEqual(len({r['id'] for r in prior['contexts']}),2208)
        self.assertTrue(updates<={r['id'] for r in prior['contexts'] if not r['files']})

    def test_eight_worn_tiles_are_exact_java_atlas_crops_including_null_resolution(self):
        self.assertEqual(len(self.ledger['worn_tiles']),8)
        for row in self.ledger['worn_tiles']:
            source=Image.open(io.BytesIO(self.assets[row['source_atlas']])).convert('RGBA')
            expected=source.crop(row['source_rectangle']);actual=Image.open(io.BytesIO(self.files[row['path']])).convert('RGBA')
            self.assertEqual(actual.size,(128,64));self.assertEqual(actual.tobytes(),expected.tobytes())
            self.assertEqual(eq.digest(actual.tobytes()),row['source_rgba_sha256']);self.assertTrue(row['not_an_inventory_icon'])
        self.assertTrue(any(r['set']=='null_armor' for r in self.ledger['worn_tiles']))

    def test_four_worn_routers_cover_16_set_slot_cases_and_leave_other_wearers_pending(self):
        self.assertEqual(len(self.ledger['worn_slots']),4);self.assertEqual(self.report['summary']['worn_set_slot_routes'],16)
        custom_ids=set()
        for row in self.ledger['worn_slots']:
            self.assertTrue(row['adult_player_only']);self.assertFalse(row['native_rig_slot_trim_material_tested'])
            d=eq.load(self.files[row['files']['attachable']['path']])['minecraft:attachable']['description']
            custom_ids.update(row['custom_icon_item_ids'])
            self.assertEqual(len(row['custom_icon_item_ids']),2)
            for name in d['textures']:
                if name not in ('default','enchanted'):self.assertIn('resource_pack/'+d['textures'][name]+'.png',self.files)
            self.assertIn('geometry.ia_worn_'+row['slot'],d['geometry'].values())
            self.assertTrue(row['ordinary_leather_reserved_dye_behavior_matches_source_intent'])
        self.assertEqual(custom_ids,{r['native_identifier_candidate'] for r in self.updates if r['worn_slot']})
        self.assertFalse(self.ledger['release_gate']['all_wearer_types_supported'])

    def test_fifteen_registration_intervals_follow_actual_graph_and_do_not_spill(self):
        contracts=self.ledger['registration_contracts'];self.assertEqual(len(contracts),15)
        for c in contracts:
            g=eq.load(self.assets[c['source_occurrence']['graph']])['model']
            low,high=c['lower_inclusive'],c['upper_exclusive']
            values=[0,low,high,adjacent_float32(low,-1),adjacent_float32(low,1),adjacent_float32(high,-1),adjacent_float32(high,1),(low+high)/2,1e9]
            for value in values:
                v=gen.F32(value)
                eligible=[e for e in g['entries'] if gen.F32(e['threshold'])<=v]
                selected=eligible[-1]['model'] if eligible else g['fallback']
                expected=eq.digest(eq.encode(selected))==c['source_occurrence']['node_sha256']
                self.assertEqual(eq.registration_matches(c,c['java_item'],c['java_item_model'],v),expected)
            self.assertFalse(c['registered_or_extension_loaded']);self.assertFalse(c['live_component_compatibility_verified'])
        java=self.files[self.ledger['registration_java_source']].decode()
        self.assertEqual(java.count('        add(event,'),15)
        self.assertIn('upper).negate()',java)
        self.assertEqual(sum(c['dyeable_default_color'] is not None for c in contracts),8)

    def test_missing_icons_evo2_and_previous_armor_weapon_portal_payloads_stay_original(self):
        missing=[r for r in self.review['icons'] if not r['available']];self.assertEqual(len(missing),8)
        mapped={r['signature']['model'] for r in self.updates}
        self.assertTrue(all(r['model'] not in mapped for r in missing))
        g=eq.load(self.assets['assets/minecraft/items/diamond_hoe.json'])['model']
        self.assertEqual(next(e['model'] for e in g['entries'] if e['threshold']==3),{'type':'minecraft:model','model':'minecraft:item/diamond_hoe'})
        previous=eq.load(self.files['stage.json'])
        roots={r['signature']['model'] for r in previous['contexts'] if r['files']}
        for i in range(1,8):self.assertIn(f'minecraft:envy_evo_model/dimensional_portal_{i}',roots)
        self.assertIn('doombringer_axe:doombringer_axe_model/doombringer_axe_ultimate',roots)
        self.assertIn('reaper:reaper_model/avarice_scythe_evo',roots)

    def test_hash_inventory_index_and_release_gates_remain_truthful(self):
        self.assertEqual(set(self.files)-{'equipment-stage.json'},set(self.ledger['artifacts_excluding_this_ledger']))
        for p,info in self.ledger['artifacts_excluding_this_ledger'].items():self.assertEqual(info,{'bytes':len(self.files[p]),'sha256':eq.digest(self.files[p])})
        raw=eq.paths_for(self.output)['index'].read_bytes();self.assertEqual(eq.digest(raw),self.report['equipment_index']['sha256'])
        self.assertEqual(eq.load(gzip.decompress(raw)),eq.compact_index(self.ledger))
        self.assertFalse(any(p.endswith('manifest.json') or p.endswith('.jar') for p in self.files))
        self.assertFalse(any(p.startswith('geyser/mappings/') for p in self.files))
        for k,v in self.ledger['release_gate'].items():
            if k!='remaining':self.assertIs(v,False,k)

    def test_publication_failure_removes_only_new_outputs(self):
        output=self.root/'atomic/gear.equipment-stage.tar.gz';real=eq.tx.publish_new;calls=[]
        def publish(source,dest):
            calls.append(dest)
            if len(calls)==2:dest.write_bytes(b'concurrent owner')
            return real(source,dest)
        def small(assets,artifacts):artifacts.write('test-only.txt',b'test');return deepcopy(self.report),{'test_only':True}
        with patch.object(eq,'compile_stage',side_effect=small),patch.object(eq,'compact_index',return_value={'test_only':True}),patch.object(eq.tx,'publish_new',side_effect=publish):
            with self.assertRaises(FileExistsError):eq.build_stage(output,self.source)
        self.assertFalse(output.exists());self.assertFalse(eq.paths_for(output)['index'].exists())
        self.assertEqual(eq.paths_for(output)['report'].read_bytes(),b'concurrent owner')

    def test_concurrent_source_change_refused_before_publication(self):
        source=self.root/'mutable.zip';shutil.copyfile(self.source,source);output=self.root/'changed/gear.equipment-stage.tar.gz'
        def change(assets,artifacts):source.write_bytes(b'changed');return deepcopy(self.report),{'test_only':True}
        with patch.object(eq,'compile_stage',side_effect=change),self.assertRaisesRegex(ValueError,'Source changed'):eq.build_stage(output,source)
        self.assertTrue(all(not p.exists() for p in eq.paths_for(output).values()))


if __name__=='__main__':
    unittest.main()
