import base64
from copy import deepcopy
import contextlib
import gzip
import io
import json
from pathlib import Path
import socket
import struct
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zlib

from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import audit_bedrock_blueprints as bp


def png(color=(10,20,30,255), compression=6):
    out=io.BytesIO();Image.new('RGBA',(2,2),color).save(out,format='PNG',compress_level=compression)
    return out.getvalue()


def png16():
    def chunk(kind,body):
        return struct.pack('>I',len(body))+kind+body+struct.pack('>I',zlib.crc32(kind+body)&0xffffffff)
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1,1,16,6,0,0,0))
            +chunk(b'IDAT',zlib.compress(b'\0'+struct.pack('>HHHH',257,514,771,65535)))+chunk(b'IEND',b''))


def project():
    return {'meta':{'format_version':'4.10','model_format':'free','box_uv':False},
        'elements':[{'uuid':'cube','type':'cube','from':[0,0,0],'to':[1,1,1],
                     'faces':{'north':{'uv':[0,0,2,2],'texture':0}}}],
        'outliner':[{'uuid':'bone','name':'body','origin':[0,0,0], 'children':['cube']}],
        'textures':[{'uuid':'tex','name':'actual.png','source':bp.PNG_PREFIX+base64.b64encode(png()).decode(),
                     'path':'/not/read/secret.png','relative_path':'../../not/read.png'}],
        'animations':[{'uuid':'animation','name':'skill','length':1,'loop':'once','override':True,
            'animators':{'bone':{'type':'bone','name':'body','keyframes':[keyframe()]}}}]}


def keyframe(time=0,channel='position',mode='linear'):
    return {'uuid':'key','time':time,'channel':channel,'interpolation':mode,
            'data_points':[{'x':'0','y':'0','z':'0'}]}


def tar_bytes(members):
    data=io.BytesIO()
    with tarfile.open(fileobj=data,mode='w',format=tarfile.PAX_FORMAT) as archive:
        for name,body,kind in members:
            info=tarfile.TarInfo(name);info.type=kind
            info.size=len(body) if kind==tarfile.REGTYPE else 0
            if kind in {tarfile.SYMTYPE,tarfile.LNKTYPE}:info.linkname='../../outside'
            archive.addfile(info,io.BytesIO(body) if kind==tarfile.REGTYPE else None)
    return gzip.compress(data.getvalue(),mtime=0)


class BlueprintArchiveSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)

    def archive(self,rows):
        path=self.root/'input.tar.gz';path.write_bytes(tar_bytes(rows));return path

    def test_reads_nested_unicode_paths_without_extracting_or_rewriting(self):
        name='blueprints/ᴇɴᴠʏ ᴇᴠᴏʟᴜᴛɪᴏɴ/demo.bbmodel';body=bp.encode(project())
        path=self.archive([('blueprints',b'',tarfile.DIRTYPE),(name,body,tarfile.REGTYPE)])
        before=path.read_bytes()
        with patch.object(tarfile.TarFile,'extractall',side_effect=AssertionError('extractall')):
            rows,identity=bp.read_archive(path)
        self.assertEqual(rows,{'demo':body});self.assertEqual(identity['project_paths'],{'demo':name})
        self.assertFalse(identity['extracted_to_filesystem']);self.assertEqual(identity['project_members'],1)
        self.assertEqual(path.read_bytes(),before);self.assertEqual(list(self.root.iterdir()),[path])

    def test_rejects_traversal_absolute_noncanonical_backslash_drive_paths(self):
        for name in ['../demo.bbmodel','/blueprints/demo.bbmodel','blueprints/../demo.bbmodel',
                     'blueprints/./demo.bbmodel','blueprints//demo.bbmodel','blueprints\\demo.bbmodel',
                     'blueprints/C:demo.bbmodel','blueprints/\x01demo.bbmodel']:
            with self.subTest(name=name),self.assertRaises(ValueError):
                bp.read_archive(self.archive([(name,b'{}',tarfile.REGTYPE)]))

    def test_links_devices_and_fifos_are_refused(self):
        for kind in [tarfile.SYMTYPE,tarfile.LNKTYPE,tarfile.CHRTYPE,tarfile.BLKTYPE,tarfile.FIFOTYPE]:
            with self.subTest(kind=kind),self.assertRaisesRegex(ValueError,'Links'):
                bp.read_archive(self.archive([('blueprints/demo.bbmodel',b'',kind)]))

    def test_duplicate_paths_and_basename_collisions_are_not_last_writer_wins(self):
        for names in [('blueprints/demo.bbmodel','blueprints/demo.bbmodel'),
                      ('blueprints/a/demo.bbmodel','blueprints/b/demo.bbmodel')]:
            with self.subTest(names=names),self.assertRaisesRegex(ValueError,'Duplicate'):
                bp.read_archive(self.archive([(n,b'{}',tarfile.REGTYPE) for n in names]))

    def test_rejects_non_blueprint_payloads_and_empty_archive(self):
        for rows in [[],[('plugins/a.jar',b'x',tarfile.REGTYPE)],
                     [('blueprints/a.png',b'x',tarfile.REGTYPE)],
                     [('blueprints/demo.bbmodel',b'',tarfile.REGTYPE)]]:
            with self.subTest(rows=rows),self.assertRaises(ValueError):bp.read_archive(self.archive(rows))

    def test_compressed_unpacked_member_and_count_limits(self):
        path=self.archive([('blueprints/a.bbmodel',b'{}',tarfile.REGTYPE),
                           ('blueprints/b.bbmodel',b'{}',tarfile.REGTYPE)])
        for field,limit in [('MAX_ARCHIVE',1),('MAX_UNPACKED',100),('MAX_PROJECT',1),('MAX_PROJECTS',1)]:
            with self.subTest(field=field),patch.object(bp,field,limit),self.assertRaises(ValueError):bp.read_archive(path)

    def test_symlink_input_is_not_followed(self):
        path=self.archive([('blueprints/demo.bbmodel',b'{}',tarfile.REGTYPE)])
        link=self.root/'link.tar.gz';link.symlink_to(path)
        with self.assertRaisesRegex(ValueError,'regular'):bp.read_archive(link)

    def test_archive_hash_pin_checked_before_parsing(self):
        path=self.archive([('blueprints/demo.bbmodel',b'{}',tarfile.REGTYPE)])
        _,identity=bp.read_archive(path)
        bp.read_archive(path,identity)
        identity['sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'identity'):bp.read_archive(path,identity)


class BlueprintProjectAuditTests(unittest.TestCase):
    def test_duplicate_json_keys_nonfinite_and_deep_json_refused(self):
        for raw in [b'{"x":1,"x":2}',b'{"x":NaN}',b'{"x":Infinity}',b'{"x":1e999}']:
            with self.subTest(raw=raw),self.assertRaises(ValueError):bp.strict_json(raw)
        with patch.object(bp,'MAX_DEPTH',2),self.assertRaisesRegex(ValueError,'nesting'):
            bp.strict_json(b'[[[[1]]]]')

    def test_source_project_required_not_generated_java_mesh(self):
        with self.assertRaisesRegex(ValueError,'complete Blockbench'):
            bp.inspect_project('demo',b'{"elements":[],"textures":{},"display":{}}')

    def test_original_project_not_mutated_or_external_paths_read(self):
        source=project();raw=bp.encode(source)
        with patch.object(socket,'socket',side_effect=AssertionError('network')):
            record=bp.inspect_project('demo',raw)
        self.assertEqual(raw,bp.encode(source));self.assertEqual(record['sha256'],bp.digest(raw))
        self.assertEqual(record['element_count'],1);self.assertEqual(record['bone_count'],1)
        self.assertFalse(record['conversion_performed']);self.assertFalse(record['textures'][0]['external_path_followed'])
        self.assertNotIn('/not/read',bp.encode(record).decode())

    def test_separate_bb5_groups_resolve_uuid_without_losing_hierarchy(self):
        d=project();definition=deepcopy(d['outliner'][0]);definition.pop('children')
        d['groups']=[definition];d['outliner']=[{'uuid':'bone','children':['cube'],'isOpen':True}]
        record=bp.inspect_project('demo',bp.encode(d));bone=record['bones'][0]
        self.assertEqual(bone['name'],'body');self.assertEqual(bone['direct_element_uuids'],['cube'])
        self.assertEqual(record['animations'][0]['counts']['keyframes'],1)

    def test_conflicting_separate_group_name_cannot_silently_override(self):
        d=project();g=deepcopy(d['outliner'][0]);g['name']='other';d['groups']=[g]
        with self.assertRaisesRegex(ValueError,'Conflicting'):bp.inspect_project('demo',bp.encode(d))

    def test_missing_duplicate_and_cyclic_outliner_references_are_refused(self):
        for change in ('missing_element','duplicate_element','duplicate_group','same_id_as_element','missing_group_name'):
            d=project()
            if change=='missing_element':d['outliner'][0]['children']=['absent']
            elif change=='duplicate_element':d['outliner'][0]['children']=['cube','cube']
            elif change=='duplicate_group':d['outliner'][0]['children'].append(deepcopy(d['outliner'][0]))
            elif change=='same_id_as_element':d['outliner'][0]['uuid']='cube'
            else:del d['outliner'][0]['name']
            with self.subTest(change=change),self.assertRaises(ValueError):bp.inspect_project('demo',bp.encode(d))

    def test_hidden_unparented_and_nonexported_elements_not_deleted(self):
        d=project();d['elements'][0]['visibility']=False;d['elements'][0]['export']=False
        d['outliner'][0]['visibility']=False;d['outliner'][0]['export']=False;d['outliner'][0]['children']=[]
        record=bp.inspect_project('demo',bp.encode(d));self.assertEqual(record['element_count'],1)
        self.assertFalse(record['bones'][0]['source_export']);self.assertFalse(record['bones'][0]['source_visibility'])
        self.assertIn('unparented_elements_not_discarded',[x['kind'] for x in record['diagnostics']])
        self.assertEqual(record['textures'][0]['declared_face_references'],1)

    def test_duplicate_name_is_reported_not_renamed_or_merged(self):
        d=project();d['outliner'].append({'uuid':'other','name':'body','children':[]})
        record=bp.inspect_project('demo',bp.encode(d));self.assertEqual(record['bone_count'],2)
        self.assertIn('duplicate_group_name_not_renamed',[x['kind'] for x in record['diagnostics']])

    def test_unknown_bone_uuid_is_reported_not_retargeted_by_matching_name(self):
        d=project();anim=d['animations'][0]['animators'];anim['unknown']=anim.pop('bone')
        record=bp.inspect_project('demo',bp.encode(d));issue=record['diagnostics'][0]
        self.assertEqual(issue['kind'],'orphan_bone_animator_uuid')
        self.assertEqual(issue['same_name_group_uuids_not_retargeted'],['bone'])
        self.assertEqual(record['animations'][0]['counts']['keyframes'],1)

    def test_duplicate_channel_times_keep_same_and_different_data(self):
        d=project();keys=d['animations'][0]['animators']['bone']['keyframes']
        keys.append(deepcopy(keys[0]));keys.append(keyframe(1));keys.append(keyframe(1))
        keys[-1]['data_points'][0]['x']=2
        record=bp.inspect_project('demo',bp.encode(d));issues=record['diagnostics']
        self.assertEqual(len(issues),2);self.assertEqual([i['identical_data_points'] for i in issues],[True,False])
        self.assertEqual(record['animations'][0]['counts']['keyframes'],4)

    def test_scripts_and_expressions_only_counted_not_executed(self):
        d=project();keys=d['animations'][0]['animators']['bone']['keyframes']
        keys[0]['data_points'][0]['x']='__import__("os").system("false")'
        keys.append({'time':.5,'channel':'timeline','interpolation':'linear','data_points':[{'script':'mm:example'}]})
        record=bp.inspect_project('demo',bp.encode(d))
        self.assertEqual(record['animations'][0]['counts']['expression_components_not_evaluated'],1)
        self.assertEqual(record['diagnostics'][0]['kind'],'runtime_effect_marker_not_executed')

    def test_step_bezier_extra_keys_and_outside_duration_are_not_flattened_or_dropped(self):
        d=project();keys=d['animations'][0]['animators']['bone']['keyframes']
        keys.extend([keyframe(2,mode='step'),keyframe(3,mode='bezier')]);keys[-1]['bezier_left_time']=[-.1]*3
        record=bp.inspect_project('demo',bp.encode(d));a=record['animations'][0]
        self.assertEqual(a['interpolations'],{'bezier':1,'linear':1,'step':1})
        self.assertEqual(a['counts']['keyframes_outside_declared_length'],2)
        self.assertEqual(a['source_sha256'],bp.digest(bp.encode(d['animations'][0])))

    def test_boolean_time_nonfinite_strings_and_keyframe_budget(self):
        d=project();d['animations'][0]['animators']['bone']['keyframes'][0]['time']=True
        with self.assertRaisesRegex(ValueError,'not boolean'):bp.inspect_project('demo',bp.encode(d))
        d=project();d['animations'][0]['animators']['bone']['keyframes'][0]['data_points'][0]['x']='1e9999'
        r=bp.inspect_project('demo',bp.encode(d));self.assertEqual(r['animations'][0]['counts']['expression_components_not_evaluated'],1)
        with patch.object(bp,'MAX_KEYFRAMES',0),self.assertRaisesRegex(ValueError,'Keyframe budget'):
            bp.inspect_project('demo',bp.encode(project()))

    def test_embedded_png_required_bad_base64_or_wrong_format_refused(self):
        for source in ['https://example.invalid/texture.png',bp.PNG_PREFIX+'!',
                       bp.PNG_PREFIX+base64.b64encode(b'not an image').decode()]:
            d=project();d['textures'][0]['source']=source
            with self.subTest(source=source),self.assertRaises(ValueError):bp.inspect_project('demo',bp.encode(d))

    def test_invalid_boolean_negative_or_unknown_texture_index_refused(self):
        for value in [True,-1,1,'0']:
            d=project();d['elements'][0]['faces']['north']['texture']=value
            with self.subTest(value=value),self.assertRaisesRegex(ValueError,'texture index'):
                bp.inspect_project('demo',bp.encode(d))

    def test_unused_texture_is_preserved_and_hash_includes_transparent_rgb(self):
        d=project();d['textures'].append({'name':'unused','source':bp.PNG_PREFIX+base64.b64encode(png((99,88,77,0))).decode()})
        r=bp.inspect_project('demo',bp.encode(d));self.assertEqual(len(r['textures']),2)
        self.assertEqual(r['textures'][1]['declared_face_references'],0)
        self.assertNotEqual(bp.png_record(png((99,88,77,0)))['rgba8_sha256'],bp.png_record(png((0,0,0,0)))['rgba8_sha256'])

    def test_different_png_encoding_pixel_match_is_not_byte_identity_or_binding(self):
        raw=png(compression=0);other=png(compression=9);self.assertNotEqual(raw,other)
        d=project();d['textures'][0]['source']=bp.PNG_PREFIX+base64.b64encode(raw).decode()
        record=bp.inspect_project('demo',bp.encode(d))
        java={'assets/x/textures/a.png':bp.png_record(other)}
        bp.associate_textures(record,java,set(java));m=record['textures'][0]['java_matches']
        self.assertEqual(m['same_file_bytes'],[]);self.assertEqual(m['same_group_decoded_rgba8'],list(java))
        self.assertFalse(m['replacement_chosen'])

    def test_global_match_does_not_silently_bind_different_java_group(self):
        r=bp.inspect_project('demo',bp.encode(project()));java={'assets/other/textures/a.png':bp.png_record(png())}
        bp.associate_textures(r,java,set());m=r['textures'][0]['java_matches']
        self.assertEqual(m['same_file_bytes'],list(java));self.assertEqual(m['same_group_file_bytes'],[])
        self.assertFalse(m['replacement_chosen'])

    def test_high_bit_png_never_counts_as_exact_rgba8_match(self):
        raw=png16();a=bp.png_record(raw);self.assertEqual(a['png_bit_depth'],16)
        self.assertIsNone(bp.comparable_pixels(a));self.assertTrue(a['rgba8_is_only_diagnostic_for_high_bit_depth'])
        r={'textures':[deepcopy(a)]};bp.associate_textures(r,{'a':a},{'a'});m=r['textures'][0]['java_matches']
        self.assertEqual(m['same_file_bytes'],['a']);self.assertEqual(m['same_decoded_rgba8'],[])

    def test_png_crc_damage_and_pixel_budget_refused(self):
        broken=bytearray(png());broken[-5]^=1
        with self.assertRaises((ValueError,OSError,SyntaxError)):bp.png_record(bytes(broken))
        with patch.object(bp.tx,'MAX_PIXELS',1),self.assertRaisesRegex(ValueError,'pixel budget'):bp.png_record(png())


class BlueprintActualSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.temp.cleanup);cls.root=Path(cls.temp.name)
        cls.java=cls.root/'source.zip';cls.explicit=cls.root/'explicit.blueprint-audit.json.gz'
        cls.offline=cls.root/'offline.blueprint-audit.json.gz'
        with patch.object(socket,'socket',side_effect=AssertionError('network')):
            bp.geo.armor.build_pack(cls.java,'26.3')
            cls.report=bp.run_audit(cls.explicit,cls.java)
            cls.offline_report=bp.run_audit(cls.offline)

    def test_all_312_groups_1124_piece_contexts_818_clips_29650_keyframes_accounted(self):
        s=self.report['summary']
        for key,n in {'projects':312,'test5_modelengine_groups':312,'test5_modelengine_item_contexts':1124,
                      'matched_group_names':312,'bones':1737,'elements':4379,'animations':818,'keyframes':29650,
                      'embedded_texture_entries':632,'native_artifacts_generated':0}.items():self.assertEqual(s[key],n,key)
        self.assertEqual(self.report['missing_blueprint_group_names'],[]);self.assertEqual(self.report['extra_blueprint_group_names'],[])

    def test_explicit_and_offline_reconstruction_audits_byte_identical_without_network(self):
        self.assertEqual(self.explicit.read_bytes(),self.offline.read_bytes())
        self.assertEqual(self.report,self.offline_report)
        self.assertEqual(bp.tx.sha_file(self.java)['sha256'],bp.read_profile()['source']['sha256'])

    def test_original_archive_and_every_project_hash_identical_to_pin(self):
        expected=bp.source_profile()['source'];projects,inventory=bp.read_archive(bp.ROOT/expected['filename'],expected)
        self.assertEqual(inventory,self.report['archive_inspection']);self.assertEqual(len(projects),312)
        for row in self.report['projects']:
            self.assertEqual(row['sha256'],bp.digest(projects[row['model']]))
            self.assertEqual(row['source_path'],inventory['project_paths'][row['model']])
        envy=next(r for r in self.report['projects'] if r['model']=='envy_evo_arrow')
        self.assertIn('ᴇɴᴠʏ ᴇᴠᴏʟᴜᴛɪᴏɴ',envy['source_path'])

    def test_texture_file_pixel_and_group_counts_not_conflated(self):
        s=self.report['summary']
        self.assertEqual(s['embedded_texture_file_identical'],7)
        self.assertEqual(s['embedded_texture_rgba8_equal_only'],602)
        self.assertEqual(s['embedded_texture_no_full_image_match'],23)
        self.assertEqual(s['same_group_texture_matches'],563);self.assertEqual(s['no_same_group_texture_match'],69)
        self.assertEqual(s['face_referenced_textures_without_same_group_match'],22)
        for r in self.report['projects']:
            for t in r['textures']:self.assertFalse(t['java_matches']['replacement_chosen'])

    def test_known_orphan_duplicate_and_runtime_markers_kept_explicit(self):
        self.assertEqual(self.report['diagnostic_counts'],{'orphan_bone_animator_uuid':59,
            'duplicate_channel_time_not_deduplicated':49,'runtime_effect_marker_not_executed':4})
        self.assertEqual(self.report['keyframe_interpolations'],{'linear':15899,'catmullrom':13709,'step':41,'bezier':1})
        duplicates=[d for p in self.report['projects'] for d in p['diagnostics'] if d['kind']=='duplicate_channel_time_not_deduplicated']
        self.assertEqual(sum(d['identical_data_points'] for d in duplicates),39)

    def test_source_gate_resolved_but_no_new_native_acceptance_or_registration(self):
        gate=self.report['release_gate'];self.assertTrue(gate['blueprint_archive_available'])
        self.assertTrue(gate['missing_original_modelengine_blueprint_request_resolved'])
        for field in ['name_coverage_proves_geometry_or_runtime_equivalence','full_conversion_complete','mcpack_created',
                      'native_client_tested','server_modified','scripts_or_expressions_executed','automatic_texture_replacement']:
            self.assertFalse(gate[field],field)
        self.assertEqual(gate['new_registered_items_or_entities'],0)

    def test_altered_manifest_and_archive_pins_refused(self):
        temp=self.root/'changed';temp.mkdir();manifest=temp/'blueprint-source.json'
        manifest.write_bytes((bp.PROFILE/manifest.name).read_bytes()+b' ')
        with self.assertRaisesRegex(ValueError,'manifest identity'):bp.source_profile(temp)
        fake=self.root/'changed.tar.gz';fake.write_bytes(b'not the source')
        with self.assertRaisesRegex(ValueError,'archive identity'):
            bp.run_audit(self.root/'bad.blueprint-audit.json.gz',self.java,fake)
        self.assertFalse((self.root/'bad.blueprint-audit.json.gz').exists())

    def test_altered_java_source_refused_and_no_artifact_published(self):
        fake=self.root/'wrong.zip';fake.write_bytes(b'wrong input');out=self.root/'wrong.blueprint-audit.json.gz'
        with self.assertRaisesRegex(ValueError,'Only exact TEST5'):bp.run_audit(out,fake)
        self.assertFalse(out.exists())

    def test_existing_output_or_symlink_refused_without_changing_it(self):
        before=self.explicit.read_bytes()
        with self.assertRaisesRegex(ValueError,'Output exists'):bp.run_audit(self.explicit,self.java)
        link=self.root/'symlink.blueprint-audit.json.gz';link.symlink_to(self.explicit)
        with self.assertRaisesRegex(ValueError,'Output exists'):bp.run_audit(link,self.java)
        self.assertEqual(self.explicit.read_bytes(),before)

    def test_output_cannot_be_mislabelled_as_pack(self):
        for suffix in ['.mcpack','.zip','.tar.gz','.json']:
            with self.subTest(suffix=suffix),self.assertRaisesRegex(ValueError,'Audit output'):
                bp.run_audit(self.root/('fake'+suffix),self.java)
        stdout,stderr=io.StringIO(),io.StringIO()
        with contextlib.redirect_stdout(stdout),contextlib.redirect_stderr(stderr):
            rc=bp.main(['--output',str(self.root/'fake.mcpack'),'--input',str(self.java)])
        self.assertEqual(rc,1);self.assertIn('refused',stderr.getvalue())


if __name__=='__main__':unittest.main()
