#!/usr/bin/env python3
"""Read-only intake of the owner's original ModelEngine/Blockbench projects.

This is a SOURCE AUDIT, not a converter or a Bedrock pack. The source archive
is retained unchanged; embedded PNGs are inspected without following external
paths. UUIDs, keyframes, unused artwork and ambiguous bindings are not repaired,
retargeted, discarded or executed. TEST5 remains the visual baseline.
"""
from __future__ import annotations

import argparse
import base64
import binascii
from collections import Counter, defaultdict
from copy import deepcopy
import gzip
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import re
import sys
import tarfile
import tempfile
import warnings
import zipfile

from PIL import Image
import bedrock_attachables as link
from bedrock_target import ROOT, PROFILE, digest, encode, read_profile

tx, geo = link.tx, link.tx.geo
RESULT = 'ORIGINAL_BLUEPRINT_SOURCE_AUDITED_NOT_CONVERTED_OR_NATIVE_TESTED'
MANIFEST_SHA256 = 'c84889b9cc347a719f8d7910fc24d3361d4379cdac66f6e1ae478ecb488be686'
CONTEXT_INDEX_SHA256 = 'ae112c73465a9fe1022e4898da5eecbbdc130b3f32dd795e81b532a31bea01b2'
MAX_ARCHIVE = 64 * 1024 * 1024
MAX_UNPACKED = 128 * 1024 * 1024
MAX_PROJECT = 8 * 1024 * 1024
MAX_PROJECTS = 1024
MAX_NODES = 32768
MAX_KEYFRAMES = 131072
MAX_DEPTH = 64
PNG_PREFIX = 'data:image/png;base64,'
MODEL_NAME = re.compile(r'[a-z0-9_-]+')
NUMBER = re.compile(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?')


def strict_json(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            if key in result:
                raise ValueError('Duplicate JSON key: ' + key)
            result[key] = value
        return result

    def invalid(value):
        raise ValueError('Nonfinite JSON number: ' + value)

    result = json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)
    # 1e999 is not a parse_constant token. Inspect both depth and finite floats.
    def visit(value, depth=0):
        if depth > MAX_DEPTH:
            raise ValueError('JSON nesting budget exceeded')
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError('Nonfinite JSON number')
        if isinstance(value, dict):
            for child in value.values(): visit(child, depth+1)
        elif isinstance(value, list):
            for child in value: visit(child, depth+1)
    visit(result)
    return result


def source_profile(directory=PROFILE):
    raw = (Path(directory)/'blueprint-source.json').read_bytes()
    if digest(raw) != MANIFEST_SHA256:
        raise ValueError('Blueprint source manifest identity differs')
    return strict_json(raw)


def read_archive(path, expected=None):
    """Bounded in-memory TAR inspection. Never call extract or follow a link."""
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_ARCHIVE:
        raise ValueError('Blueprint input must be a bounded regular file')
    with path.open('rb') as source:
        raw = source.read(MAX_ARCHIVE+1)
    if len(raw) > MAX_ARCHIVE:
        raise ValueError('Compressed blueprint archive budget exceeded')
    identity = {'bytes':len(raw), 'sha256':digest(raw),
                'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()}
    if expected and any(identity[k] != expected[k] for k in identity):
        raise ValueError('Blueprint archive identity differs from supplied main commit')
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as compressed:
        unpacked = compressed.read(MAX_UNPACKED+1)
    if len(unpacked) > MAX_UNPACKED:
        raise ValueError('Unpacked blueprint archive budget exceeded')
    projects, project_paths, names = {}, {}, set()
    total, directories = 0, 0
    with tarfile.open(fileobj=io.BytesIO(unpacked), mode='r:') as archive:
        for member in archive:
            name = member.name
            path = PurePosixPath(name)
            if (not name or path.is_absolute() or '..' in path.parts or '\\' in name
                    or ':' in name or '\x00' in name or any(ord(c)<32 for c in name)
                    or path.as_posix() != name.rstrip('/')):
                raise ValueError('Noncanonical or unsafe blueprint member path')
            canonical = path.as_posix()
            if canonical in names:
                raise ValueError('Duplicate blueprint member path')
            names.add(canonical)
            if len(names) > MAX_PROJECTS*2:
                raise ValueError('Blueprint member count budget exceeded')
            if not path.parts or path.parts[0]!='blueprints' or len(path.parts)>16 or len(name.encode())>2048:
                raise ValueError('Expected bounded paths inside blueprints/')
            if member.isdir():
                directories += 1
                continue
            if not member.isfile() or member.issparse():
                raise ValueError('Links, sparse files and special members are refused')
            if (len(path.parts)<2 or path.suffix!='.bbmodel' or not MODEL_NAME.fullmatch(path.stem)):
                raise ValueError('Expected blueprints/**/<model>.bbmodel only')
            if path.stem in projects:
                raise ValueError('Duplicate model name across blueprint subdirectories')
            if not 0 < member.size <= MAX_PROJECT:
                raise ValueError('Blueprint project byte budget exceeded')
            total += member.size
            if total > MAX_UNPACKED or len(projects) >= MAX_PROJECTS:
                raise ValueError('Blueprint project count/total budget exceeded')
            with archive.extractfile(member) as source:
                body = source.read(MAX_PROJECT+1)
            if len(body) != member.size:
                raise ValueError('Truncated blueprint member')
            projects[path.stem] = body
            project_paths[path.stem] = canonical
    if not projects:
        raise ValueError('No original blueprint projects in archive')
    return dict(sorted(projects.items())), {**identity, 'project_members':len(projects),
        'project_paths':dict(sorted(project_paths.items())),
        'directory_members':directories, 'project_bytes':total,
        'archive_paths_checked':True, 'extracted_to_filesystem':False}


def finite(value, field):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(field + ' must be finite numeric, not boolean')
    return value


def unique_ids(rows, field):
    if not isinstance(rows, list) or len(rows)>MAX_NODES:
        raise ValueError(field + ' must be a bounded list')
    result = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('uuid'), str) or not row['uuid']:
            raise ValueError(field + ' needs a nonempty UUID')
        if row['uuid'] in result:
            raise ValueError('Duplicate '+field+' UUID')
        result[row['uuid']] = row
    return result


def hierarchy(document):
    """Support both nested BB4 groups and BB5 separate group definitions.

    A name match is never a substitute for a UUID. Editor visibility/export
    flags are retained as facts, not used to delete authored nodes here.
    """
    elements = unique_ids(document['elements'], 'element')
    definitions = unique_ids(document.get('groups', []), 'group definition')
    groups, element_parents = {}, {}

    def walk(nodes, parent=None, depth=0):
        if depth > MAX_DEPTH or not isinstance(nodes, list) or len(nodes)>MAX_NODES:
            raise ValueError('Invalid/deep outliner')
        for node in nodes:
            if isinstance(node, str):
                if node not in elements or node in element_parents:
                    raise ValueError('Missing or duplicate outliner element reference')
                element_parents[node] = parent
                continue
            if not isinstance(node, dict) or not isinstance(node.get('uuid'), str):
                raise ValueError('Invalid outliner group')
            uid = node['uuid']
            if uid in groups or uid in elements or len(groups)>=MAX_NODES:
                raise ValueError('Duplicate/cyclic outliner group UUID')
            definition = definitions.get(uid, {})
            if any(k in definition and node[k]!=definition[k] for k in node if k not in {'children','isOpen'}):
                raise ValueError('Conflicting separate/nested group definitions')
            group = {**definition, **node}
            if not isinstance(group.get('name'), str) or not group['name']:
                raise ValueError('Unresolved outliner group definition/name')
            for key in ('origin','rotation'):
                vector = group.get(key,[0,0,0])
                if not isinstance(vector,list) or len(vector)!=3:
                    raise ValueError('Invalid group '+key)
                for number in vector: finite(number, 'group '+key)
            groups[uid] = {**group, '_parent_uuid':parent}
            walk(node.get('children', []), uid, depth+1)
    walk(document['outliner'])
    return elements, groups, element_parents


def png_record(body):
    """RGBA hashes are comparisons, never a reason to rewrite an original PNG."""
    if len(body)>MAX_PROJECT or not body.startswith(b'\x89PNG\r\n\x1a\n') or len(body)<33:
        raise ValueError('Expected bounded embedded PNG')
    with warnings.catch_warnings():
        warnings.simplefilter('error', Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(body)) as probe:
            if probe.format!='PNG' or getattr(probe,'n_frames',1)!=1 or probe.width*probe.height>tx.MAX_PIXELS:
                raise ValueError('Expected static PNG within pixel budget')
            probe.verify()
        with Image.open(io.BytesIO(body)) as image:
            image.load()
            size = list(image.size)
            rgba_sha = digest(image.convert('RGBA').tobytes())
    depth = body[24]
    return {'bytes':len(body), 'sha256':digest(body), 'size':size, 'png_bit_depth':depth,
            'rgba8_sha256':rgba_sha, 'rgba8_is_only_diagnostic_for_high_bit_depth':depth>8}


def texture_records(document, cache):
    textures = document['textures']
    if not isinstance(textures,list) or len(textures)>MAX_NODES:
        raise ValueError('Textures must be a bounded list')
    used = Counter()
    for element in document['elements']:
        if not isinstance(element.get('faces'),dict):
            raise ValueError('Expected source cuboid faces')
        for face in element['faces'].values():
            ref = face.get('texture')
            if ref is not None:
                if type(ref) is not int or not 0<=ref<len(textures):
                    raise ValueError('Face references nonexistent texture index')
                used[ref] += 1
    rows = []
    for i, texture in enumerate(textures):
        source = texture.get('source')
        if not isinstance(source,str) or not source.startswith(PNG_PREFIX) or len(source)>MAX_PROJECT*2:
            raise ValueError('Only embedded PNG data accepted; external paths are not read')
        try:
            raw = base64.b64decode(source[len(PNG_PREFIX):],validate=True)
        except binascii.Error as exc:
            raise ValueError('Invalid embedded PNG base64') from exc
        sha = digest(raw)
        if sha not in cache: cache[sha] = png_record(raw)
        rows.append({'index':i,'uuid':texture.get('uuid'),'name':texture.get('name'),
                     'declared_face_references':used[i], **deepcopy(cache[sha]),
                     'source_uv_size':[texture.get('uv_width'),texture.get('uv_height')],
                     'editor_animation_fields':{k:deepcopy(texture[k]) for k in (
                         'frame_time','frame_order_type','frame_order','frame_interpolate') if k in texture},
                     'source_texture_record_sha256':digest(encode(texture)),
                     'external_path_followed':False})
    return rows


def animation_records(document, groups):
    animations = document.get('animations',[])
    unique_ids(animations, 'animation')
    result, diagnostics, total = [], [], 0
    for ai, animation in enumerate(animations):
        finite(animation['length'],'animation length')
        counts, channels, interpolation = Counter(), Counter(), Counter()
        animator_map = animation.get('animators',{})
        if not isinstance(animator_map,dict):
            raise ValueError('Animators must be an object')
        for uid, animator in animator_map.items():
            pointer = f'/animations/{ai}/animators/{uid}'
            if animator.get('type')=='bone' and uid not in groups:
                diagnostics.append({'kind':'orphan_bone_animator_uuid','pointer':pointer,
                    'source_name':animator.get('name'),
                    'same_name_group_uuids_not_retargeted':sorted(k for k,g in groups.items() if g['name']==animator.get('name'))})
            keyframes = animator.get('keyframes',[])
            if not isinstance(keyframes,list):
                raise ValueError('Keyframes must be an array')
            total += len(keyframes)
            if total>MAX_KEYFRAMES:
                raise ValueError('Keyframe budget exceeded')
            tracks = defaultdict(list)
            for ki, key in enumerate(keyframes):
                time = finite(key['time'],'keyframe time')
                channel = key['channel']; mode = key['interpolation']
                if not isinstance(channel,str) or not isinstance(mode,str) or not isinstance(key['data_points'],list):
                    raise ValueError('Invalid keyframe channel/interpolation/data points')
                channels[channel]+=1; interpolation[mode]+=1; counts['keyframes']+=1
                tracks[(channel,time)].append((ki,key))
                if time<0 or time>animation['length']:
                    counts['keyframes_outside_declared_length']+=1
                if len(key['data_points'])!=1: counts['multi_data_point_keyframes']+=1
                if channel not in {'rotation','position','scale'}:
                    diagnostics.append({'kind':'runtime_effect_marker_not_executed',
                        'pointer':pointer+f'/keyframes/{ki}', 'channel':channel,'time':time,
                        'payload_sha256':digest(encode(key['data_points']))})
                if mode not in {'linear','catmullrom'}:
                    counts['nonlinear_adapter_review_keyframes']+=1
                for data in key['data_points']:
                    for axis in ('x','y','z'):
                        if axis not in data: continue
                        value = data[axis]
                        numeric = type(value) in (int,float) or (isinstance(value,str) and NUMBER.fullmatch(value.strip()))
                        if not numeric or not math.isfinite(float(value)):
                            counts['expression_components_not_evaluated']+=1
                if key.get('easing') not in (None,'','linear'):
                    counts['nonlinear_easing_keyframes']+=1
            for (channel,time), rows in sorted(tracks.items()):
                if len(rows)>1:
                    diagnostics.append({'kind':'duplicate_channel_time_not_deduplicated',
                        'pointer':pointer,'channel':channel,'time':time,'keyframe_indices':[i for i,_ in rows],
                        'identical_data_points':len({digest(encode(k['data_points'])) for _,k in rows})==1})
        result.append({'uuid':animation['uuid'],'name':animation.get('name'),
            'source_sha256':digest(encode(animation)),'length':animation['length'],'loop':animation['loop'],
            'override':animation.get('override'),'animator_count':len(animator_map),
            'counts':dict(sorted(counts.items())),'channels':dict(sorted(channels.items())),
            'interpolations':dict(sorted(interpolation.items())),
            'time_blend_fields':{k:deepcopy(animation[k]) for k in (
                'anim_time_update','blend_weight','start_delay','loop_delay') if k in animation}})
    return result, diagnostics


def inspect_project(model, body, cache=None):
    if not MODEL_NAME.fullmatch(model) or len(body)>MAX_PROJECT:
        raise ValueError('Invalid model name/project budget')
    document = strict_json(body)
    if not isinstance(document,dict) or not {'elements','outliner','textures','meta'}<=document.keys():
        raise ValueError('Expected a complete Blockbench project, not a generated item mesh')
    elements, groups, parents = hierarchy(document)
    textures = texture_records(document,cache if cache is not None else {})
    animations, diagnostics = animation_records(document,groups)
    group_names = Counter(g['name'] for g in groups.values())
    for name,count in sorted(group_names.items()):
        if count>1: diagnostics.append({'kind':'duplicate_group_name_not_renamed','name':name,'count':count})
    unparented = sorted(set(elements)-set(parents))
    if unparented: diagnostics.append({'kind':'unparented_elements_not_discarded','uuids':unparented})
    unused_definitions = sorted(set(g['uuid'] for g in document.get('groups',[]))-set(groups))
    if unused_definitions: diagnostics.append({'kind':'unused_group_definitions_not_discarded','uuids':unused_definitions})
    bone_rows = []
    for uid,group in sorted(groups.items()):
        bone_rows.append({'uuid':uid,'name':group['name'],'parent_uuid':group['_parent_uuid'],
            'origin':deepcopy(group.get('origin',[0,0,0])), 'rotation':deepcopy(group.get('rotation',[0,0,0])),
            'source_export':group.get('export',True),'source_visibility':group.get('visibility',True),
            'metadata_sha256':digest(encode({k:v for k,v in group.items() if k not in {'children','_parent_uuid'}})),
            'direct_element_uuids':sorted(k for k,v in parents.items() if v==uid)})
    return {'model':model,'source_path':f'blueprints/{model}.bbmodel','bytes':len(body),'sha256':digest(body),
        'blockbench_meta':deepcopy(document['meta']), 'source_root_fields':sorted(document),
        'source_elements_sha256':digest(encode(document['elements'])),
        'source_outliner_sha256':digest(encode(document['outliner'])),
        'source_mcmetas_sha256':digest(encode(document.get('mcmetas',{}))),
        'source_element_types':dict(sorted(Counter(e.get('type','cube') for e in elements.values()).items())),
        'element_count':len(elements),'bone_count':len(groups),'bones':bone_rows,'textures':textures,
        'animations':animations,'diagnostics':diagnostics,
        'conversion_performed':False,'original_source_retained_without_rewriting':True}


def comparable_pixels(record):
    # A Pillow RGBA8 view cannot prove equality of higher-bit originals.
    if record['rgba8_is_only_diagnostic_for_high_bit_depth']: return None
    return tuple(record['size']),record['rgba8_sha256']


def associate_textures(project, java_pngs, scoped_paths):
    """Content witnesses, not bindings. No global/name-only match is selected."""
    by_sha, by_rgba = defaultdict(list), defaultdict(list)
    for path,record in java_pngs.items():
        by_sha[record['sha256']].append(path)
        pixels = comparable_pixels(record)
        if pixels is not None: by_rgba[pixels].append(path)
    for record in project['textures']:
        exact = sorted(by_sha[record['sha256']])
        pixels = comparable_pixels(record)
        rgba = sorted(by_rgba[pixels]) if pixels is not None else []
        record['java_matches'] = {'same_file_bytes':exact,'same_decoded_rgba8':rgba,
            'same_group_file_bytes':sorted(set(exact)&set(scoped_paths)),
            'same_group_decoded_rgba8':sorted(set(rgba)&set(scoped_paths)),
            'comparison_does_not_verify_uv_or_color_management':True,
            'replacement_chosen':False}


def compile_audit(projects, assets, archive_identity):
    manifest = source_profile()
    texture_index = link.texture_index(); geometry_index = tx.geometry_index()
    context_raw = (ROOT/'reports/bedrock-attachable-index.json.gz').read_bytes()
    if digest(context_raw)!=CONTEXT_INDEX_SHA256:
        raise ValueError('Context coverage index identity differs')
    contexts = strict_json(gzip.decompress(context_raw))
    if contexts['source'] != read_profile()['source'] or contexts['result']!=link.STAGE:
        raise ValueError('Unexpected context source/stage')
    before = {p:digest(b) for p,b in assets.items()}
    source_hashes = {m['model']:m['source_model_sha256'] for m in geometry_index['models']}
    groups, group_pngs = defaultdict(list), defaultdict(set)
    for context in contexts['contexts']:
        model = context['signature']['model']
        if model.startswith('modelengine:'):
            group = model.split(':',1)[1].split('/',1)[0]
            groups[group].append({'model':model,'context_id':context['id'],'occurrences':deepcopy(context['occurrences'])})
    texture_models = {m['model']:m for m in texture_index['models']}
    for group,rows in groups.items():
        for row in rows:
            model = row['model']; path = 'assets/modelengine/models/'+model.split(':',1)[1]+'.json'
            if before.get(path)!=source_hashes[model]:
                raise ValueError('TEST5 ModelEngine model identity differs')
            group_pngs[group].update(p['source_png'] for p in texture_models[model]['parts'])
    cache, pngs = {}, {}
    for path,body in sorted(assets.items()):
        if path.endswith('.png'):
            sha = before[path]
            if sha not in cache: cache[sha] = png_record(body)
            pngs[path] = cache[sha]
    for paths in group_pngs.values():
        if not paths<=pngs.keys(): raise ValueError('Unresolved TEST5 bound PNG')
    records = []
    summary, interpolation, modes, diagnostics = Counter(), Counter(), Counter(), Counter()
    for model,body in sorted(projects.items()):
        record = inspect_project(model,body,cache)
        record['source_path'] = archive_identity['project_paths'][model]
        record['test5_item_pieces'] = sorted(groups.get(model,[]),key=lambda r:r['model'])
        record['test5_bound_pngs'] = sorted(group_pngs[model])
        associate_textures(record,pngs,group_pngs[model])
        records.append(record)
        summary['projects']+=1; summary['elements']+=record['element_count']; summary['bones']+=record['bone_count']
        summary['animations']+=len(record['animations']); summary['embedded_texture_entries']+=len(record['textures'])
        diagnostics.update(d['kind'] for d in record['diagnostics'])
        for a in record['animations']:
            summary['keyframes']+=a['counts'].get('keyframes',0); interpolation.update(a['interpolations']); modes[a['loop']]+=1
        for t in record['textures']:
            m = t['java_matches']
            category = 'file_identical' if m['same_file_bytes'] else 'rgba8_equal_only' if m['same_decoded_rgba8'] else 'no_full_image_match'
            summary['embedded_texture_'+category]+=1
            scoped = bool(m['same_group_file_bytes'] or m['same_group_decoded_rgba8'])
            summary['same_group_texture_matches' if scoped else 'no_same_group_texture_match']+=1
            if t['declared_face_references'] and not scoped: summary['face_referenced_textures_without_same_group_match']+=1
    if before != {p:digest(b) for p,b in assets.items()}:
        raise ValueError('TEST5 assets changed during source audit')
    summary.update({'test5_modelengine_groups':len(groups),'test5_modelengine_item_contexts':sum(map(len,groups.values())),
                    'matched_group_names':len(set(projects)&set(groups)), 'native_artifacts_generated':0})
    return {'schema':1,'result':RESULT,'blueprint_source':manifest['source'],
        'source_manifest_sha256':MANIFEST_SHA256,'archive_inspection':archive_identity,
        'java_source':read_profile()['source'],'prior_context_index_sha256':CONTEXT_INDEX_SHA256,
        'prior_texture_index_sha256':link.TEXTURE_INDEX_SHA256,'prior_geometry_index_sha256':tx.GEOMETRY_INDEX_SHA256,
        'summary':dict(sorted(summary.items())), 'keyframe_interpolations':dict(sorted(interpolation.items())),
        'animation_loop_modes':dict(sorted(modes.items())), 'diagnostic_counts':dict(sorted(diagnostics.items())),
        'missing_blueprint_group_names':sorted(set(groups)-set(projects)),
        'extra_blueprint_group_names':sorted(set(projects)-set(groups)),
        'release_gate':{'blueprint_archive_available':True,'all_group_names_present':set(groups)<=set(projects),
            'name_coverage_proves_geometry_or_runtime_equivalence':False,
            'full_conversion_complete':False,'mcpack_created':False,'new_registered_items_or_entities':0,
            'native_client_tested':False,'server_modified':False,'source_files_modified':False,
            'scripts_or_expressions_executed':False,'automatic_texture_replacement':False,
            'missing_original_modelengine_blueprint_request_resolved':set(groups)<=set(projects),
            'remaining':['UUID/duplicate-time semantics and original-to-TEST5 geometry/UV correspondence',
                'Native entity rigs, material/texture/state bindings and per-bone runtime color/transform bridge',
                'Authored GUI and remaining item/equipment/special/state/font/audio adapters',
                'Compiled Geyser registration and native client/runtime/visual validation']},
        'limits':['This is source intake only. Existing 938 candidates, 1270 regular pending contexts and 23 special occurrences are unchanged.',
            '312 group-name matches are not 312 working entities or proof that every mesh, UV, color and animation matches TEST5.',
            'A texture entry may be an unused/editor or emissive companion. No full-image match is not a missing PNG.',
            'Raw file identity, RGBA8 pixel equality and matching only within the same Java group are reported separately.',
            'Pixel equality ignores PNG ancillary/color-management metadata; high-bit sources get byte identity or diagnostic views only.',
            'No external texture path is opened; data strings, timeline commands, NBT and expressions are not evaluated.',
            'Orphan animator UUIDs and duplicate channel times are retained. Names never silently retarget or deduplicate them.',
            'The exact original archive is retained. Accepted absent Dracula/Starlight icons and vanilla Avarice Evo2 are unchanged.'],
        'projects':records}


def run_audit(output, source=None, blueprints=None):
    output = Path(output)
    if not output.name.endswith('.blueprint-audit.json.gz'):
        raise ValueError('Audit output must end .blueprint-audit.json.gz, never .mcpack/.zip')
    if output.exists() or output.is_symlink():
        raise ValueError('Output exists; never overwrite')
    manifest = source_profile(); expected = manifest['source']
    archive = Path(blueprints) if blueprints is not None else ROOT/expected['filename']
    projects, identity = read_archive(archive,expected)
    original = Path(source) if source is not None else geo.java.INPUT
    if original.is_symlink() or not original.is_file() or original.stat().st_size>tx.MAX_ZIP:
        raise ValueError('Java input must be a bounded regular source')
    before = tx.sha_file(original)
    if before['sha256']!=(read_profile()['source']['sha256'] if source is not None else geo.java.INPUT_SHA256):
        raise ValueError('Only exact TEST5 or retained v2 offline reconstruction accepted')
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.blueprint-audit-',dir=output.parent) as temp:
        temp = Path(temp); java_path = original
        if source is None:
            java_path = temp/'source'/read_profile()['source']['filename']
            geo.armor.build_pack(java_path,'26.3')
        if tx.sha_file(java_path)['sha256']!=read_profile()['source']['sha256']:
            raise ValueError('Reconstructed TEST5 identity differs')
        report = compile_audit(projects,tx.read_pack(java_path),identity)
        if tx.sha_file(original)!=before or tx.sha_file(archive)['sha256']!=expected['sha256']:
            raise ValueError('Source changed during blueprint audit')
        packed = gzip.compress(encode(report),mtime=0)
        staged = temp/output.name; staged.write_bytes(packed)
        tx.publish_new(staged,output)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,help='Exact TEST5 Java ZIP; default reconstructs it offline')
    parser.add_argument('--blueprints',type=Path,help='Exact owner-supplied archive; defaults to retained repo source')
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args(argv)
    try:
        report = run_audit(args.output,args.input,args.blueprints)
        print(encode({k:report[k] for k in ('result','summary','diagnostic_counts','release_gate')}).decode(),end='')
        return 0  # Read-only audit succeeded; never a full-conversion success code.
    except (OSError,ValueError,TypeError,KeyError,IndexError,OverflowError,RecursionError,
            tarfile.TarError,zipfile.BadZipFile,Image.DecompressionBombError,Image.DecompressionBombWarning) as exc:
        print('Blueprint source audit refused: '+str(exc),file=sys.stderr)
        return 1


if __name__=='__main__':
    raise SystemExit(main())
