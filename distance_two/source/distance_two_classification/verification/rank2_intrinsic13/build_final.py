"""Portable, dependency-complete build for the finite-sector proof tools."""
import argparse,hashlib,json,pathlib,subprocess
H=pathlib.Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--checked',type=pathlib.Path,required=True);p.add_argument('--gmp-include',type=pathlib.Path,required=True);p.add_argument('--gmp-library',type=pathlib.Path,required=True);p.add_argument('--output-dir',type=pathlib.Path,required=True);p.add_argument('--cxx',default='clang++');a=p.parse_args()
 assert sha(H/'normalize_pinned.cpp')=='79cc6b73aeb3b8e8194804b53b9453667a879b4528eb457f2ccca4b02b1910dc'
 checked=json.loads((a.checked/'build.json').read_bytes());lib=a.checked/'libbliss-checked.a';assert checked['library_sha256']==sha(lib)and checked['certificate_limit']==4294967292
 expected={pathlib.Path(r['source']).name:r['copy_sha256']for r in checked['checked_source_copies']if r['source'].endswith('.hh')}
 headers={x.name:sha(x)for x in(a.checked/'include/bliss').glob('*.hh')};assert headers==expected
 gmpheaders={x.name:sha(x)for x in a.gmp_include.glob('gmp*.h')};assert 'gmp.h'in gmpheaders
 sources={n:sha(H/n)for n in('build_final.py','kernel_general13.cpp','kernel_general.hpp','positive_equivalence.cpp','normalize_pinned.cpp')}
 a.output_dir.mkdir(parents=True,exist_ok=True)
 for source,name in [('kernel_general13.cpp','kernel-general13'),('positive_equivalence.cpp','positive-equivalence')]:
  output=a.output_dir/name;receipt=output.with_suffix('.build.json');assert not output.exists()and not receipt.exists();temporary=output.with_name('.'+name+'.building')
  cmd=[a.cxx,'-O3','-std=c++20','-DBLISS_USE_GMP','-I'+str(a.checked/'include'),'-I'+str(a.gmp_include),str(H/source),str(lib),str(a.gmp_library),'-o',str(output)]
  try:subprocess.run([*cmd[:-1],str(temporary)],check=True);temporary.replace(output)
  finally:temporary.unlink(missing_ok=True)
  receipt.write_text(json.dumps(dict(schema='d2-nonalternating13-proof-tool-build-v1',sources=sources,command=cmd,compiler=subprocess.check_output([a.cxx,'--version'],text=True).splitlines()[0],checked_build_sha256=sha(a.checked/'build.json'),checked_library_sha256=sha(lib),bliss_headers=headers,gmp_headers=gmpheaders,gmp_library_sha256=sha(a.gmp_library),binary_sha256=sha(output)),indent=2)+'\n')
if __name__=='__main__':main()
