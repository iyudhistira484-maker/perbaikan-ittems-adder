#!/usr/bin/env python3
"""Build a dual-rotation display-sample layer WITHOUT collapsing L*S*R.

Uses the exact previous TEST5 actor stage, retaining its geometry, UV, material,
PNG, frame schedules, source graph and whole holds. Not an installable resource
pack, ModelEngine producer, Java display translator or interpolation adapter.
Builds are offline; optional parent-stage reconstruction is also offline.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import gzip
import hashlib
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile

import audit_bedrock_blueprints as bp
import audit_bedrock_runtime_jars as probe
import bedrock_actor_bindings as actors
import bedrock_runtime_bridge as runtime
from bedrock_target import ROOT, PROFILE, digest, encode

tx = actors.tx
REFERENCE_SHA256 = '71861783d47b09f7054158ea209ec31ff7b27180e0a2bf4b8e78ac6b6312dfa6'
RESULT = 'TEST5_DUAL_ROTATION_SAMPLE_LAYER_NOT_MODELENGINE_PRODUCER_TIMING_OR_FULL_PACK'
ANIMATION = 'animation.ia_me4.display_sample'
FLOATS = ('dp_px', 'dp_py', 'dp_pz', 'dp_lx', 'dp_ly', 'dp_lz', 'dp_sx', 'dp_sy', 'dp_sz', 'dp_rx', 'dp_ry', 'dp_rz')
BONES = ('ia_dp_position', 'ia_dp_lx', 'ia_dp_ly', 'ia_dp_lz', 'ia_dp_scale', 'ia_dp_rx', 'ia_dp_ry', 'ia_dp_rz', 'ia_dp_item')
MAX_SOURCE = 12*1024*1024
MAX_UNPACKED = 128*1024*1024
DEFINES = {'__HAS_NIO__', '__HAS_UNSAFE__'}  # reviewed upstream default profile, not experimental/JVMCI
MACROS = DEFINES | {'__HAS_JVMCI__', '__HAS_INTEGER_SIGNUM__', '__HAS_VECTOR_API__'}


def references(directory=PROFILE):
    raw = (Path(directory)/'display-references.json').read_bytes()
    if digest(raw) != REFERENCE_SHA256: raise ValueError('Display reference identity differs')
    ref = bp.strict_json(raw); contract = ref['native_contract']
    if (contract['float_properties'] != list(FLOATS) or contract['hierarchy'] != list(BONES)
            or contract['property_count'] != 16): raise ValueError('Display ABI differs')
    actors.references(); probe.reference()
    if ref['modelengine4_api_contract_sha256'] != probe.REFERENCE_SHA256: raise ValueError('ModelEngine documentation contract differs')
    return ref


def math_sources(directory=PROFILE):
    ref = references(directory)['math_source_bundle']; path = Path(directory)/ref['file']; raw = path.read_bytes()
    if len(raw) != ref['bytes'] or digest(raw) != ref['sha256']: raise ValueError('Math source bundle identity differs')
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream: body = stream.read(MAX_SOURCE+1)
    if len(body) > MAX_SOURCE: raise ValueError('Math source bundle budget exceeded')
    data = bp.strict_json(body)
    if data['repository'] != ref['repository'] or data['commit'] != ref['commit'] or len(data['files']) != ref['files']:
        raise ValueError('Math source inventory differs')
    for name, row in data['files'].items():
        runtime.safe(name); content = row['content'].encode()
        if (len(content) != row['bytes'] or digest(content) != row['sha256']
                or hashlib.sha1(b'blob '+str(len(content)).encode()+b'\0'+content).hexdigest() != row['git_blob']):
            raise ValueError('Original JOML file identity differs')
    return data


def preprocess(text):
    """Only the pinned source's #ifdef/#else/#endif comment grammar, no scripts."""
    stack = []; active = True; result = []
    for line in text.splitlines(keepends=True):
        directive = line.strip()
        if directive.startswith('//#ifdef '):
            macro = directive.removeprefix('//#ifdef ')
            if macro not in MACROS: raise ValueError('Unreviewed source preprocessor macro')
            stack.append((active, macro in DEFINES, False)); active = active and macro in DEFINES
        elif directive == '//#else':
            if not stack or stack[-1][2]: raise ValueError('Orphan/duplicate preprocessor else')
            outer, condition, _ = stack[-1]; stack[-1] = (outer, condition, True); active = outer and not condition
        elif directive == '//#endif':
            if not stack: raise ValueError('Orphan preprocessor endif')
            active = stack.pop()[0]
        elif directive.startswith('//#'): raise ValueError('Unreviewed source preprocessor directive')
        elif active: result.append(line)
    if stack: raise ValueError('Unclosed preprocessor conditional')
    return ''.join(result)


