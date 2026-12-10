"""Build a portable bounded external sorter/decoder with no canonicalizer imports."""
import argparse,hashlib,json,os,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--cxx',default='g++');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 command=[a.cxx,'-O3','-std=c++20',str(HERE/'compact.cpp'),'-o',str(a.output)]
 identity=dict(command=command,compiler=subprocess.check_output([a.cxx,'--version'],text=True).splitlines()[0],sources={name:sha(HERE/name)for name in('compact.cpp','build.py')})
 receipt=a.output.with_suffix('.build.json')
 if a.output.exists()or receipt.exists():
  old=json.loads(receipt.read_bytes())
  if old['inputs']!=identity or old['binary_sha256']!=sha(a.output):raise ValueError('Existing immutable build differs')
  print(a.output,'verified');return
 a.output.parent.mkdir(parents=True,exist_ok=True);temporary=a.output.with_name(a.output.name+'.building-'+str(os.getpid()))
 try:subprocess.run([*command[:-1],str(temporary)],check=True);temporary.replace(a.output)
 finally:temporary.unlink(missing_ok=True)
 receipt.write_text(json.dumps(dict(schema='d2-projective-compact-build-v1',inputs=identity,binary_sha256=sha(a.output)),indent=2)+'\n');print(a.output)
if __name__=='__main__':main()
