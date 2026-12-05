#!/usr/bin/env python3
"""Bind exact TEST5 ModelEngine pieces to native per-actor pose/color data.

Not a full pack, ModelEngine producer or installable plugin. Blueprint PNGs and
bone names are NOT used to replace repaired TEST5 models/textures. Entire actors
with unadapted geometry/material risks are held. The complete carrier CMD graph
is preserved (including fallback and other-plugin leaves) in a compiled catalog.
"""
from __future__ import annotations

import argparse
import bisect
from collections import Counter
from copy import deepcopy
import gzip
import itertools
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

import audit_bedrock_blueprints as bp
import bedrock_attachables as link
import bedrock_runtime_bridge as runtime
from bedrock_target import ROOT, PROFILE, digest, encode

geo, tx = link.geo, link.tx
RESULT = 'TEST5_ACTOR_RENDERER_AND_COMPILED_SELECTOR_DATA_NOT_PRODUCER_OR_FULL_PACK'
REFERENCES_SHA256 = '750e483fc25cba8737e834597551ae84ff29b0260bc458782d2048297e9f513b'
POSE_ANIMATION = 'animation.ia_actor.pose'
MATERIALS = {'cutout': 'ia_actor_cutout', 'translucent': 'ia_actor_translucent'}
MATERIAL_DOCUMENT = {'materials': {'version': '1.0.0',
    'ia_actor_cutout:entity_alphatest': {'+defines': ['COLOR_BASED']},
    'ia_actor_translucent:entity_alphablend': {'+defines': ['COLOR_BASED']}}}
FLOAT_PROPERTIES = ('px', 'py', 'pz', 'rx', 'ry', 'rz', 'sx', 'sy', 'sz')
COLOR_PROPERTIES = ('red', 'green', 'blue')


def references(directory=PROFILE):
    body = (Path(directory)/'actor-references.json').read_bytes()
    if digest(body) != REFERENCES_SHA256:
        raise ValueError('Actor reference identity differs')
    data = bp.strict_json(body)
    for path, sha in data['pose_library_abi_source_sha256'].items():
        if digest((ROOT/path).read_bytes()) != sha:
            raise ValueError('Pose property ABI source differs')
    contract = data['native_contract']
    if (contract['float_properties'] != list(FLOAT_PROPERTIES)
            or contract['integer_rgb_properties'] != list(COLOR_PROPERTIES)
            or contract['property_count'] != 13):
        raise ValueError('Actor property contract differs')
    return data


def envelope(ref):
    row = ref['explicit_build_pose_envelope']
    values = [row[k] for k in ('position_pixels', 'rotation_degrees', 'scale_factor')]
    if any(type(v) not in (int, float) or not math.isfinite(v) or v < 1 or geo.java.f32(v) != v for v in values):
        raise ValueError('Finite float32 pose envelope of at least one required')
    return dict(zip(('position_pixels', 'rotation_degrees', 'scale_factor'), values))


def actor_id(context):
    return 'ia_port:me_' + context['id']


