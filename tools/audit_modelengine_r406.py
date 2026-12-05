#!/usr/bin/env python3
"""Read the owner's exact R4.0.6 JAR as data, including generic API types.

No plugin class loading, invocation, Java subprocess, extraction, networking,
installation or renderer/queue mutation. This is not a producer or full pack.
The commercial JAR and implementation bytecode are never copied into reports.
"""
from __future__ import annotations

import argparse
import io
from pathlib import Path
import struct
import sys
import zipfile
import zlib

import audit_bedrock_blueprints as bp
import audit_bedrock_runtime_jars as probe
from bedrock_target import PROFILE, digest, encode

REFERENCE_SHA256 = 'fc03402f7c2a98ecd06859d435ef21bbd6f2c71787936b173dd03a9d5f49912a'
MAX_SIGNATURE = 16384
RESULT = 'OWNER_SUPPLIED_R406_BINARY_API_SURFACE_VERIFIED_NOT_RUNTIME_OR_FULL_PACK'


def references(directory=PROFILE):
    raw = (Path(directory)/'modelengine-r406-binary-reference.json').read_bytes()
    if digest(raw) != REFERENCE_SHA256: raise ValueError('R4.0.6 binary reference identity differs')
    ref = bp.strict_json(raw)
    if ref['source']['version'] != 'R4.0.6' or not ref['limits']['binary_is_owner_supplied_not_authenticated_by_inspector']:
        raise ValueError('Unexpected exact-binary policy')
    return ref


def public_surface(body):
    """Return public header facts plus Signature attributes, never Code.

    The original bounded parser checks classfile tables/size/typed symbols.
    Signature strings remain data, not expressions or a JVM verifier. All
    unused modified-UTF8 constants stay raw and are never emitted.
    """
    record = probe.class_record(body)
    r = probe.Reader(body); r.take(8); count = r.u2(); cp = [None]*count; i = 1
    while i < count:
        tag = r.u1()
        if tag == 1: cp[i] = (tag, r.take(r.u2()))
        elif tag in (7, 8, 16, 19, 20): r.take(2)
        elif tag in (3, 4, 9, 10, 11, 12, 17, 18): r.take(4)
        elif tag in (5, 6): r.take(8); i += 1
        elif tag == 15: r.take(3)
        else: raise ValueError('Unreviewed classfile tag')
        i += 1
    def text(index):
        if not 0 < index < count or cp[index] is None or cp[index][0] != 1:
            raise ValueError('Invalid generic-signature UTF8 reference')
        raw = cp[index][1]
        if len(raw) > MAX_SIGNATURE: raise ValueError('Generic-signature text budget exceeded')
        try: value = raw.decode('ascii')
        except UnicodeDecodeError as error: raise ValueError('Non-ASCII selected API signature requires review') from error
        if not value or any(ord(c) < 32 or ord(c) == 127 for c in value): raise ValueError('Invalid selected API signature text')
        return value
    def attributes():
        signature = None
        for _ in range(r.u2()):
            name = text(r.u2()); data = r.take(r.u4())
            if name == 'Signature':
                if signature is not None or len(data) != 2: raise ValueError('Duplicate or invalid Signature attribute')
                signature = text(struct.unpack('>H', data)[0])
        return signature
    r.take(6); r.take(r.u2()*2)
    for kind in ('fields', 'methods'):
        size = r.u2()
        if size != len(record[kind]): raise ValueError('Inconsistent class member tables')
        public = []
        for row in record[kind]:
            r.take(6); signature = attributes()
            if row['public']: public.append({**row, 'generic_signature': signature})
        record[kind] = public
    record['generic_signature'] = attributes()
    if r.pos != len(body): raise ValueError('Trailing generic-signature classfile bytes')
    return record


