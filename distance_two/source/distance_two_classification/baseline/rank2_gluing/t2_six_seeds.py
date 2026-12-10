"""Complete common-rank4 seeds when a size6 fibre supplies full Sp4 symmetry."""
import argparse,json,sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from math import prod,comb
from pathlib import Path
from algebra import rref,rank,complement,combine,embed,intrinsic
from catalogues import sha,read,publish
from t1_seeds import native,support_order
from symplectic4 import matrices
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(D2/'baseline/staged_production'));import process_control

def physical(task,rows):
 H=task['check_rows'];full=H+rows;n=task['n'];assert rank(full)==len(full) and all((h&a&b).bit_count()%2==0 for h in H for a in full for b in full)
 assert len({sum((r>>j&1)<<i for i,r in enumerate(full))for j in range(n)})==n
 assert all(r.bit_count()%2==0 for r in rows)
 assert rank([sum(((a&b).bit_count()%2)<<j for j,b in enumerate(rows))for a in rows])==4
 return intrinsic(rows)
def one(args,group,catalogue_pub):
 task=group['task'];fibres=group['fibres'];sizes=list(map(len,fibres));assert task['r']==2 and task['k']==task['n']//2-4 and sizes[0]==6 and group['t']==2
 blocks=[];files={}
 for size in sizes:
  if size<6 or (min(sizes)<6 and size!=6):blocks.append(dict(codes=[],minimum_weight4_labelled_mass=0));continue
  path=args.blocks/f'n{size:02}-t02.json';assert sha(path)==catalogue_pub['files'][path.name];value=read(path)
  assert value['n']==size and value['t']==2 and value['dimension']==size//2-2
  blocks.append(value);files[path.name]=sha(path)
 assert len(blocks[0]['codes'])==1 and blocks[0]['codes'][0]['rows']==[63]
 mass=prod(b['minimum_weight4_labelled_mass']for b in blocks)*720**2;inputs=[];all_matrices=matrices()
 for codes in product(*(b['codes']for b in blocks)):
  local=[embed(row,positions)for code,positions in zip(codes,fibres)for row in code['rows']];Q=[c['quotient_basis']for c in codes];assert all(len(q)==4 for q in Q)
  # S6 acts faithfully on even(6)/unit(6), hence has order720=|Sp4(2)|.
  # Its right action simultaneously sends (A,B) to (I,B A^-1). Therefore
  # fixing the first gluing to I and exhausting every second map is complete.
  for B in all_matrices:
   glue=[embed(Q[0][i],fibres[0])^embed(Q[1][i],fibres[1])^embed(combine(Q[2],B[i]),fibres[2])for i in range(4)]
   rows=complement(rref(local+glue),task['check_rows']);assert len(rows)==task['k'];physical(task,rows);inputs.append(rows)
 folder=args.output/task['check_space_id'];folder.mkdir(parents=True,exist_ok=True)
 if inputs:value=native(args.worker,task,inputs,folder/'native.json',args.seconds);records=value['records'];assert value['footer']['support_order']==support_order(sizes)
 else:records=[]
 assert len({tuple(v['key'])for v in records})==len(records) and sum(v['orbit_size']for v in records)==mass
 raw=[]
 for r in records:
  assert r['orbit_size']*r['automorphism_order']==support_order(sizes);q=physical(task,r['logical_rows']);assert q>0
  raw.append(dict(kind='raw_candidate',n=task['n'],k=task['k'],r=2,check_rows=task['check_rows'],logical_rows=r['logical_rows'],intrinsic_k=q,d_Z=2,error_coefficient=sum(comb(m,2)for m in sizes),orbit_size=r['orbit_size']))
 proof=dict(schema='d2-rank2-maximal-common-rank-seeds-v1',task=task,t=2,common_bilinear_rank=4,physical_rank=task['n']//2-2,fibres=fibres,block_catalogue_files=files,block_publication_sha256=sha(args.blocks/'publication.json'),plan_sha256=sha(args.plan),native_sha256=sha(args.worker),native_build_sha256=sha(args.worker.with_suffix('.build.json')),producer_sha256=sha(Path(__file__)),algebra_sha256=sha(HERE/'algebra.py'),source_sha256={str(p.relative_to(D2)):sha(p)for p in(Path(__file__),HERE/'algebra.py',HERE/'catalogues.py',HERE/'t1_seeds.py',HERE/'symplectic4.py',D2/'baseline/staged_production/process_control.py')},reference_six_fibre_full_symplectic_action=True,second_gluing_matrices=all_matrices,raw_gluing_assignments=len(inputs),exact_labelled_seed_mass=mass,support_order=support_order(sizes),representatives=len(records),orbits=records,raw_candidates=raw,scope='Complete projective maximal common-rank4 stratum. A size6 fibre forces common rank4 in every projective descendant. This is not a full isotropic census.')
 publish(folder/'proof.json',proof);print(task['check_space_id'],len(inputs),len(records),dict(Counter(v['intrinsic_k']for v in raw)),flush=True);return task['check_space_id'],sha(folder/'proof.json'),len(records)
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in('plan','blocks','output'):p.add_argument(name,type=Path)
 p.add_argument('--worker',type=Path,default=D2/'baseline/selfdual_descent/build/worker');p.add_argument('--workers',type=int,default=2);p.add_argument('--seconds',type=int,default=600);a=p.parse_args();assert __debug__;a.worker=a.worker.resolve();a.output.mkdir(parents=True,exist_ok=True)
 plan=read(a.plan);assert plan['t']==2 and all(sha(D2/name)==d for name,d in plan['source_sha256'].items());catalogue=read(a.blocks/'publication.json');assert catalogue['status']=='PASS' and catalogue['native_sha256']==sha(a.worker)
 assert all(sha(D2/name)==d for name,d in catalogue['source_sha256'].items());process_control.install_handlers()
 with ThreadPoolExecutor(max_workers=a.workers)as pool:results=list(pool.map(lambda g:one(a,g,catalogue),plan['groups']))
 publish(a.output/'publication.json',dict(schema='d2-rank2-t2-six-seed-publication-v1',status='PASS',n=plan['n'],plan_sha256=sha(a.plan),block_publication_sha256=sha(a.blocks/'publication.json'),native_sha256=sha(a.worker),source_sha256={str(p.relative_to(D2)):sha(p)for p in(Path(__file__),HERE/'symplectic4.py',HERE/'algebra.py',HERE/'catalogues.py',HERE/'t1_seeds.py')},groups=len(results),seed_orbits=sum(c for _,_,c in results),proofs={h:d for h,d,c in results}))
if __name__=='__main__':main()