def graph_contract(assets, contexts, ref):
    pin = ref['input_graph']; body = assets[pin['path']]
    if digest(body) != pin['sha256']:
        raise ValueError('Authoritative carrier graph identity differs')
    document = bp.strict_json(body)
    if set(document) != {'model'}:
        raise ValueError('Unreviewed item definition settings')
    node = document['model']
    if (set(node) != {'type', 'property', 'index', 'entries', 'fallback'}
            or node['type'] != 'minecraft:range_dispatch' or node['property'] != pin['property']
            or type(node['index']) is not int or node['index'] != 0 or pin['scale'] != 1):
        raise ValueError('Only reviewed complete float-index-zero carrier graph accepted')
    by_model = {c['signature']['model']: c for c in contexts}
    if len(by_model) != len(contexts):
        raise ValueError('Ambiguous item-piece contexts')

    def leaf(value):
        if (not isinstance(value, dict) or set(value) != {'type', 'model', 'tints'}
                or value['type'] != 'minecraft:model'
                or value['tints'] != [{'type': 'minecraft:dye', 'default': -6265536}]):
            raise ValueError('Unreviewed state or tint in actor carrier graph')
        model = geo.location(value['model'])
        return {'source_model': model, 'default_rgb': value['tints'][0]['default'] & 0xFFFFFF,
                'source_node_sha256': digest(encode(value))}

    fallback = leaf(node['fallback'])
    if fallback['source_model'].startswith('modelengine:'):
        raise ValueError('Unexpected custom fallback')
    rows = []; previous = -math.inf; seen = set()
    for i, entry in enumerate(node['entries']):
        if set(entry) != {'threshold', 'model'} or type(entry['threshold']) not in (int, float):
            raise ValueError('Invalid range entry')
        value = geo.java.f32(entry['threshold'])
        if not math.isfinite(value) or value <= previous:
            raise ValueError('Thresholds must be strictly increasing float32')
        previous = value
        row = {**leaf(entry['model']), 'threshold': value, 'pointer': f'/model/entries/{i}/model'}
        if row['source_model'].startswith('modelengine:'):
            context = by_model.get(row['source_model'])
            expected = [{'graph': pin['path'], 'pointer': row['pointer'], 'node_sha256': row['source_node_sha256']}]
            if context is None or context['occurrences'] != expected or context['id'] in seen:
                raise ValueError('Actor/graph occurrence is not an exact one-to-one binding')
            if context['signature']['tints'] != entry['model']['tints']:
                raise ValueError('Context tint differs from graph')
            seen.add(context['id']); row['context_id'] = context['id']
        else:
            row['context_id'] = None
        rows.append(row)
    if len(rows) != pin['all_entries'] or len(seen) != pin['modelengine_pieces'] or seen != {c['id'] for c in contexts}:
        raise ValueError('Incomplete authoritative carrier graph')
    return {'carrier': pin['carrier'], 'item_definition': pin['item_definition'], 'source_graph': pin['path'],
            'source_graph_sha256': digest(body), 'property_index': 0, 'scale': 1,
            'missing_float_value': 0.0, 'fallback': fallback, 'entries': rows}


def input_f32(value):
    # Runtime CMD floats may include IEEE NaN/infinities; source thresholds may
    # not. Keep these two contracts separate so the Java fallback is testable.
    if type(value) not in (int, float):
        raise ValueError('CMD input must be numeric, not boolean')
    return struct.unpack('>f', struct.pack('>f', value))[0]


def select_row(graph, value):
    """Reference selection helper; no integer-CMD/equality shortcut."""
    value = 0.0 if value is None else input_f32(value)
    i = -1 if math.isnan(value) else bisect.bisect_right([r['threshold'] for r in graph['entries']], value)-1
    return graph['fallback'] if i < 0 else graph['entries'][i]


def held_reasons(model, context):
    reasons = set()
    if model['bedrock_document'] is None:
        return ['PENDING_NON_AUTHORED_ACTOR']
    flags = model['native_client_validation_flags']
    if flags['signed_cube_sizes']:
        reasons.add('PENDING_SIGNED_CUBE_NATIVE_VALIDATION')
    if flags['uv_outside_source_sprite']:
        reasons.add('PENDING_OUTSIDE_SPRITE_SAMPLING')
    for part in model['parts']:
        if not part['shade']:
            reasons.add('PENDING_SHADE_FALSE_LIGHTING')
        tint = link.tint_plan(part['tintindex'], context['signature']['tints'])
        if not tint['resolved'] and (tint['source'] != 'minecraft:dye' or part['tintindex'] != 0):
            reasons.add('PENDING_NON_DYE_ACTOR_TINT')
    return sorted(reasons)


def centered(cubes):
    result = deepcopy(cubes)
    for cube in result:
        cube['origin'][1] -= 8
        cube['pivot'][1] -= 8
    return result


def outward_f32(value):
    f = geo.java.f32(value)
    if not math.isfinite(f) or value < 0:
        raise ValueError('Native bound exceeds finite positive float32')
    if f < value:
        bits = struct.unpack('>I', struct.pack('>f', f))[0]
        f = struct.unpack('>f', struct.pack('>I', bits+1))[0]
    return f


def native_bounds(cubes, limits):
    """Bound every permitted TRS, not just bind pose or sampled keyframes.

    Signed axis scale is covered by its largest magnitude, arbitrary Euler
    rotation by a sphere, and independent axis translation by the box margin.
    The declared envelope is an offline contract, not inferred live ME limits.
    """
    if not cubes:
        raise ValueError('No cubes in actor bounds')
    radius = 0.0
    for cube in cubes:
        corners = itertools.product(*[(o, o+s) for o, s in zip(cube['origin'], cube['size'])])
        pivot = cube['pivot']
        r = math.sqrt(sum(v*v for v in pivot)) + max(math.dist(corner, pivot) for corner in corners)
        radius = max(radius, r)
    extent = outward_f32((radius*limits['scale_factor'] + limits['position_pixels'])/8 + .25)
    return {'visible_bounds_width': extent, 'visible_bounds_height': extent, 'visible_bounds_offset': [0, 0, 0]}, radius


