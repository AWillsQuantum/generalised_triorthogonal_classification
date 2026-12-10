"""Build the isolated fixed-record normalizer against the reviewed checked Bliss."""
import argparse,hashlib,json,os,pathlib,subprocess
H=pathlib.Path(__file__).resolve().parent
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--checked',type=pathlib.Path,required=True);p.add_argument('--gmp-include',type=pathlib.Path,required=True);p.add_argument('--gmp-library',type=pathlib.Path,required=True);p.add_argument('--output',type=pathlib.Path,required=True);p.add_argument('--cxx',default='c++');a=p.parse_args();assert sha(H/'normalize_pinned.cpp')=='79cc6b73aeb3b8e8194804b53b9453667a879b4528eb457f2ccca4b02b1910dc';library=a.checked/'libbliss-checked.a';proof=a.checked/'build.json';checked=json.loads(proof.read_bytes());assert checked['schema']=='d2-checked-bliss-library-build-v1' and checked['library_sha256']==sha(library) and 0<checked['certificate_limit']<=4294967292
 command=[a.cxx,'-O3','-std=c++20','-DBLISS_USE_GMP','-I'+str(a.checked/'include'),'-I'+str(a.gmp_include),str(H/'worker.cpp'),str(library),str(a.gmp_library),'-o',str(a.output)];identity=dict(command=command,compiler=subprocess.check_output([a.cxx,'--version'],text=True).splitlines()[0],sources={f:sha(H/f)for f in('worker.cpp','normalize_pinned.cpp','build.py')},bliss_sha256=sha(library),bliss_proof_sha256=sha(proof),bliss_headers={str(p.relative_to(a.checked/'include')):sha(p)for p in sorted((a.checked/'include').rglob('*.hh'))},gmp_sha256=sha(a.gmp_library));receipt=a.output.with_suffix('.build.json')
 if a.output.exists()or receipt.exists():
  old=json.loads(receipt.read_bytes());assert old['inputs']==identity and old['binary_sha256']==sha(a.output);return
 a.output.parent.mkdir(parents=True,exist_ok=True);temporary=a.output.with_name(a.output.name+'.building-'+str(os.getpid()))
 try:
  subprocess.run([*command[:-1],str(temporary)],check=True);body=json.dumps(dict(schema='d2-unit-native-normalization-build-v1',inputs=identity,binary_sha256=sha(temporary)),indent=2)+'\n';temporary.replace(a.output);receipt.write_text(body)
 finally:temporary.unlink(missing_ok=True)
if __name__=='__main__':main()
