"""Build the independent streaming union audit; no producer scientific imports."""
import argparse,hashlib,json,os,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
PIN='0cc976678e6817552593755ec504b9d7a26b58698475f34cc9d8c13012dba6bb'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--cxx',default='g++');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 if sha(HERE/'physical_pinned.cpp')!=PIN:raise ValueError('Pinned independent physical implementation changed')
 command=[a.cxx,'-O3','-std=c++20',str(HERE/'audit.cpp'),'-o',str(a.output)]
 inputs=dict(command=command,compiler=subprocess.check_output([a.cxx,'--version'],text=True).splitlines()[0],sources={name:sha(HERE/name)for name in('audit.cpp','physical_pinned.cpp','build.py')})
 receipt=a.output.with_suffix('.build.json')
 if a.output.exists()or receipt.exists():
  old=json.loads(receipt.read_bytes())
  if old['inputs']!=inputs or old['binary_sha256']!=sha(a.output):raise ValueError('Different immutable independent audit build')
  print('verified',a.output);return
 a.output.parent.mkdir(parents=True,exist_ok=True);temporary=a.output.with_name(a.output.name+'.building-'+str(os.getpid()))
 try:subprocess.run([*command[:-1],str(temporary)],check=True);temporary.replace(a.output)
 finally:temporary.unlink(missing_ok=True)
 receipt.write_text(json.dumps(dict(schema='d2-projective-sorted-union-independent-build-v1',inputs=inputs,binary_sha256=sha(a.output)),indent=2)+'\n');print(a.output)
if __name__=='__main__':main()