def pose_animation():
    def values(names): return [f"query.property('ia_port:{n}')" for n in names]
    return {'format_version': '1.8.0', 'animations': {POSE_ANIMATION: {'loop': True, 'bones': {
        'ia_pose': {'position': values(FLOAT_PROPERTIES[:3]), 'rotation': values(FLOAT_PROPERTIES[3:6]),
                    'scale': values(FLOAT_PROPERTIES[6:])}}}}}


def actor_documents(context, refined, textures, sprites, limits):
    name = context['id']
    description = {'identifier': actor_id(context), 'materials': {}, 'textures': {}, 'geometry': {},
        'animations': {'pose': POSE_ANIMATION}, 'scripts': {'animate': ['pose']}, 'render_controllers': []}
    geometries, controllers, clocks, witnesses = [], {}, {}, []
    for i, part in enumerate(refined):
        intent = part['material_intent']; tint = link.tint_plan(intent['tintindex'], context['signature']['tints'])
        if not intent['shade'] or (not tint['resolved'] and (tint['source'] != 'minecraft:dye' or intent['tintindex'] != 0)):
            raise ValueError('Unadapted tint/shade must hold the whole actor')
        record = textures[sprites[intent['sprite']]['source_png']]
        alias = f'p_{i}'; gid = f'geometry.ia_actor_{name}_{i}'; cid = f'controller.render.ia_actor_{name}_{i}'
        description['materials'][alias] = MATERIALS[part['render_class']]
        description['geometry'][alias] = gid
        description['textures'].update(record['texture_aliases'])
        color = dict(zip('rgba', tint['rgba'])) if tint['resolved'] else {
            **{channel: f"query.property('ia_port:{prop}') / 255.0" for channel, prop in zip('rgb', COLOR_PROPERTIES)}, 'a': 1.0}
        controller = {'geometry': 'geometry.'+alias, 'materials': [{'*': 'material.'+alias}], 'color': color}
        sequence = ['texture.ia_port_t_'+record['id']+'_'+key for key in record['tick_frame_keys']]
        if record['plan']['animation_enabled']:
            clock = tx.clock_scripts(record); clocks[record['id']] = clock
            array = 'array.ia_actor_'+record['id']
            controller['arrays'] = {'textures': {array: sequence}}
            controller['textures'] = [array+'['+clock['index']+']']
        else:
            controller['textures'] = sequence
        disabled = record['source_alpha_class'] == 'fully_transparent_original'
        description['render_controllers'].append({cid: '0.0' if disabled else "query.property('ia_port:visible')"})
        controllers[cid] = controller
        cubes = centered(part['cubes']); bounds, radius = native_bounds(cubes, limits)
        geometries.append({'description': {'identifier': gid, 'texture_width': 16, 'texture_height': 16, **bounds},
                           'bones': [{'name': 'ia_pose', 'pivot': [0, 0, 0], 'cubes': cubes}]})
        witnesses.append({'source_part': part['source_part'], 'source_cube_indices': part['source_cube_indices'],
            'source_png': record['source_path'], 'source_png_sha256': record['source_sha256'],
            'render_class': part['render_class'], 'tint': tint, 'color_binding': color, 'source_sprite': intent['sprite'],
            'faces': deepcopy(part['faces']), 'draw_disabled_all_source_pixels_alpha_zero': disabled,
            'native_geometry': gid, 'native_controller': cid, 'bind_radius_pixels': radius, 'pose_envelope': limits,
            'culling_bounds_native_tested': False})
    if clocks:
        description['scripts'].update({k: [clocks[x][k] for x in sorted(clocks)] for k in ('initialize', 'pre_animation')})
    return {'entity': {'format_version': '1.10.0', 'minecraft:client_entity': {'description': description}},
            'geometry': {'format_version': '1.21.0', 'minecraft:geometry': geometries},
            'controllers': {'format_version': '1.10.0', 'render_controllers': controllers}}, witnesses


