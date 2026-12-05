#!/usr/bin/env python3
"""Read-only ModelEngine-4/Geyser JAR metadata and public signature inspection.

Never loads Java classes, executes a JAR, extracts files, connects to a server,
changes a plugin, or identifies a supplied file as the actually installed one.
A matching signature is NOT a functional producer or native rendering result.
"""
from __future__ import annotations

import argparse
import io
import os
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import sys
import zipfile
import zlib

import yaml
import audit_bedrock_blueprints as bp
from bedrock_target import PROFILE, digest, encode

REFERENCE_SHA256 = '51c7b4dd9fc8670ae3c11f262886dc5c80ce162400b0b403f6e4123581cb5f83'
MAX_JAR = 128*1024*1024
MAX_UNPACKED = 512*1024*1024
MAX_ENTRIES = 50000
MAX_CLASS = 8*1024*1024
MAX_METADATA = 128*1024
RESULT = 'READ_ONLY_JAR_API_SHAPE_INSPECTION_NOT_RUNTIME_OR_FULL_PORT_ACCEPTANCE'


def reference(directory=PROFILE):
    body = (Path(directory)/'modelengine4-api-contract.json').read_bytes()
    if digest(body) != REFERENCE_SHA256:
        raise ValueError('ModelEngine-4 API reference identity differs')
    return bp.strict_json(body)


class Reader:
    def __init__(self, data): self.data, self.pos = data, 0
    def take(self, n):
        if n < 0 or self.pos+n > len(self.data): raise ValueError('Truncated or oversized classfile field')
        result = self.data[self.pos:self.pos+n]; self.pos += n; return result
    def u1(self): return self.take(1)[0]
    def u2(self): return struct.unpack('>H', self.take(2))[0]
    def u4(self): return struct.unpack('>I', self.take(4))[0]


def class_record(body):
    """Parse headers/signatures only. Code/annotations are skipped, not run.

    Unused CONSTANT_Utf8 values remain raw bytes: Java's modified UTF-8 string
    constants may contain encoded NUL/surrogates. Relevant names/descriptors
    are ASCII for the pinned public API; no arbitrary constant text is exposed.
    """
    if len(body) > MAX_CLASS: raise ValueError('Classfile size budget exceeded')
    r = Reader(body)
    if r.take(4) != b'\xca\xfe\xba\xbe': raise ValueError('Not a Java classfile')
    minor, major = r.u2(), r.u2()
    if not 45 <= major <= 100: raise ValueError('Unreviewed classfile version')
    count = r.u2()
    if count < 2: raise ValueError('Empty constant pool')
    cp = [None]*count; i = 1
    while i < count:
        tag = r.u1()
        if tag == 1: cp[i] = (tag, r.take(r.u2()))
        elif tag in (3, 4): cp[i] = (tag, r.take(4))
        elif tag in (5, 6):
            if i+1 >= count: raise ValueError('Missing second long/double constant slot')
            cp[i] = (tag, r.take(8)); i += 1
        elif tag in (7, 8, 16, 19, 20): cp[i] = (tag, r.u2())
        elif tag in (9, 10, 11, 12, 17, 18): cp[i] = (tag, (r.u2(), r.u2()))
        elif tag == 15: cp[i] = (tag, (r.u1(), r.u2()))
        else: raise ValueError('Unrecognized constant-pool tag')
        i += 1
    def entry(index, kind):
        if not 0 < index < count or cp[index] is None or cp[index][0] != kind:
            raise ValueError('Invalid typed constant-pool reference')
        return cp[index][1]
    def text(index):
        try: result = entry(index, 1).decode('ascii')
        except UnicodeDecodeError as error: raise ValueError('Non-ASCII public API symbol requires explicit review') from error
        if not result or any(ord(c) < 32 for c in result): raise ValueError('Invalid public API symbol')
        return result
    def classname(index): return text(entry(index, 7))
    def attributes():
        count = r.u2()
        if count > 4096: raise ValueError('Attribute count budget exceeded')
        for _ in range(count): text(r.u2()); r.take(r.u4())
    flags, this_class, super_class = r.u2(), r.u2(), r.u2()
    name = classname(this_class); parent = classname(super_class) if super_class else None
    n = r.u2()
    if n > 4096: raise ValueError('Interface count budget exceeded')
    interfaces = [classname(r.u2()) for _ in range(n)]
    tables = []
    for _ in range(2):
        n = r.u2()
        if n > 16384: raise ValueError('Member count budget exceeded')
        members = []; seen = set()
        for _ in range(n):
            access, member_name, descriptor = r.u2(), text(r.u2()), text(r.u2())
            if (member_name, descriptor) in seen: raise ValueError('Duplicate class member signature')
            seen.add((member_name, descriptor)); attributes()
            members.append({'name': member_name, 'descriptor': descriptor, 'public': bool(access & 1),
                            'static': bool(access & 8), 'abstract': bool(access & 0x400)})
        tables.append(members)
    attributes()
    if r.pos != len(body): raise ValueError('Trailing classfile bytes')
    return {'name': name, 'superclass': parent, 'interfaces': interfaces, 'public': bool(flags & 1),
            'interface': bool(flags & 0x200), 'major': major, 'minor': minor, 'java_release': major-44,
            'fields': tables[0], 'methods': tables[1], 'sha256': digest(body), 'bytes': len(body)}


