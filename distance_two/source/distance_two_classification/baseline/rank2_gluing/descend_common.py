"""Exact projective descendants of complete maximal common-rank seed flags."""
import argparse,hashlib,json,os,signal,subprocess,sys,time
from pathlib import Path
from math import comb
from algebra import rank,intrinsic
from catalogues import sha,read,publish
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(D2/'baseline/staged_production'));import process_control

def projective(n,H,L):return len({sum((row>>j&1)<<i for i,row in enumerate(H+L))for j in range(n)})==n

def down(args,task,parents,folder,k):
 data=''.join(' '.join(map(str,v['logical_rows']))+'\n'for v in parents)
 identity=dict(worker_sha256=sha(args.worker),n=task['n'],parent_k=k+1,check_rows=task['check_rows'],input_sha256=hashlib.sha256(data.encode()).hexdigest(),input_count=len(parents))
 path=folder/f'q{k:02}-native.json'
 if path.exists():value=read(path);assert value['inputs']==identity;return value
 start=time.monotonic()
 if parents:
  proc=process_control.start([str(args.worker),'down',str(task['n']),str(k+1),*map(str,task['check_rows'])],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,separate_group=True)
  try:
   output,error=proc.communicate(input=data,timeout=args.seconds)
   if proc.returncode:raise RuntimeError(error[-3000:])
  finally:
   try:os.killpg(proc.pid,signal.SIGKILL)
   except ProcessLookupError:pass
   proc.wait();process_control.finished(proc)
  records=[json.loads(l)for l in output.splitlines()];footer=records.pop();assert footer['kind']=='complete' and footer['inputs']==len(parents) and footer['distinct']==len(records)
 else:records=[];footer=dict(kind='empty_complete_parent_set',inputs=0,distinct=0)
 value=dict(inputs=identity,records=records,footer=footer,elapsed_seconds=time.monotonic()-start);publish(path,value);return value

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('seed_proof',type=Path);p.add_argument('output',type=Path);p.add_argument('--minimum-k',type=int,default=1);p.add_argument('--seconds',type=int,default=300);p.add_argument('--worker',type=Path,default=D2/'baseline/selfdual_descent/build/worker');a=p.parse_args();assert __debug__;a.worker=a.worker.resolve()
 seed=read(a.seed_proof);assert seed['schema']=='d2-rank2-maximal-common-rank-seeds-v1' and seed['t']in (1,2) and sha(a.worker)==seed['native_sha256']
 assert sha(a.worker.with_suffix('.build.json'))==seed['native_build_sha256'];assert seed['producer_sha256']==sha(HERE/('t1_seeds.py'if seed['t']==1 else't2_six_seeds.py')) and seed['algebra_sha256']==sha(HERE/'algebra.py')
 task=seed['task'];n=task['n'];H=task['check_rows'];sizes=list(map(len,seed['fibres']));a.output.mkdir(parents=True,exist_ok=True);assert 1<=a.minimum_k<task['k']
 source_hashes={str(p.relative_to(D2)):sha(p)for p in(Path(__file__),HERE/'algebra.py',HERE/'catalogues.py',D2/'baseline/staged_production/process_control.py')}
 parents=seed['orbits'];parent_path=a.seed_proof;proofs={};complete_projective=((4 in sizes and seed['t']==1)or(6 in sizes and seed['t']==2));common_rank=2*seed['t']
 process_control.install_handlers()
 for k in range(task['k']-1,a.minimum_k-1,-1):
  value=down(a,task,parents,a.output,k);selected=[];raw=[]
  assert len({tuple(v['key'])for v in value['records']})==len(value['records'])
  for v in value['records']:
   L=v['logical_rows'];assert len(L)==k and rank(H+L)==k+2 and all((h&b&c).bit_count()%2==0 for h in H for b in H+L for c in H+L)
   assert v['automorphism_order']*v['orbit_size']==seed['support_order']
   if not projective(n,H,L):continue
   B=rank([sum(((b&c).bit_count()%2)<<j for j,c in enumerate(L))for b in L]);assert B<=common_rank
   if complete_projective:assert B==common_rank
   selected.append(v);q=intrinsic(L)
   if q:raw.append(dict(kind='raw_candidate',n=n,k=k,r=2,check_rows=H,logical_rows=L,intrinsic_k=q,d_Z=2,error_coefficient=sum(comb(m,2)for m in sizes),orbit_size=v['orbit_size']))
  proof=dict(schema='d2-rank2-projective-descent-level-v1',check_space_id=task['check_space_id'],n=n,r=2,k=k,check_rows=H,source_sha256=source_hashes,seed_proof_sha256=sha(a.seed_proof),parent_proof_sha256=sha(parent_path),native_record_sha256=sha(a.output/f'q{k:02}-native.json'),native_sha256=sha(a.worker),native_build_sha256=sha(a.worker.with_suffix('.build.json')),complete_projective_level=complete_projective,all_generated_children=len(value['records']),projective_representatives=len(selected),weighted_projective=sum(v['orbit_size']for v in selected),nonzero_representatives=len(raw),weighted_nonzero=sum(v['orbit_size']for v in raw),projective_orbits=selected,raw_candidates=raw,scope='Full marked-key dedup of every projective child of the stated complete parent union. This covers the complete projective level only when a size-four or size-six syndrome fibre forces the stated common rank; otherwise it is a partial discovery stratum. Zero-output projective intermediates are retained. No full isotropic census is asserted.')
  path=a.output/f'q{k:02}-proof.json';publish(path,proof);proofs[str(k)]=sha(path);parents=selected;parent_path=path;print(k,len(value['records']),len(selected),len(raw),value['elapsed_seconds'],flush=True)
 publish(a.output/'publication.json',dict(schema='d2-rank2-projective-descent-publication-v1',status='PASS',seed_proof_sha256=sha(a.seed_proof),minimum_k=a.minimum_k,maximum_k=task['k']-1,check_space_id=task['check_space_id'],complete_projective_levels=complete_projective,proofs=proofs,source_sha256=source_hashes))
if __name__=='__main__':main()