def audit_actor(documents, refined, context, textures, sprites, artifacts, limits):
    expected, witnesses = actor_documents(context, refined, textures, sprites, limits)
    if documents != expected:
        raise ValueError('Native actor definition/property/texture/controller links changed')
    count = 0; maximum = 0.0
    for native, part in zip(documents['geometry']['minecraft:geometry'], refined):
        for cube, original in zip(native['bones'][0]['cubes'], part['cubes']):
            inverse = deepcopy(cube); inverse['origin'][1] += 8; inverse['pivot'][1] += 8
            for key in ('origin', 'pivot', 'size', 'rotation'):
                maximum = max(maximum, geo.assert_vector_same(inverse[key], original[key]))
            if inverse['uv'] != original['uv']:
                raise ValueError('Actor UV changed from repaired TEST5')
            count += len(cube['uv'])
    if count != sum(len(part['faces']) for part in refined):
        raise ValueError('Actor did not retain every source face exactly once')
    for path in documents['entity']['minecraft:client_entity']['description']['textures'].values():
        if 'resource_pack/'+path+'.png' not in artifacts.files:
            raise ValueError('Actor references a missing TEST5 texture/frame')
    return {'faces_checked': count, 'maximum_center_roundtrip_error': maximum,
            'native_material_or_renderer_executed': False}, witnesses


def java_source(graph, actors, limits):
    by_id = {r['context_id']: r for r in actors}
    def string(value): return 'null' if value is None else json.dumps(value, ensure_ascii=True)
    lines = ['package org.itemsadder.port.actors;', '', 'import java.util.ArrayList;',
        'import org.itemsadder.port.runtime.PoseProperties;', '',
        '/** Generated from the complete pinned TEST5 client graph; no server item_model names are invented. */',
        'public final class GeneratedActorCatalog {', '    private GeneratedActorCatalog() {}',
        '    public static ActorCatalog create() {', '        var entries = new ArrayList<ActorCatalog.Entry>();']
    chunks = [graph['entries'][i:i+48] for i in range(0, len(graph['entries']), 48)]
    for i in range(len(chunks)): lines.append(f'        part{i}(entries);')
    args = ', '.join(string(graph[k]) for k in ('carrier', 'item_definition'))
    l = ', '.join(str(limits[k])+'f' for k in ('position_pixels', 'rotation_degrees', 'scale_factor'))
    lines += [f'        return new ActorCatalog({args}, {string(graph["fallback"]["source_model"])}, {graph["fallback"]["default_rgb"]},',
              f'                entries, new PoseProperties.Limits({l}));', '    }']
    for i, entries in enumerate(chunks):
        lines.append(f'    private static void part{i}(ArrayList<ActorCatalog.Entry> entries) {{')
        for entry in entries:
            piece = 'null'
            if entry['context_id'] is not None:
                actor = by_id[entry['context_id']]
                values = [entry['source_model'], entry['context_id'], actor['source_model_sha256'],
                          actor['native_identifier'], ';'.join(actor['held_reasons'])]
                piece = 'new ActorCatalog.Piece('+', '.join(map(string, values))+')'
            lines.append(f'        entries.add(new ActorCatalog.Entry({entry["threshold"]}f, {string(entry["source_model"])}, {entry["default_rgb"]}, {piece}));')
        lines.append('    }')
    return ('\n'.join(lines+['}', ''])).encode()


def f32_neighbors(value):
    bits = struct.unpack('>I', struct.pack('>f', value))[0]
    if not 0 < value < math.inf:
        raise ValueError('Boundary witness expects positive finite threshold')
    return [struct.unpack('>f', struct.pack('>I', bits+offset))[0] for offset in (-1, 0, 1)]


def boundary_vectors(graph, actors):
    """Raw graph oracle independent of the generated binary-search code."""
    rows = graph['entries']; by_id = {r['context_id']: r for r in actors}; values = []
    for row in rows:
        value = row['threshold']
        values += f32_neighbors(value)
        values += [geo.java.f32(value+x) for x in (.25, .5, .75)]
    values += [-math.inf, -1., -0., 0., .5, math.inf, math.nan, 1124.999, 1125., 9999.5, 10000.5, 10010.5, 10011.]
    lines = []
    for value in values:
        value = input_f32(value); selected = graph['fallback']
        if not math.isnan(value):
            # Deliberately linear, reading every graph leaf including holes.
            for row in rows:
                if row['threshold'] > value: break
                selected = row
        actor = by_id.get(selected.get('context_id'))
        native = actor['native_identifier'] if actor else None
        bits = struct.unpack('>I', struct.pack('>f', value))[0]
        lines.append(f'{bits:08x}\t{selected["source_model"]}\t{native or "-"}\t{selected["default_rgb"]}')
    return ('\n'.join(lines)+'\n').encode()


