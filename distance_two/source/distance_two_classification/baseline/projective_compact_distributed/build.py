"""Portable stream merger, binding its unchanged frozen key/decoder implementation."""
import argparse,hashlib,json,os,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--cxx',default='g++');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 sources={str(p.relative_to(HERE.parent)):sha(p)for p in(HERE/'stream.cpp',HERE/'build.py',HERE.parent/'projective_compact/compact.cpp')}
 original=(HERE.parent/'projective_compact/compact.cpp').read_bytes();marker=b'\nint main('
 if original.count(marker)!=1:raise ValueError('Frozen main boundary changed')
 generated=original.split(marker)[0]+b'\n'+(HERE/'stream.cpp').read_bytes();unit=a.output.with_suffix('.source.cpp')
 command=[a.cxx,'-O3','-std=c++20',str(unit),'-o',str(a.output)]
 identity=dict(command=command,compiler=subprocess.check_output([a.cxx,'--version'],text=True).splitlines()[0],sources=sources,generated_source_sha256=hashlib.sha256(generated).hexdigest())
 receipt=a.output.with_suffix('.build.json')
 if a.output.exists()or receipt.exists():
  old=json.loads(receipt.read_bytes())
  if old['inputs']!=identity or old['binary_sha256']!=sha(a.output):raise ValueError('Existing build differs')
  return
 a.output.parent.mkdir(parents=True,exist_ok=True);temp=a.output.with_name(a.output.name+'.building-'+str(os.getpid()))
 if unit.exists()and unit.read_bytes()!=generated:raise ValueError('Generated immutable source differs')
 if not unit.exists():unit.write_bytes(generated)
 try:subprocess.run([*command[:-1],str(temp)],check=True);temp.replace(a.output)
 finally:temp.unlink(missing_ok=True)
 receipt.write_text(json.dumps(dict(schema='d2-distributed-compact-build-v1',inputs=identity,binary_sha256=sha(a.output)),indent=2)+'\n')
if __name__=='__main__':main()
