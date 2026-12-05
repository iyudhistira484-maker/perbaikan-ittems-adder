import contextlib
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import socket
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import qualify_bedrock_runtime as qualify
import bedrock_runtime_bridge as runtime


# Header fixtures are NOT a ModelEngine implementation or a compiled plugin.
# They exercise binary classification only and are never loaded/executed.
def class_bytes(name, methods=(), fields=(), interface=False, public=True, extra_utf8=None):
    pool=[]
    def utf8(value):
        data=value if isinstance(value,bytes) else value.encode('ascii')
        pool.append(b'\x01'+struct.pack('>H',len(data))+data);return len(pool)
    def cl(value):
        index=utf8(value);pool.append(b'\x07'+struct.pack('>H',index));return len(pool)
    def string(value):
        index=utf8(value);pool.append(b'\x08'+struct.pack('>H',index));return len(pool)
    this,parent=cl(name),cl('java/lang/Object');members=[];constant_attribute=utf8('ConstantValue')
    for field in fields:
        access=field.get('access',0x19);n=utf8(field['name']);d=utf8(field.get('descriptor','Ljava/lang/String;'));attributes=[]
        if 'value' in field:
            v=string(field['value']);attributes=[struct.pack('>HIH',constant_attribute,2,v)]*field.get('attributes',1)
        members.append(struct.pack('>HHHH',access,n,d,len(attributes))+b''.join(attributes))
    functions=[]
    for method in methods:
        flags=0x0401|(8 if method.get('static') else 0)
        functions.append(struct.pack('>HHHH',flags,utf8(method['name']),utf8(method['descriptor']),0))
    if extra_utf8 is not None:utf8(extra_utf8)
    return (b'\xca\xfe\xba\xbe'+struct.pack('>HHH',0,65,len(pool)+1)+b''.join(pool)
        +struct.pack('>HHHHH',0x0400|(0x0200 if interface else 0)|(1 if public else 0),this,parent,0,len(members))
        +b''.join(members)+struct.pack('>H',len(functions))+b''.join(functions)+b'\0\0')


def build_class(values=None, **kwargs):
    values=qualify.references()['expected_geyser_build_constants'] if values is None else values
    return class_bytes(qualify.BUILD_DATA_CLASS,fields=[{'name':k,'value':v} for k,v in values.items()],**kwargs)


def add_api(jar,contract):
    for name,methods in contract['classes'].items():
        jar.writestr(name+'.class',class_bytes(name,methods=methods,interface=contract['class_kinds'][name]=='interface'))