def plugin_metadata(body):
    if len(body) > MAX_METADATA: raise ValueError('Plugin metadata size budget exceeded')
    try: text = body.decode('utf-8-sig')
    except UnicodeDecodeError as error: raise ValueError('Plugin metadata is not UTF-8') from error
    # YAML is data, never a constructor/executable. Refuse aliases/anchors/tags
    # and deep/oversized trees instead of risking expansion or duplicate keys.
    depth = 0; tokens = 0
    for event in yaml.parse(text, Loader=yaml.BaseLoader):
        tokens += 1
        if tokens > 20000 or getattr(event, 'anchor', None) is not None or getattr(event, 'tag', None) is not None or isinstance(event, yaml.AliasEvent):
            raise ValueError('Unreviewed YAML alias/tag or event budget')
        if isinstance(event, (yaml.MappingStartEvent, yaml.SequenceStartEvent)): depth += 1
        if depth > 32: raise ValueError('Plugin metadata nesting budget exceeded')
        if isinstance(event, (yaml.MappingEndEvent, yaml.SequenceEndEvent)): depth -= 1
    class UniqueLoader(yaml.BaseLoader): pass
    def mapping(loader, node):
        result = {}
        for key, value in node.value:
            k = loader.construct_object(key, deep=True)
            if not isinstance(k, str) or k in result: raise ValueError('Duplicate/non-string YAML key')
            result[k] = loader.construct_object(value, deep=True)
        return result
    UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)
    value = yaml.load(text, Loader=UniqueLoader)
    if not isinstance(value, dict): raise ValueError('Expected plugin metadata mapping')
    result = {}
    for key in ('name', 'version', 'main'):
        v = value.get(key)
        if not isinstance(v, str) or not v.strip() or len(v) > 256 or any(ord(c) < 32 for c in v):
            raise ValueError('Missing/invalid plugin '+key)
        result[key] = v
    return result


def manifest_metadata(body):
    if len(body) > MAX_METADATA: raise ValueError('Manifest size budget exceeded')
    try: lines = body.decode('utf-8').replace('\r\n', '\n').split('\n')
    except UnicodeDecodeError as error: raise ValueError('Manifest is not UTF-8') from error
    fields = {}; previous = None
    for line in lines:
        if not line: break  # Main manifest section only, never entry digests.
        if line.startswith(' '):
            if previous is None: raise ValueError('Orphan manifest continuation')
            fields[previous] += line[1:]; continue
        if ': ' not in line: raise ValueError('Invalid manifest header')
        name, value = line.split(': ', 1); name = name.lower()
        if name in fields: raise ValueError('Duplicate manifest header')
        fields[name] = value; previous = name
    allowed = {'implementation-title', 'implementation-version', 'build-number', 'git-commit', 'git-commit-id',
               'geyser-version', 'geyser-build-number', 'geyser-branch', 'multi-release'}
    return {k: v for k, v in fields.items() if k in allowed and len(v) <= 512}


