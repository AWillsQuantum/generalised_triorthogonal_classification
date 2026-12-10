"""Recanonicalize independent ascending n28 witnesses against complete t1 seeds."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
D2=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D2/'baseline/rank2_gluing'))
from algebra import rank
from catalogues import sha,read,publish
seed=D2/'results/rank2-gluing-n28-t2-large';pub=read(seed/'publication.json');assert pub['status']=='PASS'
worker=D2/'baseline/selfdual_descent/build/worker'
roots=[D2/'results/engaging/28-heavy-layers-3710647c1f344b6b/raw-cache']
roots+=sorted((D2/'results/engaging').glob('raw28-*/raw-cache'))
reports=[];missing=[]
for h,digest in pub['proofs'].items():
 p=seed/h/'proof.json';assert sha(p)==digest;proof=read(p);assert sha(worker)==proof['native_sha256'];task=proof['task']
 paths=[r/h/'q10.jsonl'for r in roots if(r/h/'q10.jsonl').exists()]
 if not paths:
  assert proof['representatives']==0;missing.append(h);continue
 signatures=[]
 for path in paths:
  rows=[json.loads(l)for l in path.open()];census=rows.pop();assert census['k']==10 and census['n']==28 and census['r']==2
  values=[v for v in rows if rank([sum(((a&b).bit_count()%2)<<j for j,b in enumerate(v['logical_rows']))for a in v['logical_rows']])==4]
  assert all(v['check_rows']==task['check_rows']for v in values)
  if values:
   result=subprocess.run([str(worker),'seed','28','10',*map(str,task['check_rows'])],input=''.join(' '.join(map(str,v['logical_rows']))+'\n'for v in values),text=True,capture_output=True,timeout=120,check=True)
   records=[json.loads(l)for l in result.stdout.splitlines()];footer=records.pop();assert footer['kind']=='complete' and footer['inputs']==len(values)
  else:records=[]
  signature=lambda rs:sorted((tuple(v['key']),v['automorphism_order'],v['orbit_size'])for v in rs)
  assert signature(records)==signature(proof['orbits']),(h,len(records),len(proof['orbits']))
  reports.append(dict(check_space_id=h,reference=str(path.relative_to(D2)),reference_sha256=sha(path),t2_representatives=len(values),seed_proof_sha256=digest))
out=dict(schema='d2-rank2-t2-independent-ascending-control-v1',status='PASS',producer_sha256=sha(Path(__file__)),seed_publication_sha256=sha(seed/'publication.json'),native_sha256=sha(worker),comparisons=reports,missing_zero_seed_controls=missing,scope='Exact full marked-code keys, automorphism orders and fixed-H orbit masses agree for every available complete ascending n28 q10 control restricted to common bilinear rank4. Empty seed groups without an existing raw control remain covered only by the separate seed proof.')
publish(Path(__file__).with_name('t2-large-n28-control.json'),out);print(len(reports),sum(v['t2_representatives']for v in reports),missing)
