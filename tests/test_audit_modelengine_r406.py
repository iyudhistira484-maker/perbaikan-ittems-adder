import contextlib
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import audit_modelengine_r406 as r406

ROOT=Path(__file__).resolve().parents[1]
OWNER_JAR=ROOT/'build/bedrock-conversion/owner-runtime/3b49fff2d72b73db331b1fbe063f55a5c3b571f5/ModelEngine-4.0.6.jar'
PREFIX='com/ticxo/modelengine/api/'


def header_fixture(name='fixture/PublicSurfaceOnly', fields=(), methods=(), signature=None, extra_utf8=None):
    """Synthetic classfile TABLES only, never compiled, loaded or run as API."""
    pool=[]
    def utf8(value):
        data=value if isinstance(value,bytes) else value.encode('ascii')
        pool.append(b'\x01'+struct.pack('>H',len(data))+data);return len(pool)
    def cl(value):
        index=utf8(value);pool.append(b'\x07'+struct.pack('>H',index));return len(pool)
    def attrs(row):
        result=[]
        if row.get('signature') is not None:
            attr_name=utf8('Signature');index=utf8(row['signature']);data=struct.pack('>H',index)
            if 'signature_data' in row:data=row['signature_data']
            result.extend([struct.pack('>HI',attr_name,len(data))+data]*row.get('signature_count',1))
        if row.get('code_data') is not None:
            data=row['code_data'];result.append(struct.pack('>HI',utf8('Code'),len(data))+data)
        return struct.pack('>H',len(result))+b''.join(result)
    this,parent=cl(name),cl('java/lang/Object');tables=[]
    for rows in (fields,methods):
        members=[]
        for row in rows:
            members.append(struct.pack('>HHH',row.get('access',1),utf8(row['name']),utf8(row['descriptor']))+attrs(row))
        tables.append(struct.pack('>H',len(members))+b''.join(members))
    class_attributes=attrs({'signature':signature})
    if extra_utf8 is not None:utf8(extra_utf8)
    return (b'\xca\xfe\xba\xbe'+struct.pack('>HHH',0,61,len(pool)+1)+b''.join(pool)
        +struct.pack('>HHHH',0x0401,this,parent,0)+b''.join(tables)+class_attributes)