def compile_catalog(generated, vectors, work, cache=runtime.CACHE):
    """Compile original public APIs, the unchanged pose sink and actual catalog."""
    toolchain = runtime.verify_toolchain(cache); temp = Path(work)
    dependencies = runtime.unpack_sources(temp/'sources'); templates = temp/'templates'
    runtime.generate_templates(dependencies, templates); roots = runtime.source_roots(dependencies, templates)
    api_classes = temp/'api-classes'; classes = temp/'classes'
    api_files = sorted(roots[0].rglob('*.java'))+sorted(templates.rglob('*.java'))+sorted((dependencies/'CloudburstMC/Math/immutable/src/main/java').rglob('*.java'))
    compiler = [toolchain['java'], '-Xmx768m', '-jar', toolchain['compiler'], '-source', '21', '-target', '21',
                '-encoding', 'UTF-8', '-proc:none', '-g:lines,source', '-nowarn']
    runtime.run(compiler+['-d', api_classes, '-classpath', toolchain['annotation'], '-sourcepath', os.pathsep.join(map(str, roots))]+api_files)
    resources = dependencies/'CloudburstMC/Math/immutable/src/main/resources'
    for path in resources.rglob('*'):
        if path.is_file(): runtime.write_new(api_classes/path.relative_to(resources), path.read_bytes())
    src = temp/'generated/org/itemsadder/port/actors/GeneratedActorCatalog.java'; runtime.write_new(src, generated)
    vector_path = temp/'boundary-vectors.tsv'; runtime.write_new(vector_path, vectors)
    own_sources = sorted((ROOT/'bridge/modelengine/src/main/java').rglob('*.java'))+sorted((ROOT/'bridge/actors/src/main/java').rglob('*.java'))
    test_sources = sorted((ROOT/'tests/java/org/itemsadder/port/actors').rglob('*.java'))
    if len(own_sources) != 4 or len(test_sources) != 1:
        raise ValueError('Unreviewed actor Java/test source inventory')
    before = {p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in own_sources+test_sources}
    runtime.run(compiler+['-d', classes, '-classpath', api_classes]+own_sources+test_sources+[src])
    output = runtime.run([toolchain['java'], '-Xmx256m', '-cp', str(classes)+os.pathsep+str(api_classes),
                          'org.itemsadder.port.actors.ActorCatalogSelfTest', vector_path], 60)
    result = bp.strict_json(output)
    if result['result'] != 'ACTOR_CATALOG_AND_POSE_DATA_TESTS_PASSED_NOT_NATIVE_OR_LIVE' or result['boundary_vectors'] != vectors.count(b'\n'):
        raise ValueError('Actor catalog JVM tests did not complete')
    if before != {p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in own_sources+test_sources}:
        raise ValueError('Actor sources changed during compilation')
    entries = {p.relative_to(classes).as_posix(): p.read_bytes() for p in classes.rglob('*.class') if not p.name.startswith('ActorCatalogSelfTest')}
    if not entries or any(not p.startswith('org/itemsadder/port/') for p in entries):
        raise ValueError('External classes would enter actor library')
    entries['META-INF/MANIFEST.MF'] = b'Manifest-Version: 1.0\r\nImplementation-Title: TEST5 actor catalog and pose data library\r\nImplementation-Version: 0.1-internal\r\n\r\n'
    entries['NOT-INSTALLABLE.txt'] = b'Compiled TEST5 actor selector/pose library only. No ModelEngine producer, event bootstrap, Java item-display translator, installation or native acceptance. Do not put in plugins/extensions as a full port.\n'
    contract = {'source_hashes': before, 'generated_catalog_sha256': digest(generated), 'boundary_vectors_sha256': digest(vectors),
        'public_api_reference_sha256': runtime.REFERENCES_SHA256, 'actor_reference_sha256': REFERENCES_SHA256,
        'java_bytecode_release': 21, 'api_reference_classes': len(list(api_classes.rglob('*.class'))),
        'library_classes': sum(p.endswith('.class') for p in entries), 'self_test': result,
        'dependencies_packaged': False, 'installable_plugin_or_extension': False, 'live_runtime_tested': False}
    entries['compile-contract.json'] = encode(contract)
    jar = temp/'actor-catalog.runtime-library.jar'; runtime.zip_library(jar, entries)
    return jar.read_bytes(), {**contract, 'jar_bytes': jar.stat().st_size, 'jar_sha256': digest(jar.read_bytes()),
        'entries': {p: {'bytes': len(b), 'sha256': digest(b)} for p, b in sorted(entries.items())}}