def compile_library(work, cache=runtime.CACHE):
    temp = Path(work); tools = runtime.verify_toolchain(cache)
    dependencies = runtime.unpack_sources(temp/'api-sources'); templates = temp/'templates'
    runtime.generate_templates(dependencies, templates); roots = runtime.source_roots(dependencies, templates)
    api_classes = temp/'api-classes'; math_classes = temp/'math-classes'; classes = temp/'classes'
    compiler = [tools['java'], '-Xmx768m', '-jar', tools['compiler'], '-source', '21', '-target', '21', '-encoding', 'UTF-8', '-proc:none', '-g:lines,source', '-nowarn']
    api_files = sorted(roots[0].rglob('*.java'))+sorted(templates.rglob('*.java'))+sorted((dependencies/'CloudburstMC/Math/immutable/src/main/java').rglob('*.java'))
    runtime.run(compiler+['-d', api_classes, '-classpath', tools['annotation'], '-sourcepath', os.pathsep.join(map(str, roots))]+api_files)
    math = math_sources(); math_files = []; generated_hashes = {}
    for name, row in sorted(math['files'].items()):
        if not name.endswith('.java'): continue
        body = preprocess(row['content']).encode(); target = temp/'joml'/name
        runtime.write_new(target, body); math_files.append(target); generated_hashes[name] = digest(body)
    runtime.run(compiler+['-d', math_classes, '-classpath', api_classes,
                         '-sourcepath', dependencies/'JetBrains/java-annotations/common/src/main/java']+math_files)
    own = sorted((ROOT/'bridge/display/src/main/java').rglob('*.java'))
    tests = sorted((ROOT/'tests/java/org/itemsadder/port/display').rglob('*.java'))
    if len(own) != 2 or len(tests) != 1: raise ValueError('Unreviewed display source/test inventory')
    hashes = {p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in own+tests}
    # Production adapter has no JOML / ModelEngine dependency. JOML is ONLY a test oracle.
    runtime.run(compiler+['-d', classes, '-classpath', api_classes]+own)
    runtime.run(compiler+['-d', classes, '-classpath', os.pathsep.join(map(str, (classes, api_classes, math_classes)))]+tests)
    output = runtime.run([tools['java'], '-Xmx256m', '-Djoml.nounsafe=true', '-cp', os.pathsep.join(map(str, (classes, api_classes, math_classes))),
                          'org.itemsadder.port.display.DisplayPoseSelfTest'], 90)
    result = bp.strict_json(output)
    if result['result'] != 'DUAL_ROTATION_SAMPLE_AND_PUBLIC_API_TESTS_PASSED_NOT_NATIVE_OR_LIVE': raise ValueError('Display JVM self-test did not complete')
    if hashes != {p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in own+tests}: raise ValueError('Display sources changed during compilation')
    entries = {p.relative_to(classes).as_posix(): p.read_bytes() for p in classes.rglob('*.class') if not p.name.startswith('DisplayPoseSelfTest')}
    if len(entries) != 6 or any(not n.startswith('org/itemsadder/port/display/') for n in entries): raise ValueError('Unexpected library classes')
    contract = {'reference_sha256': REFERENCE_SHA256, 'source_hashes': hashes, 'public_api_reference_sha256': runtime.REFERENCES_SHA256,
        'api_reference_classes': len(list(api_classes.rglob('*.class'))), 'math_reference_classes': len(list(math_classes.rglob('*.class'))),
        'math_source_bundle': references()['math_source_bundle'], 'math_preprocessor_defines': sorted(DEFINES),
        'processed_math_source_hashes': generated_hashes, 'upstream_build_scripts_executed': False,
        'java_bytecode_release': 21, 'library_classes': len(entries), 'self_test': result,
        'dependencies_or_test_doubles_packaged': False, 'modelengine_api_stubs_compiled': False,
        'installed_modelengine_or_geyser_tested': False, 'installable_plugin_or_extension': False}
    entries['META-INF/MANIFEST.MF'] = b'Manifest-Version: 1.0\r\nImplementation-Title: TEST5 dual-rotation sample support\r\nImplementation-Version: 0.1-internal\r\n\r\n'
    entries['NOT-INSTALLABLE.txt'] = b'Sample-local affine transform/property library only. No ModelEngine producer, interpolation timing, lifecycle, supported Java carrier, bootstrap or native client acceptance. Do not install as a Bukkit plugin/Geyser extension or claim a full conversion.\n'
    entries['compile-contract.json'] = encode(contract)
    jar = temp/'display-sample.runtime-library.jar'; runtime.zip_library(jar, entries)
    return jar.read_bytes(), {**contract, 'jar_bytes': jar.stat().st_size, 'jar_sha256': digest(jar.read_bytes()),
        'entries': {n: {'bytes': len(b), 'sha256': digest(b)} for n, b in sorted(entries.items())}}