def bounded_jar(path):
    """O_NOFOLLOW + a bounded read on the opened inode, including re-checks."""
    if path.suffix.lower() != '.jar': raise ValueError('Expected bounded regular .jar file, not a link')
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as error:
        raise ValueError('Expected bounded regular .jar file, not a link') from error
    with os.fdopen(fd, 'rb') as stream:
        start = os.fstat(stream.fileno())
        if not stat.S_ISREG(start.st_mode) or start.st_size > MAX_JAR:
            raise ValueError('Expected bounded regular .jar file, not a link')
        body = stream.read(MAX_JAR+1)
        end = os.fstat(stream.fileno())
        current = path.lstat()
        if len(body) > MAX_JAR: raise ValueError('JAR grew beyond read budget')
        if (len(body) != start.st_size or (start.st_dev, start.st_ino, start.st_size, start.st_mtime_ns, start.st_ctime_ns)
                != (end.st_dev, end.st_ino, end.st_size, end.st_mtime_ns, end.st_ctime_ns)
                or not stat.S_ISREG(current.st_mode) or (current.st_dev, current.st_ino) != (start.st_dev, start.st_ino)):
            raise ValueError('JAR changed during bounded read')
        return body


def safe_member(info):
    if info.orig_filename != info.filename: raise ValueError('Truncated/noncanonical JAR member name')
    name = info.filename[:-1] if info.is_dir() else info.filename
    path = PurePosixPath(name)
    if (not name or path.is_absolute() or path.as_posix() != name or '\\' in name or ':' in name
            or any(p in ('', '.', '..') for p in name.split('/')) or any(ord(c) < 32 for c in name)):
        raise ValueError('Unsafe/noncanonical JAR member path')
    if stat.S_ISLNK(info.external_attr >> 16): raise ValueError('JAR links refused')
    if info.flag_bits & 1 or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
        raise ValueError('Encrypted or unsupported-compression JAR member')
    if info.file_size < 0 or info.file_size > MAX_JAR: raise ValueError('JAR member size budget exceeded')


def check_contract(classes, requirements, kinds=None):
    if kinds is not None and set(kinds) != set(requirements): raise ValueError('Incomplete class-kind contract')
    results = []; all_ok = True
    for name, methods in sorted(requirements.items()):
        parsed = classes.get(name)
        missing = []
        for requirement in methods:
            found = parsed is not None and parsed['public'] and any(
                m['name'] == requirement['name'] and m['descriptor'] == requirement['descriptor']
                and m['public'] and m['static'] == requirement['static'] for m in parsed['methods'])
            if not found: missing.append(requirement)
        kind = ('interface' if parsed['interface'] else 'class') if parsed else None
        kind_match = kinds is None or kind == kinds[name]
        ok = parsed is not None and parsed['public'] and kind_match and not missing; all_ok &= ok
        results.append({'class': name, 'present': parsed is not None, 'public': parsed['public'] if parsed else None,
            'kind': kind, 'kind_matches': kind_match, 'expected_kind': kinds[name] if kinds is not None else None,
            'sha256': parsed['sha256'] if parsed else None, 'java_release': parsed['java_release'] if parsed else None,
            'required_method_count': len(methods), 'missing_public_signatures': missing, 'shape_matched': ok})
    return all_ok, results


