import contextlib
import io
import json
from pathlib import Path
import socket
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import bedrock_runtime_bridge as runtime


class RuntimeBuildSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)

    def test_reference_and_original_source_bundle_hashes_checked_offline(self):
        with patch.object(socket,'socket',side_effect=AssertionError('network')):
            ref=runtime.references();sources=runtime.sources()
        self.assertEqual(ref['public_api_contract']['properties_per_independent_actor'],13)
        self.assertEqual(len(sources['repositories']),9)
        self.assertEqual(sum(len(r['files']) for r in sources['repositories']),802)
        self.assertTrue(all(any('LICENSE' in p for p in r['files']) for r in sources['repositories']))

    def test_tampered_manifest_refused(self):
        (self.root/'runtime-bridge-references.json').write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError,'identity'):runtime.references(self.root)

    def test_dependency_hash_and_symlink_refusal(self):
        p=self.root/'dependency';p.write_bytes(b'original');record={'bytes':8,'sha256':runtime.digest(b'original')}
        runtime.checked_file(p,record)
        link=self.root/'link';link.symlink_to(p)
        with self.assertRaisesRegex(ValueError,'regular'):runtime.checked_file(link,record)
        p.write_bytes(b'modified')
        with self.assertRaisesRegex(ValueError,'fingerprint'):runtime.checked_file(p,record)

    def test_noncanonical_dependency_paths_refused(self):
        for name in ['../a','/a','a//b','a/./b','a/../b','a\\b','C:a','a\x00b','a/']:
            with self.subTest(name=name),self.assertRaises(ValueError):runtime.safe(name)
        self.assertEqual(runtime.safe('src/main/a.java').as_posix(),'src/main/a.java')

    def test_unreviewed_download_hosts_refused_before_network(self):
        with patch.object(socket,'socket',side_effect=AssertionError('network')):
            for url in ['http://registry.npmjs.org/x','https://example.invalid/x','https://u:p@api.github.com/x']:
                with self.subTest(url=url),self.assertRaisesRegex(ValueError,'URL'):runtime.fetch(url)

    def wheel(self,rows):
        p=self.root/'java.whl'
        with zipfile.ZipFile(p,'w') as z:
            for name,body,mode in rows:
                info=zipfile.ZipInfo(name);info.external_attr=mode<<16;z.writestr(info,body)
        return p

    def test_runtime_extraction_is_prefix_bound_and_rejects_links_traversal(self):
        rows=[('jdk4py/java-runtime/bin/java',b'java',0o100755),('jdk4py/java-runtime/lib/modules',b'modules',0o100644),('other/path',b'unused',0o100644)]
        self.assertEqual(runtime.runtime_entries(self.wheel(rows)),{'bin/java':b'java','lib/modules':b'modules'})
        for bad in [('jdk4py/java-runtime/../escape',b'x',0o100644),('jdk4py/java-runtime/lib/link',b'../bad',0o120777)]:
            with self.subTest(bad=bad),self.assertRaises(ValueError):runtime.runtime_entries(self.wheel(rows+[bad]))

    def test_original_math_templates_and_build_versions_expand_without_stubs(self):
        deps=runtime.unpack_sources(self.root/'deps');gen=self.root/'gen';runtime.generate_templates(deps,gen)
        vector=(gen/'org/cloudburstmc/math/vector/Vector3f.java').read_text()
        self.assertIn('public abstract class Vector3f',vector);self.assertIn('public abstract float getX()',vector)
        self.assertIn('public static Quaterniond slerp',(gen/'org/cloudburstmc/math/GenericMath.java').read_text())
        self.assertIn('"2.12.1"',(gen/'org/geysermc/geyser/api/BuildData.java').read_text())
        self.assertIn('"1.0.3"',(gen/'org/geysermc/api/BuildData.java').read_text())
        self.assertTrue(all(p.is_dir() for p in runtime.source_roots(deps,gen)))

    def test_existing_item_source_body_is_identical_not_an_expanded_mapping_claim(self):
        body=runtime.generated_items();ref=runtime.references()['equipment_registration_input']
        self.assertEqual(runtime.digest(body),ref['generated_java_sha256']);self.assertEqual(body.count(b'        add(event,'),15)
        self.assertIn(b'.negate()',body);self.assertNotIn(b'ia_port:avarice',body)

    def test_library_suffix_and_existing_output_or_sidecar_never_overwritten(self):
        for name in ['full.mcpack','full.zip','plugin.jar']:
            with self.subTest(name=name),self.assertRaises(ValueError):runtime.paths_for(self.root/name)
        target=self.root/'test.runtime-library.jar';report=runtime.paths_for(target)['report'];report.write_bytes(b'owner')
        with self.assertRaisesRegex(ValueError,'exists'):runtime.build(target,self.root/'absent-cache')
        self.assertEqual(report.read_bytes(),b'owner');self.assertFalse(target.exists())

    def test_deterministic_library_zip_has_no_bootstrap_or_external_classes(self):
        entries={'org/itemsadder/port/test.class':b'\xca\xfe\xba\xbe','NOT-INSTALLABLE.txt':b'library only'}
        a=self.root/'a.jar';b=self.root/'b.jar';runtime.zip_library(a,entries);runtime.zip_library(b,entries)
        self.assertEqual(a.read_bytes(),b.read_bytes())
        with zipfile.ZipFile(a) as z:self.assertNotIn('plugin.yml',z.namelist())
        with self.assertRaises(FileExistsError):runtime.zip_library(a,entries)

    def test_build_cli_exit_two_is_incomplete_not_installable(self):
        r={'result':runtime.RESULT,'compilation':{},'self_test':{},'release_gate':{'full_conversion_complete':False}}
        with patch.object(runtime,'build',return_value=r),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(runtime.main(['build','--output','a.runtime-library.jar']),2)


