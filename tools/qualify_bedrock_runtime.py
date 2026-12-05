#!/usr/bin/env python3
"""Qualify owner-reported R4.0.6 / Geyser b1318 without executing plugins.

No arguments other than --output records the now-known console observation and
source alignment. Optional JARs are inspected as data. No plugin class loading,
Java process, network, extraction, installation or server modification occurs.
Neither neighboring Javadoc version is assumed to be the installed R4.0.6 ABI.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
from pathlib import Path
import struct
import sys
import zipfile
import zlib

import audit_bedrock_blueprints as bp
import audit_bedrock_runtime_jars as probe
import bedrock_target as target
from bedrock_target import PROFILE, digest, encode

REFERENCE_SHA256 = '3e3613dc74418e86173512edfc0f6e09ab6274b820bff49c7cf84828140f18cb'
BUILD_DATA_CLASS = 'org/geysermc/geyser/BuildData'
BUILD_FIELDS = frozenset({'BUILD_NUMBER', 'BRANCH', 'COMMIT', 'GIT_VERSION', 'VERSION'})
RESULT = 'OWNER_RUNTIME_VERSION_AND_READ_ONLY_BINARY_QUALIFICATION_NOT_FULL_PORT'
MAX_REFERENCE = 128*1024


def references(directory=PROFILE):
    directory = Path(directory); raw = (directory/'runtime-compatibility-references.json').read_bytes()
    if digest(raw) != REFERENCE_SHA256: raise ValueError('Runtime compatibility reference identity differs')
    data = bp.strict_json(raw)
    if data['historical_api_contract_sha256'] != probe.REFERENCE_SHA256: raise ValueError('Historical API contract changed')
    probe.reference()
    for key in ('observation', 'modelengine_target'):
        row = data[key]
        if digest((directory/row['file']).read_bytes()) != row['sha256']: raise ValueError('Owner runtime observation/target identity differs')
    return data


def source_bundle(directory=PROFILE):
    ref = references(directory)['geyser_source_bundle']; raw = (Path(directory)/ref['file']).read_bytes()
    if len(raw) != ref['bytes'] or digest(raw) != ref['sha256']: raise ValueError('Qualification source bundle identity differs')
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream: body = stream.read(MAX_REFERENCE+1)
    if len(body) > MAX_REFERENCE: raise ValueError('Qualification source budget exceeded')
    source = bp.strict_json(body)
    if source['repository'] != ref['repository'] or source['commit'] != ref['commit'] or len(source['files']) != ref['files']:
        raise ValueError('Qualification source inventory differs')
    for name, row in source['files'].items():
        if name.startswith('/') or '..' in Path(name).parts or '\\' in name: raise ValueError('Unsafe qualification source path')
        b = row['content'].encode()
        if len(b) != row['bytes'] or digest(b) != row['sha256'] or hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest() != row['git_blob']:
            raise ValueError('Original qualification source identity differs')
    return source


def observation(directory=PROFILE):
    ref = references(directory); owner = bp.strict_json((Path(directory)/ref['observation']['file']).read_bytes())
    source = target.verify_target(); pin = source['geyser_reference_commit']
    geyser = owner['geyser']; me = owner['modelengine']
    if (me['version'] != 'R4.0.6' or geyser['build_number'] != 1318 or geyser['version'] != '2.12.1-b1318'
            or geyser['git_branch'] != 'master' or geyser['git_commit_abbreviation'] != pin[:7]
            or geyser['reference_commit_matching_abbreviation'] != pin or ref['expected_geyser_build_constants']['COMMIT'] != pin
            or geyser['requested_bedrock_client'] != source['bedrock_version_explicitly_registered']):
        raise ValueError('Owner observation does not align with the reviewed source/build target')
    # Retain the old pinned target.json for reproducible historical data builds;
    # do not propagate its superseded unknown-build fields into current intake.
    return {'owner': owner, 'source_alignment': {
        'modelengine_exact_version_reported': me['version'], 'geyser_exact_version_reported': geyser['version'],
        'geyser_build_number_reported': geyser['build_number'], 'geyser_commit_abbreviation_reported': geyser['git_commit_abbreviation'],
        'reference_commit': pin, 'reported_commit_prefix_matches_reference': True,
        'full_commit_was_printed_in_owner_console': False,
        'bedrock_client_explicitly_registered': source['bedrock_version_explicitly_registered'], 'bedrock_codec': source['codec_class'],
        'geyser_java_label_is_supported_protocol_not_paper_or_jvm_version': True,
        'paper_server_or_jvm_upgrade_inferred': False, 'owner_version_commands_need_repeating': False,
        'installed_binary_hash_or_authenticity_verified': False, 'runtime_or_native_acceptance_proven': False}}


def constant_strings(body):
    """Read only public static final String ConstantValue fields of BuildData.

    No bytecode, static initializer, method, annotation or class loader runs.
    Bounded header/table validation uses the original classfile inspector;
    this is not a JVM bytecode verifier or proof that the class would load.
    Unused modified-UTF8 constants remain raw and are never emitted.
    """
    record = probe.class_record(body)
    if record['name'] != BUILD_DATA_CLASS or not record['public'] or record['interface']:
        raise ValueError('Expected public Geyser core BuildData class')
    r = probe.Reader(body); r.take(8); count = r.u2(); cp = [None]*count; i = 1
    while i < count:
        tag = r.u1()
        if tag == 1: cp[i] = (tag, r.take(r.u2()))
        elif tag in (7, 8, 16, 19, 20): cp[i] = (tag, r.u2())
        elif tag in (3, 4): r.take(4)
        elif tag in (5, 6): r.take(8); i += 1
        elif tag in (9, 10, 11, 12, 17, 18): r.take(4)
        elif tag == 15: r.take(3)
        else: raise ValueError('Unreviewed constant-pool tag')
        i += 1
    def entry(index, tag):
        if not 0 < index < count or cp[index] is None or cp[index][0] != tag: raise ValueError('Invalid constant value reference')
        return cp[index][1]
    def text(index):
        try: value = entry(index, 1).decode('ascii')
        except UnicodeDecodeError as error: raise ValueError('Non-ASCII BuildData constant requires review') from error
        if len(value) > 512 or any(ord(c) < 32 or ord(c) == 127 for c in value): raise ValueError('Unreviewed BuildData constant value')
        return value
    r.take(6); r.take(r.u2()*2); fields = r.u2(); selected = {}
    for _ in range(fields):
        access, name, descriptor = r.u2(), text(r.u2()), text(r.u2()); constant = None; seen = False
        for _ in range(r.u2()):
            attribute, size = text(r.u2()), r.u4(); data = r.take(size)
            if attribute == 'ConstantValue':
                if seen or size != 2: raise ValueError('Duplicate/invalid ConstantValue attribute')
                seen = True; constant = struct.unpack('>H', data)[0]
        if name in BUILD_FIELDS and access & 0x19 == 0x19 and descriptor == 'Ljava/lang/String;' and constant is not None:
            selected[name] = text(entry(constant, 8))
    return selected


def build_details(path, expected_hash):
    body = probe.bounded_jar(Path(path))
    if digest(body) != expected_hash: raise ValueError('JAR changed between API and build metadata inspection')
    wanted = BUILD_DATA_CLASS+'.class'; raw = None; names = set(); total = 0; variants = []
    with zipfile.ZipFile(io.BytesIO(body)) as jar:
        for info in jar.infolist():
            probe.safe_member(info)
            if info.filename in names: raise ValueError('Duplicate JAR path')
            names.add(info.filename); total += info.file_size
            if len(names) > probe.MAX_ENTRIES or total > probe.MAX_UNPACKED: raise ValueError('JAR archive budget exceeded')
            if info.filename.startswith('META-INF/versions/') and info.filename.endswith('/'+wanted): variants.append(info.filename)
            if info.filename != wanted: continue
            if info.file_size > probe.MAX_CLASS: raise ValueError('BuildData class budget exceeded')
            with jar.open(info) as f: raw = f.read(probe.MAX_CLASS+1)
            if len(raw) != info.file_size: raise ValueError('BuildData size differs')
    if digest(probe.bounded_jar(Path(path))) != expected_hash: raise ValueError('JAR changed during build metadata inspection')
    values = constant_strings(raw) if raw is not None else {}
    expected = references()['expected_geyser_build_constants']
    return {'class': BUILD_DATA_CLASS, 'present': raw is not None, 'class_sha256': digest(raw) if raw is not None else None,
        'self_described_constant_values': values, 'mismatched_or_missing_fields': sorted(k for k,v in expected.items() if values.get(k) != v),
        'ambiguous_multi_release_build_variants': sorted(variants),
        'owner_build_constants_match': values == expected and not variants,
        'constant_values_authenticate_file_or_prove_installed_binary': False}


def identity(row):
    values = list(row['metadata'].values())
    return values[0] if values and not row['metadata_conflict'] else None


def api_shape(row):
    return bool(row['expected_plugin_identity'] and row['required_public_signatures_match'] and not row['ambiguous_multi_release_api_variants'])


def inspect_modelengine(path):
    ref = references(); expected_version = observation()['owner']['modelengine']['version']; variants = []
    for name, layout in sorted(ref['documented_layouts'].items()):
        row = probe.inspect(path, 'modelengine4', layout['contract'])
        variants.append({'layout': name, 'documentation_version': layout['documentation_version'], 'inspection': row,
                         'shape_matched': api_shape(row)})
    hashes = {v['inspection']['sha256'] for v in variants}
    if len(hashes) != 1: raise ValueError('ModelEngine JAR changed between candidate-layout inspections')
    first = variants[0]['inspection']; info = identity(first)
    version_match = bool(info and info['version'] == expected_version)
    matches = [v['layout'] for v in variants if v['shape_matched']]
    reasons = []
    if not first['expected_plugin_identity']: reasons.append('MODELENGINE_PLUGIN_IDENTITY_MISSING_OR_CONFLICTING')
    if not version_match: reasons.append('PROVIDED_VERSION_DIFFERS_FROM_OWNER_R4_0_6')
    if not matches: reasons.append('NO_REVIEWED_DOCUMENTED_API_LAYOUT_MATCH')
    if len(matches) > 1: reasons.append('AMBIGUOUS_API_LAYOUTS_NOT_AUTOMATICALLY_SELECTED')
    return {'kind': 'modelengine', 'filename': Path(path).name, 'bytes': first['bytes'], 'sha256': first['sha256'],
        'expected_version': expected_version, 'provided_metadata': first['metadata'], 'version_matches_owner': version_match,
        'candidate_layouts': variants, 'matched_layouts': matches, 'selected_layout_for_further_review': matches[0] if len(matches) == 1 and not reasons else None,
        'candidate_for_further_binary_review': not reasons, 'reasons': reasons,
        'documentation_version_is_not_proof_of_installed_r4_0_6_semantics': True,
        'modelengine_producer_implemented_or_activated_by_probe': False, 'jar_executed_or_classes_loaded': False,
        'provided_jar_proven_currently_installed': False, 'runtime_or_semantic_compatibility_proven': False}


def inspect_geyser(path):
    row = probe.inspect(path, 'geyser'); info = identity(row); ref = references()
    label_match = bool(info and info['version'] in ref['accepted_geyser_plugin_metadata_labels'])
    build = build_details(path, row['sha256']); reasons = []
    if not row['expected_plugin_identity']: reasons.append('GEYSER_SPIGOT_PLUGIN_IDENTITY_MISSING_OR_CONFLICTING')
    if not label_match: reasons.append('PROVIDED_GEYSER_METADATA_LABEL_DIFFERS')
    if not api_shape(row): reasons.append('PUBLIC_GEYSER_API_SHAPE_NOT_MATCHED')
    if not build['owner_build_constants_match']: reasons.append('CORE_BUILD_CONSTANTS_MISSING_DIFFERENT_OR_MULTIRELEASE_AMBIGUOUS')
    return {'kind': 'geyser', 'filename': Path(path).name, 'bytes': row['bytes'], 'sha256': row['sha256'],
        'provided_metadata': row['metadata'], 'metadata_label_matches_reviewed_owner_build': label_match,
        'public_api_inspection': row, 'core_build_inspection': build,
        'candidate_for_further_binary_review': not reasons, 'reasons': reasons,
        'note': 'Legacy generic probe expects a SNAPSHOT plugin.yml label; this exact-owner qualifier also accepts the reported b1318 label, but requires all five core BuildData constants.',
        'provided_jar_proven_currently_installed': False, 'runtime_or_semantic_compatibility_proven': False,
        'java_item_display_spawn_transport_proven': False, 'jar_executed_or_classes_loaded': False}


def qualify(output, modelengine=None, geyser=None):
    output = Path(output)
    if not output.name.endswith('.runtime-qualification.json'): raise ValueError('Use .runtime-qualification.json, never .jar/.mcpack')
    if output.exists() or output.is_symlink(): raise ValueError('Output exists; never overwrite')
    ref = references(); source_bundle(); observed = observation(); files = []
    if modelengine is not None: files.append(inspect_modelengine(modelengine))
    if geyser is not None: files.append(inspect_geyser(geyser))
    both = len(files) == 2
    report = {'schema': 1, 'result': RESULT, 'reference_sha256': REFERENCE_SHA256, **observed,
        'historical_target_preserved': 'profiles/bedrock-geyser-full/target.json',
        'documented_api_differences': ref['documented_breaks'], 'files': files,
        'both_plugin_files_supplied': both,
        'all_supplied_files_are_candidates': bool(files) and all(r['candidate_for_further_binary_review'] for r in files),
        'both_files_are_candidates_for_further_review': both and all(r['candidate_for_further_binary_review'] for r in files),
        'limits': ref['limits'], 'release_gate': {
            'full_conversion_complete': False, 'mcpack_created': False, 'bridge_bootstrap_or_transport_activated': False,
            'installed_binaries_authenticated': False, 'plugin_classes_loaded_or_jars_executed': False,
            'server_modified': False, 'native_client_tested': False, 'new_item_coverage': 0,
            'registered_item_or_entity_instances': 0}}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('xb') as f: f.write(encode(report))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--modelengine', type=Path); parser.add_argument('--geyser', type=Path)
    parser.add_argument('--output', type=Path, required=True); args = parser.parse_args(argv)
    try:
        report = qualify(args.output, args.modelengine, args.geyser)
        print(encode(report).decode(), end='')
        return 0 if report['both_files_are_candidates_for_further_review'] else 2
    except (OSError, ValueError, KeyError, TypeError, struct.error, zipfile.BadZipFile, zlib.error, EOFError, probe.yaml.YAMLError) as error:
        print('Read-only runtime qualification refused: '+str(error), file=sys.stderr); return 1


if __name__ == '__main__': raise SystemExit(main())
