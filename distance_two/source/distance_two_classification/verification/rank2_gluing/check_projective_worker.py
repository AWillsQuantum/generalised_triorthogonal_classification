"""Exact rank2 projective-only native control against full ascending/downward flags."""
import json,hashlib,subprocess,time
from pathlib import Path
D2=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
worker=D2/'baseline/rank2_gluing/projective_native/build/worker';assert read(worker.with_suffix('.build.json'))['binary_sha256']==sha(worker);results=[]
for seedrel,descentrel in [('rank2-gluing-n28-t1-v2/n28-r2-c6d3f8af782241c1','rank2-gluing-control28-descend'),('rank2-gluing-n28-t2-six-v2/n28-r2-e1dd5ba13820b8b8','rank2-gluing-control28-t2-descend')]:
 seed=read(D2/'results'/seedrel/'proof.json');parents=seed['orbits'];task=seed['task'];n=task['n'];H=task['check_rows'];folder=D2/'results'/descentrel;pub=read(folder/'publication.json')
 for k in range(task['k']-1,0,-1):
  p=folder/f'q{k:02}-proof.json';assert sha(p)==pub['proofs'][str(k)];old=read(p)
  if not parents:assert not old['projective_orbits'];continue
  payload=''.join(' '.join(map(str,v['logical_rows']))+'\n'for v in parents);start=time.monotonic()
  cp=subprocess.run([str(worker),'down',str(n),str(k+1),*map(str,H)],input=payload,text=True,capture_output=True,timeout=120,check=True);rows=[json.loads(l)for l in cp.stdout.splitlines()];footer=rows.pop()
  assert footer['kind']=='projective_complete'and footer['input_orbits']==footer['input_projective_orbits']==len(parents)
  assert footer['input_projective_mass']==sum(v['orbit_size']for v in parents)
  assert len(rows)==footer['distinct_projective_orbits']==old['projective_representatives']
  assert [{a:b for a,b in v.items()if a!='kind'}for v in rows]==old['projective_orbits']
  syndrome=[sum((h>>j&1)<<i for i,h in enumerate(H))for j in range(n)];admissible=weighted=0
  for parent in parents:
   L=parent['logical_rows'];cols=[sum((r>>j&1)<<i for i,r in enumerate(L))for j in range(n)];forbidden={cols[i]^cols[j]for i in range(n)for j in range(i+1,n)if syndrome[i]==syndrome[j]};assert 0 not in forbidden
   count=2**(k+1)-1-len(forbidden);admissible+=count;weighted+=count*parent['orbit_size']
  assert footer['admissible_functionals']==admissible and footer['weighted_incidence']==weighted
  results.append(dict(n=n,k=k,reference_proof_sha256=sha(p),input_orbits=len(parents),projective_orbits=len(rows),exact_representatives=True,seconds=time.monotonic()-start));parents=old['projective_orbits']
report=dict(status='PASS',producer_sha256=sha(Path(__file__).resolve()),native_sha256=sha(worker),build_sha256=sha(worker.with_suffix('.build.json')),source_sha256=sha(worker.parents[1]/'worker.cpp'),original_unit_worker_sha256=sha(D2/'baseline/projective_descent/worker.cpp'),levels=results,projective_flags=sum(v['projective_orbits']for v in results),scope='Every complete nonempty-parent level agrees literally with the original full-native control, and all admissible hyperplane and weighted incidence counts are independently reconstructed using equal-check-syndrome pairs.')
out=Path(__file__).with_name('projective-worker-control.json');assert not out.exists();out.write_text(json.dumps(report,indent=2)+'\n');print(report['projective_flags'],len(results))