def inspect(path, kind, contract=None):
    if kind not in {'modelengine4', 'geyser'}: raise ValueError('Unreviewed plugin family')
    ref = reference(); policy = contract if contract is not None else ref['contracts'][kind]
    path = Path(path)
    before = bounded_jar(path)
    wanted = {n+'.class' for n in policy['classes']}; contents = {}; variants = []; total = 0; names = set(); nested = 0
    with zipfile.ZipFile(io.BytesIO(before)) as jar:
        for info in jar.infolist():
            safe_member(info)
            if info.filename in names: raise ValueError('Duplicate JAR path')
            names.add(info.filename); total += info.file_size
            if len(names) > MAX_ENTRIES or total > MAX_UNPACKED: raise ValueError('JAR archive budget exceeded')
            if info.is_dir(): continue
            nested += info.filename.lower().endswith('.jar')
            match = re.fullmatch(r'META-INF/versions/([0-9]+)/(.+\.class)', info.filename)
            if match and match[2] in wanted: variants.append(info.filename)
            if info.filename not in wanted | {'plugin.yml', 'paper-plugin.yml', 'META-INF/MANIFEST.MF'}: continue
            limit = MAX_CLASS if info.filename.endswith('.class') else MAX_METADATA
            if info.file_size > limit: raise ValueError('Required class/metadata exceeds read budget')
            with jar.open(info) as f: body = f.read(limit+1)
            if len(body) != info.file_size: raise ValueError('Truncated/oversized JAR member')
            contents[info.filename] = body
    if digest(bounded_jar(path)) != digest(before): raise ValueError('JAR changed during inspection')
    metadata = {p: plugin_metadata(contents[p]) for p in ('plugin.yml', 'paper-plugin.yml') if p in contents}
    identities = {(m['name'], m['version'], m['main']) for m in metadata.values()}
    identity = next(iter(metadata.values())) if len(identities) == 1 else None
    expected_identity = identity is not None and identity['name'] in policy['expected_plugin_names'] and identity['main'].startswith(policy['expected_main_prefix'])
    declared_version_matches = bool(expected_identity and (re.match(r'(?i)^R?4(?:[.\-_]|$)', identity['version']) if kind == 'modelengine4' else identity['version'].startswith('2.12.1-SNAPSHOT')))
    classes = {}
    for name in wanted:
        if name not in contents: continue
        row = class_record(contents[name])
        if row['name'] != name[:-6]: raise ValueError('Classfile internal name differs from JAR path')
        classes[row['name']] = row
    shape, results = check_contract(classes, policy['classes'], policy.get('class_kinds'))
    return {'kind': kind, 'filename': path.name, 'bytes': len(before), 'sha256': digest(before),
        'jar_members': len(names), 'uncompressed_bytes_declared': total, 'nested_jars_not_loaded': nested,
        'metadata': metadata, 'metadata_conflict': len(identities) > 1, 'expected_plugin_identity': expected_identity,
        'declared_version_matches_requested_family_or_label': declared_version_matches,
        'manifest_self_description': manifest_metadata(contents['META-INF/MANIFEST.MF']) if 'META-INF/MANIFEST.MF' in contents else {},
        'classes': results, 'required_public_signatures_match': shape, 'ambiguous_multi_release_api_variants': sorted(variants),
        'candidate_for_further_binary_review': bool(expected_identity and declared_version_matches and shape and not variants),
        'runtime_or_semantic_compatibility_proven': False, 'provided_jar_proven_currently_installed': False,
        'classes_loaded_or_jar_executed': False, 'signature_authenticity_verified': False}


def audit(output, modelengine=None, geyser=None):
    output = Path(output)
    if not output.name.endswith('.runtime-jars-audit.json'): raise ValueError('Use .runtime-jars-audit.json, never .mcpack/.jar')
    if output.exists() or output.is_symlink(): raise ValueError('Output exists; never overwrite')
    if modelengine is None and geyser is None: raise ValueError('Provide at least one real plugin JAR')
    rows = []
    if modelengine is not None: rows.append(inspect(modelengine, 'modelengine4'))
    if geyser is not None: rows.append(inspect(geyser, 'geyser'))
    report = {'schema': 1, 'result': RESULT, 'reference_sha256': REFERENCE_SHA256, 'files': rows,
        'all_supplied_files_are_candidates_for_further_review': all(r['candidate_for_further_binary_review'] for r in rows),
        'both_plugins_supplied': len(rows) == 2,
        'limits': reference()['limits'], 'release_gate': {'full_conversion_complete': False, 'modelengine_producer_implemented_by_this_probe': False,
            'native_client_tested': False, 'geyser_core_java_item_display_support_proven': False,
            'server_modified': False, 'jar_files_extracted_or_executed': False}}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('xb') as f: f.write(encode(report))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--modelengine', type=Path); parser.add_argument('--geyser', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = audit(args.output, args.modelengine, args.geyser)
        print(encode(report).decode(), end='')
        return 0 if report['all_supplied_files_are_candidates_for_further_review'] else 2
    except (OSError, ValueError, KeyError, TypeError, struct.error, zipfile.BadZipFile, zlib.error, EOFError, yaml.YAMLError) as error:
        print('Read-only runtime JAR audit refused: '+str(error), file=sys.stderr); return 1


if __name__ == '__main__': raise SystemExit(main())
