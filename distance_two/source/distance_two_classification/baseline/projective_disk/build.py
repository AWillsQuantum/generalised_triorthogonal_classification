"""Build the standalone projective physical validator; no graph key changes."""
import argparse, hashlib, json, os, subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--cxx',default='g++');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 command=[a.cxx,'-O3','-std=c++20',str(HERE/'physical.cpp'),'-o',str(a.output)]
 identity=dict(command=command,compiler=subprocess.check_output([a.cxx,'--version'],text=True).splitlines()[0],sources={x.name:sha(x)for x in[HERE/'physical.cpp',Path(__file__).resolve()]})
 receipt=a.output.with_suffix('.build.json')
 if a.output.exists()or receipt.exists():
  old=json.loads(receipt.read_bytes());assert old['inputs']==identity and old['binary_sha256']==sha(a.output);print(a.output,'verified');return
 a.output.parent.mkdir(parents=True,exist_ok=True);temp=a.output.with_name(a.output.name+'.building-'+str(os.getpid()));subprocess.run([*command[:-1],str(temp)],check=True);temp.replace(a.output)
 receipt.write_text(json.dumps(dict(schema='d2-projective-physical-build-v1',inputs=identity,binary_sha256=sha(a.output)),indent=2)+'\n');print(a.output)
if __name__=='__main__':main()