def inspect(path):
    ref = references(); path = Path(path); body = probe.bounded_jar(path); source = ref['source']
    if len(body) != source['bytes'] or digest(body) != source['sha256']:
        raise ValueError('Different/unreviewed JAR; this audit is pinned to the owner-supplied R4.0.6 file')
    wanted = {name+'.class': name for name in ref['public_api_surface']}
    surfaces = {}; names = set(); total = 0; contents = {}; nms = set(); classes = 0; nested = 0
    with zipfile.ZipFile(io.BytesIO(body)) as jar:
        for info in jar.infolist():
            probe.safe_member(info)
            if info.filename in names: raise ValueError('Duplicate JAR path')
            names.add(info.filename); total += info.file_size
            if len(names) > probe.MAX_ENTRIES or total > probe.MAX_UNPACKED: raise ValueError('JAR archive budget exceeded')
            if info.is_dir(): continue
            classes += info.filename.endswith('.class'); nested += info.filename.lower().endswith('.jar')
            parts = info.filename.split('/')
            if len(parts) > 4 and parts[:3] == ['com', 'ticxo', 'modelengine'] and parts[3].startswith('v1_'):
                nms.add(parts[3])
            if info.filename not in wanted and info.filename not in {'plugin.yml', 'paper-plugin.yml'}: continue
            limit = probe.MAX_CLASS if info.filename in wanted else probe.MAX_METADATA
            if info.file_size > limit: raise ValueError('Selected JAR member exceeds budget')
            with jar.open(info) as stream: raw = stream.read(limit+1)
            if len(raw) != info.file_size: raise ValueError('Selected member size differs')
            if info.filename in wanted:
                row = public_surface(raw); name = wanted[info.filename]
                if row['name'] != name or not row['public']: raise ValueError('Selected public class identity differs')
                surfaces[name] = row
            else: contents[info.filename] = probe.plugin_metadata(raw)
    if digest(probe.bounded_jar(path)) != source['sha256']: raise ValueError('JAR changed during binary inspection')
    identities = {(m['name'], m['version'], m['main']) for m in contents.values()}
    expected = source['plugin_metadata']
    if identities != {(expected['name'], expected['version'], expected['main'])}:
        raise ValueError('Owner JAR metadata identity differs')
    if surfaces != ref['public_api_surface']: raise ValueError('Observed public/generic API surface differs from exact binary reference')
    absent = {name: name+'.class' not in names for name in ref['absent_modern_api_types']}
    if not all(absent.values()): raise ValueError('Unexpected modern API type in exact legacy-bone binary')
    kinds = {name: 'interface' if row['interface'] else 'class' for name,row in surfaces.items()}
    return {'schema': 1, 'result': RESULT, 'reference_sha256': REFERENCE_SHA256,
        'source': source, 'input': {'filename': path.name, 'bytes': len(body), 'sha256': digest(body)},
        'plugin_metadata': contents, 'public_api_surface': surfaces,
        'summary': {'jar_members': len(names), 'uncompressed_bytes_declared': total, 'class_entries': classes,
            'selected_public_types': len(surfaces), 'selected_interfaces': sum(k == 'interface' for k in kinds.values()),
            'selected_classes': sum(k == 'class' for k in kinds.values()),
            'selected_public_methods': sum(len(row['methods']) for row in surfaces.values()),
            'generic_method_signatures': sum(m['generic_signature'] is not None for row in surfaces.values() for m in row['methods']),
            'selected_classfile_java_releases': sorted({row['java_release'] for row in surfaces.values()}),
            'nested_jars_not_opened': nested},
        'absent_modern_api_types': absent, 'observed_nms_package_names_not_a_support_matrix': sorted(nms),
        'observed_contract_facts': ref['observed_contract_facts'],
        'limits': ref['limits'], 'release_gate': {
            'selected_supplied_file_api_surface_verified': True,
            'supplied_file_proven_currently_installed': False, 'signature_authenticity_verified': False,
            'r406_adapter_compilation_proven': False, 'modelengine_producer_complete': False,
            'geyser_binary_supplied_or_inspected': False,
            'geyser_transport_complete': False, 'plugin_classes_loaded_or_jars_executed': False,
            'native_client_tested': False, 'server_modified': False, 'main_branch_modified': False,
            'premium_binary_or_implementation_vendored_in_working_branch': False,
            'full_conversion_complete': False, 'mcpack_created': False, 'new_item_coverage': 0,
            'registered_item_or_entity_instances': 0}}


def audit(path, output):
    output = Path(output)
    if not output.name.endswith('.r406-binary-audit.json'): raise ValueError('Use .r406-binary-audit.json, never .mcpack/.jar')
    if output.exists() or output.is_symlink(): raise ValueError('Output exists; never overwrite')
    report = inspect(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('xb') as stream: stream.write(encode(report))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--modelengine', type=Path, required=True); parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = audit(args.modelengine, args.output); print(encode(report).decode(), end='')
        return 0  # only the pinned single-file read-only audit; never full-pack acceptance
    except (OSError, ValueError, KeyError, TypeError, struct.error, zipfile.BadZipFile, zlib.error, EOFError, probe.yaml.YAMLError) as error:
        print('Exact R4.0.6 binary audit refused: '+str(error), file=sys.stderr); return 1


if __name__ == '__main__': raise SystemExit(main())
