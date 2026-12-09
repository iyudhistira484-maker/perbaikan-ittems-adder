#!/usr/bin/env python3
"""Build an exact-owner-R4.0.6 target producer, not an installable full port.

prepare: explicit pinned compile-SDK/toolchain downloads and read-only recovery
         of the owner-supplied JAR from its known Git object, never a reupload.
build:   offline compile + actual API/data-holder tests + TEST5 graph linking.
Only our classes enter the deterministic support JAR. No proprietary binary,
SDK, plugin descriptor, deployment, registry patch or claimed native carrier.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

import audit_bedrock_blueprints as bp
import audit_bedrock_runtime_jars as headers
import bedrock_actor_bindings as actors
import bedrock_runtime_bridge as runtime
from bedrock_target import ROOT, PROFILE, digest, encode

REFERENCE_SHA256 = 'dabce0ab78545d375afcd3daf8d5d0f42c1c8736a2e7fd9f3c605a28b3af520d'
CACHE = ROOT/'build/bedrock-conversion/producer-r406/deps'
RESULT = 'COMPILED_R406_FACTORY_TARGET_PRODUCER_NOT_GLOBAL_BOOTSTRAP_TIMING_TRANSPORT_OR_FULL_PACK'
MAX_INDEX = 24 * 1024 * 1024
SOURCE_DIR = ROOT/'bridge/r406/src/main/java'
TEST_FILE = ROOT/'tests/java/org/itemsadder/port/r406/R406SelfTest.java'
DISPLAY_SOURCE = ROOT/'bridge/display/src/main/java/org/itemsadder/port/display/DisplayPose.java'


def references(directory=PROFILE):
    raw = (Path(directory)/'r406-producer-references.json').read_bytes()
    if digest(raw) != REFERENCE_SHA256:
        raise ValueError('R4.0.6 producer reference identity differs')
    return bp.strict_json(raw)


def owner_jar(path=None):
    ref = references()['owner_jar']
    path = ROOT/ref['cache'] if path is None else Path(path)
    return runtime.checked_file(path, ref)


def checked_sdks(cache=CACHE):
    ref = references(); cache = Path(cache)
    paths = [runtime.checked_file(cache/row['local'], row) for row in ref['compile_only_sdks']]
    # Cross-check actual public descriptors from two separately pinned mirrors,
    # not substitute generated API declarations for missing Bukkit types.
    with zipfile.ZipFile(paths[0]) as a, zipfile.ZipFile(paths[1]) as b:
        for row in ref['sdk_public_surface_crosscheck']:
            records = []
            for jar, field in [(a, 'primary_class_sha256'), (b, 'comparison_class_sha256')]:
                raw = jar.read(row['class']+'.class')
                if digest(raw) != row[field]:
                    raise ValueError('Compile SDK class identity differs')
                methods = sorted((m['name'], m['descriptor'], m['static'])
                                 for m in headers.class_record(raw)['methods'] if m['public'])
                if len(methods) != row['public_methods'] or digest(json.dumps(methods, separators=(',', ':')).encode()) != row['public_descriptor_set_sha256']:
                    raise ValueError('Compile SDK public surface differs')
                records.append(methods)
            if records[0] != records[1]:
                raise ValueError('Compile SDK mirror descriptor disagreement')
    return paths


def prepare(cache=CACHE, toolchain=runtime.CACHE):
    ref = references(); cache = Path(cache); cache.mkdir(parents=True, exist_ok=True)
    runtime.prepare(toolchain)
    for row in ref['compile_only_sdks']:
        target = cache/row['local']
        if not target.exists() and not target.is_symlink():
            url = f"https://api.github.com/repos/{row['repository']}/git/blobs/{row['git_blob']}"
            data = bp.strict_json(runtime.fetch(url, 12*1024*1024))
            if data.get('encoding') != 'base64':
                raise ValueError('Unexpected SDK blob encoding')
            body = base64.b64decode(data['content'], validate=False)
            blob = hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()
            if len(body) != row['bytes'] or digest(body) != row['sha256'] or blob != row['git_blob']:
                raise ValueError('SDK download fingerprint differs')
            runtime.write_new(target, body)
    sdk = checked_sdks(cache)
    row = ref['owner_jar']; path = ROOT/row['cache']
    if not path.exists() and not path.is_symlink():
        # This object was supplied on main; reading it does not switch/merge or
        # modify main, and does not put the premium JAR on the work branch.
        result = subprocess.run(['git', 'show', row['commit']+':'+row['path']], cwd=ROOT, capture_output=True, timeout=30)
        if result.returncode:
            raise ValueError('Pinned owner Git object not available locally; use the already supplied exact JAR path, not another version')
        if len(result.stdout) != row['bytes'] or digest(result.stdout) != row['sha256']:
            raise ValueError('Pinned owner Git object identity differs')
        runtime.write_new(path, result.stdout)
    owner_jar(path)
    return {'sdks': [str(p) for p in sdk], 'owner_jar': str(path), 'server_modified': False}


def inputs():
    rows = references()['prior_inputs']; result = {}
    for name, expected in rows.items():
        raw = runtime.checked_file(ROOT/name, expected).read_bytes()
        if name.endswith('.gz'):
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
                body = stream.read(MAX_INDEX+1)
            if len(body) > MAX_INDEX:
                raise ValueError('Pinned index budget exceeded')
            result[name] = bp.strict_json(body)
        else:
            result[name] = bp.strict_json(raw)
    return result['reports/bedrock-actor-index.json.gz'], result['reports/bedrock-display-index.json.gz']


def generated_catalog():
    before, display = inputs(); graph = before['source_graph']
    prior = {r['context_id']: r for r in before['actors']}
    by_id = {r['context_id']: r for r in display['actors']}
    if (len(by_id) != 1124 or len(prior) != 1124 or len(display['actors']) != 1124
            or len(before['actors']) != 1124 or set(by_id) != set(prior) or len(graph['entries']) != 1135):
        raise ValueError('Complete TEST5 graph/actor inventory differs')
    contract = display['native_contract']
    if (contract['position_pixels_limit'], contract['effective_scale_limit'], contract['property_count'],
            contract['actor_identifier_prefix'], contract['accepted_item_display_contexts']) != (128.0, 16.0, 16, 'ia_port:me4_', ['NONE', 'FIXED']):
        raise ValueError('Dual-rotation native contract differs')
    for cid, row in by_id.items():
        old = prior[cid]
        if (row['source_model'] != old['source_model'] or row['source_model_sha256'] != old['source_model_sha256']
                or row['held_reasons'] != old['held_reasons']):
            raise ValueError('Whole-piece source identity/holds changed')
        expected = None if row['held_reasons'] else 'ia_port:me4_'+cid
        if row['native_identifier'] != expected:
            raise ValueError('Wrong separate dual-rotation actor ABI')
    string = lambda value: 'null' if value is None else json.dumps(value, ensure_ascii=True)
    lines = ['package org.itemsadder.port.r406;', '', 'import java.util.ArrayList;', 'import java.util.List;',
             'import org.itemsadder.port.display.DisplayPose;', '',
             '/** Generated from pinned complete TEST5 graph and dual-rotation actor index. */',
             'public final class GeneratedR406Catalog {', '    private GeneratedR406Catalog() { }',
             '    public static R406DisplayCatalog create() {', '        var entries = new ArrayList<R406DisplayCatalog.Entry>();']
    chunks = [graph['entries'][i:i+48] for i in range(0, len(graph['entries']), 48)]
    for i in range(len(chunks)):
        lines.append(f'        part{i}(entries);')
    args = ', '.join(string(graph[k]) for k in ['carrier', 'item_definition'])
    lines += [f'        return new R406DisplayCatalog({args}, {string(graph["fallback"]["source_model"])}, {graph["fallback"]["default_rgb"]},',
              '                entries, new DisplayPose.Limits(128f, 16f));', '    }']
    for i, entries in enumerate(chunks):
        lines.append(f'    private static void part{i}(ArrayList<R406DisplayCatalog.Entry> entries) {{')
        for entry in entries:
            piece = 'null'
            if entry['context_id'] is not None:
                row = by_id[entry['context_id']]
                if entry['source_model'] != row['source_model']:
                    raise ValueError('Graph leaf and pinned native source model differ')
                values = [entry['source_model'], entry['context_id'], row['source_model_sha256'], row['native_identifier']]
                reasons = 'List.of('+', '.join(map(string, row['held_reasons']))+')'
                piece = 'new R406DisplayCatalog.Piece('+', '.join(map(string, values))+', '+reasons+')'
            lines.append(f'        entries.add(new R406DisplayCatalog.Entry({entry["threshold"]}f, {string(entry["source_model"])}, {entry["default_rgb"]}, {piece}));')
        lines.append('    }')
    body = ('\n'.join(lines+['}', ''])).encode()
    # The historical linear source-graph oracle, not our new binary search.
    vectors = actors.boundary_vectors(graph, before['actors']).replace(b'ia_port:me_', b'ia_port:me4_')
    return body, vectors


def run(command, home, timeout=90):
    # Do not give compile/test subprocesses the user's credential environment.
    # Compiler -proc:none also prevents annotation processors from executing.
    home = Path(home); home.mkdir(parents=True, exist_ok=True)
    env = {'PATH': '/usr/bin:/bin', 'HOME': str(home), 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8'}
    result = subprocess.run(list(map(str, command)), cwd=home, env=env, capture_output=True, timeout=timeout)
    log = result.stdout + result.stderr
    if result.returncode:
        raise ValueError('R4.0.6 compile/self-test failed:\n'+log.decode(errors='replace')[-18000:])
    return log


def compile_library(work, modelengine=None, cache=CACHE, toolchain=runtime.CACHE):
    work = Path(work).resolve(); c = runtime.verify_toolchain(toolchain)
    owner = owner_jar(modelengine).resolve(); sdks = [p.resolve() for p in checked_sdks(cache)]
    generated, vectors = generated_catalog()
    generated_path = work/'generated/org/itemsadder/port/r406/GeneratedR406Catalog.java'
    runtime.write_new(generated_path, generated)
    vector_path = work/'graph-boundaries.tsv'; runtime.write_new(vector_path, vectors)
    own = sorted(SOURCE_DIR.rglob('*.java')) + [DISPLAY_SOURCE]
    tests = [TEST_FILE] if TEST_FILE.is_file() else []
    if len(own) != 9 or len(tests) != 1:
        raise ValueError('Unreviewed R4.0.6 source/test inventory')
    before = {p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in own+tests}
    compiler = [c['java'], '-Xmx512m', '-jar', c['compiler'], '-source', '17', '-target', '17', '-proc:none', '-encoding', 'UTF-8']
    cp = os.pathsep.join(map(str, [owner, sdks[0]])); classes = work/'classes'; test_classes = work/'test-classes'
    compile_log = run(compiler+['-d', classes, '-classpath', cp, *own, generated_path], work/'empty-home')
    test_log = run(compiler+['-d', test_classes, '-classpath', str(classes)+os.pathsep+cp, *tests], work/'empty-home')
    output = run([c['java'], '-Xmx384m', '-Djoml.nounsafe=true', '-cp', os.pathsep.join(map(str, [classes, test_classes, owner, sdks[0]])),
                  'org.itemsadder.port.r406.R406SelfTest', vector_path], work/'empty-home')
    result = bp.strict_json(output)
    if result != {'cases': 45, 'checks': 28637, 'boundary_vectors': 6823, 'actual_r406_data_holders': True, 'server_or_client_started': False}:
        raise ValueError(f'R4.0.6 self-test inventory differs: expected 45 cases / 28,637 checks; got {result!r}')
    if before != {p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in own+tests}:
        raise ValueError('Source changed while building')
    entries = {}
    for path in sorted(classes.rglob('*.class')):
        name = path.relative_to(classes).as_posix(); raw = path.read_bytes()
        if not name.startswith(('org/itemsadder/port/r406/', 'org/itemsadder/port/display/DisplayPose')) or headers.class_record(raw)['major'] != 61:
            raise ValueError('Unexpected third-party or wrong-release output class')
        entries[name] = raw
    class_count = len(entries)
    entries['META-INF/MANIFEST.MF'] = b'Manifest-Version: 1.0\r\nImplementation-Title: TEST5 R4.0.6 factory target producer\r\nImplementation-Version: 0.1-internal\r\n\r\n'
    entries['NOT-INSTALLABLE.txt'] = b'Exact R4.0.6 public-factory target capture library only. No existing-model interception, global bootstrap, client-time interpolation, Geyser carrier/transport or native acceptance. Not a full pack or server plugin.\n'
    jar = work/'r406-producer.r406-library.jar'; runtime.zip_library(jar, entries)
    return jar.read_bytes(), {'source_hashes': before, 'generated_catalog_sha256': digest(generated), 'boundary_vectors_sha256': digest(vectors),
        'java_bytecode_release': 17, 'library_classes': class_count, 'self_test': result,
        'compile_log_sha256': digest(compile_log), 'test_compile_log_sha256': digest(test_log), 'self_test_stdout_sha256': digest(output),
        'actual_owner_jar_compiled_against': True, 'actual_owner_data_holders_exercised': True,
        'modelengine_or_bukkit_api_stubs': False, 'sdk_or_owner_classes_in_library': False,
        'plugin_entrypoint_or_nms_parser_started': False, 'installed_runtime_or_client_tested': False}


def paths_for(output):
    output = Path(output)
    if not output.name.endswith('.r406-library.jar'):
        raise ValueError('Output must end .r406-library.jar; not a plugin or full .mcpack')
    return {'library': output, 'report': output.with_suffix('.report.json')}


def build(output, modelengine=None, cache=CACHE, toolchain=runtime.CACHE):
    paths = paths_for(output)
    for path in paths.values():
        if path.exists() or path.is_symlink():
            raise ValueError('Output exists; never overwrite a release or evidence receipt')
    ref = references(); owner_jar(modelengine); checked_sdks(cache)
    paths['library'].parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.r406-build-', dir=paths['library'].parent) as tmp:
        jar, compilation = compile_library(tmp, modelengine, cache, toolchain)
    report = {'schema': 1, 'result': RESULT, 'reference_sha256': REFERENCE_SHA256,
        'owner_source': ref['owner_jar'], 'compilation': compilation,
        'library': {'bytes': len(jar), 'sha256': digest(jar)},
        'summary': {'source_graph_entries': 1135, 'source_pieces': 1124, 'native_target_bindings': 1075, 'whole_actor_holds': 49,
                    'property_abi': 16, 'active_registrations': 0},
        'release_gate': {'full_conversion_complete': False, 'installable_plugin': False, 'mcpack_created': False, 'server_modified': False,
            'existing_model_factories_intercepted': False, 'java_assets_modified': False, 'native_client_tested': False,
            'remaining': ['Bootstrap interception of the actual existing model creation paths without live reflection/registry races',
                          'Native carrier/spawn/transport and per-connection/world lifecycle on the pinned Geyser event loop',
                          'Java-client delay/duration/slerp timing and per-viewer cull/force-update semantics',
                          'All held geometry, display contexts, lighting/glow/glint/behavior renderers and texture global-clock parity',
                          'Full item/equipment/UI/effects registration and Bedrock client/performance acceptance']}}
    runtime.write_new(paths['library'], jar); runtime.write_new(paths['report'], encode(report))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    prep = sub.add_parser('prepare'); prep.add_argument('--cache', type=Path, default=CACHE)
    make = sub.add_parser('build'); make.add_argument('--output', type=Path, required=True)
    make.add_argument('--modelengine', type=Path); make.add_argument('--cache', type=Path, default=CACHE)
    args = parser.parse_args(argv)
    try:
        if args.command == 'prepare':
            print(json.dumps(prepare(args.cache), indent=2)); return 0
        report = build(args.output, args.modelengine, args.cache)
        print(json.dumps({'result': report['result'], 'summary': report['summary'], 'compilation': report['compilation']['self_test'], 'release_gate': report['release_gate']}, indent=2))
        return 2  # genuine internal producer build, never full-port acceptance
    except (ValueError, OSError, KeyError, zipfile.BadZipFile, subprocess.TimeoutExpired) as error:
        print(str(error), file=sys.stderr); return 1


if __name__ == '__main__':
    raise SystemExit(main())
