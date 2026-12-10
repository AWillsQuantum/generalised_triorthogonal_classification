"""Build new immutable marked-layer raw and optionally checked q13 tensor workers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=HERE.parents[2]


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
    return h.hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--native',type=Path,default=ROOT/'code/code/native')
    p.add_argument('--native-build',type=Path,required=True)
    p.add_argument('--output-dir',type=Path,required=True)
    p.add_argument('--cxx',default='g++')
    p.add_argument('--gmp-include',type=Path)
    p.add_argument('--gmp-library',default='-lgmp')
    p.add_argument('--checked-bliss-build',type=Path)
    p.add_argument('--with-flag-checker',action='store_true')
    a=p.parse_args()
    manifest_path=HERE/'production-source-manifest.json'
    manifest=json.loads(manifest_path.read_text())
    for name,expected in manifest['sources'].items():
        prefix='code/code/native/'
        source=a.native/name[len(prefix):] if name.startswith(prefix) else ROOT/name
        if digest(source)!=expected:raise ValueError('Production source differs from reviewed manifest: '+name)
    objects=sorted(f for f in a.native_build.glob('*.o') if f.stem!='utsp_native' and not f.stem.startswith('bliss_'))
    if not objects or not (a.native_build/'libbliss.a').is_file():raise ValueError('Missing original native dependency build')
    native_receipt=a.native_build/'verification.json'
    native_evidence=json.loads(native_receipt.read_text())
    required={'build.py','vendor/bliss-0.77.zip'}
    required.update('src/'+f.stem+'.cpp' for f in objects)
    required.update(str(f.relative_to(a.native)) for f in (a.native/'include/utsp').glob('*.hpp'))
    for name in sorted(required):
        if native_evidence['source_sha256'].get(name)!=digest(a.native/name):
            raise ValueError('Pinned native-build source evidence differs: '+name)
    flags=['-O3','-std=c++20','-pthread','-DUTSP_HAVE_BLISS','-DBLISS_USE_GMP','-I'+str(a.native/'include')]
    if a.gmp_include:flags.append('-I'+str(a.gmp_include))
    units=[('raw-worker-layers',[HERE/'raw_worker_layers.cpp',HERE/'marked_code_canonical.cpp'],a.native_build/'include',a.native_build/'libbliss.a')]
    if a.with_flag_checker:
        units.append(('marked-flag-key',[HERE/'flag_keys.cpp',BASE/'prefix_native/marked_code_canonical.cpp'],a.native_build/'include',a.native_build/'libbliss.a'))
    if a.checked_bliss_build:
        lib=a.checked_bliss_build/'libbliss-checked.a';record_path=a.checked_bliss_build/'build.json'
        info=json.loads(record_path.read_text())
        if info['library_sha256']!=digest(lib):raise ValueError('Checked Bliss library hash mismatch')
        if info['certificate_limit']!=2**32-4:raise ValueError('Refusing a test-only reduced Bliss certificate limit')
        for source in info['checked_source_copies']:
            copied=a.checked_bliss_build/'include/bliss'/Path(source['source']).name
            if digest(copied)!=source['copy_sha256']:raise ValueError('Checked Bliss source copy changed')
        units.append(('tensor-worker-q13',[BASE/'staged_native/tensor_worker_q13.cpp'],a.checked_bliss_build/'include',lib))
    a.output_dir.mkdir(parents=True,exist_ok=True)
    compiler=subprocess.check_output([a.cxx,'--version'],text=True).splitlines()[0]
    for name,sources,include,library in units:
        output=a.output_dir/name;receipt=output.with_suffix('.build.json')
        command=[a.cxx,*flags,'-I'+str(include),*map(str,sources),*map(str,objects),str(library),a.gmp_library,'-o',str(output)]
        inputs=dict(command=command,compiler=compiler,production_manifest_sha256=digest(manifest_path),
                    sources=manifest['sources'],native_objects={str(f):digest(f) for f in objects},
                    native_build_verification_sha256=digest(native_receipt),
                    bliss_library_sha256=digest(library),bliss_headers={str(f):digest(f) for f in sorted((include/'bliss').glob('*.hh'))},
                    gmp_library_sha256=digest(a.gmp_library) if Path(a.gmp_library).is_file() else None)
        if name=='tensor-worker-q13':inputs['checked_bliss_build_manifest_sha256']=digest(a.checked_bliss_build/'build.json')
        if output.exists() or receipt.exists():
            if not output.exists() or not receipt.exists():raise ValueError('Incomplete prior immutable build: '+str(output))
            old=json.loads(receipt.read_text())
            if old['inputs']!=inputs or old['binary_sha256']!=digest(output):raise ValueError('Refusing to overwrite a different immutable build: '+str(output))
            print(str(output)+' (verified cached build)');continue
        temporary=output.with_name(output.name+'.building-'+str(os.getpid()))
        try:
            subprocess.run([*command[:-1],str(temporary)],check=True)
            temporary.replace(output)
        finally:
            if temporary.exists():temporary.unlink()
        record=dict(schema='d2-marked-layers-production-build-v1',inputs=inputs,binary_sha256=digest(output),
                    arithmetic='GMP exact',raw_scope=dict(maximum_n=28,maximum_k=13),
                    marked_code_key_scheme='invariant-weight-layers-v1' if name=='raw-worker-layers' else None,
                    output_tensor_schemes='unchanged lex<=6, pairing-product-graph-v1<=11, line-product-graph-v2<=13')
        temporary=receipt.with_name(receipt.name+'.tmp-'+str(os.getpid()))
        temporary.write_text(json.dumps(record,indent=2)+'\n');temporary.replace(receipt)
        print(output)


if __name__=='__main__':main()
