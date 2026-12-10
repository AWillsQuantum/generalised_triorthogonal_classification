"""Portable dependency-free exact tensor-key collection build."""
import argparse,hashlib,json,os,pathlib,subprocess
H=pathlib.Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=pathlib.Path,required=True);p.add_argument('--cxx',default='c++');a=p.parse_args();sources={x:sha(H/x)for x in('collect.cpp','build_collect.py')};cmd=[a.cxx,'-O3','-std=c++20',str(H/'collect.cpp'),'-o',str(a.output)];identity=dict(sources=sources,command=cmd,compiler=subprocess.check_output([a.cxx,'--version'],text=True).splitlines()[0]);receipt=a.output.with_suffix('.build.json')
 if a.output.exists()or receipt.exists():
  old=json.loads(receipt.read_bytes());assert old['inputs']==identity and old['binary_sha256']==sha(a.output);return
 a.output.parent.mkdir(parents=True,exist_ok=True);temp=a.output.with_name('.'+a.output.name+'.'+str(os.getpid()))
 try:
  subprocess.run([*cmd[:-1],str(temp)],check=True);temp.replace(a.output);receipt.write_text(json.dumps(dict(schema='d2-native-output-collector-build-v1',inputs=identity,binary_sha256=sha(a.output)),indent=2)+'\n')
 finally:temp.unlink(missing_ok=True)
if __name__=='__main__':main()
