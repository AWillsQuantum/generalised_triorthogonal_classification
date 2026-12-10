"""Isolated checked-library build; no existing normalizer source or key is changed."""
import argparse,hashlib,json,os,pathlib,subprocess
H=pathlib.Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--checked',type=pathlib.Path,required=True);p.add_argument('--gmp-include',type=pathlib.Path,required=True);p.add_argument('--gmp-library',type=pathlib.Path,required=True);p.add_argument('--output',type=pathlib.Path,required=True);p.add_argument('--cxx',default='clang++');a=p.parse_args()
 assert sha(H/'normalize_pinned.cpp')=='79cc6b73aeb3b8e8194804b53b9453667a879b4528eb457f2ccca4b02b1910dc'
 lib=a.checked/'libbliss-checked.a';b=json.loads((a.checked/'build.json').read_bytes());assert sha(lib)==b['library_sha256']
 command=[a.cxx,'-O3','-std=c++20','-DBLISS_USE_GMP','-I'+str(a.checked/'include'),'-I'+str(a.gmp_include),str(H/'kernel_general13.cpp'),str(lib),str(a.gmp_library),'-o',str(a.output)]
 identity=dict(command=command,compiler=subprocess.check_output([a.cxx,'--version'],text=True).splitlines()[0],sources={n:sha(H/n)for n in('kernel_general13.cpp','kernel_general.hpp','normalize_pinned.cpp','build_general.py')},checked_build_sha256=sha(a.checked/'build.json'),library_sha256=sha(lib),gmp_sha256=sha(a.gmp_library));receipt=a.output.with_suffix('.build.json');assert not a.output.exists()and not receipt.exists();a.output.parent.mkdir(parents=True,exist_ok=True);temporary=a.output.with_name('.'+a.output.name+'.building')
 try:subprocess.run([*command[:-1],str(temporary)],check=True);temporary.replace(a.output)
 finally:temporary.unlink(missing_ok=True)
 receipt.write_text(json.dumps(dict(schema='d2-nonalternating13-kernel-build-v1',inputs=identity,binary_sha256=sha(a.output)),indent=2)+'\n')
if __name__=='__main__':main()