def compile_stage(assets, artifacts, work, cache=runtime.CACHE):
    ref = references(); limits = envelope(ref); link.references(); tx.references(); tx.target.verify_target()
    before = {p: digest(b) for p, b in sorted(assets.items())}
    texture_index = link.texture_index(); geometry_index = tx.geometry_index()
    all_contexts, _ = link.source_contexts(assets)
    contexts = [r for r in all_contexts if r['signature']['model'].startswith('modelengine:')]
    graph = graph_contract(assets, contexts, ref)
    prior_models = {r['model']: r for r in geometry_index['models']}
    resolver = geo.bake.GeometryResolver(assets, geo.java.load_reference()['vanilla'])
    models = {}
    for context in contexts:
        root = context['signature']['model']; model = geo.convert_model(root, resolver); pin = prior_models[root]
        if (digest(encode(model['bedrock_document'])) != pin['native_geometry_document_sha256']
                or digest(assets[geo.resource(root, 'models', '.json')]) != pin['source_model_sha256']):
            raise ValueError('Rebuilt TEST5 piece differs from pinned geometry')
        models[root] = model
    paths = {texture_index['sprites'][p['sprite']]['source_png'] for m in models.values() for p in m['parts']}
    prior_textures = {r['source_path']: r for r in texture_index['textures']}
    textures = {p: tx.convert_texture(p, assets, artifacts) for p in sorted(paths)}
    if any(textures[p] != prior_textures[p] for p in textures):
        raise ValueError('TEST5 PNG/frame conversion differs from prior texture stage')
    sampler = link.AlphaSampler(assets, textures, texture_index['sprites'])
    artifacts.write('source_graph/'+Path(graph['source_graph']).name, assets[graph['source_graph']])
    artifacts.write('resource_pack/animations/ia_port/actors/pose.animation.json', encode(pose_animation()))
    artifacts.write('resource_pack/materials/ia_actor.material', encode(MATERIAL_DOCUMENT))
    actors = []; counts = Counter(); held_counts = Counter()
    for context in sorted(contexts, key=lambda c: c['signature']['model']):
        root = context['signature']['model']; model = models[root]; path = geo.resource(root, 'models', '.json')
        source_copy = 'source_models/'+context['id']+'.json'; artifacts.write(source_copy, assets[path])
        reasons = held_reasons(model, context)
        row = {'source_model': root, 'source_model_sha256': digest(assets[path]), 'source_model_copy': source_copy,
            'context_id': context['id'], 'occurrences': deepcopy(context['occurrences']),
            'source_geometry_sha256': digest(encode(model['bedrock_document'])), 'source_visible_faces': len(model['faces']),
            'source_validation_flags': model['native_client_validation_flags'], 'source_tints': context['signature']['tints'],
            'held_reasons': reasons, 'native_identifier': None if reasons else actor_id(context), 'files': {},
            'part_bindings': [], 'runtime_producer_complete': False, 'native_client_tested': False,
            'blueprint_name_retarget_or_texture_substitution': False}
        counts['source_item_pieces'] += 1; counts['source_faces'] += len(model['faces'])
        counts['source_degenerate_face_declarations_not_drawn_like_java'] += len(model['java_degenerate_face_declarations'])
        if reasons:
            row['status'] = 'WHOLE_ACTOR_HELD'; counts['whole_actor_holds'] += 1
            counts['held_source_faces'] += len(model['faces']); held_counts.update(reasons)
        else:
            refined = link.split_materials(model, sampler)
            documents, _ = actor_documents(context, refined, textures, texture_index['sprites'], limits)
            audit, witnesses = audit_actor(documents, refined, context, textures, texture_index['sprites'], artifacts, limits)
            row.update(status='NATIVE_ACTOR_DATA_BOUND_TO_TEST5_NOT_RUNTIME_ACCEPTANCE', audit=audit, part_bindings=witnesses)
            for kind, prefix, suffix in [('entity', 'entity', '.entity.json'), ('geometry', 'models/entity', '.geo.json'),
                                         ('controllers', 'render_controllers', '.json')]:
                target = f'resource_pack/{prefix}/ia_port/actors/{context["id"]}{suffix}'
                row['files'][kind] = {'path': target, **artifacts.write(target, encode(documents[kind]))}
            counts['native_actor_definitions'] += 1; counts['native_material_parts'] += len(refined)
            counts['native_bound_faces'] += audit['faces_checked']
            counts['transparent_original_part_draws_disabled'] += sum(w['draw_disabled_all_source_pixels_alpha_zero'] for w in witnesses)
        actors.append(row)
    if counts['source_faces'] != counts['native_bound_faces']+counts['held_source_faces']:
        raise ValueError('Source actor face coverage is not an exact partition')
    generated = java_source(graph, actors, limits); vectors = boundary_vectors(graph, actors)
    artifacts.write('runtime_sources/org/itemsadder/port/actors/GeneratedActorCatalog.java', generated)
    artifacts.write('verification/boundary-vectors.tsv', vectors)
    jar, compilation = compile_catalog(generated, vectors, work, cache)
    artifacts.write('runtime/actor-catalog.runtime-library.jar', jar)
    counts.update({'complete_cmd_graph_entries': len(graph['entries']), 'test5_texture_files_preserved': len(textures),
        'test5_animated_texture_schedules_preserved': sum(r['plan']['animation_enabled'] for r in textures.values()),
        'test5_authored_frame_slots_preserved': sum(r['plan']['frame_slots'] for r in textures.values()),
        'test5_rgba_intermediate_frames_unchanged': sum(len(r['intermediate_frames']) for r in textures.values()),
        'compiled_selector_entries': len(graph['entries']), 'jvm_boundary_vectors': vectors.count(b'\n')})
    gate = {'full_conversion_complete': False, 'mcpack_created': False, 'installable_plugin_or_extension': False,
        'registered_item_or_entity_instances': 0, 'server_modified': False, 'java_source_modified': False,
        'native_client_tested': False, 'installed_geyser_tested': False, 'modelengine_producer_complete': False,
        'blueprint_to_test5_rig_binding_inferred': False, 'new_item_coverage': 0, 'prior_item_candidates_unchanged': 938,
        'prior_pending_regular_unchanged': 1270, 'prior_pending_special_unchanged': 23,
        'remaining': ['Supported actor producer/transport/bootstrap/spawn/despawn/viewer lifecycle; public item_display is unsupported by reviewed Geyser',
            'Authoritative final per-bone transforms/tint/visibility and non-TRS/two-quaternion display adaptation without shear loss',
            'Whole actor geometry holds; native material/cutout/blend/mip/tint/culling and performance acceptance',
            'Java resource-global texture clocks versus current per-actor frame schedule clocks',
            'All item GUI/equipment/special/state/font/audio/registration systems and full-pack/native validation']}
    if before != {p: digest(b) for p, b in sorted(assets.items())}:
        raise ValueError('TEST5 source changed during actor build')
    ledger = {'schema': 1, 'result': RESULT, 'source': tx.target.read_profile()['source'], 'reference_sha256': REFERENCES_SHA256,
        'source_graph': graph, 'pose_envelope': limits, 'summary': dict(sorted(counts.items())),
        'held_reason_counts_overlapping': dict(sorted(held_counts.items())), 'actors': actors, 'textures': list(textures.values()),
        'compilation': compilation, 'release_gate': gate}
    artifacts.write('INTERNAL-ACTOR-STAGE-NOT-A-PACK.txt',
        b'TEST5 item-piece native actors and compiled selector data only. No manifest, ModelEngine producer, bootstrap or installation. Source rig/animation data is separate. Item_display lacks a Java translator in the reviewed Geyser source. Native rendering, transforms/culling and all full-port gates remain open. Do not rename to .mcpack.\n')
    ledger['artifacts_excluding_this_ledger'] = deepcopy(artifacts.files)
    artifacts.write('actor-stage.json', encode(ledger))
    report = {k: deepcopy(ledger[k]) for k in ('schema', 'result', 'source', 'reference_sha256', 'pose_envelope', 'summary', 'held_reason_counts_overlapping', 'compilation', 'release_gate')}
    report.update(artifact_files=len(artifacts.files), artifact_uncompressed_bytes=artifacts.total,
                  limits=deepcopy(ref['policy']['limits']))
    return report, ledger


