"""Exact rank2,t1 maximal projective seeds from complete block codes and all36 gluings."""
import argparse,hashlib,json,os,signal,subprocess,sys,time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from math import factorial,prod,comb
from pathlib import Path
from algebra import rref,rank,complement,combine,embed,intrinsic,sp2
from catalogues import sha,read,packed,publish
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(D2/'baseline/staged_production'));import process_control

def support_order(sizes):return prod(factorial(m)for m in sizes)*prod(factorial(c)for c in Counter(sizes).values())
def physical(task,rows):
 n=task['n'];H=task['check_rows'];full=H+rows;k=len(rows)
 assert len(full)==rank(full) and all((h&a&b).bit_count()%2==0 for h in H for a in full for b in full)
 assert len({sum((row>>j&1)<<i for i,row in enumerate(full))for j in range(n)})==n
 assert rank([sum(((a&b).bit_count()%2)<<j for j,b in enumerate(rows))for a in rows])==2
 assert all(row.bit_count()%2==0 for row in rows)
 return intrinsic(rows)
def native(worker,task,inputs,output,seconds):
 n=task['n'];k=task['k'];checks=task['check_rows'];data=''.join(' '.join(map(str,row))+'\n'for row in inputs)
 identity=dict(worker_sha256=sha(worker),n=n,k=k,checks=checks,input_sha256=hashlib.sha256(data.encode()).hexdigest(),input_count=len(inputs))
 if output.exists():
  value=read(output);assert value['inputs']==identity;return value
 start=time.monotonic();proc=process_control.start([str(worker),'seed',str(n),str(k),*map(str,checks)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,separate_group=True)
 try:
  stdout,stderr=proc.communicate(input=data,timeout=seconds)
  if proc.returncode:raise RuntimeError(stderr[-3000:])
 finally:
  try:os.killpg(proc.pid,signal.SIGKILL)
  except ProcessLookupError:pass
  proc.wait();process_control.finished(proc)
 values=[json.loads(line)for line in stdout.splitlines()];footer=values.pop();assert footer['kind']=='complete' and footer['inputs']==len(inputs) and footer['distinct']==len(values)
 value=dict(inputs=identity,records=values,footer=footer,elapsed_seconds=time.monotonic()-start);publish(output,value);return value

def one(args,group,catalogue_pub):
 task=group['task'];n=task['n'];fibres=group['fibres'];sizes=list(map(len,fibres));assert task['r']==2 and task['k']==n//2-3 and group['t']==1
 blocks=[];files={}
 for size in sizes:
  if size<4:
   assert size==2
   blocks.append(dict(n=size,t=1,dimension=0,codes=[],minimum_weight4_labelled_mass=0,obstruction='The even subspace modulo the unit has dimension m-2=0, so it cannot contain a rank-two common form.'))
   continue
  path=args.blocks/f'n{size:02}-t01.json';assert sha(path)==catalogue_pub['files'][path.name]
  value=read(path);assert value['n']==size and value['t']==1 and value['dimension']==size//2-1
  blocks.append(value);files[path.name]=sha(path)
 mass=prod(block['minimum_weight4_labelled_mass']for block in blocks)*36
 inputs=[];matrices=sp2()
 for codes in product(*(block['codes']for block in blocks)):
  local=[embed(row,positions)for code,positions in zip(codes,fibres)for row in code['rows']]
  Q=[code['quotient_basis']for code in codes];assert all(len(q)==2 for q in Q)
  for A,B in product(matrices,repeat=2):
   glue=[embed(Q[0][i],fibres[0])^embed(combine(Q[1],A[i]),fibres[1])^embed(combine(Q[2],B[i]),fibres[2])for i in range(2)]
   rows=complement(rref(local+glue),task['check_rows']);assert len(rows)==task['k'];physical(task,rows);inputs.append(rows)
 folder=args.output/task['check_space_id'];folder.mkdir(parents=True,exist_ok=True)
 if inputs:value=native(args.worker,task,inputs,folder/'native.json',args.seconds);records=value['records'];assert value['footer']['support_order']==support_order(sizes)
 else:records=[]
 assert len({tuple(r['key'])for r in records})==len(records)
 assert sum(r['orbit_size']for r in records)==mass
 raw=[]
 for r in records:
  assert r['automorphism_order']*r['orbit_size']==support_order(sizes)
  q=physical(task,r['logical_rows']);assert q>0
  raw.append(dict(kind='raw_candidate',n=n,k=task['k'],r=2,check_rows=task['check_rows'],logical_rows=r['logical_rows'],intrinsic_k=q,d_Z=2,error_coefficient=sum(comb(m,2)for m in sizes),orbit_size=r['orbit_size']))
 proof=dict(schema='d2-rank2-maximal-common-rank-seeds-v1',task=task,t=1,common_bilinear_rank=2,physical_rank=n//2-1,fibres=fibres,block_catalogue_files=files,block_publication_sha256=sha(args.blocks/'publication.json'),plan_sha256=sha(args.plan),native_sha256=sha(args.worker),native_build_sha256=sha(args.worker.with_suffix('.build.json')),producer_sha256=sha(Path(__file__)),algebra_sha256=sha(HERE/'algebra.py'),gluing_matrices=matrices,raw_gluing_assignments=len(inputs),exact_labelled_seed_mass=mass,support_order=support_order(sizes),representatives=len(records),orbits=records,raw_candidates=raw,scope='Complete projective maximal common-bilinear-rank2 seed stratum only. This is not the complete isotropic or full logical-level census; other common ranks are separate.')
 publish(folder/'proof.json',proof)
 print(task['check_space_id'],len(inputs),len(records),dict(Counter(v['intrinsic_k']for v in raw)),flush=True)
 return task['check_space_id'],sha(folder/'proof.json'),len(records)

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('plan','blocks','output'):p.add_argument(name,type=Path)
 p.add_argument('--worker',type=Path,default=D2/'baseline/selfdual_descent/build/worker');p.add_argument('--workers',type=int,default=2);p.add_argument('--seconds',type=int,default=600)
 a=p.parse_args();assert __debug__ and a.workers>0;a.worker=a.worker.resolve();a.output.mkdir(parents=True,exist_ok=True)
 assert sha(a.worker)==read(a.worker.with_suffix('.build.json'))['binary_sha256'];plan=read(a.plan);assert plan['schema']=='d2-rank2-gluing-seed-plan-v1' and plan['t']==1
 assert all(sha(D2/name)==digest for name,digest in plan['source_sha256'].items());catalogue=read(a.blocks/'publication.json');assert catalogue['status']=='PASS'
 assert catalogue['native_sha256']==sha(a.worker) and all(sha(D2/name)==digest for name,digest in catalogue['source_sha256'].items())
 process_control.install_handlers()
 with ThreadPoolExecutor(max_workers=a.workers)as pool:results=list(pool.map(lambda g:one(a,g,catalogue),plan['groups']))
 publish(a.output/'publication.json',dict(schema='d2-rank2-t1-seed-publication-v1',status='PASS',n=plan['n'],plan_sha256=sha(a.plan),block_publication_sha256=sha(a.blocks/'publication.json'),native_sha256=sha(a.worker),source_sha256={str(p.relative_to(D2)):sha(p)for p in(Path(__file__),HERE/'algebra.py',HERE/'catalogues.py')},groups=len(results),seed_orbits=sum(c for _,_,c in results),proofs={h:d for h,d,c in results}))
if __name__=='__main__':main()
