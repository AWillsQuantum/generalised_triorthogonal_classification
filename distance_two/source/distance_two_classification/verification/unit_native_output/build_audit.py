"""Portable standalone independent audit build, without graph libraries."""
import argparse,hashlib,json,os,pathlib,subprocess
H=pathlib.Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=pathlib.Path,required=True);p.add_argument('--cxx',default='c++');a=p.parse_args()
 command=[a.cxx,'-O3','-std=c++20',str(H/'audit.cpp'),'-o',str(a.output)]
 identity=dict(command=command,compiler=subprocess.check_output([a.cxx,'--version'],text=True).splitlines()[0],sources={f:sha(H/f)for f in('audit.cpp','build_audit.py')})
 receipt=a.output.with_suffix('.build.json')
 if a.output.exists()or receipt.exists():
  old=json.loads(receipt.read_bytes());assert old['inputs']==identity and old['binary_sha256']==sha(a.output);return
 a.output.parent.mkdir(parents=True,exist_ok=True);temporary=a.output.with_name(a.output.name+'.building-'+str(os.getpid()))
 try:
  subprocess.run([*command[:-1],str(temporary)],check=True);body=json.dumps(dict(schema='d2-unit-native-normalization-audit-build-v1',inputs=identity,binary_sha256=sha(temporary)),indent=2)+'\n';temporary.replace(a.output);receipt.write_text(body)
 finally:temporary.unlink(missing_ok=True)
if __name__=='__main__':main()