def compact_index(ledger):
    result = {k: deepcopy(v) for k, v in ledger.items() if k not in {'artifacts_excluding_this_ledger', 'textures'}}
    result['textures'] = [{k: r[k] for k in ('source_path', 'source_sha256', 'original_copy', 'source_size', 'source_alpha_class',
                                           'source_metadata_path', 'source_metadata_sha256')} for r in ledger['textures']]
    for actor in result['actors']:
        for part in actor['part_bindings']:
            part['face_count'] = len(part['faces']); part['face_witnesses_sha256'] = digest(encode(part.pop('faces')))
    return result


def paths_for(output):
    output = Path(output)
    if not output.name.endswith('.actor-stage.tar.gz'):
        raise ValueError('Internal output must end .actor-stage.tar.gz, never .mcpack/.zip')
    stem = output.name[:-7]
    return {'archive': output, 'report': output.with_name(stem+'.report.json'), 'index': output.with_name(stem+'.index.json.gz')}


def publish(staged, paths):
    """Fresh only; rollback only the inode this invocation actually published."""
    owned = []
    try:
        for key, path in paths.items():
            # Capture the opened descriptor, not a later path.stat() which
            # could describe a user's replacement rather than our own inode.
            with Path(staged[key]).open('rb') as reader, path.open('xb') as writer:
                info = os.fstat(writer.fileno()); owned.append((path, info.st_dev, info.st_ino))
                shutil.copyfileobj(reader, writer, 1024*1024)
            current = path.lstat()
            if (current.st_dev, current.st_ino) != (info.st_dev, info.st_ino) or path.is_symlink():
                raise ValueError('Output was replaced during publication; owner file left untouched')
    except BaseException:
        for path, dev, ino in owned:
            try:
                info = path.lstat()
                if (info.st_dev, info.st_ino) == (dev, ino) and not path.is_symlink(): path.unlink()
            except FileNotFoundError:
                pass
        raise