def read_parent(path):
    pin = references()['previous_actor_stage']; path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != pin['bytes']:
        raise ValueError('Expected exact regular prior actor stage')
    raw = path.read_bytes()
    if digest(raw) != pin['sha256']: raise ValueError('Prior actor stage identity differs')
    contents = {}; total = 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as archive:
        for member in archive:
            runtime.safe(member.name)
            if not member.isfile() or member.name in contents or member.size < 0:
                raise ValueError('Nonregular/duplicate parent artifact')
            total += member.size
            if len(contents) >= 10000 or total > MAX_UNPACKED: raise ValueError('Parent artifact budget exceeded')
            body = archive.extractfile(member).read(member.size+1)
            if len(body) != member.size: raise ValueError('Parent artifact size differs')
            contents[member.name] = body
    ledger = bp.strict_json(contents['actor-stage.json'])
    expected = ledger['artifacts_excluding_this_ledger']
    if set(expected) | {'actor-stage.json'} != set(contents): raise ValueError('Parent ledger membership differs')
    for name, record in expected.items():
        if record != {'bytes': len(contents[name]), 'sha256': digest(contents[name])}: raise ValueError('Parent artifact hash differs')
    index_raw = (ROOT/pin['index']).read_bytes()
    if digest(index_raw) != pin['index_sha256'] or actors.compact_index(ledger) != bp.strict_json(gzip.decompress(index_raw)):
        raise ValueError('Published parent index differs')
    if ledger['reference_sha256'] != pin['reference_sha256']: raise ValueError('Parent ABI identity differs')
    return contents, ledger


def pose_animation():
    def query(name): return f"query.property('ia_port:{name}')"
    bones = {'ia_dp_position': {'position': [query(n) for n in FLOATS[:3]]},
             'ia_dp_scale': {'scale': [query(n) for n in FLOATS[6:9]]}}
    for prefix, names in [('l', FLOATS[3:6]), ('r', FLOATS[9:12])]:
        for axis, name in enumerate(names):
            value = [0, 0, 0]; value[axis] = query(name)
            bones[f'ia_dp_{prefix}{"xyz"[axis]}'] = {'rotation': value}
    return {'format_version': '1.8.0', 'animations': {ANIMATION: {'loop': True, 'bones': bones}}}


def transform_documents(documents, context_id):
    if not re.fullmatch(r'[0-9a-f]{32}', context_id): raise ValueError('Exact context identity required')
    result = deepcopy(documents)
    entity = result['entity']['minecraft:client_entity']['description']
    if entity['identifier'] != 'ia_port:me_'+context_id or entity['animations']['pose'] != actors.POSE_ANIMATION:
        raise ValueError('Unexpected prior actor ABI')
    entity['identifier'] = 'ia_port:me4_'+context_id; entity['animations']['pose'] = ANIMATION
    entity['geometry'] = {k: v.replace('geometry.ia_actor_', 'geometry.ia_me4_', 1) for k, v in entity['geometry'].items()}
    entity['render_controllers'] = [{k.replace('controller.render.ia_actor_', 'controller.render.ia_me4_', 1): v for k, v in r.items()} for r in entity['render_controllers']]
    controllers = result['controllers']['render_controllers']
    result['controllers']['render_controllers'] = {k.replace('controller.render.ia_actor_', 'controller.render.ia_me4_', 1): v for k, v in controllers.items()}
    count = 0
    for geometry in result['geometry']['minecraft:geometry']:
        geometry['description']['identifier'] = geometry['description']['identifier'].replace('geometry.ia_actor_', 'geometry.ia_me4_', 1)
        previous = geometry['bones']
        if len(previous) != 1 or previous[0]['name'] != 'ia_pose' or previous[0]['pivot'] != [0, 0, 0] or set(previous[0]) != {'name', 'pivot', 'cubes'}:
            raise ValueError('Prior geometry is not the reviewed centered actor')
        cubes = previous[0]['cubes']; count += sum(len(c['uv']) for c in cubes)
        hierarchy = []
        for i, name in enumerate(BONES):
            bone = {'name': name, 'pivot': [0, 0, 0]}
            if i: bone['parent'] = BONES[i-1]
            hierarchy.append(bone)
        hierarchy[-1]['rotation'] = [0, -180, 0]
        hierarchy[-1]['cubes'] = cubes
        geometry['bones'] = hierarchy
    return result, count


