"""Build an exact block quotient automorphism helper from pinned dependencies."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--native',type=Path,default=ROOT/'code/code/native')
    p.add_argument('--native-build',type=Path,required=True)
    p.add_argument('--gmp-include',type=Path,required=True)
    p.add_argument('--gmp-library',type=Path,required=True)
    p.add_argument('--cxx',default='g++')
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    parent=HERE.parents[1]/'marked_layers/production-source-manifest.json'
    sources=json.loads(parent.read_text())['sources']
    for name,expected in sources.items():
        path=a.native/name.removeprefix('code/code/native/') if name.startswith('code/code/native/') else ROOT/name
        if digest(path)!=expected:raise ValueError('Changed reviewed dependency: '+name)
    sources={**sources,str(Path(__file__).resolve().relative_to(ROOT)):digest(Path(__file__)),
             str((HERE/'quotient.cpp').relative_to(ROOT)):digest(HERE/'quotient.cpp'),
             str((HERE.parents[1]/'unit_shards/label_space.hpp').relative_to(ROOT)):digest(HERE.parents[1]/'unit_shards/label_space.hpp')}
    objects=sorted(p for p in a.native_build.glob('*.o') if p.stem!='utsp_native' and not p.stem.startswith('bliss_'))
    verification=a.native_build/'verification.json'
    native_sources=json.loads(verification.read_text())['source_sha256']
    required={'build.py','vendor/bliss-0.77.zip'}
    required.update('src/'+path.stem+'.cpp'for path in objects)
    required.update(str(path.relative_to(a.native))for path in(a.native/'include/utsp').glob('*.hpp'))
    for source in required:
        assert native_sources[source]==digest(a.native/source)
    if not objects:raise ValueError('Missing native objects')
    command=[a.cxx,'-O3','-std=c++20','-pthread','-DUTSP_HAVE_BLISS','-DBLISS_USE_GMP',
             '-I'+str(a.native/'include'),'-I'+str(a.native_build/'include'),'-I'+str(a.gmp_include),
             str(HERE/'quotient.cpp'),*map(str,objects),str(a.native_build/'libbliss.a'),str(a.gmp_library),'-o',str(a.output)]
    identity=dict(command=command,compiler=subprocess.check_output([a.cxx,'--version'],text=True).splitlines()[0],
                  sources=sources,objects={str(p):digest(p)for p in objects},
                  bliss_library_sha256=digest(a.native_build/'libbliss.a'),gmp_library_sha256=digest(a.gmp_library),
                  bliss_headers_sha256={str(p.relative_to(a.native_build/'include')):digest(p)
                                        for p in sorted((a.native_build/'include/bliss').rglob('*')) if p.is_file()},
                  native_verification_sha256=digest(verification),parent_manifest_sha256=digest(parent))
    if not identity['bliss_headers_sha256']:raise ValueError('Missing extracted Bliss headers')
    receipt=a.output.with_suffix('.build.json')
    if a.output.exists() or receipt.exists():
        old=json.loads(receipt.read_text())
        if old['inputs']!=identity or old['binary_sha256']!=digest(a.output):raise ValueError('Existing immutable build differs')
        print(str(a.output)+' (verified)');return
    a.output.parent.mkdir(parents=True,exist_ok=True)
    temporary=a.output.with_name(a.output.name+'.building-'+str(os.getpid()))
    subprocess.run([*command[:-1],str(temporary)],check=True)
    temporary.replace(a.output)
    receipt.write_text(json.dumps(dict(schema='d2-block-quotient-action-build-v1',inputs=identity,binary_sha256=digest(a.output)),indent=2)+'\n')
    print(a.output)


if __name__=='__main__':main()