def build_stage(output, source=None, cache=runtime.CACHE):
    paths = paths_for(output)
    if any(p.exists() or p.is_symlink() for p in paths.values()):
        raise ValueError('Output or sidecar exists; refusing overwrite')
    references(); link.texture_index(); tx.geometry_index(); runtime.verify_toolchain(cache)
    profile = tx.target.read_profile(); original = Path(source) if source is not None else geo.java.INPUT
    if original.is_symlink() or not original.is_file() or original.stat().st_size > tx.MAX_ZIP:
        raise ValueError('Expected bounded regular Java source')
    identity = tx.sha_file(original)
    if identity['sha256'] != (profile['source']['sha256'] if source is not None else geo.java.INPUT_SHA256):
        raise ValueError('Only exact TEST5 or retained v2 reconstruction accepted')
    paths['archive'].parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.actor-stage-', dir=paths['archive'].parent) as tmp:
        temp = Path(tmp); input_path = original
        if source is None:
            input_path = temp/'source'/profile['source']['filename']; geo.armor.build_pack(input_path, '26.3')
        if tx.sha_file(input_path)['sha256'] != profile['source']['sha256'] or input_path.stat().st_size != profile['source']['bytes']:
            raise ValueError('Reconstructed TEST5 identity differs')
        artifacts = tx.Artifacts(temp/'artifacts')
        report, ledger = compile_stage(tx.read_pack(input_path), artifacts, temp/'compiler', cache)
        if tx.sha_file(original) != identity or tx.sha_file(input_path)['sha256'] != profile['source']['sha256']:
            raise ValueError('Source changed during actor publication')
        staged = {k: temp/p.name for k, p in paths.items()}; tx.pack_artifacts(artifacts, staged['archive'])
        index = gzip.compress(encode(compact_index(ledger)), mtime=0); staged['index'].write_bytes(index)
        report['internal_archive'] = {'file': paths['archive'].name, **tx.sha_file(staged['archive']), 'kind': 'actor_data_not_installable'}
        report['actor_index'] = {'file': paths['index'].name, 'bytes': len(index), 'sha256': digest(index)}
        staged['report'].write_bytes(encode(report)); publish(staged, paths)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path); parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cache', type=Path, default=runtime.CACHE)
    args = parser.parse_args(argv)
    try:
        report = build_stage(args.output, args.input, args.cache)
        print(encode({k: report[k] for k in ('result', 'summary', 'held_reason_counts_overlapping', 'release_gate')}).decode(), end='')
        return 2
    except (OSError, ValueError, KeyError, TypeError, IndexError, OverflowError, RecursionError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        print('Actor binding stage refused: '+str(error), file=sys.stderr); return 1


if __name__ == '__main__':
    raise SystemExit(main())
