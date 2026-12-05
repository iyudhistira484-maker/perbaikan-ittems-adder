#!/usr/bin/env python3
"""Compile the tested public-Geyser-API pose sink, NOT an installable full port.

prepare: explicitly fetch hash-pinned compiler/Java build dependencies only.
build: offline API/source compilation, mock tests and fresh support-library JAR.
No plugin bootstrap, ModelEngine producer, actor catalog, pack import, deployment
or panel/server actions. API/reference classes never enter the output library.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import io
import os
from pathlib import Path, PurePosixPath
import platform
import re
import stat
import subprocess
import sys
import tarfile
import tempfile
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

import audit_bedrock_blueprints as bp
import bedrock_equipment as equipment
from bedrock_target import ROOT, PROFILE, digest, encode

REFERENCES_SHA256='5bedda632e48aab96f705430de612ff0708fa4db8933efbc46b268b60613165f'
CACHE=ROOT/'build/bedrock-conversion/toolchain'
JAVA_PREFIX='jdk4py/java-runtime/'
RESULT='COMPILED_PUBLIC_API_POSE_LIBRARY_NOT_MODELENGINE_PRODUCER_PLUGIN_OR_FULL_PORT'
MAX_DOWNLOAD=128*1024*1024
MAX_RUNTIME=256*1024*1024
MAX_SOURCES=16*1024*1024
ALLOWED_DOWNLOAD_HOSTS={'files.pythonhosted.org','registry.npmjs.org','api.github.com'}


def references(directory=PROFILE):
    raw=(Path(directory)/'runtime-bridge-references.json').read_bytes()
    if digest(raw)!=REFERENCES_SHA256:raise ValueError('Runtime bridge reference identity differs')
    return bp.strict_json(raw)


def sources(directory=PROFILE):
    ref=references(directory);raw=(Path(directory)/ref['source_bundle']['file']).read_bytes()
    if len(raw)!=ref['source_bundle']['bytes'] or digest(raw)!=ref['source_bundle']['sha256']:
        raise ValueError('Public API source bundle identity differs')
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:body=stream.read(MAX_SOURCES+1)
    if len(body)>MAX_SOURCES:raise ValueError('Source bundle budget exceeded')
    data=bp.strict_json(body)
    for repo in data['repositories']:
        for name,row in repo['files'].items():
            safe(name);content=row['content'].encode()
            if (len(content)!=row['bytes'] or digest(content)!=row['sha256']
                    or hashlib.sha1(b'blob '+str(len(content)).encode()+b'\0'+content).hexdigest()!=row['git_blob']):
                raise ValueError('Original API/dependency source identity differs')
    return data


def safe(name):
    p=PurePosixPath(name)
    if (not name or p.is_absolute() or p.as_posix()!=name or '\\' in name or ':' in name
            or any(x in {'','..','.'} for x in name.split('/')) or any(ord(c)<32 for c in name)):
        raise ValueError('Noncanonical dependency path')
    return p


def checked_file(path,expected):
    path=Path(path)
    if path.is_symlink() or not path.is_file():raise ValueError('Expected regular dependency: '+str(path))
    if path.stat().st_size!=expected['bytes'] or digest(path.read_bytes())!=expected['sha256']:
        raise ValueError('Dependency fingerprint differs: '+path.name)
    return path


def fetch(url,limit=MAX_DOWNLOAD):
    # Never follow a dependency redirect to an unreviewed host.
    class Redirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,request,fp,code,msg,headers,newurl):
            check_url(newurl)
            return super().redirect_request(request,fp,code,msg,headers,newurl)
    def check_url(url):
        p=urllib.parse.urlparse(url)
        if p.scheme!='https' or p.hostname not in ALLOWED_DOWNLOAD_HOSTS or p.username or p.password:
            raise ValueError('Unreviewed build-dependency URL')
    check_url(url)
    with urllib.request.build_opener(Redirect).open(url,timeout=60) as response:body=response.read(limit+1)
    if len(body)>limit:raise ValueError('Dependency download budget exceeded')
    return body


def write_new(path,body):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream:stream.write(body)


def runtime_entries(wheel):
    result={};total=0
    with zipfile.ZipFile(wheel) as archive:
        for info in archive.infolist():
            if not info.filename.startswith(JAVA_PREFIX):continue
            relative=info.filename[len(JAVA_PREFIX):]
            if info.is_dir():continue
            safe(relative)
            if relative in result or stat.S_ISLNK(info.external_attr>>16):raise ValueError('Duplicate or symlink Java runtime entry')
            total+=info.file_size
            if len(result)>4096 or total>MAX_RUNTIME:raise ValueError('Java runtime budget exceeded')
            raw=archive.read(info)
            if len(raw)!=info.file_size:raise ValueError('Truncated Java runtime member')
            result[relative]=raw
    if 'bin/java' not in result or 'lib/modules' not in result:raise ValueError('Incomplete Java runtime wheel')
    return result


def prepare(cache=CACHE):
    """Download-only preparation. Does not execute npm/pip/upstream scripts."""
    ref=references();cache=Path(cache)
    if platform.system()!='Linux' or platform.machine() not in {'x86_64','amd64'}:
        raise ValueError('Pinned build runtime is Linux x86_64; no guessed alternative binary')
    cache.mkdir(parents=True,exist_ok=True)
    java=ref['java_runtime'];wheel=cache/java['filename']
    if not wheel.exists() and not wheel.is_symlink():
        body=fetch(java['url'])
        if len(body)!=java['bytes'] or digest(body)!=java['sha256']:raise ValueError('Java wheel fingerprint differs')
        write_new(wheel,body)
    checked_file(wheel,java)
    java_dir=cache/'java-runtime'
    if java_dir.is_symlink():raise ValueError('Java runtime directory is a symlink')
    if not java_dir.exists():
        with tempfile.TemporaryDirectory(prefix='.java-runtime-',dir=cache) as temp:
            staging=Path(temp)/'java-runtime'
            for name,body in runtime_entries(wheel).items():
                out=staging/name;write_new(out,body)
                if name.startswith('bin/') or name=='lib/jspawnhelper':out.chmod(0o755)
            if java_dir.exists() or java_dir.is_symlink():raise ValueError('Java runtime appeared during preparation')
            staging.rename(java_dir)
    compiler=ref['compiler'];compiler_path=cache/compiler['file']
    if not compiler_path.exists() and not compiler_path.is_symlink():
        package=fetch(compiler['tarball']);algorithm,expected=compiler['integrity'].split('-',1)
        if algorithm!='sha512' or base64.b64encode(hashlib.sha512(package).digest()).decode()!=expected:
            raise ValueError('Compiler npm distribution integrity differs')
        found=[]
        with tarfile.open(fileobj=io.BytesIO(package),mode='r:gz') as archive:
            for member in archive:
                if member.name==compiler['package_path']:
                    if not member.isfile() or member.size!=compiler['bytes']:raise ValueError('Compiler member differs')
                    found.append(archive.extractfile(member).read(compiler['bytes']+1))
        if len(found)!=1 or digest(found[0])!=compiler['sha256']:raise ValueError('Compiler JAR fingerprint differs')
        write_new(compiler_path,found[0])
    annotation=ref['jsr305'];annotation_path=cache/annotation['filename']
    if not annotation_path.exists() and not annotation_path.is_symlink():
        data=bp.strict_json(fetch(f"https://api.github.com/repos/{annotation['repository']}/git/blobs/{annotation['git_blob']}"))
        body=base64.b64decode(data['content'],validate=False)
        if len(body)!=annotation['bytes'] or digest(body)!=annotation['sha256']:raise ValueError('Compile-only annotation JAR differs')
        write_new(annotation_path,body)
    return verify_toolchain(cache)


def verify_toolchain(cache=CACHE):
    ref=references();cache=Path(cache);wheel=checked_file(cache/ref['java_runtime']['filename'],ref['java_runtime'])
    java_dir=cache/'java-runtime'
    if java_dir.is_symlink() or not java_dir.is_dir():raise ValueError('Run explicit prepare for the pinned Java runtime')
    # Derive the expected extracted hashes from the pinned wheel, not a mutable
    # local receipt. Reject extra executable/library files and directory links.
    entries=runtime_entries(wheel);actual=set()
    for p in java_dir.rglob('*'):
        if p.is_symlink():raise ValueError('Java runtime link refused')
        if p.is_file():actual.add(p.relative_to(java_dir).as_posix())
    if actual!=set(entries):raise ValueError('Extracted Java runtime file inventory differs')
    for name,body in entries.items():
        if digest((java_dir/name).read_bytes())!=digest(body):raise ValueError('Extracted Java runtime fingerprint differs')
    java=java_dir/'bin/java'
    if not os.access(java,os.X_OK):raise ValueError('Java runtime is not executable')
    compiler=checked_file(cache/ref['compiler']['file'],ref['compiler'])
    annotation=checked_file(cache/ref['jsr305']['filename'],ref['jsr305'])
    return {'java':java,'compiler':compiler,'annotation':annotation}


def unpack_sources(directory):
    root=Path(directory)
    for repo in sources()['repositories']:
        for name,row in repo['files'].items():write_new(root/repo['repository']/name,row['content'].encode())
    return root


def generate_templates(dependencies,generated):
    dependencies=Path(dependencies);generated=Path(generated);math=dependencies/'CloudburstMC/Math'
    namespace={'m':'http://maven.apache.org/POM/4.0.0'}
    for module in ('api','immutable'):
        pom=ET.fromstring((math/module/'pom.xml').read_bytes())
        for execution in pom.findall('.//m:execution',namespace):
            config=execution.find('m:configuration',namespace)
            if config is None:continue
            template=config.find('m:templateDir',namespace)
            if template is None:continue
            safe(template.text);folder=math/module/template.text;types=[]
            for row in config.findall('m:types/m:type',namespace):
                parameters={'#e#':row.find('m:primitive',namespace).text,'#E#':row.find('m:abbreviation',namespace).text,'#ET#':row.find('m:wrapper',namespace).text}
                for p in row.find('m:placeholders',namespace):parameters['#E'+p.tag.split('}')[1]+'#']=p.text
                types.append(parameters)
            def substitute(text,parameters):
                for key,value in parameters.items():text=text.replace(key,value)
                return text
            for path in sorted(folder.rglob('*.template')):
                text=path.read_text();sections=re.findall(r'====START_REPLICATED_CONTENT #(\d+)====\s*\n(.*?)=====END_REPLICATED_CONTENT #\1=====',text,re.S)
                body=text.split('====START_REPLICATED_CONTENT')[0].rstrip()+'\n'
                for number,section in sections:body=body.replace('#REPLICATED'+number+'#','\n'.join(substitute(section,typ) for typ in types))
                for typ in types if '_E_' in path.name else [{}]:
                    target=generated/str(path.relative_to(folder)).replace('_E_',typ.get('#E#','')).removesuffix('.template');target=target.with_suffix('.java')
                    result=substitute(body,typ)
                    if re.search(r'#[A-Za-z0-9]+#',result):raise ValueError('Unexpanded original math template')
                    write_new(target,result.encode())
    for root,version,token in [(dependencies/'GeyserMC/api/base','1.0.3','{{ version }}'),(dependencies/'GeyserMC/Geyser/api','2.12.1','{{ version }}'),(dependencies/'google/gson/gson','2.10.1','${project.version}')]:
        for path in (root/'src/main/java-templates').rglob('*.java'):
            write_new(generated/path.relative_to(root/'src/main/java-templates'),path.read_text().replace(token,version).encode())


def source_roots(dependencies,generated):
    parts=['GeyserMC/Geyser/api/src/main/java','GeyserMC/api/base/src/main/java','GeyserMC/events/src/main/java',
           'GeyserMC/Cumulus/src/main/java','CloudburstMC/Math/api/src/main/java','CloudburstMC/Math/immutable/src/main/java',
           'typetools/checker-framework/checker-qual/src/main/java','jspecify/jspecify/src/main/java',
           'JetBrains/java-annotations/common/src/main/java','google/gson/gson/src/main/java']
    return [Path(dependencies)/p for p in parts]+[Path(generated)]


def generated_items():
    ref=references()['equipment_registration_input'];path=ROOT/ref['index_file'];raw=path.read_bytes()
    if digest(raw)!=ref['index_sha256']:raise ValueError('Equipment registration input differs')
    data=bp.strict_json(gzip.decompress(raw));equipment.references();equipment.prior_index()
    if data['result']!=equipment.STAGE or len(data['registration_contracts'])!=ref['definitions']:
        raise ValueError('Unexpected equipment registration scope')
    body=equipment.registration_java(data['registration_contracts'])
    if digest(body)!=ref['generated_java_sha256']:raise ValueError('Original generated item definitions changed')
    return body


def run(command,timeout=120):
    result=subprocess.run(list(map(str,command)),capture_output=True,timeout=timeout)
    output=result.stdout+result.stderr
    if result.returncode:raise ValueError('Java compile/test failed:\n'+output.decode(errors='replace')[-16000:])
    return output


def paths_for(output):
    output=Path(output)
    if not output.name.endswith('.runtime-library.jar'):raise ValueError('Output must end .runtime-library.jar (not a plugin/full pack)')
    return {'library':output,'report':output.with_suffix('.report.json')}


def zip_library(path,entries):
    with zipfile.ZipFile(path,'x',zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,body in sorted(entries.items()):
            safe(name);info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.create_system=3;info.external_attr=0o100644<<16
            archive.writestr(info,body,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)


def build(output,cache=CACHE):
    paths=paths_for(output)
    if any(p.exists() or p.is_symlink() for p in paths.values()):raise ValueError('Output/sidecar exists; never overwrite')
    toolchain=verify_toolchain(cache);paths['library'].parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.runtime-bridge-',dir=paths['library'].parent) as tmp:
        temp=Path(tmp);dependencies=unpack_sources(temp/'sources');generated=temp/'generated'
        generate_templates(dependencies,generated);roots=source_roots(dependencies,generated)
        if any(not p.is_dir() for p in roots):raise ValueError('Missing original compilation source root')
        api_classes=temp/'api-classes';our_classes=temp/'library-classes'
        api_files=sorted(roots[0].rglob('*.java'))+sorted(generated.rglob('*.java'))+sorted((dependencies/'CloudburstMC/Math/immutable/src/main/java').rglob('*.java'))
        compiler=[toolchain['java'],'-Xmx768m','-jar',toolchain['compiler'],'-source','21','-target','21','-encoding','UTF-8','-proc:none','-g:lines,source','-nowarn']
        api_log=run(compiler+['-d',api_classes,'-classpath',toolchain['annotation'],'-sourcepath',os.pathsep.join(map(str,roots))]+api_files)
        resource=dependencies/'CloudburstMC/Math/immutable/src/main/resources'
        for path in resource.rglob('*'):
            if path.is_file():write_new(api_classes/path.relative_to(resource),path.read_bytes())
        items=temp/'items/org/itemsadder/port/GeneratedItems.java';write_new(items,generated_items())
        our_sources=sorted((ROOT/'bridge/modelengine/src/main/java').rglob('*.java'))
        test_sources=sorted((ROOT/'tests/java/org/itemsadder/port/runtime').rglob('*.java'))
        if len(our_sources)!=3 or len(test_sources)!=1:raise ValueError('Unreviewed bridge/test source inventory')
        original_hashes={p.relative_to(ROOT).as_posix():digest(p.read_bytes()) for p in our_sources+test_sources}
        library_log=run(compiler+['-d',our_classes,'-classpath',api_classes]+our_sources+test_sources+[items])
        java_version=run([toolchain['java'],'-version']).decode();compiler_version=run([toolchain['java'],'-jar',toolchain['compiler'],'-version']).decode()
        test_output=run([toolchain['java'],'-Xmx256m','-cp',str(our_classes)+os.pathsep+str(api_classes),'org.itemsadder.port.runtime.PoseBridgeSelfTest'],60)
        test_result=bp.strict_json(test_output)
        if test_result['result']!='PUBLIC_API_MOCK_POSE_TESTS_PASSED_NOT_NATIVE_OR_LIVE' or test_result['cases']!=19:
            raise ValueError('Unexpected Java self-test outcome')
        if original_hashes!={p.relative_to(ROOT).as_posix():digest(p.read_bytes()) for p in our_sources+test_sources}:raise ValueError('Bridge sources changed during build')
        entries={p.relative_to(our_classes).as_posix():p.read_bytes() for p in our_classes.rglob('*.class') if not p.name.startswith('PoseBridgeSelfTest')}
        if not entries or any(not name.startswith('org/itemsadder/port/') for name in entries):raise ValueError('Unexpected classes would enter the library')
        entries['META-INF/MANIFEST.MF']=b'Manifest-Version: 1.0\r\nImplementation-Title: ItemsAdder public API pose support library\r\nImplementation-Version: 0.1-internal\r\n\r\n'
        entries['NOT-INSTALLABLE.txt']=b'Internal compiled support library, NOT a Bukkit plugin or Geyser extension. No bootstrap, ModelEngine producer, verified actor catalog or native pack/controller binding. No live/client compatibility claim. 15 existing item source definitions are compiled, not registered. Do not install in plugins/extensions as a full conversion.\n'
        entries['compile-contract.json']=encode({'schema':1,'reference_sha256':REFERENCES_SHA256,'source_bundle_sha256':references()['source_bundle']['sha256'],
            'source_hashes':{p:v for p,v in original_hashes.items() if p.startswith('bridge/')},'generated_items_sha256':digest(items.read_bytes()),
            'java_bytecode_release':21,'packaged_dependencies':False,'installable':False,'full_conversion_complete':False})
        library=temp/paths['library'].name;zip_library(library,entries)
        report={'schema':1,'result':RESULT,'references_sha256':REFERENCES_SHA256,'api_source_bundle':references()['source_bundle'],
            'library':{'file':paths['library'].name,'bytes':library.stat().st_size,'sha256':digest(library.read_bytes()),'entries':{p:{'bytes':len(v),'sha256':digest(v)} for p,v in sorted(entries.items())}},
            'compilation':{'java_version':java_version.strip(),'compiler_version':compiler_version.strip(),'java_bytecode_release':21,
                'api_reference_class_count':len(list(api_classes.rglob('*.class'))),'library_class_count':sum(p.endswith('.class') for p in entries),
                'generated_registration_definitions':15,'source_hashes':original_hashes,'generated_items_sha256':digest(items.read_bytes()),
                'api_compiler_log_sha256':digest(api_log),'library_compiler_log_sha256':digest(library_log),'annotation_processors_enabled':False},
            'self_test':test_result,'release_gate':{**references()['limits'],'full_conversion_complete':False,'runtime_server_actions':False,
                'registered_item_or_entity_instances':0,'new_item_coverage':0,'mcpack_created':False,'libraries_not_runtime_plugins':True}}
        report_path=temp/paths['report'].name;report_path.write_bytes(encode(report));published=[]
        try:
            for key,source in [('library',library),('report',report_path)]:bp.tx.publish_new(source,paths[key]);published.append(paths[key])
        except BaseException:
            for path in published:path.unlink(missing_ok=True)
            raise
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    prep=sub.add_parser('prepare');prep.add_argument('--cache',type=Path,default=CACHE)
    compile=sub.add_parser('build');compile.add_argument('--cache',type=Path,default=CACHE);compile.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(argv)
    try:
        if args.command=='prepare':
            result=prepare(args.cache);print(encode({'result':'PINNED_BUILD_DEPENDENCIES_READY_NO_SERVER_ACTIONS','paths':{k:str(v) for k,v in result.items()}}).decode(),end='');return 0
        report=build(args.output,args.cache);print(encode({k:report[k] for k in ('result','compilation','self_test','release_gate')}).decode(),end='');return 2
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError,tarfile.TarError,zipfile.BadZipFile) as error:
        print('Runtime bridge build refused: '+str(error),file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