class ObservationTests(unittest.TestCase):
    def test_exact_versions_recorded_and_abbreviation_matches_existing_full_source_pin(self):
        result=qualify.observation();a=result['source_alignment']
        self.assertEqual(a['modelengine_exact_version_reported'],'R4.0.6')
        self.assertEqual(a['geyser_exact_version_reported'],'2.12.1-b1318');self.assertEqual(a['geyser_build_number_reported'],1318)
        self.assertTrue(a['reference_commit'].startswith(a['geyser_commit_abbreviation_reported']))
        self.assertFalse(a['full_commit_was_printed_in_owner_console']);self.assertFalse(a['owner_version_commands_need_repeating'])
        self.assertFalse(a['installed_binary_hash_or_authenticity_verified'])

    def test_reported_java_protocol_does_not_infer_paper_or_jvm_upgrade(self):
        r=qualify.observation();self.assertEqual(r['owner']['geyser']['reported_supported_java_protocol'],'26.3')
        self.assertFalse(r['source_alignment']['paper_server_or_jvm_upgrade_inferred'])
        self.assertTrue(r['source_alignment']['geyser_java_label_is_supported_protocol_not_paper_or_jvm_version'])
        self.assertEqual(r['source_alignment']['bedrock_client_explicitly_registered'],'26.66')

    def test_historical_target_is_not_rewritten_just_to_record_current_binary_observation(self):
        historical=qualify.target.read_profile()
        self.assertEqual(historical['owner_reported']['geyser_version_label'],'2.12.1-SNAPSHOT')
        self.assertIsNone(historical['owner_reported']['geyser_build_number_or_commit'])
        self.assertEqual(qualify.digest((qualify.PROFILE/'target.json').read_bytes()),qualify.target.TARGET_SHA256)
        owner=qualify.observation()['owner'];self.assertTrue(owner['interpretation']['this_file_supersedes_unknown_build_fields_for_current_runtime_intake'])

    def test_neighboring_javadoc_layouts_are_not_claimed_as_the_r406_binary(self):
        ref=qualify.references();layouts=ref['documented_layouts']
        self.assertEqual(set(layouts),{'legacy_nested_bone_r404_docs','modern_displaybone_r410_docs'})
        prefix='com/ticxo/modelengine/api/model/render/'
        legacy=layouts['legacy_nested_bone_r404_docs']['contract'];modern=layouts['modern_displaybone_r410_docs']['contract']
        self.assertIn(prefix+'DisplayRenderer$Bone',legacy['classes']);self.assertNotIn(prefix+'DisplayBone',legacy['classes'])
        self.assertIn(prefix+'DisplayBone$BoneData',modern['classes'])
        old_model=next(m for m in legacy['classes'][prefix+'DisplayRenderer$Bone'] if m['name']=='getModel')
        new_model=next(m for m in modern['classes'][prefix+'DisplayBone'] if m['name']=='getModel')
        self.assertIn('DataTracker',old_model['descriptor']);self.assertEqual(new_model['descriptor'],'()Ljava/util/Map;')
        self.assertTrue(all(not v['actual_r4_0_6_layout_proven'] for v in layouts.values()))

    def test_reference_doc_metadata_retains_provenance_without_bundling_premium_code(self):
        docs=qualify.references()['modelengine_legacy_documentation'];self.assertEqual(len(docs),12)
        self.assertTrue(all(not d['body_bundled'] and 'R4.0.4' in d['title'] for d in docs))
        self.assertTrue(all(d['commit']=='3f75a2fbdc091cfc2368dc8b3ad696be4fa7b62a' for d in docs))
        self.assertFalse(qualify.references()['limits']['full_conversion_complete'])

    def test_original_geyser_source_bundle_has_matching_git_blobs_and_version_command_facts(self):
        source=qualify.source_bundle();self.assertEqual(len(source['files']),6)
        self.assertIn('Permission is hereby granted',source['files']['LICENSE']['content'])
        version=source['files']['core/src/main/java/org/geysermc/geyser/command/defaults/VersionCommand.java']['content']
        self.assertIn('GameProtocol.getJavaVersions()',version)
        build=source['files']['core/build.gradle.kts']['content'];self.assertIn('property("commit", gitCommitName)',build)
        self.assertIn('it?.name?.substring(0, 7)',build)

    def test_mutated_reference_or_owner_observation_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);ref=qualify.references()
            (root/'runtime-compatibility-references.json').write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError,'reference identity'):qualify.references(root)
            (root/'runtime-compatibility-references.json').write_bytes((qualify.PROFILE/'runtime-compatibility-references.json').read_bytes())
            (root/ref['observation']['file']).write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError,'observation/target identity'):qualify.references(root)


class ConstantValueTests(unittest.TestCase):
    def test_five_public_compile_time_strings_are_read_without_a_class_loader(self):
        self.assertEqual(qualify.constant_strings(build_class()),qualify.references()['expected_geyser_build_constants'])

    def test_unknown_unused_modified_utf8_and_private_values_are_not_emitted(self):
        fields=[{'name':'BUILD_NUMBER','value':'1318'},{'name':'secret','value':b'\xc0\x80\xed\xa0\x80','access':0x1A}]
        raw=class_bytes(qualify.BUILD_DATA_CLASS,fields=fields,extra_utf8=b'\xc0\x80')
        self.assertEqual(qualify.constant_strings(raw),{'BUILD_NUMBER':'1318'})

    def test_nonconstant_private_or_nonstatic_build_field_cannot_fake_a_compile_time_constant(self):
        for field in [{'name':'BUILD_NUMBER'}, {'name':'BUILD_NUMBER','value':'1318','access':0x1A},
                      {'name':'BUILD_NUMBER','value':'1318','access':0x11}, {'name':'BUILD_NUMBER','value':'1318','descriptor':'Ljava/lang/Object;'}]:
            with self.subTest(field=field):self.assertEqual(qualify.constant_strings(class_bytes(qualify.BUILD_DATA_CLASS,fields=[field])),{})

    def test_wrong_class_kind_identity_access_duplicate_attribute_and_truncation_refused(self):
        bodies=[class_bytes('example/BuildData'),build_class(interface=True),build_class(public=False),build_class()[:-1],
                class_bytes(qualify.BUILD_DATA_CLASS,fields=[{'name':'BUILD_NUMBER','value':'1318','attributes':2}])]
        for b in bodies:
            with self.subTest(size=len(b)),self.assertRaises(ValueError):qualify.constant_strings(b)

    def test_control_nonascii_or_oversized_selected_constant_refused(self):
        for value in [b'\xc0\x80',b'bad\nvalue',b'bad\x7fvalue',b'x'*513]:
            with self.subTest(value=value[:20]),self.assertRaises(ValueError):qualify.constant_strings(build_class({'VERSION':value}))


class CandidateJarTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)

    def modelengine(self,layouts=('legacy_nested_bone_r404_docs',),version='R4.0.6',metadata=True,extra=()):
        path=self.root/'fixture-modelengine.jar';contracts=qualify.references()['documented_layouts']
        combined={'classes':{},'class_kinds':{}}
        for layout in layouts:
            c=contracts[layout]['contract'];combined['classes'].update(c['classes']);combined['class_kinds'].update(c['class_kinds'])
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',UserWarning)
            with zipfile.ZipFile(path,'w') as z:
                if metadata:z.writestr('plugin.yml',f'name: ModelEngine\nversion: {version}\nmain: com.ticxo.modelengine.HeaderFixtureNotPlugin\n')
                add_api(z,combined)
                for name,body in extra:z.writestr(name,body)
        return path

    def geyser(self,values=None,version='2.12.1-SNAPSHOT',build=True,api=True,extra=()):
        path=self.root/'fixture-geyser.jar'
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',UserWarning)
            with zipfile.ZipFile(path,'w') as z:
                z.writestr('plugin.yml',f'name: Geyser-Spigot\nversion: {version}\nmain: org.geysermc.geyser.HeaderFixtureNotPlugin\n')
                if api:add_api(z,qualify.probe.reference()['contracts']['geyser'])
                if build:z.writestr(qualify.BUILD_DATA_CLASS+'.class',build_class(values))
                for name,body in extra:z.writestr(name,body)
        return path

    def test_r406_single_legacy_layout_is_a_review_candidate_not_runtime_acceptance(self):
        path=self.modelengine();before=path.read_bytes()
        with patch.object(socket,'socket',side_effect=AssertionError('network')):row=qualify.inspect_modelengine(path)
        self.assertEqual(path.read_bytes(),before);self.assertTrue(row['candidate_for_further_binary_review'])
        self.assertEqual(row['selected_layout_for_further_review'],'legacy_nested_bone_r404_docs')
        self.assertFalse(row['runtime_or_semantic_compatibility_proven']);self.assertFalse(row['provided_jar_proven_currently_installed'])
        self.assertFalse(row['jar_executed_or_classes_loaded'])

    def test_shape_is_selected_from_actual_header_not_guessed_from_neighboring_minor_version(self):
        row=qualify.inspect_modelengine(self.modelengine(layouts=('modern_displaybone_r410_docs',)))
        self.assertEqual(row['selected_layout_for_further_review'],'modern_displaybone_r410_docs')
        self.assertTrue(row['documentation_version_is_not_proof_of_installed_r4_0_6_semantics'])
        self.assertFalse(row['modelengine_producer_implemented_or_activated_by_probe'])

    def test_r410_or_other_exact_version_is_not_accepted_for_owner_r406(self):
        for version in ['R4.1.0','R4.0.5','R4.0.6-extra','R3.1.8']:
            with self.subTest(version=version):
                row=qualify.inspect_modelengine(self.modelengine(version=version))
                self.assertFalse(row['candidate_for_further_binary_review']);self.assertIsNone(row['selected_layout_for_further_review'])
                self.assertIn('PROVIDED_VERSION_DIFFERS_FROM_OWNER_R4_0_6',row['reasons'])

    def test_zero_or_both_layouts_are_explicitly_unresolved_not_first_match(self):
        for layouts,reason in [((), 'NO_REVIEWED_DOCUMENTED_API_LAYOUT_MATCH'),
            (('legacy_nested_bone_r404_docs','modern_displaybone_r410_docs'),'AMBIGUOUS_API_LAYOUTS_NOT_AUTOMATICALLY_SELECTED')]:
            with self.subTest(layouts=layouts):
                row=qualify.inspect_modelengine(self.modelengine(layouts=layouts));self.assertIsNone(row['selected_layout_for_further_review'])
                self.assertFalse(row['candidate_for_further_binary_review']);self.assertIn(reason,row['reasons'])

    def test_missing_or_conflicting_modelengine_metadata_does_not_select_a_layout(self):
        row=qualify.inspect_modelengine(self.modelengine(metadata=False));self.assertFalse(row['candidate_for_further_binary_review'])
        row=qualify.inspect_modelengine(self.modelengine(extra=[('paper-plugin.yml',b'name: ModelEngine\nversion: R4.1.0\nmain: com.ticxo.modelengine.Fixture\n')]))
        self.assertFalse(row['candidate_for_further_binary_review']);self.assertIsNone(row['selected_layout_for_further_review'])

    def test_geyser_snapshot_label_requires_all_five_exact_core_build_constants(self):
        row=qualify.inspect_geyser(self.geyser());self.assertTrue(row['candidate_for_further_binary_review'])
        self.assertTrue(row['core_build_inspection']['owner_build_constants_match'])
        self.assertFalse(row['runtime_or_semantic_compatibility_proven']);self.assertFalse(row['java_item_display_spawn_transport_proven'])

    def test_reported_b1318_plugin_label_accepted_without_generic_snapshot_false_negative(self):
        row=qualify.inspect_geyser(self.geyser(version='2.12.1-b1318'))
        self.assertFalse(row['public_api_inspection']['declared_version_matches_requested_family_or_label'])
        self.assertTrue(row['metadata_label_matches_reviewed_owner_build']);self.assertTrue(row['candidate_for_further_binary_review'])

    def test_changed_full_commit_branch_build_git_version_or_version_is_not_ignored(self):
        for key in sorted(qualify.BUILD_FIELDS):
            values=deepcopy(qualify.references()['expected_geyser_build_constants']);values[key]='different'
            with self.subTest(key=key):
                row=qualify.inspect_geyser(self.geyser(values=values));self.assertFalse(row['candidate_for_further_binary_review'])
                self.assertEqual(row['core_build_inspection']['mismatched_or_missing_fields'],[key])

    def test_short_commit_only_is_not_a_full_binary_commit_match(self):
        values=deepcopy(qualify.references()['expected_geyser_build_constants']);values['COMMIT']='dad26db'
        row=qualify.inspect_geyser(self.geyser(values=values));self.assertFalse(row['core_build_inspection']['owner_build_constants_match'])

    def test_build_metadata_alone_or_public_api_alone_is_not_geyser_binary_qualification(self):
        for build,api in [(False,True),(True,False)]:
            with self.subTest(build=build,api=api):self.assertFalse(qualify.inspect_geyser(self.geyser(build=build,api=api))['candidate_for_further_binary_review'])

    def test_different_plugin_version_is_not_hidden_by_matching_core_constants(self):
        row=qualify.inspect_geyser(self.geyser(version='2.12.2-SNAPSHOT'))
        self.assertTrue(row['core_build_inspection']['owner_build_constants_match']);self.assertFalse(row['candidate_for_further_binary_review'])

    def test_multirelease_build_class_or_api_variant_refuses_automatic_selection(self):
        name='META-INF/versions/21/'+qualify.BUILD_DATA_CLASS+'.class'
        row=qualify.inspect_geyser(self.geyser(extra=[(name,build_class())]));self.assertFalse(row['candidate_for_further_binary_review'])
        self.assertEqual(row['core_build_inspection']['ambiguous_multi_release_build_variants'],[name])
        api='com/ticxo/modelengine/api/model/render/DisplayRenderer.class'
        row=qualify.inspect_modelengine(self.modelengine(extra=[('META-INF/versions/21/'+api,b'not executed')]))
        self.assertFalse(row['candidate_for_further_binary_review'])

    def test_duplicate_paths_and_changed_jar_hash_refused(self):
        path=self.geyser(extra=[('plugin.yml',b'duplicate')])
        with self.assertRaisesRegex(ValueError,'Duplicate'):qualify.inspect_geyser(path)
        path=self.geyser()
        with self.assertRaisesRegex(ValueError,'changed'):qualify.build_details(path,'0'*64)

    def test_no_files_records_known_owner_version_without_binary_success(self):
        out=self.root/'owner.runtime-qualification.json'
        with patch.object(socket,'socket',side_effect=AssertionError('network')):report=qualify.qualify(out)
        self.assertEqual(report['files'],[]);self.assertFalse(report['all_supplied_files_are_candidates'])
        self.assertFalse(report['both_files_are_candidates_for_further_review'])
        self.assertEqual(json.loads(out.read_bytes()),report)
        self.assertFalse(report['source_alignment']['owner_version_commands_need_repeating'])

    def test_one_file_cannot_pass_the_two_file_cli_gate(self):
        out=self.root/'one.runtime-qualification.json';report=qualify.qualify(out,geyser=self.geyser())
        self.assertTrue(report['all_supplied_files_are_candidates']);self.assertFalse(report['both_files_are_candidates_for_further_review'])

    def test_two_candidates_still_keep_all_runtime_native_and_server_gates_closed(self):
        out=self.root/'both.runtime-qualification.json';report=qualify.qualify(out,self.modelengine(),self.geyser())
        self.assertTrue(report['both_files_are_candidates_for_further_review'])
        self.assertTrue(all(value in (False,0) for value in report['release_gate'].values()))
        self.assertNotIn(str(self.root),out.read_text())

    def test_output_suffix_overwrite_and_symlink_refused(self):
        for name in ['pack.mcpack','plugin.jar','old.runtime-jars-audit.json']:
            with self.assertRaises(ValueError):qualify.qualify(self.root/name)
        out=self.root/'x.runtime-qualification.json';out.write_bytes(b'owner')
        with self.assertRaisesRegex(ValueError,'exists'):qualify.qualify(out)
        self.assertEqual(out.read_bytes(),b'owner');out.unlink();out.symlink_to(self.root/'missing')
        with self.assertRaisesRegex(ValueError,'exists'):qualify.qualify(out)

    def test_cli_exit_two_for_observation_or_one_file_zero_only_for_two_candidates(self):
        for paths,expected in [({},2),({'geyser':self.geyser()},2),({'geyser':self.geyser(),'modelengine':self.modelengine()},0)]:
            out=self.root/f'cli{len(paths)}.runtime-qualification.json';args=['--output',str(out)]
            for key,path in paths.items():args.extend(['--'+key,str(path)])
            with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(qualify.main(args),expected)
        with contextlib.redirect_stderr(io.StringIO()):self.assertEqual(qualify.main(['--output',str(self.root/'bad.mcpack')]),1)