class PublicGenericSurfaceTests(unittest.TestCase):
    def test_class_field_and_method_generic_signatures_are_data(self):
        body=header_fixture(signature='<T:Ljava/lang/Object;>Ljava/lang/Object;',
            fields=[{'name':'value','descriptor':'Ljava/lang/Object;','signature':'TT;'}],
            methods=[{'name':'get','descriptor':'()Ljava/lang/Object;','signature':'()TT;','access':0x401}])
        row=r406.public_surface(body)
        self.assertEqual(row['generic_signature'],'<T:Ljava/lang/Object;>Ljava/lang/Object;')
        self.assertEqual(row['fields'][0]['generic_signature'],'TT;')
        self.assertEqual(row['methods'][0]['generic_signature'],'()TT;')
        self.assertEqual(row['java_release'],17);self.assertEqual(row['sha256'],hashlib.sha256(body).hexdigest())

    def test_erased_descriptor_and_generic_type_stay_separate(self):
        method={'name':'getStep','descriptor':'()Lexample/Tracker;','signature':'()Lexample/Tracker<Ljava/lang/Boolean;>;','access':0x401}
        a=r406.public_surface(header_fixture(methods=[method]))
        b=r406.public_surface(header_fixture(methods=[{**method,'signature':'()Lexample/Tracker<Ljava/lang/Integer;>;'}]))
        self.assertEqual(a['methods'][0]['descriptor'],b['methods'][0]['descriptor'])
        self.assertNotEqual(a['methods'][0]['generic_signature'],b['methods'][0]['generic_signature'])
        self.assertNotEqual(a['sha256'],b['sha256'])

    def test_absent_signature_is_none_and_old_parser_output_is_not_changed(self):
        raw=header_fixture(methods=[{'name':'tick','descriptor':'()I'}]);old=r406.probe.class_record(raw)
        self.assertNotIn('generic_signature',old)
        self.assertNotIn('generic_signature',old['methods'][0])
        new=r406.public_surface(raw);self.assertIsNone(new['generic_signature']);self.assertIsNone(new['methods'][0]['generic_signature'])

    def test_private_fields_methods_code_and_unused_modified_utf8_are_not_emitted(self):
        raw=header_fixture(fields=[{'name':'secret','descriptor':'Ljava/lang/Object;','access':2,'signature':'PRIVATE_FIELD_SECRET'}],
            methods=[{'name':'privateMethod','descriptor':'()V','access':2,'signature':'PRIVATE_METHOD_SECRET','code_data':b'CODE_SECRET'},
                     {'name':'publicMethod','descriptor':'()V','code_data':b'OTHER_CODE_SECRET'}],extra_utf8=b'\xc0\x80\xed\xa0\x80')
        row=r406.public_surface(raw);text=json.dumps(row)
        self.assertEqual(row['fields'],[]);self.assertEqual(len(row['methods']),1)
        self.assertNotIn('SECRET',text);self.assertNotIn('privateMethod',text)
        self.assertFalse(any(k=='Code' for k in row))

    def test_duplicate_or_wrong_length_signature_attribute_refused(self):
        base={'name':'get','descriptor':'()Ljava/lang/Object;','signature':'()TT;'}
        for override in [{'signature_count':2},{'signature_data':b'\0'},{'signature_data':b'\0\1\0'}]:
            with self.subTest(override=override),self.assertRaisesRegex(ValueError,'Signature attribute'):
                r406.public_surface(header_fixture(methods=[{**base,**override}]))

    def test_invalid_constant_reference_refused(self):
        for value in [b'\0\0',b'\xff\xff',b'\0\2']:
            with self.subTest(value=value),self.assertRaisesRegex(ValueError,'UTF8 reference'):
                r406.public_surface(header_fixture(methods=[{'name':'get','descriptor':'()V','signature':'()V','signature_data':value}]))

    def test_nonascii_control_empty_or_over_budget_selected_signature_refused(self):
        for value in [b'',b'\xc0\x80',b'bad\nvalue',b'bad\x7fvalue',b'x'*(r406.MAX_SIGNATURE+1)]:
            with self.subTest(size=len(value)),self.assertRaises(ValueError):r406.public_surface(header_fixture(signature=value))

    def test_truncation_trailing_data_wrong_magic_and_class_budget_refused(self):
        raw=header_fixture(signature='Ljava/lang/Object;')
        for body in [raw[:-1],raw+b'\0',b'nope'+raw[4:],b'x'*(r406.probe.MAX_CLASS+1)]:
            with self.subTest(size=len(body)),self.assertRaises(ValueError):r406.public_surface(body)


