"""Build immutable small-spanning tensor grouper from pinned native objects and checked Bliss."""
import argparse,json,subprocess
from pathlib import Path
from common import sha,save
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--native',type=Path,default=ROOT/'code/code/native');p.add_argument('--native-build',type=Path,required=True);p.add_argument('--checked-bliss-build',type=Path,required=True);p.add_argument('--helpers-root',type=Path,default=HERE.parents[1]/'verification/spanning_tensor');p.add_argument('--output',type=Path,required=True);p.add_argument('--cxx',default='g++');p.add_argument('--gmp-include',type=Path);p.add_argument('--gmp-library',default='-lgmp');a=p.parse_args()
 objects=sorted(f for f in a.native_build.glob('*.o') if f.stem!='utsp_native' and not f.stem.startswith('bliss_'))
 if not objects:raise ValueError('No native objects')
 verification=a.native_build/'verification.json';old=json.loads(verification.read_text());required={'build.py','vendor/bliss-0.77.zip'}|{'src/'+f.stem+'.cpp' for f in objects}|{str(f.relative_to(a.native)) for f in (a.native/'include/utsp').glob('*.hpp')}
 for name in required:
  if old['source_sha256'].get(name)!=sha(a.native/name):raise ValueError('Pinned native source mismatch: '+name)
 checked=a.checked_bliss_build/'build.json';info=json.loads(checked.read_text());library=a.checked_bliss_build/'libbliss-checked.a'
 if info['library_sha256']!=sha(library) or info['certificate_limit']!=2**32-4:raise ValueError('Unverified or test-only Bliss archive')
 for item in info['checked_source_copies']:
  if sha(a.checked_bliss_build/'include/bliss'/Path(item['source']).name)!=item['copy_sha256']:raise ValueError('Checked Bliss source changed')
 flags=['-O3','-std=c++20','-pthread','-DUTSP_HAVE_BLISS','-DBLISS_USE_GMP','-I'+str(a.native/'include'),'-I'+str(a.checked_bliss_build/'include')]
 if a.gmp_include:flags.append('-I'+str(a.gmp_include))
 source=a.helpers_root/'group.cpp';command=[a.cxx,*flags,str(source),*map(str,objects),str(library),a.gmp_library,'-o',str(a.output)]
 inputs=dict(command=command,compiler=subprocess.check_output([a.cxx,'--version'],text=True).splitlines()[0],source_sha256=sha(source),builder_sha256=sha(__file__),common_sha256=sha(HERE/'common.py'),native_verification_sha256=sha(verification),native_sources={name:sha(a.native/name) for name in sorted(required)},native_objects={str(f):sha(f) for f in objects},checked_bliss_build_sha256=sha(checked),checked_bliss_library_sha256=sha(library),gmp_library_sha256=sha(a.gmp_library) if Path(a.gmp_library).is_file() else None)
 receipt=a.output.with_suffix('.build.json')
 if a.output.exists() or receipt.exists():
  if not a.output.exists() or not receipt.exists():raise ValueError('Incomplete existing immutable build')
  prior=json.loads(receipt.read_text())
  if prior['inputs']!=inputs or prior['binary_sha256']!=sha(a.output):raise ValueError('Existing immutable build differs')
  print(a.output);return
 a.output.parent.mkdir(parents=True,exist_ok=True);temporary=a.output.with_name(a.output.name+'.building')
 subprocess.run([*command[:-1],str(temporary)],check=True);temporary.replace(a.output)
 save(receipt,dict(schema='d2-compact-group-worker-build-v1',inputs=inputs,binary_sha256=sha(a.output)));print(a.output)


if __name__=='__main__':main()
