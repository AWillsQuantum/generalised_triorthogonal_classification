"""Constructive strict shortening of the six remaining r>=3 n30 candidates."""
import hashlib,json,sys
from collections import defaultdict
from itertools import combinations_with_replacement
from pathlib import Path
D2=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D2/'baseline/rank2_gluing'));from algebra import rank,intrinsic
sys.path.insert(0,str(D2/'baseline'));from run import solve_width
sys.path.insert(0,str(D2/'verification/projective_nonunit'));from audit30_raw import physical

def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def tensor(rows):return [(a&b&c).bit_count()%2 for a,b,c in combinations_with_replacement(rows,3)]
def publish(p,v):
 data=(json.dumps(v,indent=2,sort_keys=True)+'\n').encode()
 if p.exists():assert p.read_bytes()==data
 else:p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
evidence={};audits={}
for q in (11,12):
 p=D2/f'verification/unit_mid/q{q}-pareto-audit.json';v=read(p);assert v['status']=='PASS' and v['task']['n']==28 and v['task']['k']==q and v['task']['r']==1
 for rel,digest in v['evidence'].items():assert sha(D2/rel)==digest,(q,rel)
 audits[q]=v;evidence[str(p.relative_to(D2))]=sha(p)
p=D2/'results/through27-certification.json';assert read(p)['complete_within_scope'] and read(p)['maximum_input_length']==27;evidence[str(p.relative_to(D2))]=sha(p)
for rel in ('verification/alternating_reduction/PROOF.md','verification/alternating_reduction/STRICT_EVEN.md','verification/alternating_reduction/forced-pair-controls.json','verification/projective_nonunit/n30-pm-half-physical-audit.json','analysis/n30-projective-high-intrinsic.json'):
 evidence[rel]=sha(D2/rel)
source=read(D2/'analysis/n30-projective-high-intrinsic.json');out=[]
for entry in source:
 task=entry['task']
 if task['index']not in (3789,3790):continue
 q=task['k'];assert q in (11,12) and task['r']==3 and task['n']==30
 rawpath=D2/entry['raw_path'];values=[json.loads(l)for l in rawpath.open()];census=values.pop();capture=rawpath.parent/'complete.json';proof=read(capture)
 assert proof['levels'][rawpath.name]==sha(rawpath) and task in proof['inputs']['required_tasks']
 assert len(values)==entry['all_candidates']==census['nonzero_representatives'];assert sum(v['orbit_size']for v in values)==census['weighted_nonzero']
 witnesses=[]
 for idx,raw in enumerate(values):
  physical(raw);L=raw['logical_rows'];H=raw['check_rows'];assert raw['intrinsic_k']==q and len(L)==q and all((a&b).bit_count()%2==0 for a in L for b in L)
  z=next(h for h in H if h not in (0,(1<<30)-1));i=next(i for i in range(30)if z>>i&1);j=next(j for j in range(30)if not(z>>j&1))
  shifted=[r^(z if(r>>i^r>>j)&1 else 0)for r in L];assert tensor(shifted)==tensor(L)
  columns=defaultdict(list)
  for col in range(30):columns[sum((r>>col&1)<<a for a,r in enumerate(shifted))].append(col)
  assert any(i in positions and j in positions for positions in columns.values())
  keep=sorted(v[0]for v in columns.values()if len(v)%2);newL=[sum((r>>p&1)<<a for a,p in enumerate(keep))for r in shifted];n=len(keep);unit=(1<<n)-1
  assert n<=28 and n%2==0 and tensor(newL)==tensor(L) and rank(newL+[unit])==q+1 and intrinsic(newL)==q
  assert len({sum((r>>p&1)<<a for a,r in enumerate(newL))for p in range(n)})==n
  assert all((a&b).bit_count()%2==0 for a in newL+[unit]for b in newL+[unit])
  strings=[format(r,f'0{n}b')[::-1]for r in newL+[unit]];w,schedule=solve_width(strings,q);assert w==q+1
  reduced=dict(n=n,k=q,r=1,check_rows=[unit],logical_rows=newL,intrinsic_k=q,d_Z=2,error_coefficient=n*(n-1)//2)
  # Unit check forbids weight-one logical errors; distinct complete columns
  # ensure every two-column check collision has nonzero logical syndrome.
  assert n>=2 and q>0 and reduced['error_coefficient']>0
  witnesses.append(dict(candidate_index=idx,raw=raw,added_check=z,forced_pair=[i,j],kept_coordinates=keep,shortened=reduced,N=q+1,w=w,schedule=schedule,original_N=q+3,original_w_lower_bound=q+1,coverage='unit28_intrinsic_sector'if n==28 else'certified_through27'))
 out.append(dict(task=task,raw_path=entry['raw_path'],raw_sha256=sha(rawpath),capture_proof_sha256=sha(capture),projective_census=census,witnesses=witnesses,conclusion='Every nonzero projective candidate is strictly Pareto dominated by an exactly classified shorter protocol of the same output class and exact distance2.'))
assert len(out)==2 and sum(len(v['witnesses'])for v in out)==6
sources=[Path(__file__),D2/'baseline/rank2_gluing/algebra.py',D2/'baseline/run.py',D2/'verification/projective_nonunit/audit30_raw.py']
report=dict(schema='d2-n30-alternating-dominance-closure-v1',status='PASS',evidence=evidence,source_sha256={str(p.relative_to(D2)):sha(p)for p in sources},tasks=out,covered_task_indices=[3789,3790],dominated_candidates=6,dependency_satisfied=True,scope='Pareto coverage of two complete projective task levels at exact distance2. Original nonzero projective census is retained verbatim; no zero-census claim and no assertion of full length30 coverage. The shorter construction preserves all tensor coefficients, so no new output identifier is needed.')
p=D2/'results/n30-high-alternating-dominance.json';publish(p,report);print(p,[(v['task']['index'],[w['shortened']['n']for w in v['witnesses']])for v in out])
