import argparse,hashlib,json,pathlib,subprocess
H=pathlib.Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
p=argparse.ArgumentParser();p.add_argument('--output',type=pathlib.Path,required=True);p.add_argument('--cxx',default='c++');a=p.parse_args();assert not a.output.exists();a.output.parent.mkdir(parents=True,exist_ok=True);command=[a.cxx,'-O3','-std=c++20',str(H/'audit.cpp'),'-o',str(a.output)];subprocess.run(command,check=True);a.output.with_suffix('.build.json').write_text(json.dumps(dict(schema='d2-shortened-check-independent-build-v1',command=command,compiler=subprocess.check_output([a.cxx,'--version'],text=True).splitlines()[0],sources={n:sha(H/n)for n in('audit.cpp','build_audit.py')},binary_sha256=sha(a.output)),indent=2)+'\n')
