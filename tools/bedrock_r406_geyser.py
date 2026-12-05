#!/usr/bin/env python3
"""Build the pinned Geyser public-API route stage plus a ModelEngine R4.0.6 event observer.

This is NOT a Geyser core patch, Bukkit plugin, Geyser extension, carrier
spawner, installable pack, or native-client acceptance. The offline build uses
original Geyser/API source pinned in the existing source bundle and compiles
ModelEngine event classes against the pinned owner JAR; it does not require or
pretend to have the failed-to-download installed Geyser jar or a running server.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

import audit_bedrock_blueprints as bp
import bedrock_display_transforms as display
import bedrock_r406_producer as producer
import bedrock_runtime_bridge as runtime
from bedrock_target import ROOT, PROFILE, digest, encode

RESULT = 'COMPILED_PINNED_GEYSER_PUBLIC_API_16_PROPERTY_ROUTE_AND_R406_MODELENGINE_EVENT_OBSERVER_NOT_CORE_PATCH_PLUGIN_OR_FULL_PACK'
SOURCE_DIR = ROOT/'bridge/r406-geyser/src/main/java'
TEST_FILE = ROOT/'tests/java/org/itemsadder/port/r406/geyser/R406GeyserBridgeSelfTest.java'
MODELENGINE_EVENT_TEST_FILE = ROOT/'tests/java/org/itemsadder/port/r406/geyser/R406ModelEngineEventsSelfTest.java'
DISPLAY_PROPERTIES = ROOT/'bridge/display/src/main/java/org/itemsadder/port/display/DisplayProperties.java'
FLOAT_NAMES = ('dp_px','dp_py','dp_pz','dp_lx','dp_ly','dp_lz','dp_sx','dp_sy','dp_sz','dp_rx','dp_ry','dp_rz')
COLOR_NAMES = ('red','green','blue')
PROPERTY_COUNT = 16


def sources():
    """Verify all cross-module pins before work or output creation."""
    producer.references(); display.references(); runtime.references()
    geyser_sources = runtime.sources()
    pinned = [row for row in geyser_sources['repositories'] if row['repository']=='GeyserMC/Geyser']
    if len(pinned)!=1 or pinned[0]['commit']!='dad26db885a0a5ef53f244a4e1b635b5f275d7a2':
        raise ValueError('Geyser public API sources differ from the pinned 2.12.1/b1318 source prefix')
    if len(pinned[0]['files'])<200:
        raise ValueError('Incomplete pinned Geyser API/core source reference bundle')
    before, actor_index = producer.inputs()
    generated, vectors = producer.generated_catalog()
    if (len(before['source_graph']['entries'])!=1135 or len(actor_index['actors'])!=1124
            or len(vectors.decode().splitlines())!=6823):
        raise ValueError('Pinned complete TEST5 actor graph differs')
    contract=actor_index['native_contract']
    if (contract['property_count']!=PROPERTY_COUNT or contract['float_properties']!=list(FLOAT_NAMES)
            or contract['integer_rgb_properties']!=list(COLOR_NAMES)
            or contract['actor_identifier_prefix']!='ia_port:me4_'):
        raise ValueError('Dual-rotation actor property contract differs')
    bridge_sources=sorted(SOURCE_DIR.rglob('*.java'))
    expected_bridge_sources={'R406GeyserBridge.java','R406ModelEngineEvents.java'}
    if ({path.name for path in bridge_sources}!=expected_bridge_sources
            or len(bridge_sources)!=len(expected_bridge_sources) or not TEST_FILE.is_file()
            or not MODELENGINE_EVENT_TEST_FILE.is_file()):
        raise ValueError('Unreviewed public Geyser/ModelEngine event bridge source/test inventory')
    return geyser_sources, before, actor_index, generated, vectors, bridge_sources


def registration_manifest(actor_index, api_bundle, api_repositories):
    actors=[]; native=holds=0
    for actor in actor_index['actors']:
        files={}
        for kind,row in sorted(actor['files'].items()):
            files[kind]={'path':row['path'],'bytes':row['bytes'],'sha256':row['sha256']}
        identifier=actor['native_identifier']
        if actor['held_reasons']:
            holds+=1
            if identifier is not None or files:
                raise ValueError('Whole actor hold was given a partial/native file binding')
        else:
            native+=1
            if identifier!='ia_port:me4_'+actor['context_id'] or set(files)!={'controllers','entity','geometry'}:
                raise ValueError('Eligible actor does not match the exact dual-rotation resource files')
        actors.append({'context_id':actor['context_id'],'source_model':actor['source_model'],
                       'source_model_sha256':actor['source_model_sha256'],'bedrock_identifier':identifier,
                       'held_reasons':actor['held_reasons'],'resource_files':files})
    if (len(actors),native,holds)!=(1124,1075,49):
        raise ValueError('Registration manifest must retain 1,075 definitions and 49 whole holds')
    geyser=next(row for row in api_repositories if row['repository']=='GeyserMC/Geyser')
    api=next(row for row in api_repositories if row['repository']=='GeyserMC/api')
    owner=producer.references()['owner_jar']
    manifest={'schema':1,'result':'PUBLIC_GEYSER_REGISTRATION_CATALOG_NOT_LOADED_OR_FULL_PACK',
       'scope':'Pinned TEST5 R4.0.6 dual-rotation actor definition/property catalog, per-connection route identifiers, and optional notification-only Add/Remove event observer; no live startup registration.',
       'geyser_source':{'repository':geyser['repository'],'commit':geyser['commit'],
                        'api_repository_commit':api['commit'],'api_source_bundle_sha256':api_bundle['sha256'],
                        'reported_runtime':'Geyser-Spigot 2.12.1-b1318 / git-master-dad26db; owner-reported, not authenticated by this build'},
       'counts':{'source_graph_entries':1135,'source_pieces':1124,'native_custom_entity_definitions':native,
                 'whole_holds':holds,'properties_per_definition':PROPERTY_COUNT,'registered_during_build':0},
       'definition_api':'GeyserDefineEntitiesEvent.register(CustomEntityDefinition) for every non-held bedrock_identifier',
       'property_api':'GeyserDefineEntityPropertiesEvent: 12 finite float properties, RGB 0..255 integer properties, visible boolean (16 total per definition)',
       'property_contract':{'identifier_namespace':'ia_port','float_names':list(FLOAT_NAMES),'integer_rgb_names':list(COLOR_NAMES),
             'visibility_name':'visible','initial_visibility':False,'position_pixels_limit':128.0,
             'signed_scale_factor_limit':16.0,'single_axis_rotation_degrees_limit':180.0,'no_clamping':True},
       'spawn_contract':{'event':'ServerSpawnEntityEvent','route_key':'connection object identity + real per-session Java ID + UUID',
             'binding':'route is declared before spawn; replace only the exact original default definition; apply complete initial pose in preSpawnConsumer with immediate property update',
             'carrier_identifier':None,'carrier_selected':False,'carrier_created_by_this_library':False,
             'unsupported_java_types':['minecraft:item_display','minecraft:block_display','minecraft:marker'],
             'unsupported_type_reason':'Pinned Java translator does not emit a public spawn event for these types; a custom Bedrock definition does not add a Java translator.'},
       'modelengine_event_contract':{'owner_jar_sha256':owner['sha256'],'listener':'R406ModelEngineEvents',
             'add_event':'com.ticxo.modelengine.api.events.AddModelEvent','remove_event':'com.ticxo.modelengine.api.events.RemoveModelEvent',
             'priority':'MONITOR','ignore_cancelled':True,'meaning':'Non-cancelled add/remove requests observed inline before ModelEngine commits the corresponding mutation; later generation/mutation can still fail.',
             'notification_only':True,'renderer_factory_interception':False,'carrier_or_route_created':False,
             'server_plugin_manager_dispatch_tested':False},
       'actors':actors,
       'gates':{'full_mcpack':False,'plugin_or_extension':False,'native_client_tested':False,
                'installed_geyser_binary_tested':False,'modelengine_event_listener_bootstrapped':False,
                'modelengine_server_event_dispatch_tested':False,'existing_model_factories_intercepted':False,
                'server_modified':False,'active_registrations':0}}
    return (json.dumps(manifest,ensure_ascii=True,sort_keys=True,indent=2)+'\n').encode(),manifest


def clean_env(home):
    home=Path(home);home.mkdir(parents=True,exist_ok=True)
    return {'PATH':'/usr/bin:/bin','HOME':str(home),'LANG':'C.UTF-8','LC_ALL':'C.UTF-8'}


def clean_run(command,home,timeout=120):
    result=subprocess.run(list(map(str,command)),cwd=home,env=clean_env(Path(home)/'empty-home'),capture_output=True,timeout=timeout)
    log=result.stdout+result.stderr
    if result.returncode:
        raise ValueError('Pinned Geyser API compilation/self-test failed:\n'+log.decode(errors='replace')[-18000:])
    return log


def write_jar(path,entries):
    path=Path(path)
    with zipfile.ZipFile(path,'x',zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,body in sorted(entries.items()):
            runtime.safe(name)
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            info.create_system=3;info.external_attr=0o100644<<16
            archive.writestr(info,body,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)


def pack_classes(directory,entries):
    found={}
    for path in sorted(Path(directory).rglob('*.class')):
        name=path.relative_to(directory).as_posix()
        raw=path.read_bytes()
        if not name.startswith('org/itemsadder/port/') or not raw.startswith(b'\xca\xfe\xba\xbe') or int.from_bytes(raw[6:8],'big')!=61:
            raise ValueError('Only project-owned Java 17 classes may enter the support library')
        if name in found:raise ValueError('Duplicate packaged project class')
        found[name]=raw
    for name,raw in found.items():
        if name in entries:raise ValueError('Class-path collision in support library')
        entries[name]=raw
    return found


def paths_for(output,registration_output=None):
    output=Path(output)
    if not output.name.endswith('.r406-geyser-library.jar'):
        raise ValueError('Output must end .r406-geyser-library.jar; never a plugin, extension or full pack')
    registration=Path(registration_output) if registration_output is not None else output.with_suffix('.registration.json')
    return {'library':output,'report':output.with_suffix('.report.json'),'registration':registration}


def build(output,registration_output=None):
    pathset=paths_for(output,registration_output)
    for path in pathset.values():
        if path.exists() or path.is_symlink():raise ValueError('Output exists; fresh-only build will not overwrite')
    for parent in {path.parent for path in pathset.values()}:parent.mkdir(parents=True,exist_ok=True)
    refs, before, actor_index, generated_catalog, vectors, bridge_sources=sources()
    toolchain=runtime.verify_toolchain()
    bridge_inputs=bridge_sources+[TEST_FILE,MODELENGINE_EVENT_TEST_FILE,DISPLAY_PROPERTIES]
    source_hashes={p.relative_to(ROOT).as_posix():digest(p.read_bytes()) for p in bridge_inputs}
    with tempfile.TemporaryDirectory(prefix='.r406-geyser-build-',dir=pathset['library'].parent.resolve()) as workspace:
        temp=Path(workspace)
        # Recompile producer in this fresh work area against the exact owner JAR
        # and pinned compile-only Spigot API, not an inherited stale cache JAR.
        producer_work=temp/'producer';producer_work.mkdir()
        producer_jar,producer_report=producer.compile_library(producer_work)
        producer_jar_path=producer_work/'r406-producer.r406-library.jar'
        if producer_jar_path.read_bytes()!=producer_jar:raise ValueError('Fresh producer archive bytes differ')
        owner_jar=producer.owner_jar().resolve();spigot_api=producer.checked_sdks()[0].resolve()
        # Compile original pinned Geyser/API source from the existing verified
        # source bundle; build scripts and upstream annotation processors are not run.
        dependencies=runtime.unpack_sources(temp/'geyser-sources');generated=temp/'geyser-generated'
        runtime.generate_templates(dependencies,generated);roots=runtime.source_roots(dependencies,generated)
        api_files=sorted(roots[0].rglob('*.java'))+sorted(generated.rglob('*.java'))+sorted((dependencies/'CloudburstMC/Math/immutable/src/main/java').rglob('*.java'))
        if len(api_files)<250 or any(not root.is_dir() for root in roots):raise ValueError('Pinned Geyser public source set incomplete')
        api_classes=temp/'geyser-api-classes'
        api_compiler=[toolchain['java'],'-Xmx768m','-jar',toolchain['compiler'],'-source','21','-target','21',
                      '-encoding','UTF-8','-proc:none','-g:lines,source','-nowarn']
        api_log=clean_run(api_compiler+['-d',api_classes,'-classpath',toolchain['annotation'],
                 '-sourcepath',os.pathsep.join(map(str,roots)),*api_files],temp,240)
        resource=dependencies/'CloudburstMC/Math/immutable/src/main/resources'
        for path in resource.rglob('*'):
            if path.is_file():runtime.write_new(api_classes/path.relative_to(resource),path.read_bytes())
        display_classes=temp/'display-classes'
        display_log=clean_run([toolchain['java'],'-Xmx768m','-jar',toolchain['compiler'],'-source','17','-target','17',
                 '-encoding','UTF-8','-proc:none','-nowarn','-d',display_classes,'-classpath',os.pathsep.join(map(str,[api_classes,producer_jar_path])),DISPLAY_PROPERTIES],temp)
        bridge_classes=temp/'bridge-classes';bridge_cp=os.pathsep.join(map(str,[api_classes,display_classes,producer_jar_path,owner_jar,spigot_api]))
        bridge_log=clean_run([toolchain['java'],'-Xmx768m','-jar',toolchain['compiler'],'-source','17','-target','17',
                 '-encoding','UTF-8','-proc:none','-nowarn','-d',bridge_classes,'-classpath',bridge_cp,*bridge_sources],temp)
        test_classes=temp/'test-classes';test_cp=os.pathsep.join(map(str,[api_classes,display_classes,bridge_classes,producer_jar_path,owner_jar,spigot_api]))
        test_sources=[TEST_FILE,MODELENGINE_EVENT_TEST_FILE]
        test_compile_log=clean_run([toolchain['java'],'-Xmx768m','-jar',toolchain['compiler'],'-source','17','-target','17',
                 '-encoding','UTF-8','-proc:none','-nowarn','-d',test_classes,'-classpath',test_cp,*test_sources],temp)
        runtime_cp=os.pathsep.join(map(str,[test_classes,bridge_classes,display_classes,producer_jar_path,api_classes,owner_jar,spigot_api]))
        test_output=clean_run([toolchain['java'],'-Xmx512m','-cp',runtime_cp,
                               'org.itemsadder.port.r406.geyser.R406GeyserBridgeSelfTest'],temp,120)
        result=bp.strict_json(test_output)
        if result!={'result':'PINNED_GEYSER_PUBLIC_API_16_PROPERTY_TRANSPORT_TESTS_PASSED_NOT_CORE_BINARY_SERVER_OR_CLIENT',
                    'cases':7,'checks':321,'native_actor_registrations':1075,'server_or_client_started':False}:
            raise ValueError('Pinned Geyser API transport self-test inventory differs')
        modelengine_event_output=clean_run([toolchain['java'],'-Xmx384m','-cp',runtime_cp,
                    'org.itemsadder.port.r406.geyser.R406ModelEngineEventsSelfTest'],temp,120)
        modelengine_event_result=bp.strict_json(modelengine_event_output)
        if modelengine_event_result!={'result':'PINNED_R406_MODELENGINE_ADD_REMOVE_EVENT_ADAPTER_TESTS_PASSED_NOT_SERVER_FACTORY_OR_GEYSER_RUNTIME',
                    'cases':6,'checks':44,'server_or_client_started':False}:
            raise ValueError('Pinned ModelEngine R4.0.6 lifecycle-event self-test inventory differs')
        if source_hashes!={p.relative_to(ROOT).as_posix():digest(p.read_bytes()) for p in bridge_inputs}:
            raise ValueError('Geyser/ModelEngine bridge source changed while building')
        archive_entries={}
        with zipfile.ZipFile(producer_jar_path) as jar:
            for info in jar.infolist():
                if info.filename.endswith('.class'):
                    body=jar.read(info.filename)
                    if not info.filename.startswith('org/itemsadder/port/') or int.from_bytes(body[6:8],'big')!=61:
                        raise ValueError('R4.0.6 producer jar contains an unexpected class')
                    archive_entries[info.filename]=body
        producer_class_count=len(archive_entries)
        display_added=pack_classes(display_classes,archive_entries)
        bridge_added=pack_classes(bridge_classes,archive_entries)
        if any(name.startswith(('org/geysermc/','com/ticxo/','org/bukkit/','org/joml/')) for name in archive_entries):
            raise ValueError('Premium/server/API dependencies cannot enter the library')
        archive_entries['META-INF/MANIFEST.MF']=b'Manifest-Version: 1.0\r\nImplementation-Title: TEST5 R4.0.6 ModelEngine event and Geyser public API support stage\r\nImplementation-Version: 0.2-internal\r\n\r\n'
        archive_entries['NOT-INSTALLABLE.txt']=(b'Internal Java 17 support library only. Includes a manually host-registered ModelEngine R4.0.6 AddModelEvent/RemoveModelEvent observer, not a plugin bootstrap or renderer-factory hook. Public Geyser API sources were compiled from the pinned source bundle; no Geyser core/JAR, supported carrier producer/spawner, resource-pack importer, or native client is included or tested. Not a full mcpack.\n')
        registration,manifest=registration_manifest(actor_index,runtime.references()['source_bundle'],refs['repositories'])
        archive_entries['META-INF/r406-geyser-registration.json']=registration
        archive_entries['META-INF/r406-compile-contract.json']=encode({'schema':1,'result':RESULT,
            'r406_reference_sha256':producer.REFERENCE_SHA256,'display_reference_sha256':display.REFERENCE_SHA256,
            'geyser_api_source_bundle_sha256':runtime.references()['source_bundle']['sha256'],
            'geyser_api_class_count':len(list(api_classes.rglob('*.class'))),'producer_class_count':producer_class_count,
            'display_support_class_count':len(display_added),'geyser_bridge_class_count':len(bridge_added),
            'modelengine_event_test_cases':modelengine_event_result['cases'],'modelengine_event_test_checks':modelengine_event_result['checks'],
            'modelengine_event_dispatch_tested_with_server':False,
            'test_cases':result['cases'],'test_checks':result['checks'],'packaged_third_party_classes':False,
            'geyser_core_binary_used':False,'plugin_or_extension_descriptor':False,'installable':False,'full_mcpack':False})
        library_path=temp/pathset['library'].name;write_jar(library_path,archive_entries)
        raw=library_path.read_bytes()
        if source_hashes!={p.relative_to(ROOT).as_posix():digest(p.read_bytes()) for p in bridge_inputs}:
            raise ValueError('Geyser/ModelEngine bridge source changed before finalization')
        api_repo=next(row for row in refs['repositories'] if row['repository']=='GeyserMC/Geyser')
        report={'schema':1,'result':RESULT,'references':{'r406_producer_sha256':producer.REFERENCE_SHA256,
                'display_sha256':display.REFERENCE_SHA256,'runtime_api_sha256':runtime.REFERENCES_SHA256,
                'geyser_source_bundle_sha256':runtime.references()['source_bundle']['sha256'],
                'geyser_source_commit':api_repo['commit']},
            'owner_input':producer.references()['owner_jar'],'producer_compilation':producer_report,
            'geyser_public_api_compilation':{'repository':'GeyserMC/Geyser','commit':api_repo['commit'],
                'java_source_file_count':len(api_files),'reference_class_count':len(list(api_classes.rglob('*.class'))),
                'source_hashes':source_hashes,'api_compiler_log_sha256':digest(api_log),
                'display_properties_compiler_log_sha256':digest(display_log),'bridge_compiler_log_sha256':digest(bridge_log),
                'test_compiler_log_sha256':digest(test_compile_log),'test_output_sha256':digest(test_output),
                'modelengine_event_test_output_sha256':digest(modelengine_event_output),
                'source_api_only_no_geyser_core_binary':True,'annotation_processors_enabled':False,
                'modelengine_owner_jar_compiled_against':producer.references()['owner_jar'],
                'modelengine_compile_only_spigot_sdk':producer.references()['compile_only_sdks'][0],
                'modelengine_event_self_test':modelengine_event_result,
                'modelengine_server_event_dispatch_tested':False,
                'java_bytecode_release_for_new_library':17,'self_test':result},
            'library':{'bytes':len(raw),'sha256':digest(raw),'class_count':sum(name.endswith('.class') for name in archive_entries),
                'third_party_or_owner_classes_packaged':False},
            'registration_manifest':{'sha256':digest(registration),'bytes':len(registration),'actor_definitions':manifest['counts']['native_custom_entity_definitions'],
                'whole_holds':manifest['counts']['whole_holds'],'sidecar_name':pathset['registration'].name},
            'release_gate':{'full_conversion_complete':False,'mcpack_created':False,'installable_plugin_or_extension':False,
                'modelengine_add_remove_event_observer_compiled':True,'modelengine_event_listener_bootstrapped':False,
                'modelengine_server_event_dispatch_tested':False,'existing_model_factories_intercepted':False,
                'java_item_display_spawn_translator_added':False,'server_carrier_created_or_spawned':False,
                'live_geyser_registered':False,'native_client_tested':False,
                'geyser_installed_binary_tested':False,'server_modified':False,'active_registrations':0,
                'remaining':['Register the lifecycle listener from a real host plugin and independently hook the actual ModelEngine existing-model renderer factory; Add/Remove events are pre-commit notifications, not a factory or committed-state hook',
                    'Choose and implement a supported Java carrier or obtain a reviewed Geyser translator; item_display remains unsupported',
                    'Provide a real carrier producer with identity/lifetime/world/yaw/cull semantics and no Java-visible side effects',
                    'Assemble original dual-rotation actor files plus preserved TEST5 resources into the complete mcpack',
                    'Complete item/equipment/UI/particle/audio registration, native client visual and performance acceptance']}}
        # Source references/manifests are inside the JAR solely as metadata; they
        # contain no plugin/SDK bytecode. The source code itself is tracked.
        runtime.write_new(pathset['library'],raw)
        runtime.write_new(pathset['report'],encode(report))
        runtime.write_new(pathset['registration'],registration)
    return report


def prepare(cache=producer.CACHE,toolchain=runtime.CACHE):
    return producer.prepare(cache,toolchain)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    prep=sub.add_parser('prepare');prep.add_argument('--cache',type=Path,default=producer.CACHE);prep.add_argument('--toolchain',type=Path,default=runtime.CACHE)
    make=sub.add_parser('build');make.add_argument('--output',type=Path,required=True);make.add_argument('--registration-output',type=Path)
    args=parser.parse_args(argv)
    try:
        if args.command=='prepare':
            print(json.dumps(prepare(args.cache,args.toolchain),indent=2));return 0
        report=build(args.output,args.registration_output)
        print(json.dumps({'result':report['result'],'library':report['library'],'registration_manifest':report['registration_manifest'],
                          'self_test':report['geyser_public_api_compilation']['self_test'],'release_gate':report['release_gate']},indent=2));return 2
    except (ValueError,OSError,KeyError,TypeError,zipfile.BadZipFile,subprocess.SubprocessError) as error:
        print('R4.0.6 Geyser public API build refused: '+str(error),file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