@unittest.skipUnless((runtime.CACHE/'java-runtime/bin/java').is_file(),'Run explicit runtime bridge prepare to enable real compiler/JVM integration tests')
class RuntimeCompilerIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name)
        cls.output=cls.root/'a.runtime-library.jar'
        with patch.object(socket,'socket',side_effect=AssertionError('Network forbidden during build')):
            cls.report=runtime.build(cls.output)

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_actual_public_api_compiler_and_mock_jvm_cases_pass(self):
        self.assertEqual(self.report['self_test']['cases'],19);self.assertGreater(self.report['self_test']['checks'],7000)
        self.assertEqual(self.report['compilation']['generated_registration_definitions'],15)
        self.assertEqual(self.report['compilation']['api_reference_class_count'],399)
        self.assertFalse(self.report['compilation']['annotation_processors_enabled'])

    def test_library_contains_only_our_classes_and_java21_bytecode(self):
        with zipfile.ZipFile(self.output) as z:
            self.assertNotIn('plugin.yml',z.namelist());self.assertNotIn('extension.yml',z.namelist())
            classes=[p for p in z.namelist() if p.endswith('.class')];self.assertEqual(len(classes),11)
            self.assertTrue(all(p.startswith('org/itemsadder/port/') and 'SelfTest' not in p for p in classes))
            for p in classes:
                data=z.read(p);self.assertEqual(data[:4],b'\xca\xfe\xba\xbe');self.assertEqual(struct.unpack('>H',data[6:8])[0],65)
        gate=self.report['release_gate'];self.assertFalse(gate['full_conversion_complete']);self.assertEqual(gate['registered_item_or_entity_instances'],0)

    def test_second_offline_rebuild_produces_identical_library_bytes(self):
        other=self.root/'second'/'a.runtime-library.jar'
        with patch.object(socket,'socket',side_effect=AssertionError('Network forbidden during build')):runtime.build(other)
        self.assertEqual(self.output.read_bytes(),other.read_bytes())


if __name__=='__main__':unittest.main()
