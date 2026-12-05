#!/usr/bin/env python3
"""Generated-icon and adult-player equipment integration on the pinned linker.

Internal stage only: original flat icons + extruded held meshes, source-sized
worn armor rigs/atlas tiles, and BOUNDED Geyser API registration source for the
new icon candidates. No installable pack, compiled/loaded extension, arbitrary
held-item color bridge, native visual acceptance or live server changes.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import gzip
import math
from pathlib import Path
import re
import sys
import tempfile
import zipfile

import bedrock_generated as gen
from bedrock_target import digest, encode
from recover_client_1_21_11 import load, location, resource

link, tx, geo = gen.link, gen.tx, gen.geo
STAGE = "GENERATED_ICON_PLAYER_ARMOR_API_SOURCE_STAGE_FULL_PORT_BLOCKED"
REFERENCES_SHA256 = "94bcfe4b4f8ce3cb72bfde1af657f7e67ffecfa1f335b3e4f80b983398223bf3"
PRIOR_INDEX = tx.target.ROOT / "reports/bedrock-attachable-index.json.gz"
PRIOR_INDEX_SHA256 = "ae112c73465a9fe1022e4898da5eecbbdc130b3f32dd795e81b532a31bea01b2"
SLOTS = {"helmet": (0, 1, "helmet_layer_visible", ("head", "hat")),
         "chestplate": (1, 1, "chest_layer_visible", ("body", "rightArm", "leftArm")),
         "leggings": (2, 2, "leg_layer_visible", ("body", "rightLeg", "leftLeg")),
         "boots": (3, 1, "boot_layer_visible", ("rightLeg", "leftLeg"))}
ARMOR_GLINT = "textures/misc/enchanted_actor_glint"


def references(directory=tx.target.PROFILE):
    raw = (Path(directory) / 'equipment-references.json').read_bytes()
    if digest(raw) != REFERENCES_SHA256:
        raise ValueError('Equipment reference identity changed')
    result = load(raw)
    runtime = geo.java.load_reference()['runtime']; _, bake = geo.bake.load_bake_reference()
    for row in result['files']:
        if row.get('existing_body_reused'):
            body = (bake if 'bake-sources' in row['existing_body_reused'] else runtime)[row['path']]
            if digest(body) != row['sha256'] or geo.java.git_blob(body) != row['git_blob'] or len(body) != row['bytes']:
                raise ValueError('Existing equipment reference body differs')
    if result['dependencies']['armor_review_sha256'] != geo.armor.REVIEW_SHA256:
        raise ValueError('Armor scope/source review changed')
    if result['armor_facts']['custom_dyeable_attachable_format'] != gen.DYEABLE_ATTACHABLE_FORMAT:
        raise ValueError('Custom dyeable attachable format differs from review')
    return result


def prior_index(path=PRIOR_INDEX):
    raw = Path(path).read_bytes()
    if digest(raw) != PRIOR_INDEX_SHA256:
        raise ValueError('Prior attachable coverage identity changed')
    result = load(gzip.decompress(raw))
    if result['source'] != tx.target.read_profile()['source'] or result['result'] != link.STAGE:
        raise ValueError('Prior attachable source/state differs')
    return result


def armor_geometry(slot):
    """Adult source dimensions, with native player bone names/anchor convention.

    Do not alias the target's vanilla armor meshes: their torso/leg inflation
    differs from Java 26.3. Bone inheritance/animation still needs native tests.
    """
    if slot not in SLOTS:
        raise ValueError('Unknown worn slot')
    inner = slot == 'leggings'; amount = .5 if inner else 1.0
    leg_amount = gen.F32(gen.F32(amount) + gen.F32(-.1))
    specifications = {
        'body': {'parent':'waist','pivot':[0,24,0], 'origin':[-4,12,-2], 'size':[8,12,4], 'uv':[16,16], 'inflate':amount},
        'head': {'parent':'body','pivot':[0,24,0], 'origin':[-4,24,-4], 'size':[8,8,8], 'uv':[0,0], 'inflate':amount},
        'hat': {'parent':'head','pivot':[0,24,0], 'origin':[-4,24,-4], 'size':[8,8,8], 'uv':[32,0], 'inflate':amount+.5},
        'rightArm': {'parent':'body','pivot':[-5,22,0], 'origin':[-8,12,-2], 'size':[4,12,4], 'uv':[40,16], 'inflate':amount},
        'leftArm': {'parent':'body','pivot':[5,22,0], 'origin':[4,12,-2], 'size':[4,12,4], 'uv':[40,16], 'inflate':amount, 'mirror':True},
        'rightLeg': {'parent':'body','pivot':[-1.9,12,0], 'origin':[-3.9,0,-2], 'size':[4,12,4], 'uv':[0,16], 'inflate':leg_amount},
        'leftLeg': {'parent':'body','pivot':[1.9,12,0], 'origin':[-.1,0,-2], 'size':[4,12,4], 'uv':[0,16], 'inflate':leg_amount, 'mirror':True},
    }
    bones = [{'name':'waist','pivot':[0,12,0]}]
    for name, spec in specifications.items():
        bone = {'name':name, 'pivot':spec['pivot'], 'parent':spec['parent']}
        if name in SLOTS[slot][3]:
            bone['cubes'] = [{k:deepcopy(v) for k,v in spec.items() if k not in {'parent','pivot'}}]
        bones.append(bone)
    return {'format_version':geo.FORMAT, 'minecraft:geometry':[{
        'description':{'identifier':'geometry.ia_worn_'+slot, 'texture_width':64, 'texture_height':32,
                       'visible_bounds_width':2.5, 'visible_bounds_height':2.5, 'visible_bounds_offset':[0,1,0]},
        'bones':bones}]}


def select_reserved_color(rgb, sets):
    if not isinstance(rgb, (list, tuple)) or len(rgb) != 3 or any(type(n) not in (int,float) or not math.isfinite(n) or not 0<=n<=1 for n in rgb):
        raise ValueError('Expected three normalized native color channels')
    quantized = [math.floor(gen.F32(gen.F32(n) * 255) + .5) for n in rgb]
    matches = [i+1 for i,row in enumerate(sets) if row['rgb'] == quantized]
    if len(matches) > 1:
        raise ValueError('Ambiguous reserved dye colors')
    return matches[0] if matches else 0


def armor_tiles(assets, artifacts, review):
    geo.armor.verify_original_evidence(assets, review)
    rows = []
    for armor in review['sets']:
        if armor['frame_count'] != 1 or armor['use_color'] is not False:
            raise ValueError('Unreviewed worn animation/tint contract')
        for layer, source in enumerate(review['original_atlases'], 1):
            image = tx.rgba_image(assets[source['path']]); x = armor['tile'] * 128
            rect = [x,0,x+128,64]; crop = image.crop(rect)
            path = f"resource_pack/textures/ia_port/worn/{armor['namespace']}_{layer}.png"
            copied = artifacts.png(path,crop)
            rows.append({'set':armor['namespace'], 'layer':layer, 'source_atlas':source['path'],
                         'source_atlas_sha256':source['sha256'],'source_rectangle':rect,
                         'source_rgba_sha256':digest(crop.tobytes()),'not_an_inventory_icon':True,
                         'texture':path.removeprefix('resource_pack/').removesuffix('.png'), **copied})
    return rows


def armor_documents(slot, sets, tiles, custom_item_ids=()):
    index, layer, visibility, _ = SLOTS[slot]
    var = f'variable.ia_worn_{index}'
    init = [f'{var} = 0.0;']
    pre = [f'{var}_{c} = math.floor(query.armor_color_slot({index}, {n}) * 255.0 + 0.5);' for n,c in enumerate('rgb')]
    select = '0.0'
    for i, armor in reversed(list(enumerate(sets, 1))):
        condition = ' && '.join(f'{var}_{c} == {channel}.0' for c,channel in zip('rgb', armor['rgb']))
        select = f'({condition}) ? {i}.0 : ({select})'
    pre.append(f'{var} = {select};')
    wearable = "query.owner_identifier == 'minecraft:player' && context.item_slot != 'main_hand' && context.item_slot != 'off_hand'"
    texture_map = {'default':f'textures/models/armor/leather_{layer}', 'enchanted':ARMOR_GLINT}
    for armor in sets:
        texture_map[armor['namespace']] = next(t['texture'] for t in tiles if t['set']==armor['namespace'] and t['layer']==layer)
    identifier = f'minecraft:leather_{slot}.player'
    desc = {'identifier':identifier, 'item':{f'minecraft:leather_{slot}':wearable, **{key:wearable for key in sorted(custom_item_ids)}},
            'materials':{'default':'armor_leather','enchanted':'armor_leather_enchanted','custom':'armor','custom_enchanted':'armor_enchanted'},
            'textures':texture_map, 'geometry':{'default':f'geometry.player.armor.{slot}', 'custom':'geometry.ia_worn_'+slot},
            'scripts':{'parent_setup':f'variable.{visibility} = 0.0;', 'initialize':init, 'pre_animation':pre, 'animate':['offset']},
            'animations':{'offset':f'animation.armor.{slot}.offset'}, 'render_controllers':['controller.render.ia_worn_'+slot]}
    native_material = 'variable.is_enchanted ? material.enchanted : material.default'
    custom_material = 'variable.is_enchanted ? material.custom_enchanted : material.custom'
    controller = {'geometry':f'{var} > 0.0 ? geometry.custom : geometry.default',
                  'arrays':{'textures':{f'array.ia_worn_{slot}':['texture.default']+['texture.'+r['namespace'] for r in sets]}},
                  'materials':[{'*':f'({var} > 0.0 && !variable.has_trim) ? ({custom_material}) : ({native_material})'}],
                  'textures':[f'variable.has_trim ? variable.trim_path : array.ia_worn_{slot}[{var}]','texture.enchanted']}
    return {'attachable':{'format_version':gen.DYEABLE_ATTACHABLE_FORMAT,'minecraft:attachable':{'description':desc}},
            'geometry':armor_geometry(slot),
            'controllers':{'format_version':'1.8.0','render_controllers':{'controller.render.ia_worn_'+slot:controller}}}


def registration_contract(context, assets, icon):
    """Only reviewed direct CMD range leaves. No guessed inherited predicates."""
    if len(context['occurrences']) != 1:
        raise ValueError('Multiple item occurrences need an explicit registration group')
    occurrence = context['occurrences'][0]
    match = re.fullmatch(r'/model/entries/(\d+)/model',occurrence['pointer'])
    if not match:
        raise ValueError('Registration source requires a direct CMD interval')
    graph = load(assets[occurrence['graph']])['model']; n = int(match[1])
    if (location(graph['type'])!='minecraft:range_dispatch' or location(graph['property'])!='minecraft:custom_model_data'
            or type(graph.get('index',0)) is not int or graph.get('index',0)!=0
            or type(graph.get('scale',1)) not in (int,float) or graph.get('scale',1)!=1):
        raise ValueError('Registration range property/index/scale unreviewed')
    if any(type(e['threshold']) not in (int,float) for e in graph['entries']):
        raise ValueError('Registration thresholds must be numeric, not boolean')
    thresholds = [gen.F32(e['threshold']) for e in graph['entries']]
    if any(not math.isfinite(v) for v in thresholds) or any(a>=b for a,b in zip(thresholds,thresholds[1:])) or n+1>=len(thresholds):
        raise ValueError('Registration needs ordered finite lower/upper bounds')
    node = graph['entries'][n]['model']
    if (node.get('type') not in ('model','minecraft:model') or digest(encode(node)) != occurrence['node_sha256']
            or node.get('model') != context['signature']['model'] or node.get('tints',[]) != context['signature']['tints']):
        raise ValueError('Registration does not identify the original leaf')
    m = re.fullmatch(r'assets/([^/]+)/items/(.+)\.json',occurrence['graph'])
    if not m:
        raise ValueError('Invalid Java item-definition path')
    carrier = m[1]+':'+m[2]
    return {'java_item':carrier,'java_item_model':carrier,'bedrock_identifier':context['native_identifier_candidate'],
            'icon':icon['key'],'lower_inclusive':thresholds[n],'upper_exclusive':thresholds[n+1],
            'cmd_float_index':0,'predicate_strategy':'AND','source_occurrence':deepcopy(occurrence),
            'dyeable_default_color':0xA06540 if carrier in {f'minecraft:leather_{s}' for s in SLOTS} else None,
            'components_not_overridden':True,'live_component_compatibility_verified':False,
            'dyed_gui_color_behavior_verified':False,
            'gui_component_color_acceptance_required':carrier in {f'minecraft:leather_{s}' for s in SLOTS},
            'registered_or_extension_loaded':False}


def registration_matches(contract, java_item, item_model, cmd_float):
    if type(cmd_float) not in (int,float):
        raise ValueError('CMD must be numeric, not boolean')
    try:
        if not math.isfinite(cmd_float):
            return False
        value = gen.F32(cmd_float)
    except OverflowError:
        return False  # no nonfinite float can belong to these finite intervals
    return (java_item==contract['java_item'] and item_model==contract['java_item_model']
            and value>=contract['lower_inclusive'] and value<contract['upper_exclusive'])


def registration_java(contracts):
    ids = [r['bedrock_identifier'] for r in contracts]
    if len(ids)!=len(set(ids)):
        raise ValueError('Duplicate Bedrock registration identifier')
    lines = [
        '// INTERNAL GENERATED SOURCE, not a compiled or installed Geyser extension.',
        '// Invoke only from GeyserDefineCustomItemsEvent after full-port acceptance.',
        '// Only the generated-icon subset is covered. Existing mappings/component contracts need integration.',
        'package org.itemsadder.port;', '',
        'import org.geysermc.geyser.api.event.lifecycle.GeyserDefineCustomItemsEvent;',
        'import org.geysermc.geyser.api.item.custom.v2.CustomItemDefinition;',
        'import org.geysermc.geyser.api.item.custom.v2.CustomItemBedrockOptions;',
        'import org.geysermc.geyser.api.item.custom.v2.CustomItemIcons;',
        'import org.geysermc.geyser.api.predicate.item.ItemRangeDispatchPredicate;',
        'import org.geysermc.geyser.api.util.Identifier;', '',
        'public final class GeneratedItems {',
        '    private GeneratedItems() {}',
        '    public static void register(GeyserDefineCustomItemsEvent event) {'
    ]
    for row in contracts:
        if (row['java_item']!=row['java_item_model'] or row['predicate_strategy']!='AND'
                or type(row['cmd_float_index']) is not int or row['cmd_float_index']!=0):
            raise ValueError('Unreviewed registration emitter contract')
        strings = [row[k] for k in ('java_item','bedrock_identifier','icon')]
        if any(not isinstance(s,str) or not re.fullmatch(r'[a-z0-9_.:/-]+',s) for s in strings):
            raise ValueError('Invalid registration literal')
        low, high = row['lower_inclusive'], row['upper_exclusive']
        if (any(type(v) not in (int,float) or not math.isfinite(v) for v in (low,high))
                or not low<high or any(gen.F32(v)!=v for v in (low,high))):
            raise ValueError('Invalid bounded registration interval; require exact finite float32')
        color = row['dyeable_default_color']
        expected = 0xA06540 if row['java_item'] in {f'minecraft:leather_{s}' for s in SLOTS} else None
        if color!=expected or (color is not None and type(color) is not int):
            raise ValueError('Unreviewed dyeable registration default')
    ends = {}
    for row in sorted(contracts,key=lambda r:(r['java_item'],r['lower_inclusive'])):
        strings = [row[k] for k in ('java_item','bedrock_identifier','icon')]
        low, high = row['lower_inclusive'], row['upper_exclusive']
        if low<ends.get(row['java_item'],-math.inf):
            raise ValueError('Overlapping registration intervals')
        ends[row['java_item']] = high
        color = 'null' if row['dyeable_default_color'] is None else '0xA06540'
        lines.append('        add(event, '+', '.join('"'+s+'"' for s in strings)+f', {float(low)!r}f, {float(high)!r}f, {color});')
    lines += ['    }', '',
              '    private static void add(GeyserDefineCustomItemsEvent event, String base, String id,',
              '                            String icon, float lower, float upper, Integer dyeDefault) {',
              '        var options = CustomItemBedrockOptions.builder()',
              '            .icons(CustomItemIcons.builder().defaultIcon(icon));',
              '        if (dyeDefault != null) options.dyeable(dyeDefault);',
              '        var definition = CustomItemDefinition.builder(Identifier.of(id), Identifier.of(base))',
              '            .predicate(ItemRangeDispatchPredicate.customModelData(0, lower))',
              '            .predicate(ItemRangeDispatchPredicate.customModelData(0, upper).negate())',
              '            .bedrockOptions(options).build();',
              '        event.register(Identifier.of(base), definition);',
              '    }', '}', '']
    return '\n'.join(lines).encode()


def compile_stage(assets, artifacts):
    equipment_refs = references(); prior = prior_index(); before = {p:digest(b) for p,b in sorted(assets.items())}
    prior_report, previous_ledger = link.compile_stage(assets,artifacts)
    if digest(gzip.compress(encode(link.compact_index(previous_ledger)),mtime=0)) != PRIOR_INDEX_SHA256:
        raise ValueError('Rebuilt prior candidate stage differs')
    preserved_prior = deepcopy(artifacts.files)
    source_contexts = {r['id']:r for r in link.source_contexts(assets)[0]}
    reference = geo.java.load_reference(); resolver = geo.bake.GeometryResolver(assets,reference['vanilla'])
    _, registries = geo.java.atlas_sets(assets,reference)
    ti = link.texture_index(); textures = {r['source_path']:r for r in ti['textures']}
    sprites = deepcopy(ti['sprites'])
    review = geo.armor.load_review()
    armor_models = {r['model']:r['material'].removeprefix('leather_') for r in review['icons'] if r['available']}
    updates, generated, pending, icons, contracts = [], [], [], {}, []
    for original in prior['contexts']:
        if 'PENDING_GENERATED_LAYER_EXTRUSION_AND_GUI_ADAPTER' not in original['reasons']:
            continue
        context = source_contexts[original['id']]; root = context['signature']['model']
        layers, missing = gen.resolve_layers(root,resolver,registries,assets,textures)
        if missing:
            pending.append({'context_id':context['id'],'model':root,'status':'PENDING_VANILLA_GENERATED_DELEGATION',
                            'missing_from_pack_not_missing_vanilla':[p for p in missing], 'layers':layers,
                            'original_geometry_pending_status_retained':True})
            continue
        if geo.effective_settings(root,resolver.documents)['gui_light']!='front':
            raise ValueError('Generated GUI lighting needs its own renderer')
        for layer in layers:
            binding = {'atlas':layer['atlas'],'source_png':layer['source_png']}
            if layer['sprite'] in sprites and sprites[layer['sprite']]!=binding:
                raise ValueError('Generated sprite differs from prior authored binding')
            sprites[layer['sprite']] = binding
        converted = gen.convert_generated(root,layers,assets,textures)
        display = link.resolve_display(root,resolver.documents)
        docs, tint_plans = gen.make_candidate(context,converted,display,textures,sprites,root in armor_models)
        icon = gen.direct_icon(converted,display,context['signature']['tints'],textures)
        icon['key'] = 'ia_port.icon_'+context['id']; icons[icon['key']] = {'textures':icon['texture']}
        result = {**deepcopy(original), 'status':'EXPERIMENTAL_GENERATED_ICON_ATTACHABLE_NOT_REGISTERED','reasons':[],
                  'display':display,'icon':icon,'effective_render_tints':tint_plans,'files':{},
                  'source_generated_model_sha256':digest(assets[resource(root,'models','.json')]),
                  'source_faces':len(converted['quads']),'side_faces':converted['side_face_count'],
                  'worn_slot':armor_models.get(root)}
        for key,path in {'attachable':f"resource_pack/attachables/ia_port/{context['id']}.json",
                         'geometry':f"resource_pack/models/entity/ia_port/{context['id']}.geo.json",
                         'controllers':f"resource_pack/render_controllers/ia_port/{context['id']}.json",
                         'animations':f"resource_pack/animations/ia_port/{context['id']}.animation.json"}.items():
            result['files'][key] = {'path':path,**artifacts.write(path,encode(docs[key]))}
        for path in docs['attachable']['minecraft:attachable']['description']['textures'].values():
            if path!=link.GLINT_TEXTURE and 'resource_pack/'+path+'.png' not in artifacts.files:
                raise ValueError('Generated candidate has an unresolved PNG')
        for c in link.SLOT_CONDITIONS:
            link.audit_pose(display[c],docs['animations']['animations'][f"animation.ia_link_{context['id']}.{c}"]['bones'])
        contracts.append(registration_contract(result,assets,icon))
        generated.append({'context_id':context['id'],'model':root, 'layers':converted['layers'],'quads':converted['quads'],
                          'native_geometry_sha256':digest(encode(docs['geometry'])),
                          'arbitrary_authored_signed_sizes_not_modified':True})
        updates.append(result)
    artifacts.write('resource_pack/textures/item_texture.json',encode({'resource_pack_name':'ItemsAdder native port candidates',
                    'texture_name':'atlas.items','texture_data':icons}))
    tiles = armor_tiles(assets,artifacts,review)
    worn = []
    for slot in SLOTS:
        custom_ids = [r['native_identifier_candidate'] for r in updates if r['worn_slot']==slot]
        docs = armor_documents(slot,review['sets'],tiles,custom_ids)
        for texture in docs['attachable']['minecraft:attachable']['description']['textures'].values():
            if texture not in equipment_refs['engine_texture_allowlist'] and 'resource_pack/'+texture+'.png' not in artifacts.files:
                raise ValueError('Worn candidate has an unresolved or unpinned texture')
        row = {'slot':slot,'adult_player_only':True,'source_set_colors':[{'set':r['namespace'],'rgb':r['rgb'],'cmd_independent':True} for r in review['sets']],
               'vanilla_item':f'minecraft:leather_{slot}', 'custom_icon_item_ids':custom_ids,'files':{},
               'native_rig_slot_trim_material_tested':False,'ordinary_leather_reserved_dye_behavior_matches_source_intent':True}
        for key,path in {'attachable':f'resource_pack/attachables/leather_{slot}.player.json',
                         'geometry':f'resource_pack/models/entity/ia_port/worn_{slot}.geo.json',
                         'controllers':f'resource_pack/render_controllers/ia_port/worn_{slot}.json'}.items():
            row['files'][key] = {'path':path,**artifacts.write(path,encode(docs[key]))}
        worn.append(row)
    java_path = 'geyser_registration_sources/org/itemsadder/port/GeneratedItems.java'
    artifacts.write(java_path,registration_java(contracts))
    artifacts.write('geyser_registration_sources/NOT-INSTALLABLE.txt',b'Bounded API registration source for generated-icon subset only. Not a compiled or installed extension and not a Geyser JSON mappings file. Native pack and remaining definitions/states/components must be integrated and validated before installation. No server changes authorized.\n')
    if any(artifacts.read(p) is None or artifacts.files[p]!=info for p,info in preserved_prior.items()):
        raise ValueError('Prior stage resource changed')
    if before!={p:digest(b) for p,b in sorted(assets.items())}:
        raise ValueError('Source changed during equipment compilation')
    summary = {'prior_attachable_candidates':prior['summary']['experimental_attachable_candidates'],
               'new_generated_attachable_and_original_icon_candidates':len(updates),
               'combined_regular_attachable_candidates':prior['summary']['experimental_attachable_candidates']+len(updates),
               'generated_layers':sum(len(r['layers']) for r in generated),
               'generated_surface_faces':sum(2*len(r['layers']) for r in generated),
               'generated_pixel_edge_faces':sum(r['side_faces'] for r in updates),
               'generated_total_faces_retained':sum(r['source_faces'] for r in updates),
               'combined_authored_and_generated_source_faces':prior['summary']['source_faces_retained_after_material_split']+sum(r['source_faces'] for r in updates),
               'new_generated_part_controllers':sum(len(r['layers']) for r in generated),
               'new_generated_pose_animations':len(updates)*len(link.SLOT_CONDITIONS),
               'source_zero_alpha_layer_draws_disabled_with_tint_intent_retained':sum(bool(p['draw_disabled']) for r in updates for p in r['effective_render_tints']),
               'prior_2656_original_pngs_retained_byte_identically':len(textures),
               'prior_artifact_files_retained_byte_identically':len(preserved_prior),
               'worn_atlas_tiles_cropped_losslessly':len(tiles),'worn_player_slot_rigs':len(worn),
               'worn_set_slot_routes':len(worn)*len(review['sets']), 'bounded_geyser_api_source_registrations':len(contracts),
               'dyeable_registration_gui_color_acceptance_pending':sum(c['gui_component_color_acceptance_required'] for c in contracts),
               'pending_regular_contexts':prior['summary']['pending_regular_contexts']-len(updates),
               'pending_generated_vanilla_contexts':len(pending),'special_occurrences_pending':len(prior['special_occurrences']),
               'missing_armor_inventory_originals_not_invented':sum(not r['available'] for r in review['icons'])}
    gate = {'full_conversion_complete':False,'mcpack_created':False,'geyser_mapping_ready':False,'geyser_extension_compiled_or_loaded':False,
            'native_client_tested':False,'runtime_arbitrary_held_tint_bridge_implemented':False,'all_wearer_types_supported':False,
            'native_material_trim_pose_parity_verified':False,'native_dyeable_gui_color_parity_verified':False,
            'server_modified':False,'java_source_modified':False,
            'remaining':[f"{summary['pending_regular_contexts']} regular contexts and special models require additional adapters/routing",
                         'full Geyser CMD/state/fallback registration and runtime component reconciliation',
                         'compile/integrate registration extension; installed snapshot compatibility',
                         'native import, hand/worn switching, slim-player/trim/dye/material/camera/pose tests',
                         'dyeable item UI must retain untinted source icon while transmitting dye to worn armor; default-icon fallback is not color-parity proof',
                         'non-player equipment carriers, generated vanilla delegation and authored GUI rendering',
                         'resource-global animation phase/mips, font/UI/audio/effects and client performance']}
    ledger = {'schema':1,'result':STAGE,'source':tx.target.read_profile()['source'],'reference_sha256':REFERENCES_SHA256,
              'prior_index_sha256':PRIOR_INDEX_SHA256,'summary':summary,'release_gate':gate,
              'source_payload_sha256':before,'prior_artifacts_retained':preserved_prior,'context_updates':updates,
              'generated_models':generated,'pending_generated_contexts':pending,'worn_tiles':tiles,'worn_slots':worn,
              'registration_contracts':contracts,'registration_java_source':java_path,
              'engine_dependencies':{'materials':['armor','armor_enchanted','armor_leather','armor_leather_enchanted'],
                                     'textures':[ARMOR_GLINT,'textures/models/armor/leather_1','textures/models/armor/leather_2'],
                                     'geometries':[f'geometry.player.armor.{s}' for s in SLOTS],
                                     'animations':[f'animation.armor.{s}.offset' for s in SLOTS],
                                     'trim':'variable.trim_path kept as engine-controlled native trim branch, not a guessed PNG'}}
    artifacts.write('INTERNAL-EQUIPMENT-STAGE-NOT-A-PACK.txt',b'Internal integration stage. stage.json is the retained prior attachable ledger; equipment-stage.json is the combined artifact ledger. No manifest, compiled extension, deployment or full visual acceptance. Do not rename to .mcpack.\n')
    ledger['artifacts_excluding_this_ledger'] = deepcopy(artifacts.files)
    artifacts.write('equipment-stage.json',encode(ledger))
    report = {k:deepcopy(ledger[k]) for k in ('schema','result','source','reference_sha256','prior_index_sha256','summary','release_gate')}
    report.update(artifact_files=len(artifacts.files),artifact_uncompressed_bytes=artifacts.total,
                  limits=['Static/source/CPU checks are not Bedrock rendering or Geyser registration acceptance.',
                          'Only 15 static original generated icons are newly linked; authored 3D models are not flattened to bitmap icons.',
                          'Transparent layer draws are disabled only after proving every sheet pixel alpha zero; their original geometry/artwork/tint intent remains recorded.',
                          'Player armor uses source dimensions and original worn-atlas tile pixels; native bone/material/dye/trim behavior still requires client tests.',
                          'Four reserved colors also affect ordinary leather, as in the retained Java bridge. Eight absent icons are not generated from worn sheets.',
                          'Geyser dyeable definitions fall back to the default icon when no dyed icon is supplied; unchanged PNG bytes do not prove native UI is untinted. No grayscale/repainted replacement is invented.',
                          'GeneratedItems.java is bounded API source, not a compiled extension, complete mapping, live registration or installation.'])
    return report,ledger


def compact_index(ledger):
    return {k:deepcopy(ledger[k]) for k in ('schema','result','source','reference_sha256','prior_index_sha256','summary','release_gate',
                                          'context_updates','pending_generated_contexts','worn_tiles','worn_slots','registration_contracts','engine_dependencies')}


def paths_for(output):
    output = Path(output)
    if not output.name.endswith('.equipment-stage.tar.gz'):
        raise ValueError('Internal equipment output must end .equipment-stage.tar.gz, never .mcpack/.zip')
    base = output.name[:-7]
    return {'archive':output,'report':output.with_name(base+'.report.json'),'index':output.with_name(base+'.index.json.gz')}


def build_stage(output, source=None):
    paths = paths_for(output)
    if any(p.exists() or p.is_symlink() for p in paths.values()):
        raise ValueError('Output or sidecar exists; never overwrite')
    profile = tx.target.read_profile(); original = Path(source) if source is not None else geo.java.INPUT
    if not original.is_file() or original.is_symlink() or original.stat().st_size>tx.MAX_ZIP:
        raise ValueError('Expected bounded regular source')
    identity = tx.sha_file(original)
    if identity['sha256']!=(profile['source']['sha256'] if source is not None else geo.java.INPUT_SHA256):
        raise ValueError('Only exact TEST5 or retained v2 offline reconstruction accepted')
    references(); prior_index()
    paths['archive'].parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.bedrock-equipment-',dir=paths['archive'].parent) as temp:
        temp = Path(temp); input_path = original
        if source is None:
            input_path = temp/'source'/profile['source']['filename']; geo.armor.build_pack(input_path,'26.3')
        if tx.sha_file(input_path)['sha256']!=profile['source']['sha256'] or input_path.stat().st_size!=profile['source']['bytes']:
            raise ValueError('Reconstructed TEST5 identity differs')
        artifacts = tx.Artifacts(temp/'artifacts')
        report, ledger = compile_stage(tx.read_pack(input_path),artifacts)
        if tx.sha_file(original)!=identity or tx.sha_file(input_path)['sha256']!=profile['source']['sha256']:
            raise ValueError('Source changed during equipment build')
        staged = {k:temp/p.name for k,p in paths.items()}; tx.pack_artifacts(artifacts,staged['archive'])
        raw = gzip.compress(encode(compact_index(ledger)),mtime=0); staged['index'].write_bytes(raw)
        report['internal_archive'] = {'file':paths['archive'].name,**tx.sha_file(staged['archive']),'kind':'internal_equipment_stage_not_installable'}
        report['equipment_index'] = {'file':paths['index'].name,'bytes':len(raw),'sha256':digest(raw)}
        staged['report'].write_bytes(encode(report))
        published = []
        try:
            for key,path in paths.items():
                tx.publish_new(staged[key],path); published.append(path)
        except BaseException:
            for path in published: path.unlink(missing_ok=True)
            raise
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--input',type=Path); parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args(argv)
    try:
        report = build_stage(args.output,args.input)
        print(encode({k:report[k] for k in ('result','summary','release_gate')}).decode(),end=''); return 2
    except (OSError,ValueError,TypeError,KeyError,IndexError,OverflowError,RecursionError,zipfile.BadZipFile) as exc:
        print('Bedrock equipment stage refused/incomplete: '+str(exc),file=sys.stderr); return 1


if __name__=='__main__':
    raise SystemExit(main())
