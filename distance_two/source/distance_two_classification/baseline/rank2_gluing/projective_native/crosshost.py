"""Literal same-input key, representative, group and incidence cross-host check."""
import hashlib,json,subprocess,sys
from pathlib import Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
worker,cases,out=map(Path,sys.argv[1:]);data=json.loads(cases.read_bytes());build=json.loads(worker.with_suffix('.build.json').read_bytes())
assert sha(worker)==build['binary_sha256'] and build['inputs']['sources']==data['source_sha256']
answers=[]
for case in data['cases']:
    cp=subprocess.run([str(worker),*case['argv']],input=case['stdin'],text=True,capture_output=True,timeout=120,check=True)
    assert cp.stdout==case['stdout']
    answers.append(dict(input_sha256=hashlib.sha256(case['stdin'].encode()).hexdigest(),output_sha256=hashlib.sha256(cp.stdout.encode()).hexdigest(),argv=case['argv']))
result=dict(schema='d2-rank2-projective-crosshost-control-v1',status='PASS',cases_sha256=sha(cases),native_sha256=sha(worker),native_build_sha256=sha(worker.with_suffix('.build.json')),producer_sha256=sha(Path(__file__).resolve()),cases=answers)
text=json.dumps(result,indent=2)+'\n'
if out.exists():assert out.read_text()==text
else:out.parent.mkdir(parents=True,exist_ok=True);out.write_text(text)
print('PASS',len(answers),flush=True)