def compile_stage(contents, parent, artifacts, work, cache=runtime.CACHE):
    refs = references(); rows = []; faces = 0; parts = 0; preserved = {}
    # All non-renderer inputs/dependencies are copied byte-for-byte. The old
    # 13-property library remains explicitly named; it is not silently rewritten.
    for name, body in sorted(contents.items()):
        if name.startswith(('resource_pack/textures/', 'resource_pack/materials/', 'source_metadata/', 'source_models/', 'source_graph/', 'runtime/', 'runtime_sources/', 'verification/')):
            preserved[name] = artifacts.write(name, body)
    for actor in parent['actors']:
        model = bp.strict_json(contents[actor['source_model_copy']])
        if model.get('parent') is not None or set(model.get('display', {})) - {'gui'}:
            raise ValueError('Identity NONE/FIXED item context not established for this TEST5 piece')
        row = {'context_id': actor['context_id'], 'source_model': actor['source_model'], 'source_model_sha256': actor['source_model_sha256'],
            'prior_actor_identifier': actor['native_identifier'], 'native_identifier': None, 'held_reasons': actor['held_reasons'],
            'source_visible_faces': actor['source_visible_faces'], 'files': {}, 'native_client_tested': False}
        if not row['held_reasons']:
            source = {k: bp.strict_json(contents[v['path']]) for k, v in actor['files'].items()}
            documents, count = transform_documents(source, actor['context_id'])
            if count != actor['source_visible_faces']: raise ValueError('Display hierarchy lost source faces')
            row['native_identifier'] = documents['entity']['minecraft:client_entity']['description']['identifier']
            for kind, old_record in actor['files'].items():
                name = old_record['path'].replace('/ia_port/actors/', '/ia_port/displays/', 1)
                row['files'][kind] = {'path': name, **artifacts.write(name, encode(documents[kind]))}
            faces += count; parts += len(documents['geometry']['minecraft:geometry'])
        rows.append(row)
    artifacts.write('resource_pack/animations/ia_port/displays/pose.animation.json', encode(pose_animation()))
    bindings = {'schema': 1, 'source_graph_sha256': parent['source_graph']['source_graph_sha256'],
        'property_abi': refs['native_contract'], 'complete_source_graph': parent['source_graph'],
        'actors': rows, 'not_a_live_registration': True, 'replace_old_actor_id_only_after_separate_16_property_registration': True}
    artifacts.write('runtime/display-bindings.json', encode(bindings))
    jar, compilation = compile_library(work, cache)
    artifacts.write('runtime/display-sample.runtime-library.jar', jar)
    artifacts.write('INTERNAL-DISPLAY-STAGE-NOT-A-PACK.txt',
        b'Dual-rotation sample layer only. No manifest, ModelEngine producer, sample interpolation or spawn transport. Existing geometry holds, global texture clock and native material/client acceptance remain open. Do not rename to .mcpack or install either support JAR as a plugin.\n')
    gate = {**deepcopy(parent['release_gate']), 'display_sample_adapter_implemented': True,
        'modelengine_producer_complete': False, 'java_interpolation_timing_implemented': False,
        'remaining': refs['policy']['limits']+['A supported Geyser carrier/transport/bootstrap and authoritative ModelEngine snapshots/lifecycle',
                   'All previous item/armor/GUI/special/font/audio/registration/full-pack gates remain unchanged']}
    summary = {'source_item_pieces': len(rows), 'dual_rotation_actor_definitions': sum(r['native_identifier'] is not None for r in rows),
        'whole_actor_holds': sum(bool(r['held_reasons']) for r in rows), 'native_material_parts': parts, 'bound_faces_unchanged': faces,
        'preserved_prior_files_byte_identical': len(preserved), 'all_source_texture_files_unchanged': parent['summary']['test5_texture_files_preserved'],
        'all_source_frame_slots_unchanged': parent['summary']['test5_authored_frame_slots_preserved'],
        'complete_cmd_graph_entries_unchanged': len(parent['source_graph']['entries']), 'new_item_coverage': 0,
        'native_properties_per_actor': 16, 'bones_per_material_part': len(BONES)}
    if summary['dual_rotation_actor_definitions'] != 1075 or summary['whole_actor_holds'] != 49 or faces != 14923:
        raise ValueError('Prior actor scope changed')
    ledger = {'schema': 1, 'result': RESULT, 'reference_sha256': REFERENCE_SHA256,
        'parent_actor_stage': refs['previous_actor_stage'], 'native_contract': refs['native_contract'], 'summary': summary,
        'actors': rows, 'preserved_prior_files': preserved, 'compilation': compilation, 'release_gate': gate}
    ledger['artifacts_excluding_this_ledger'] = deepcopy(artifacts.files)
    artifacts.write('display-stage.json', encode(ledger))
    report = {k: deepcopy(v) for k, v in ledger.items() if k not in {'actors', 'preserved_prior_files', 'artifacts_excluding_this_ledger'}}
    report.update(artifact_files=len(artifacts.files), artifact_uncompressed_bytes=artifacts.total)
    return report, ledger