class RecordedOwnerContractTests(unittest.TestCase):
    def test_source_identifies_owner_main_upload_not_an_installed_or_official_authenticated_binary(self):
        ref=r406.references();source=ref['source']
        self.assertEqual(source['source_commit'],'3b49fff2d72b73db331b1fbe063f55a5c3b571f5')
        self.assertEqual(source['git_blob'],'b186a8e77a99a02518195530032d0b844254e9bf')
        self.assertEqual(source['bytes'],2333728)
        self.assertEqual(source['sha256'],'5ace59c01bde6344feb8d5e244c3e73b0525c951a1a31b96c019df4eabd27ca0')
        self.assertEqual(source['version'],'R4.0.6');self.assertTrue(ref['limits']['binary_is_owner_supplied_not_authenticated_by_inspector'])
        self.assertTrue(ref['limits']['do_not_request_this_modelengine_jar_or_versions_or_blueprints_again'])
        self.assertFalse(ref['limits']['geyser_binary_supplied_in_this_main_upload'])

    def test_step_is_boolean_not_an_interpolation_duration(self):
        row=r406.references()['public_api_surface'][PREFIX+'model/render/DisplayRenderer$Bone']
        method=next(m for m in row['methods'] if m['name']=='getStep')
        self.assertEqual(method['generic_signature'],'()Lcom/ticxo/modelengine/api/utils/data/tracker/DataTracker<Ljava/lang/Boolean;>;')
        self.assertTrue(r406.references()['observed_contract_facts']['step_tracker_is_boolean_not_integer_interpolation_duration'])

    def test_itemstack_quaternions_scale_and_modifiers_keep_their_actual_tracker_types(self):
        row=r406.references()['public_api_surface'][PREFIX+'model/render/DisplayRenderer$Bone'];methods={m['name']:m for m in row['methods']}
        types={'getModel':'org/bukkit/inventory/ItemStack','getPosition':'org/joml/Vector3f','getScale':'org/joml/Vector3f',
               'getLeftRotation':'org/joml/Quaternionf','getRightRotation':'org/joml/Quaternionf',
               'getDisplay':'org/bukkit/entity/ItemDisplay$ItemDisplayTransform',
               'getRender':'java/lang/Boolean','getVisibility':'java/lang/Boolean','getGlowing':'java/lang/Boolean',
               'getGlowColor':'java/lang/Integer','getBrightness':'java/lang/Integer'}
        for name,value in types.items():
            self.assertEqual(methods[name]['generic_signature'],f'()L{PREFIX}utils/data/tracker/DataTracker<L{value};>;')
        self.assertNotIn('getModelHash',methods);self.assertNotIn('getBillboard',methods)

    def test_renderparsers_exists_but_second_argument_is_parser_instance_not_supplier(self):
        rows=r406.references()['public_api_surface'];parser=rows[PREFIX+'nms/RenderParsers']
        method=next(m for m in parser['methods'] if m['name']=='registerModelParser')
        self.assertEqual(method['descriptor'],f'(Ljava/util/function/Predicate;L{PREFIX}model/render/ModelRendererParser;)V')
        self.assertNotIn('Supplier',method['descriptor']);self.assertFalse(parser['interface'])
        self.assertTrue(r406.references()['observed_contract_facts']['r4_0_4_layout_match_does_not_mean_identical_complete_r4_0_4_api'])

    def test_full_update_and_viewer_tracking_are_player_typed_not_uuid_guesses(self):
        rows=r406.references()['public_api_surface'];renderer=rows[PREFIX+'model/render/DisplayRenderer']
        for name,ret in [('pushFullUpdate','V'),('pollFullUpdate','Z')]:
            self.assertEqual(next(m['descriptor'] for m in renderer['methods'] if m['name']==name),'(Lorg/bukkit/entity/Player;)'+ret)
        data=rows[PREFIX+'entity/data/IEntityData'];sig=next(m['generic_signature'] for m in data['methods'] if m['name']=='getTracking')
        self.assertEqual(sig,'()Ljava/util/Map<Lorg/bukkit/entity/Player;Lcom/ticxo/modelengine/api/entity/CullType;>;')

    def test_eighteen_public_surfaces_and_no_plugin_implementation_code(self):
        ref=r406.references();rows=ref['public_api_surface']
        self.assertEqual(len(rows),18);self.assertEqual(sum(len(r['methods']) for r in rows.values()),361)
        self.assertEqual(sum(bool(m['generic_signature']) for r in rows.values() for m in r['methods']),91)
        self.assertTrue(all(r['public'] and r['java_release']==17 for r in rows.values()))
        self.assertTrue(all(m['public'] for r in rows.values() for m in r['fields']+r['methods']))
        self.assertFalse(ref['limits']['plugin_implementation_or_binary_bodies_vendored'])
        self.assertFalse(ref['limits']['plugin_classes_loaded_or_jar_executed'])
        for n in ['model/render/DisplayBone','model/render/DisplayBone$BoneData','utils/math/Transform']:
            self.assertIn(PREFIX+n,ref['absent_modern_api_types']);self.assertNotIn(PREFIX+n,rows)

    def test_modified_reference_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/'modelengine-r406-binary-reference.json').write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError,'identity'):r406.references(tmp)


class InspectionBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.path=self.root/'synthetic-input-not-a-plugin.jar';self.name='fixture/PublicSurfaceOnly'
        self.raw=header_fixture(self.name,methods=[{'name':'get','descriptor':'()Ljava/lang/Object;','signature':'()TT;'}])
        self.make_jar();self.ref={'source':{'bytes':self.path.stat().st_size,'sha256':r406.digest(self.path.read_bytes()),
            'plugin_metadata':{'name':'SYNTHETIC_HEADER_TEST','version':'R4.0.6','main':'example.NotAPlugin'}},
            'public_api_surface':{self.name:r406.public_surface(self.raw)},'absent_modern_api_types':['fixture/Absent'],
            'observed_contract_facts':{'synthetic_not_a_modelengine_implementation':True},
            'limits':{'full_conversion_complete':False}}
        patcher=patch.object(r406,'references',return_value=self.ref);patcher.start();self.addCleanup(patcher.stop)

    def make_jar(self,extra=()):
        with zipfile.ZipFile(self.path,'w') as jar:
            jar.writestr('plugin.yml','name: SYNTHETIC_HEADER_TEST\nversion: R4.0.6\nmain: example.NotAPlugin\n')
            jar.writestr(self.name+'.class',self.raw)
            jar.writestr('private-config.yml','PRIVATE_RESOURCE_SECRET')
            jar.writestr('embedded/unused.jar',b'not opened or executed')
            for name,body in extra:jar.writestr(name,body)

    def repin_fixture(self):
        self.ref['source']['bytes']=self.path.stat().st_size;self.ref['source']['sha256']=r406.digest(self.path.read_bytes())

    def test_inspection_is_offline_no_process_no_extraction_no_private_resource_report(self):
        before=self.path.read_bytes()
        with patch.object(socket,'socket',side_effect=AssertionError('network')),patch.object(subprocess,'Popen',side_effect=AssertionError('process')):
            report=r406.inspect(self.path)
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(report['summary']['nested_jars_not_opened'],1)
        self.assertNotIn('PRIVATE_RESOURCE_SECRET',json.dumps(report));self.assertNotIn(str(self.root),json.dumps(report))
        self.assertTrue(report['release_gate']['selected_supplied_file_api_surface_verified'])
        self.assertTrue(all(v in (False,0) for k,v in report['release_gate'].items() if k!='selected_supplied_file_api_surface_verified'))
        self.assertEqual(list(self.root.iterdir()),[self.path])

    def test_unreviewed_jar_same_name_is_not_accepted(self):
        self.path.write_bytes(b'not the reviewed jar')
        with self.assertRaisesRegex(ValueError,'Different/unreviewed'):r406.inspect(self.path)

    def test_changed_input_between_reads_is_refused(self):
        raw=self.path.read_bytes()
        with patch.object(r406.probe,'bounded_jar',side_effect=[raw,raw+b'changed']),self.assertRaisesRegex(ValueError,'changed'):
            r406.inspect(self.path)

    def test_metadata_conflict_or_generic_type_change_is_not_ignored(self):
        self.make_jar(extra=[('paper-plugin.yml','name: OTHER\nversion: R4.0.6\nmain: other.NotAPlugin\n')]);self.repin_fixture()
        with self.assertRaisesRegex(ValueError,'metadata'):r406.inspect(self.path)
        self.raw=header_fixture(self.name,methods=[{'name':'get','descriptor':'()Ljava/lang/Object;','signature':'()Ljava/lang/Integer;'}])
        self.make_jar();self.repin_fixture()
        with self.assertRaisesRegex(ValueError,'surface differs'):r406.inspect(self.path)

    def test_wrong_internal_class_name_missing_class_or_present_forbidden_type_refused(self):
        original=self.raw;self.raw=header_fixture('fixture/WrongName');self.make_jar();self.repin_fixture()
        with self.assertRaisesRegex(ValueError,'identity differs'):r406.inspect(self.path)
        self.raw=original;self.make_jar(extra=[('fixture/Absent.class',b'not loaded')]);self.repin_fixture()
        with self.assertRaisesRegex(ValueError,'modern API type'):r406.inspect(self.path)
        self.ref['public_api_surface']['fixture/Missing']=r406.public_surface(header_fixture('fixture/Missing'))
        with self.assertRaisesRegex(ValueError,'surface differs'):r406.inspect(self.path)

    def test_output_suffix_existing_file_and_dangling_symlink_refused_first(self):
        for name in ['pack.mcpack','plugin.jar','x.json']:
            with self.assertRaisesRegex(ValueError,'Use'):r406.audit(self.path,self.root/name)
        out=self.root/'x.r406-binary-audit.json';out.write_bytes(b'owner')
        with patch.object(r406,'inspect',side_effect=AssertionError('must refuse first')),self.assertRaisesRegex(ValueError,'exists'):
            r406.audit(self.path,out)
        self.assertEqual(out.read_bytes(),b'owner');out.unlink();out.symlink_to(self.root/'missing')
        with self.assertRaisesRegex(ValueError,'exists'):r406.audit(self.path,out)

    def test_cli_zero_is_single_file_inspection_not_full_pack_and_error_writes_no_report(self):
        out=self.root/'success.r406-binary-audit.json'
        with contextlib.redirect_stdout(io.StringIO()):code=r406.main(['--modelengine',str(self.path),'--output',str(out)])
        self.assertEqual(code,0);self.assertFalse(json.loads(out.read_bytes())['release_gate']['full_conversion_complete'])
        failure=self.root/'failure.r406-binary-audit.json';self.path.write_bytes(b'wrong')
        with contextlib.redirect_stderr(io.StringIO()):code=r406.main(['--modelengine',str(self.path),'--output',str(failure)])
        self.assertEqual(code,1);self.assertFalse(failure.exists())


