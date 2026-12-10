"""Full raw-domain and downstream tensor/width regression through length sixteen."""
from pathlib import Path
import json,subprocess,os,sys,hashlib
HERE=Path(__file__).resolve().parent;base=HERE.parent
sys.path.insert(0,str(base))
from run import solve_width
env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs',D2_PREFIX_THREADS='1')
domain=json.loads((base/'check-spaces-through16.json').read_text())
report={'status':'PASS','checks':[]};levels=0;candidates=0
for h in domain['check_spaces']:
 n=h['n'];checks=h['check_rows'];q=n//2-len(checks)+1;comparison=[]
 for tag,worker in [('full',base/'raw-prefix-worker-q13'),('layers',HERE/'raw-worker-layers')]:
  process=subprocess.run([str(worker),str(n),str(q),*map(str,checks)],text=True,capture_output=True,check=True,env=env)
  records=[json.loads(x) for x in process.stdout.splitlines()]
  censuses=[x for x in records if x['kind']=='census'];raw=[x for x in records if x['kind']=='raw_candidate']
  inputs=''.join(' '.join(map(str,[c['n'],c['r'],c['k'],*c['check_rows'],*c['logical_rows']]))+'\n' for c in raw)
  result=subprocess.run([str(HERE/'audit-layers'),'records'],input=inputs,text=True,capture_output=True,check=True,env=env)
  canon=[json.loads(x) for x in result.stdout.splitlines()];signature={}
  for c,d in zip(raw,canon):
   tensor=subprocess.run([str(base/'tensor-worker-q13'),str(c['k']),*map(str,c['logical_rows'])],text=True,capture_output=True,check=True,env=env)
   tensor=json.loads(tensor.stdout)
   rows=[format(v,f'0{n}b')[::-1] for v in c['logical_rows']+c['check_rows']]
   width,_=solve_width(rows,c['k'])
   value={k:c[k] for k in ['n','r','k','intrinsic_k','d_Z','error_coefficient','orbit_size']};value.update(w=width,tensor=tensor)
   key=tuple(d['full_key'])
   if key in signature:raise RuntimeError('Duplicate canonical marked orbit')
   signature[key]=value
  comparison.append((censuses,signature))
 if comparison[0]!=comparison[1]:raise RuntimeError(f'Regression failed: {h}')
 levels+=len(comparison[0][0]);candidates+=len(comparison[0][1])
 report['checks'].append({'n':n,'checks':checks,'levels':len(comparison[0][0]),'candidate_orbits':len(comparison[0][1])})
report.update(levels=levels,candidate_orbits=candidates,domain_sha256=hashlib.sha256((base/'check-spaces-through16.json').read_bytes()).hexdigest(),binary_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [base/'raw-prefix-worker-q13',base/'tensor-worker-q13',HERE/'raw-worker-layers',HERE/'audit-layers']})
(HERE/'regression-through16.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='checks'}))