def paths_for(output):
    path = Path(output)
    if not path.name.endswith('.display-stage.tar.gz'): raise ValueError('Use .display-stage.tar.gz, never .mcpack/.zip/plugin JAR')
    return {'archive': path, 'report': path.with_name(path.name[:-7]+'.report.json'), 'index': path.with_name(path.name[:-7]+'.index.json.gz')}


def build_stage(output, parent_archive=None, cache=runtime.CACHE):
    paths = paths_for(output)
    if any(p.exists() or p.is_symlink() for p in paths.values()): raise ValueError('Output or sidecar exists; never overwrite')
    references(); runtime.verify_toolchain(cache); paths['archive'].parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.display-stage-', dir=paths['archive'].parent) as tmp:
        temp = Path(tmp)
        if parent_archive is None:
            parent_archive = temp/references()['previous_actor_stage']['file']
            actors.build_stage(parent_archive, cache=cache)  # offline TEST5 reconstruction; no new source intake
        contents, parent = read_parent(parent_archive)
        artifacts = tx.Artifacts(temp/'artifacts'); report, ledger = compile_stage(contents, parent, artifacts, temp/'compiler', cache)
        if tx.sha_file(Path(parent_archive))['sha256'] != references()['previous_actor_stage']['sha256']: raise ValueError('Parent changed during display build')
        staged = {k: temp/p.name for k, p in paths.items()}
        tx.pack_artifacts(artifacts, staged['archive'])
        index = {k: v for k, v in ledger.items() if k not in {'preserved_prior_files', 'artifacts_excluding_this_ledger'}}
        index_body = gzip.compress(encode(index), mtime=0); staged['index'].write_bytes(index_body)
        report['internal_archive'] = {'file': paths['archive'].name, **tx.sha_file(staged['archive']), 'kind': 'display_sample_data_not_installable'}
        report['display_index'] = {'file': paths['index'].name, 'bytes': len(index_body), 'sha256': digest(index_body)}
        staged['report'].write_bytes(encode(report)); actors.publish(staged, paths)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--actors', type=Path, help='Exact previous actor stage; omit to reconstruct offline')
    parser.add_argument('--output', type=Path, required=True); parser.add_argument('--cache', type=Path, default=runtime.CACHE)
    args = parser.parse_args(argv)
    try:
        report = build_stage(args.output, args.actors, args.cache)
        print(encode({k: report[k] for k in ('result', 'summary', 'release_gate')}).decode(), end='')
        return 2  # Successful internal build, intentionally NOT full port acceptance.
    except (OSError, ValueError, KeyError, TypeError, IndexError, OverflowError, RecursionError, subprocess.SubprocessError, tarfile.TarError) as error:
        print('Display sample stage refused: '+str(error), file=sys.stderr); return 1


if __name__ == '__main__': raise SystemExit(main())
