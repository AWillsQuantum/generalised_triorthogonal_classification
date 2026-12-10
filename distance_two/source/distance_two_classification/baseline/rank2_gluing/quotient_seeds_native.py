"""Exact maximal seeds via the simultaneous action on pairs of quotient gluings."""
import argparse,json,sys
from collections import Counter
from itertools import product
from math import prod,comb
from pathlib import Path
from algebra import rref,rank,complement,combine,embed,intrinsic
from catalogues import sha,read,publish
from t1_seeds import native,support_order
from gluing_pairs_native import representatives
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(D2/'baseline/staged_production'));import process_control

def one(a,group,catalogue,actions):
 task=group['task'];t=group['t'];q=2*t;fibres=group['fibres'];sizes=list(map(len,fibres));assert task['k']==task['n']//2-t-2 and t in(1,2,3)
 blocks=[];files={}
 for m in sizes:
  p=a.blocks/f'n{m:02}-t{t:02}.json';assert sha(p)==catalogue['files'][p.name];v=read(p);assert v['t']==t and v['n']==m;blocks.append(v);files[p.name]=sha(p)
 mass=prod(b['minimum_weight4_labelled_mass']for b in blocks)*({1:6,2:720,3:1451520}[t])**2;inputs=[];pair_evidence=[]
 def physical(L):
  H=task['check_rows'];F=H+L;n=task['n'];assert rank(F)==len(F) and all((h&x&y).bit_count()%2==0 for h in H for x in F for y in F)
  assert len({sum((x>>j&1)<<i for i,x in enumerate(F))for j in range(n)})==n
  assert rank(sum(((x&y).bit_count()%2)<<i for i,y in enumerate(L))for x in L)==q
 for indices in product(*(range(len(b['codes']))for b in blocks)):
  codes=[b['codes'][i]for b,i in zip(blocks,indices)];act=[actions['records'][f'n{m:02}-t{t:02}.json:{i}']for m,i in zip(sizes,indices)]
  for c,v in zip(codes,act):assert c['rows']==v['rows']and c['quotient_basis']==v['quotient_basis']and c['automorphism_order']==v['automorphism_order']
  pairs=representatives(act);pair_evidence.append(dict(block_indices=list(indices),**pairs));Q=[c['quotient_basis']for c in codes];local=[embed(row,F)for c,F in zip(codes,fibres)for row in c['rows']]
  for maps in pairs['representatives']:
   A=maps['first'];B=maps['second'];glue=[embed(Q[0][i],fibres[0])^embed(combine(Q[1],A[i]),fibres[1])^embed(combine(Q[2],B[i]),fibres[2])for i in range(q)]
   L=complement(rref(local+glue),task['check_rows']);assert len(L)==task['k'];physical(L);inputs.append(L)
 folder=a.output/task['check_space_id'];folder.mkdir(parents=True,exist_ok=True)
 if inputs:v=native(a.worker,task,inputs,folder/'native.json',a.seconds);records=v['records'];assert v['footer']['support_order']==support_order(sizes)
 else:records=[]
 assert len({tuple(r['key'])for r in records})==len(records) and sum(r['orbit_size']for r in records)==mass
 raw=[]
 for r in records:
  physical(r['logical_rows']);assert r['orbit_size']*r['automorphism_order']==support_order(sizes)
  raw.append(dict(kind='raw_candidate',n=task['n'],k=task['k'],r=2,logical_rows=r['logical_rows'],check_rows=task['check_rows'],intrinsic_k=intrinsic(r['logical_rows']),d_Z=2,error_coefficient=sum(comb(m,2)for m in sizes),orbit_size=r['orbit_size']))
 proof=dict(schema='d2-rank2-quotient-gluing-seeds-v1',task=task,t=t,common_bilinear_rank=q,fibres=fibres,block_publication_sha256=sha(a.blocks/'publication.json'),block_catalogue_files=files,actions_sha256=sha(a.actions),plan_sha256=sha(a.plan),native_sha256=sha(a.worker),native_build_sha256=sha(a.worker.with_suffix('.build.json')),source_sha256={str(p.relative_to(D2)):sha(p)for p in(Path(__file__).resolve(),HERE/'algebra.py',HERE/'catalogues.py',HERE/'t1_seeds.py',HERE/'gluing_pairs_native.py',HERE/'pairs_native/pairs.cpp',HERE/'pairs_native/build.py')},quotient_pair_orbits=pair_evidence,raw_gluing_assignments=len(inputs),exact_labelled_seed_mass=mass,support_order=support_order(sizes),representatives=len(records),orbits=records,raw_candidates=raw,scope='Complete projective maximal common-rank2t stratum only. Higher/lower common ranks and descendants are separate; no full logical-level census is asserted.')
 publish(folder/'proof.json',proof);print(task['check_space_id'],len(inputs),len(records),dict(Counter(v['intrinsic_k']for v in raw)),flush=True);return task['check_space_id'],sha(folder/'proof.json')
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in('plan','blocks','actions','output'):p.add_argument(name,type=Path)
 p.add_argument('--worker',type=Path,default=D2/'baseline/selfdual_descent/build/worker');p.add_argument('--seconds',type=int,default=300);a=p.parse_args();assert __debug__;a.worker=a.worker.resolve();a.output.mkdir(parents=True,exist_ok=True)
 plan=read(a.plan);catalogue=read(a.blocks/'publication.json');actions=read(a.actions);assert catalogue['status']==actions['status']=='PASS' and actions['catalogue_publication_sha256']==sha(a.blocks/'publication.json')
 process_control.install_handlers();results=[one(a,g,catalogue,actions)for g in plan['groups']];publish(a.output/'publication.json',dict(schema='d2-rank2-quotient-gluing-publication-v1',status='PASS',plan_sha256=sha(a.plan),actions_sha256=sha(a.actions),proofs=dict(results)))
if __name__=='__main__':main()
