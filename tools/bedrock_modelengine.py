#!/usr/bin/env python3
"""Original ModelEngine rig and keyframe data -> native Bedrock format stage.

This is an INTERNAL skeletal-geometry/animation stage, not a full pack, entity
bridge, or renderer acceptance. All original projects/PNG entries survive.
TEST5 is not overwritten. Whole ambiguous clips are held instead of exporting
an apparently working subset, retargeting UUIDs, deduplicating times or baking
Bezier curves to a lower sampling rate. No timeline/script is executed.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from decimal import Decimal
import gzip
import itertools
import math
from pathlib import Path
import struct
import sys
import tempfile
import zipfile
import base64

import audit_bedrock_blueprints as source
from bedrock_target import digest, encode, ROOT, PROFILE, read_profile

tx, geo = source.tx, source.geo
STAGE = 'NATIVE_MODELENGINE_RIG_CLIP_STAGE_NOT_RUNTIME_ENTITY_OR_FULL_PACK'
REFERENCE_SHA256 = 'ce67a53d93c3a01cd0f0a26f8ffb9949ff28dcd54b2e6189dfa130863515f743'
SOURCE_INDEX = ROOT/'reports/bedrock-modelengine.blueprint-audit.json.gz'
SOURCE_INDEX_SHA256 = '2e0cd6cffb19f85483fda0bfb2d64762ff5378cd28458e123f8ffc285b566974'
GEOMETRY_FORMAT = '1.21.0'
ANIMATION_FORMAT = '1.8.0'
FACES = {'north','south','west','east','up','down'}
CHANNELS = {'position','rotation','scale'}
ROOT_BONE = 'ia_root'
MAX_NATIVE_PARTS = 2048
MAX_CUBES = 32768


class Pending(ValueError):
    """Representability/integration failure, not permission to alter artwork."""


def references(directory=PROFILE):
    raw=(Path(directory)/'modelengine-references.json').read_bytes()
    if digest(raw)!=REFERENCE_SHA256:
        raise ValueError('ModelEngine format reference identity differs')
    result=source.strict_json(raw)
    if (result['native_facts']['geometry_format']!=GEOMETRY_FORMAT
            or result['native_facts']['animation_format']!=ANIMATION_FORMAT):
        raise ValueError('Native format contract differs')
    return result


def source_index(path=SOURCE_INDEX):
    raw=Path(path).read_bytes()
    if digest(raw)!=SOURCE_INDEX_SHA256:
        raise ValueError('Original blueprint intake identity differs')
    index=source.strict_json(gzip.decompress(raw))
    if (index['blueprint_source']!=source.source_profile()['source'] or index['java_source']!=read_profile()['source']
            or index['result']!=source.RESULT or index['release_gate']['full_conversion_complete']):
        raise ValueError('Unexpected blueprint intake source/state')
    return index


def finite(number, field='number'):
    if type(number) not in (int,float) or not math.isfinite(number):
        raise Pending(field+' must be finite numeric, not boolean')
    try:
        if not math.isfinite(geo.java.f32(number)):
            raise Pending(field+' cannot be represented by native float32')
    except OverflowError as exc:
        raise Pending(field+' exceeds native float32 range') from exc
    return number


def vector(value, field='vector'):
    if not isinstance(value,list) or len(value)!=3:
        raise Pending(field+' requires three components')
    return [finite(v,field) for v in value]


def signs(values, channel):
    values=vector(values,channel)
    if channel=='rotation': return [-values[0],-values[1],values[2]]
    if channel in {'position','pivot'}: return [-values[0],values[1],values[2]]
    if channel=='scale': return list(values)
    raise Pending('Unknown transform channel')


def bone_name(uid):
    if not isinstance(uid,str) or not uid: raise Pending('Missing bone UUID')
    return 'b_'+digest(uid.encode())[:24]


def id_for(model, uid):
    return digest(encode([model,uid]))[:32]


def logical_uv_size(document, texture):
    resolution=document.get('resolution',{})
    values=[texture.get('uv_width',resolution.get('width')),texture.get('uv_height',resolution.get('height'))]
    if any(type(v) is not int or not 0<v<=65536 for v in values):
        raise Pending('Logical texture UV dimensions need positive bounded integers')
    # Do not use the full PNG sheet height, editor width/height, a frame crop,
    # or a blanket 16x16 when source logical per-texture dimensions are present.
    return values


def face_uv(face,direction):
    if direction not in FACES: raise Pending('Unknown source face')
    uv=face.get('uv');rotation=face.get('rotation',0)
    if not isinstance(uv,list) or len(uv)!=4:
        raise Pending('Face UV must have four numeric values')
    u0,v0,u1,v1=[finite(v,'UV') for v in uv]
    if type(rotation) is not int or rotation not in {0,90,180,270}:
        raise Pending('Unsupported face UV rotation')
    if direction in {'up','down'}:
        result={'uv':[u1,v1],'uv_size':[u0-u1,v0-v1]}
    else:
        result={'uv':[u0,v0],'uv_size':[u1-u0,v1-v0]}
    if rotation: result['uv_rotation']=rotation
    return result


def source_cube(element):
    if element.get('type','cube')!='cube': raise Pending('Noncuboid source element needs an adapter')
    if element.get('box_uv',False) or element.get('rescale',False):
        raise Pending('Box UV or rescaled rotation is not a per-face cuboid contract')
    a=vector(element['from'],'cube from');b=vector(element['to'],'cube to')
    pivot=vector(element.get('origin',[0,0,0]),'cube origin')
    rotation=vector(element.get('rotation',[0,0,0]),'cube rotation')
    inflate=finite(element.get('inflate',0),'cube inflate')
    result={'origin':[-b[0],a[1],a[2]],'size':[y-x for x,y in zip(a,b)],
            'pivot':signs(pivot,'pivot'),'rotation':signs(rotation,'rotation')}
    if inflate: result['inflate']=inflate
    return result


def native_bounds(document, elements, groups, parents):
    """Conservative source-bind/individual-clip envelope, NOT live pose bounds.

    Rotation is bounded by pivot spheres. Translation/scale curves use control
    envelopes, not finite sampling. Catmull-Rom's absolute coefficient sum is
    <= 1.25; a centered 1.25x control envelope is conservative. Bezier values remain in
    their value control hull. Unrecognized/non-numeric tracks cannot certify
    the clip envelope and are explicitly flagged. Concurrent runtime animation
    layering, manual transforms and entity scaling still need a live contract.
    """
    order=[]
    def visit(uid):
        if uid in order: return
        parent=groups[uid]['_parent_uuid']
        if parent is not None: visit(parent)
        order.append(uid)
    for uid in groups: visit(uid)
    cube_radii=defaultdict(float)
    for uid,e in elements.items():
        if e.get('export',True) is False: continue
        a,b=vector(e['from']),vector(e['to']);inflate=finite(e.get('inflate',0))
        pivot=vector(e.get('origin',[0,0,0]));parent=parents.get(uid)
        group_origin=vector(groups[parent].get('origin',[0,0,0])) if parent is not None else [0,0,0]
        corners=list(itertools.product(*[(min(x,y)-abs(inflate),max(x,y)+abs(inflate)) for x,y in zip(a,b)]))
        # Any cube rotation is covered, including arbitrary multi-axis Euler.
        radius=math.dist(pivot,group_origin)+max(math.dist(c,pivot) for c in corners)
        cube_radii[parent]=max(cube_radii[parent],radius)
    clips=[None]+document.get('animations',[]);radius=0;not_bounded=[]
    for clip in clips:
        curves={};complete=True
        for uid,animator in (clip.get('animators',{}) if clip else {}).items():
            if animator.get('type')!='bone':continue
            if uid not in groups:
                complete=False;continue
            per=defaultdict(list)
            try:
                for key in animator.get('keyframes',[]):
                    channel=key.get('channel')
                    if channel not in {'position','scale'}:continue
                    for p in key['data_points']:
                        value=point(p)
                        per[channel].append(value)
                        if key.get('interpolation')=='bezier':
                            for name in ('bezier_left_value','bezier_right_value'):
                                per[channel].append([v+h for v,h in zip(value,vector(key.get(name,[0,0,0])))])
                curves[uid]={}
                for channel,values in per.items():
                    envelope=[]
                    for axis in range(3):
                        low=min(v[axis] for v in values);high=max(v[axis] for v in values)
                        center=(low+high)/2;amplitude=(high-low)/2
                        envelope.append(abs(center)+1.25*amplitude)
                    curves[uid][channel]=envelope
            except (ValueError,KeyError,TypeError): complete=False
        centers={None:0.0};scales={None:1.0}
        for uid in order:
            g=groups[uid];parent=g['_parent_uuid'];pos=vector(g.get('origin',[0,0,0]))
            parent_pos=vector(groups[parent].get('origin',[0,0,0])) if parent is not None else [0,0,0]
            motion=curves.get(uid,{}).get('position',[0,0,0]);scale=curves.get(uid,{}).get('scale',[1,1,1])
            centers[uid]=centers[parent]+scales[parent]*(math.dist(pos,parent_pos)+math.sqrt(sum(x*x for x in motion)))
            scales[uid]=scales[parent]*max(map(abs,scale))
        maximum=max((centers[p]+scales[p]*r for p,r in cube_radii.items()),default=0)
        radius=max(radius,maximum)
        if not complete and clip is not None:not_bounded.append(clip.get('uuid'))
    # A small outward margin absorbs serialization/native float rounding,
    # not missing runtime behavior. No clamp or arbitrary hardcoded tiny box.
    extent=max(.25,finite(radius/8+.25,'computed visible bounds'))
    rounded=geo.java.f32(extent)
    if rounded<extent:
        bits=struct.unpack('>I',struct.pack('>f',rounded))[0]
        rounded=struct.unpack('>f',struct.pack('>I',bits+1))[0]
    extent=finite(rounded,'outward native visible bounds')
    return {'visible_bounds_width':extent,'visible_bounds_height':extent,'visible_bounds_offset':[0,0,0]}, {
        'method':'pivot_spheres_and_individual_numeric_clip_control_envelopes',
        'source_radius_pixels':radius,'unbounded_source_clip_uuids':not_bounded,
        'concurrent_or_manual_runtime_transforms_covered':False,'native_culling_tested':False}


def geometry(document,model):
    elements,groups,parents=source.hierarchy(document)
    if len(elements)>MAX_CUBES: raise Pending('Cuboid budget exceeded')
    names={uid:bone_name(uid) for uid in groups}
    if len(set(names.values()))!=len(names): raise Pending('Native bone identifier collision')
    skeleton=[{'name':ROOT_BONE,'pivot':[0,0,0]}];bone_contract=[]
    # The intake already checks references/UUID uniqueness; recurse parents
    # explicitly so separate BB5 group definitions are not flattened.
    emitted=set()
    def append(uid):
        if uid in emitted:return
        g=groups[uid];parent=g['_parent_uuid']
        if parent is not None:append(parent)
        if type(g.get('export',True)) is not bool or g.get('export',True) is not True:
            raise Pending('Nonexported group hierarchy needs explicit descendant semantics')
        if g.get('mirror_uv',False): raise Pending('Group box-UV mirroring is not a per-face adapter')
        bone={'name':names[uid],'parent':names[parent] if parent is not None else ROOT_BONE,
              'pivot':signs(vector(g.get('origin',[0,0,0])),'pivot')}
        rotation=signs(vector(g.get('rotation',[0,0,0])),'rotation')
        if any(rotation):bone['rotation']=rotation
        skeleton.append(bone);emitted.add(uid)
        bone_contract.append({'uuid':uid,'source_name':g['name'],'native_name':names[uid],
            'parent_uuid':parent,'source_pivot':deepcopy(g.get('origin',[0,0,0])),
            'source_rotation':deepcopy(g.get('rotation',[0,0,0])),
            'source_visibility':g.get('visibility',True),
            'source_behavior_metadata_sha256':digest(encode({k:v for k,v in g.items() if k not in {'children','_parent_uuid'}})),
            'runtime_visibility_head_behavior_or_tint_not_inferred_from_editor_flags':True})
    for uid in groups:append(uid)
    part_cubes=defaultdict(lambda:defaultdict(list));witnesses=[];excluded=[];flags=Counter()
    for uid,e in elements.items():
        if type(e.get('export',True)) is not bool:raise Pending('Element export flag must be boolean')
        if e.get('export',True) is False:
            excluded.append({'uuid':uid,'reason':'authored_export_false','source_sha256':digest(encode(e))});continue
        cube=source_cube(e);owner=parents.get(uid);bone=names[owner] if owner is not None else ROOT_BONE
        if any(n<0 for n in cube['size']):flags['signed_size_cubes']+=1
        if e.get('visibility',True) is False:flags['editor_hidden_cubes_not_assumed_runtime_hidden']+=1
        if sum(bool(r) for r in cube['rotation'])>1:flags['multi_axis_cube_rotations']+=1
        if not isinstance(e.get('faces'),dict) or set(e['faces'])-FACES:raise Pending('Unknown source faces')
        per_texture=defaultdict(dict)
        for direction,face in e['faces'].items():
            index=face.get('texture')
            if index is None:
                excluded.append({'uuid':uid,'face':direction,'reason':'no_source_texture_assignment',
                                 'source_sha256':digest(encode(face))});continue
            if type(index) is not int or not 0<=index<len(document['textures']):raise Pending('Missing source texture index')
            uv=face_uv(face,direction);per_texture[index][direction]=uv
            width,height=logical_uv_size(document,document['textures'][index])
            if any(not 0<=face['uv'][i]<=limit for i,limit in enumerate([width,height,width,height])):flags['uv_outside_logical_texture_faces']+=1
            if face.get('tint',-1)!=-1:flags['source_face_tint_declarations']+=1
        for index,faces in sorted(per_texture.items()):
            ordinal=len(part_cubes[index][bone]);part_cubes[index][bone].append({**deepcopy(cube),'uv':faces})
            witnesses.append({'element_uuid':uid,'source_element_sha256':digest(encode(e)), 'source_bone_uuid':owner,
                'native_bone':bone,'texture_index':index,'part_bone_cube_index':ordinal,
                'faces':{d:{'source_uv':deepcopy(e['faces'][d]['uv']),'source_rotation':e['faces'][d].get('rotation',0),
                            'source_tint':e['faces'][d].get('tint',-1)} for d in sorted(faces)}})
    if len(part_cubes)>MAX_NATIVE_PARTS:raise Pending('Native per-texture part budget exceeded')
    if not part_cubes:raise Pending('No exported textured cuboid; do not emit an empty geometry placeholder')
    bounds,bound_contract=native_bounds(document,elements,groups,parents)
    documents=[];parts=[]
    for index,cubes in sorted(part_cubes.items()):
        width,height=logical_uv_size(document,document['textures'][index]);identifier='geometry.ia_me_'+id_for(model,index)
        bones=[]
        for bone in skeleton:
            bone=deepcopy(bone)
            if bone['name'] in cubes:bone['cubes']=deepcopy(cubes[bone['name']])
            bones.append(bone)
        documents.append({'description':{'identifier':identifier,'texture_width':width,'texture_height':height,**bounds},'bones':bones})
        parts.append({'texture_index':index,'geometry':identifier,'logical_uv_size':[width,height],
            'cubes':sum(map(len,cubes.values())),'faces':sum(len(c['uv']) for cs in cubes.values() for c in cs),
            'material_tint_visibility_and_runtime_bindings_complete':False})
    return {'document':{'format_version':GEOMETRY_FORMAT,'minecraft:geometry':documents},
        'parts':parts,'bones':bone_contract,'face_witnesses':witnesses,'excluded_declarations':excluded,
        'source_element_count':len(elements),'validation_flags':dict(sorted(flags.items())),
        'bounds_contract':bound_contract,'native_bone_names':names,
        'source_world_space_and_java_generated_piece_correspondence_verified':False}


def point(data):
    if not isinstance(data,dict) or set(data)-{'x','y','z'}:
        raise Pending('Unadapted keyframe data or executable expression')
    result=[]
    for axis in 'xyz':
        value=data.get(axis)
        if isinstance(value,str):
            value=value.strip()
            if not source.NUMBER.fullmatch(value):raise Pending('Keyframe expression is data, not evaluated')
            value=float(value)
        result.append(finite(value,'keyframe component'))
    return result


def time_key(value):
    value=finite(value,'timestamp')
    if value<0:raise Pending('Negative native timestamp')
    # Exact decimal spelling of the parsed JSON value; never round to 4 places
    # or to animation.snapping. Expanded exponent notation avoids parser quirks.
    text=format(Decimal(str(value)),'f')
    return text if '.' in text else text+'.0'


def compile_track(keys,channel,length):
    if channel not in CHANNELS:raise Pending('Runtime effect/unknown animation channel')
    ordered=sorted(keys,key=lambda k:finite(k['time'],'keyframe time'))
    if not ordered:raise Pending('Empty animation track')
    seen=set();seen32=set();values=[]
    for key in ordered:
        t=finite(key['time'],'keyframe time');text=time_key(t)
        if t>length:raise Pending('Keyframe extends beyond authored clip length')
        f32=struct.pack('>f',t)
        if t in seen or text in seen:raise Pending('Duplicate channel time; no deduplication')
        if f32 in seen32:raise Pending('Distinct timestamps collide at native float32 precision')
        seen.add(t);seen.add(text);seen32.add(f32)
        mode=key.get('interpolation','linear')
        if mode not in {'linear','catmullrom','step'}:raise Pending('Bezier/unknown interpolation needs lossless runtime adapter')
        if key.get('easing') not in (None,'','linear'):raise Pending('Nonlinear easing needs a runtime adapter')
        points=key.get('data_points')
        if not isinstance(points,list) or len(points) not in {1,2}:raise Pending('Unadapted multi-point keyframe')
        vectors=[signs(point(p),channel) for p in points]
        values.append({'time':t,'key':text,'mode':mode,'pre':vectors[0],'post':vectors[-1], 'points':len(points),
                       'source_keyframe_sha256':digest(encode(key))})
    for previous,current in zip(values,values[1:]):
        if previous['mode']=='step' and current['mode']=='catmullrom':
            raise Pending('Step-to-catmull discontinuity requires a verified segment adapter')
    native={};witness=[]
    for i,value in enumerate(values):
        previous=values[i-1] if i else None
        pre=deepcopy(value['pre']);post=deepcopy(value['post']);mode=value['mode']
        if previous and previous['mode']=='step': pre=deepcopy(previous['post'])
        if mode=='catmullrom':
            node={'post':post,'lerp_mode':'catmullrom'}
            # An incoming discontinuity boundary separates the linear side
            # from the outgoing cubic side. Source points are not collapsed.
            if value['points']==2 or (previous is None and value['time']>0) or (previous and previous['mode']!='catmullrom'):
                node['pre']=pre
        elif value['points']==2 or (previous and previous['mode']=='step'):
            node={'pre':pre,'post':post}
        else:node=post
        native[value['key']]=node
        witness.append({**value,'native_value':deepcopy(node)})
    return native,witness


def animation(document,model,clip,names):
    """All-or-nothing native declaration for one complete original clip."""
    length=finite(clip['length'],'animation length')
    if length<0:raise Pending('Negative clip length')
    for key in ('anim_time_update','blend_weight','start_delay','loop_delay'):
        if clip.get(key) not in (None,''):raise Pending('Authored time/blend expression needs runtime integration')
    if clip.get('loop') not in {'once','loop','hold'}:raise Pending('Unknown animation repeat mode')
    if type(clip.get('override',False)) is not bool:raise Pending('Animation override must be boolean')
    node={'animation_length':length,'loop':{'once':False,'loop':True,'hold':'hold_on_last_frame'}[clip['loop']],
          'override_previous_animation':clip.get('override',False),'bones':{}}
    tracks=[];keyframes=0
    for uid,animator in clip.get('animators',{}).items():
        if animator.get('type')!='bone':raise Pending('Runtime effect animator cannot be executed as native Molang')
        if uid not in names:raise Pending('Orphan bone animator UUID; no name-based retargeting')
        if animator.get('rotation_global') or animator.get('quaternion_interpolation'):
            raise Pending('Global/quaternion source track needs a verified adapter')
        per_channel=defaultdict(list)
        for key in animator.get('keyframes',[]):per_channel[key['channel']].append(key)
        if not per_channel:continue
        bone={}
        for channel,keys in sorted(per_channel.items()):
            track,witness=compile_track(keys,channel,length);bone[channel]=track;keyframes+=len(keys)
            tracks.append({'bone_uuid':uid,'native_bone':names[uid],'channel':channel,'keys':witness})
        node['bones'][names[uid]]=bone
    identifier='animation.ia_me_'+id_for(model,clip['uuid'])
    return {'identifier':identifier,'document':node,'tracks':tracks,'keyframes':keyframes,
        'source_uuid':clip['uuid'],'source_name':clip.get('name'),'source_sha256':digest(encode(clip)),
        'native_molang_curve_or_runtime_blending_tested':False}


def audit_geometry(document,rig):
    """Independent inverse numeric witness, not a native renderer/schema VM."""
    elements,groups,parents=source.hierarchy(document)
    names=rig['native_bone_names'];parts=rig['document']['minecraft:geometry']
    by_texture={part['texture_index']:native for part,native in zip(rig['parts'],parts)}
    if len(by_texture)!=len(parts):raise ValueError('Geometry part inventory differs')
    checked=0;maximum=0.0;seen=set();cubes_seen=set()
    def same(actual,expected):
        nonlocal maximum
        if len(actual)!=len(expected):raise ValueError('Numeric witness length differs')
        error=max((abs(finite(a)-finite(b)) for a,b in zip(actual,expected)),default=0)
        maximum=max(maximum,error)
        if error>1e-9:raise ValueError('Skeletal numeric round-trip differs')
    for index,native in by_texture.items():
        bones={b['name']:b for b in native['bones']}
        if len(bones)!=len(native['bones']) or set(bones)!={ROOT_BONE,*names.values()}:
            raise ValueError('Native bone hierarchy inventory differs')
        if bones[ROOT_BONE].get('parent') is not None or bones[ROOT_BONE]['pivot']!=[0,0,0]:
            raise ValueError('Invalid source-space container root')
        for uid,g in groups.items():
            b=bones[names[uid]];parent=g['_parent_uuid']
            if b['parent']!=(names[parent] if parent is not None else ROOT_BONE):raise ValueError('Bone parent changed')
            p=b['pivot'];same([-p[0],p[1],p[2]],g.get('origin',[0,0,0]))
            r=b.get('rotation',[0,0,0]);same([-r[0],-r[1],r[2]],g.get('rotation',[0,0,0]))
        if [native['description']['texture_width'],native['description']['texture_height']]!=logical_uv_size(document,document['textures'][index]):
            raise ValueError('Logical UV size replaced with pixel sheet size')
    for witness in rig['face_witnesses']:
        uid=witness['element_uuid'];element=elements[uid];index=witness['texture_index'];name=witness['native_bone']
        native=by_texture[index];bone=next(b for b in native['bones'] if b['name']==name)
        ordinal=witness['part_bone_cube_index'];cube=bone['cubes'][ordinal]
        identity=(index,name,ordinal)
        if identity in cubes_seen:raise ValueError('Duplicate native cube witness')
        cubes_seen.add(identity)
        if name!=(names[parents[uid]] if parents.get(uid) is not None else ROOT_BONE):raise ValueError('Element parent changed')
        x,y,z=cube['origin'];sx,sy,sz=cube['size']
        same([-x-sx,y,z],element['from']);same([-x,y+sy,z+sz],element['to'])
        px,py,pz=cube['pivot'];same([-px,py,pz],element.get('origin',[0,0,0]))
        rx,ry,rz=cube['rotation'];same([-rx,-ry,rz],element.get('rotation',[0,0,0]))
        same([cube.get('inflate',0)],[element.get('inflate',0)])
        if set(cube['uv'])!=set(witness['faces']):raise ValueError('Native face inventory differs')
        for direction,face in cube['uv'].items():
            src=element['faces'][direction];identity=(uid,direction)
            if identity in seen or src.get('texture')!=index or element.get('export',True) is False:
                raise ValueError('Duplicated/unassigned/nonexported source face')
            seen.add(identity);u,v=face['uv'];du,dv=face['uv_size']
            same([u+du,v+dv,u,v] if direction in {'up','down'} else [u,v,u+du,v+dv],src['uv'])
            if face.get('uv_rotation',0)!=src.get('rotation',0):raise ValueError('Source UV rotation changed')
            checked+=1
    expected={(uid,d) for uid,e in elements.items() if e.get('export',True) is not False
              for d,f in e['faces'].items() if f.get('texture') is not None}
    if seen!=expected:raise ValueError('Missing source faces in complete skeletal conversion')
    total_cubes=sum(len(b.get('cubes',[])) for n in parts for b in n['bones'])
    if len(cubes_seen)!=total_cubes:raise ValueError('Unwitnessed native cubes')
    return {'source_faces_checked':checked,'native_part_cubes_checked':total_cubes,
            'maximum_numeric_roundtrip_error':maximum,'native_renderer_executed':False}


def audit_animation(clip,converted,names):
    native=converted['document'];count=0;components=0
    if (native['animation_length']!=clip['length'] or native['loop']!={'once':False,'loop':True,'hold':'hold_on_last_frame'}[clip['loop']]
            or native['override_previous_animation']!=clip.get('override',False)):
        raise ValueError('Animation length/repeat/override intent changed')
    expected_bones=set()
    for uid,animator in clip.get('animators',{}).items():
        per=defaultdict(list)
        for key in animator.get('keyframes',[]):per[key['channel']].append(key)
        if not per:continue
        name=names[uid];expected_bones.add(name);bone=native['bones'][name]
        if set(bone)!=set(per):raise ValueError('Animation channel inventory changed')
        for channel,keys in per.items():
            keys=sorted(keys,key=lambda k:k['time']);target=bone[channel]
            if len(target)!=len(keys):raise ValueError('Keyframes dropped or inserted')
            timeline={float(t):n for t,n in target.items()}
            if len(timeline)!=len(target):raise ValueError('Native timestamp aliases collide')
            for i,key in enumerate(keys):
                if key['time'] not in timeline:raise ValueError('Timestamp changed or rounded')
                value=timeline[key['time']];post=value['post'] if isinstance(value,dict) else value
                def check_vector(native_value,point_value):
                    nonlocal components
                    expect=[float(point_value[a]) for a in 'xyz'];a=list(native_value)
                    if channel in {'position','rotation'}:a[0]=-a[0]
                    if channel=='rotation':a[1]=-a[1]
                    if a!=expect:raise ValueError('Authored animation component changed')
                    components+=3
                check_vector(post,key['data_points'][-1])
                if isinstance(value,dict) and 'pre' in value:
                    expected=keys[i-1]['data_points'][-1] if i and keys[i-1]['interpolation']=='step' else key['data_points'][0]
                    check_vector(value['pre'],expected)
                elif i and keys[i-1]['interpolation']=='step':
                    raise ValueError('Step discontinuity missing its destination pre value')
                if (isinstance(value,dict) and value.get('lerp_mode')=='catmullrom')!=(key['interpolation']=='catmullrom'):
                    raise ValueError('Cubic interpolation declaration changed')
                count+=1
    if set(native['bones'])!=expected_bones:raise ValueError('Unwitnessed native animation bone')
    return {'source_keyframes_checked':count,'component_values_checked':components,
            'native_curve_clock_blending_or_renderer_executed':False}


def texture_bindings(record,document,artifacts,assets):
    """Retain every embedded original; TEST5 candidates need unambiguous scope.

    No blueprint PNG replaces TEST5. Matching file bytes/pixels are witnesses;
    even unique matches do not certify geometry/UV, timing or material parity.
    """
    rows=[]
    for i,texture in enumerate(document['textures']):
        original=base64.b64decode(texture['source'][len(source.PNG_PREFIX):],validate=True)
        entry=record['textures'][i]
        if digest(original)!=entry['sha256']:raise ValueError('Embedded original texture identity differs')
        path=f'source_assets/modelengine/png/{entry["sha256"]}.png'
        if path not in artifacts.files:artifacts.write(path,original)
        matches=entry['java_matches'];choices=sorted(set(matches['same_group_file_bytes'] or matches['same_group_decoded_rgba8']))
        candidate=None;reason='no_same_group_file_or_pixel_match'
        if choices:
            # Two aliases are interchangeable here only if BOTH original file
            # bytes and full Java PNG metadata are identical. Do not collapse
            # texture-animation differences just because the sheet matches.
            equivalence={(digest(assets[p]),digest(assets.get(p+'.mcmeta',b''))) for p in choices}
            if len(equivalence)==1:
                candidate=choices[0];reason='unique_or_identical_test5_alias_candidate_only'
            else:reason='multiple_test5_candidates_with_distinct_file_or_metadata'
        row={'index':i,'source_uuid':texture.get('uuid'),'source_name':texture.get('name'),
            'original_embedded_png':path,'original_sha256':entry['sha256'],'original_size':entry['size'],
            'logical_uv_size':logical_uv_size(document,texture),'declared_face_references':entry['declared_face_references'],
            'same_group_test5_candidates':choices,'test5_png_candidate':candidate,'reason':reason,
            'geometry_uv_or_runtime_binding_accepted':False}
        if candidate:
            row['test5_png_sha256']=digest(assets[candidate]);row['test5_metadata_sha256']=digest(assets[candidate+'.mcmeta']) if candidate+'.mcmeta' in assets else None
        rows.append(row)
    return rows


def compile_stage(projects,assets,archive_identity,artifacts):
    references();prior=source_index();index={r['model']:r for r in prior['projects']}
    if set(projects)!=set(index):raise ValueError('Source project inventory differs')
    if archive_identity!=prior['archive_inspection']:raise ValueError('Source archive inventory/identity differs')
    before={p:digest(b) for p,b in assets.items()}
    ledger_models=[];counts=Counter();statuses=Counter();all_geometry_ids=set();all_animation_ids=set()
    for model,raw in sorted(projects.items()):
        intake=index[model]
        if digest(raw)!=intake['sha256']:raise ValueError('Original project body differs')
        document=source.strict_json(raw);source_path=f'source_assets/modelengine/projects/{model}.bbmodel'
        artifacts.write(source_path,raw)
        texture_rows=texture_bindings(intake,document,artifacts,assets)
        row={'model':model,'source_archive_path':intake['source_path'],'source_project_copy':source_path,
             'source_sha256':digest(raw),'source_animation_count':len(document.get('animations',[])),
             'source_keyframe_count':sum(len(a.get('keyframes',[])) for c in document.get('animations',[]) for a in c.get('animators',{}).values()),
             'textures':texture_rows,'test5_item_pieces':deepcopy(intake['test5_item_pieces']),
             'source_input_diagnostics':deepcopy(intake['diagnostics']),
             'runtime_entity_ready':False,'geyser_registration_created':False}
        counts['source_projects']+=1;counts['original_embedded_texture_entries']+=len(texture_rows)
        counts['original_animation_clips']+=row['source_animation_count'];counts['original_keyframes']+=row['source_keyframe_count']
        counts['same_group_test5_texture_candidates']+=sum(t['test5_png_candidate'] is not None for t in texture_rows)
        try:
            rig=geometry(document,model)
        except (Pending,ValueError,KeyError,TypeError) as exc:
            row.update(status='PENDING_SKELETAL_GEOMETRY_ADAPTER',reason=str(exc),geometry=None,animations=[])
            counts['pending_geometry_projects']+=1
            counts['pending_animation_clips']+=row['source_animation_count'];counts['pending_keyframes']+=row['source_keyframe_count']
        else:
            rig['numeric_audit']=audit_geometry(document,rig)
            path=f'resource_pack/models/entity/ia_port/modelengine/{model}.geo.json'
            artifacts.write(path,encode(rig['document']))
            row.update(status='NATIVE_RIG_AND_CLIP_DATA_ONLY_RUNTIME_BINDINGS_PENDING',geometry={k:deepcopy(v) for k,v in rig.items() if k not in {'document','native_bone_names'}},
                       geometry_path=path,geometry_sha256=digest(encode(rig['document'])))
            counts['converted_skeletal_projects']+=1;counts['converted_source_bones']+=len(rig['bones'])
            counts['native_geometry_parts']+=len(rig['parts']);counts['native_part_cubes']+=sum(p['cubes'] for p in rig['parts'])
            counts['source_face_declarations_in_native_parts']+=sum(p['faces'] for p in rig['parts'])
            counts['authored_export_false_elements_not_drawn']+=sum(r['reason']=='authored_export_false' for r in rig['excluded_declarations'])
            counts['unassigned_texture_faces_not_drawn']+=sum(r['reason']=='no_source_texture_assignment' for r in rig['excluded_declarations'])
            for part in rig['parts']:
                if part['geometry'] in all_geometry_ids:raise ValueError('Global geometry identifier collision')
                all_geometry_ids.add(part['geometry'])
            clips=[];native={}
            for clip in document.get('animations',[]):
                try:converted=animation(document,model,clip,rig['native_bone_names'])
                except Pending as exc:
                    n=sum(len(a.get('keyframes',[])) for a in clip.get('animators',{}).values())
                    clips.append({'source_uuid':clip['uuid'],'source_name':clip.get('name'),'source_sha256':digest(encode(clip)),
                                  'status':'PENDING_WHOLE_CLIP','reason':str(exc),'source_keyframes':n,'native_animation_emitted':False})
                    counts['pending_animation_clips']+=1;counts['pending_keyframes']+=n;statuses[str(exc)]+=1
                else:
                    converted['numeric_audit']=audit_animation(clip,converted,rig['native_bone_names'])
                    identifier=converted['identifier']
                    if identifier in all_animation_ids:raise ValueError('Global animation identifier collision')
                    all_animation_ids.add(identifier);native[identifier]=converted['document']
                    clips.append({k:deepcopy(v) for k,v in converted.items() if k!='document'}|{'status':'NATIVE_CLIP_DECLARATION_NOT_RUNTIME_ACCEPTANCE','native_sha256':digest(encode(converted['document']))})
                    counts['converted_animation_clips']+=1;counts['converted_keyframes']+=converted['keyframes']
                    counts['native_transform_tracks']+=len(converted['tracks'])
            row['animations']=clips
            if native:
                path=f'resource_pack/animations/ia_port/modelengine/{model}.animation.json'
                body=encode({'format_version':ANIMATION_FORMAT,'animations':native});artifacts.write(path,body)
                row.update(animations_path=path,animations_sha256=digest(body))
        ledger_models.append(row)
    if before!={p:digest(b) for p,b in assets.items()}:raise ValueError('TEST5 assets changed during skeletal stage')
    if counts['converted_animation_clips']+counts['pending_animation_clips']!=counts['original_animation_clips'] or counts['converted_keyframes']+counts['pending_keyframes']!=counts['original_keyframes']:
        raise ValueError('Animation coverage is not an exact partition')
    counts['unique_original_png_bodies_retained']=sum(p.startswith('source_assets/modelengine/png/') for p in artifacts.files)
    gate={'full_conversion_complete':False,'mcpack_created':False,'native_client_tested':False,'runtime_entity_ready':False,
          'new_registered_items_or_entities':0,'server_modified':False,'source_assets_modified':False,
          'scripts_executed':False,'source_rgba_repainted_or_resized':False,'prior_equipment_candidates_unchanged':938,
          'prior_pending_regular_contexts_unchanged':1270,'prior_pending_special_occurrences_unchanged':23,
          'remaining':['Source-to-TEST5 geometry/UV/material and source bone-to-Java piece correspondence',
            'Held item versus entity runtime state, full per-bone color/visibility/head/transform and trigger routing',
            'Pending whole clips, runtime overrides/blending/phases and live culling bounds',
            'Full native entity/controller/texture bindings and compiled Geyser registration',
            'Other item GUI/equipment/special/font/audio adapters and native client acceptance']}
    ledger={'schema':1,'result':STAGE,'java_source':read_profile()['source'],'blueprint_source':prior['blueprint_source'],
            'blueprint_intake_sha256':SOURCE_INDEX_SHA256,'reference_sha256':REFERENCE_SHA256,
            'summary':dict(sorted(counts.items())),'pending_clip_reason_counts':dict(sorted(statuses.items())),
            'release_gate':gate,'models':ledger_models}
    artifacts.write('INTERNAL-MODELENGINE-STAGE-NOT-A-PACK.txt',
        b'Native skeletal geometry and eligible clip declarations only. Original blueprint/PNG bodies retained. No manifest, entity renderer, live transform/color bridge or compiled registrations. Do not install or rename to .mcpack. TEST5 remains the visual baseline; source correspondence and pending whole clips must be resolved.\n')
    ledger['artifacts_excluding_this_ledger']=deepcopy(artifacts.files)
    artifacts.write('modelengine-stage.json',encode(ledger))
    report={k:deepcopy(ledger[k]) for k in ('schema','result','java_source','blueprint_source','blueprint_intake_sha256','reference_sha256','summary','pending_clip_reason_counts','release_gate')}
    report['limits']=['This converts actual source rig/UV/keyframe data, but does not replace the existing TEST5 item geometry or increase accepted item coverage.',
        'UUID-derived names preserve hierarchy without sanitized-name collisions. They need runtime UUID/name registration; no guessed name-based retargeting.',
        'Every embedded original texture is copied byte-identically, including unused/differing artwork. TEST5 texture matches are candidates only, not substitutions.',
        'Per-face UV axes/rotation, signed extents, multi-axis rotations, inflate and logical UV dimensions are retained. Material/shader/utility-bone/editor-visibility semantics are still external.',
        'All-or-nothing clip refusal preserves full originals. No orphan/duplicate key removal, curve baking, frame-rate reduction, automatic effect execution or four-decimal timestamp rounding.',
        'Native interpolation endpoints, float32 rounding, source runtime blend rules and renderer/culling behavior are not verified by source-file/CPU tests.',
        'Bounds enclose source bind and individual numeric clip control envelopes, not arbitrary concurrent/manual runtime transformations.',
        'No compiled Geyser registration, live server installation or full .mcpack is included.']
    return report,ledger


def compact_index(ledger):
    result={k:deepcopy(v) for k,v in ledger.items() if k not in {'models','artifacts_excluding_this_ledger'}}
    result['models']=[]
    for row in ledger['models']:
        row=deepcopy(row)
        if row.get('geometry'):
            row['geometry'].pop('face_witnesses',None)
        for clip in row['animations']:
            if 'tracks' in clip:
                clip['track_index']=[{'bone_uuid':t['bone_uuid'],'native_bone':t['native_bone'],'channel':t['channel'],
                    'key_count':len(t['keys']),'witness_sha256':digest(encode(t['keys']))} for t in clip.pop('tracks')]
        result['models'].append(row)
    return result


def paths_for(output):
    output=Path(output)
    if not output.name.endswith('.modelengine-stage.tar.gz'):
        raise ValueError('Internal output must end .modelengine-stage.tar.gz, never .mcpack/.zip')
    base=output.name[:-7]
    return {'archive':output,'report':output.with_name(base+'.report.json'),'index':output.with_name(base+'.index.json.gz')}


def build_stage(output,java_input=None,blueprints=None):
    paths=paths_for(output)
    if any(p.exists() or p.is_symlink() for p in paths.values()):raise ValueError('Output or sidecar exists; never overwrite')
    references();prior=source_index();pin=source.source_profile()['source']
    archive=Path(blueprints) if blueprints is not None else ROOT/pin['filename']
    projects,identity=source.read_archive(archive,pin)
    original=Path(java_input) if java_input is not None else geo.java.INPUT
    if original.is_symlink() or not original.is_file() or original.stat().st_size>tx.MAX_ZIP:raise ValueError('Expected bounded regular Java input')
    before=tx.sha_file(original)
    if before['sha256']!=(read_profile()['source']['sha256'] if java_input is not None else geo.java.INPUT_SHA256):
        raise ValueError('Only exact TEST5 or retained v2 reconstruction accepted')
    paths['archive'].parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.modelengine-stage-',dir=paths['archive'].parent) as temp:
        temp=Path(temp);input_path=original
        if java_input is None:
            input_path=temp/'source'/read_profile()['source']['filename'];geo.armor.build_pack(input_path,'26.3')
        if tx.sha_file(input_path)['sha256']!=read_profile()['source']['sha256']:raise ValueError('TEST5 reconstruction identity differs')
        artifacts=tx.Artifacts(temp/'artifacts')
        report,ledger=compile_stage(projects,tx.read_pack(input_path),identity,artifacts)
        if tx.sha_file(original)!=before or tx.sha_file(archive)['sha256']!=pin['sha256']:raise ValueError('Source changed during native rig stage')
        staged={k:temp/p.name for k,p in paths.items()};tx.pack_artifacts(artifacts,staged['archive'])
        raw=gzip.compress(encode(compact_index(ledger)),mtime=0);staged['index'].write_bytes(raw)
        report['internal_archive']={'file':paths['archive'].name,**tx.sha_file(staged['archive']),'kind':'skeletal_geometry_clip_stage_not_installable'}
        report['model_index']={'file':paths['index'].name,'bytes':len(raw),'sha256':digest(raw)}
        staged['report'].write_bytes(encode(report));published=[]
        try:
            for key,path in paths.items():tx.publish_new(staged[key],path);published.append(path)
        except BaseException:
            for path in published:path.unlink(missing_ok=True)
            raise
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path);parser.add_argument('--blueprints',type=Path);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(argv)
    try:
        report=build_stage(args.output,args.input,args.blueprints)
        print(encode({k:report[k] for k in ('result','summary','pending_clip_reason_counts','release_gate')}).decode(),end='')
        return 2
    except (OSError,ValueError,TypeError,KeyError,IndexError,OverflowError,RecursionError,zipfile.BadZipFile) as exc:
        print('ModelEngine skeletal stage refused: '+str(exc),file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