@unittest.skipUnless(OWNER_JAR.is_file(),'Requires the exact owner-supplied JAR in excluded local input cache, not a public test dependency')
class ActualOwnerBinaryTests(unittest.TestCase):
    def test_actual_owner_binary_matches_all_eighteen_surfaces_without_execution(self):
        before=OWNER_JAR.read_bytes()
        with patch.object(socket,'socket',side_effect=AssertionError('network')),patch.object(subprocess,'Popen',side_effect=AssertionError('no Java/plugin process')):
            report=r406.inspect(OWNER_JAR)
        self.assertEqual(OWNER_JAR.read_bytes(),before)
        self.assertEqual(report['summary']['selected_public_types'],18)
        self.assertEqual(report['summary']['selected_public_methods'],361)
        self.assertEqual(report['summary']['generic_method_signatures'],91)
        self.assertEqual(report['summary']['jar_members'],1476)
        self.assertEqual(report['summary']['selected_classfile_java_releases'],[17])
        self.assertEqual(report['plugin_metadata']['plugin.yml']['version'],'R4.0.6')
        self.assertTrue(all(report['absent_modern_api_types'].values()))
        self.assertFalse(report['release_gate']['supplied_file_proven_currently_installed'])
        self.assertFalse(report['release_gate']['plugin_classes_loaded_or_jars_executed'])

    def test_git_blob_and_sha_match_actual_bytes_and_no_new_worktree_jar_is_required(self):
        body=OWNER_JAR.read_bytes();ref=r406.references()['source']
        self.assertEqual(hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest(),ref['git_blob'])
        self.assertEqual(hashlib.sha256(body).hexdigest(),ref['sha256'])
        self.assertFalse((ROOT/'ModelEngine-4.0.6.jar').exists())

    def test_actual_audit_is_repeatable_and_input_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=Path(tmp)/'a.r406-binary-audit.json';b=Path(tmp)/'b.r406-binary-audit.json'
            first=r406.audit(OWNER_JAR,a);second=r406.audit(OWNER_JAR,b)
            self.assertEqual(first,second);self.assertEqual(a.read_bytes(),b.read_bytes())
            self.assertEqual(r406.digest(OWNER_JAR.read_bytes()),r406.references()['source']['sha256'])


if __name__=='__main__':unittest.main()