@unittest.skipUnless((runtime.CACHE/'java-runtime/bin/java').is_file(),'Prepare explicit local compiler for original BuildData template test')
class GenuineCompiledBuildDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name)
        source=qualify.source_bundle()['files']['core/src/main/java-templates/org/geysermc/geyser/BuildData.java']['content']
        values=qualify.references()['expected_geyser_build_constants']
        substitutions={'gitVersion':values['GIT_VERSION'],'version':values['VERSION'],'buildNumber':values['BUILD_NUMBER'],
            'branch':values['BRANCH'],'commit':values['COMMIT'],'repository':'https://github.com/GeyserMC/Geyser','devVersion':'false'}
        for key,value in substitutions.items():source=source.replace('{{ '+key+' }}',value)
        assert '{{' not in source
        path=cls.root/'src/org/geysermc/geyser/BuildData.java';path.parent.mkdir(parents=True);path.write_text(source)
        with patch.object(socket,'socket',side_effect=AssertionError('offline')):
            tools=runtime.verify_toolchain()
            runtime.run([tools['java'],'-Xmx256m','-jar',tools['compiler'],'-source','21','-target','21','-encoding','UTF-8','-proc:none','-d',cls.root/'classes',path])
        cls.body=(cls.root/'classes'/ (qualify.BUILD_DATA_CLASS+'.class')).read_bytes()

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_original_template_compiles_to_the_five_expected_constant_values(self):
        self.assertEqual(qualify.constant_strings(self.body),qualify.references()['expected_geyser_build_constants'])
        self.assertEqual(int.from_bytes(self.body[6:8],'big'),65)

    def test_real_compiler_constant_class_can_be_inspected_as_data_without_loading_it(self):
        path=self.root/'build-data-only.jar'
        with zipfile.ZipFile(path,'w') as jar:jar.writestr(qualify.BUILD_DATA_CLASS+'.class',self.body)
        with patch.object(socket,'socket',side_effect=AssertionError('network')):
            result=qualify.build_details(path,hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertTrue(result['owner_build_constants_match'])
        self.assertFalse(result['constant_values_authenticate_file_or_prove_installed_binary'])
        # It is deliberately not a complete Geyser JAR.
        self.assertFalse(qualify.inspect_geyser(path)['candidate_for_further_binary_review'])


if __name__ == '__main__':unittest.main()
