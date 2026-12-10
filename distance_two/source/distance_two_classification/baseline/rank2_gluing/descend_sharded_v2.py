"""Exact projective descendants of complete maximal common-rank seed flags."""
import argparse,hashlib,json,os,signal,subprocess,sys,time
from pathlib import Path
from math import comb
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
from algebra import rank,intrinsic
from catalogues import sha,read,publish
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(D2/'baseline/staged_production'));import process_control

def projective(n,H,L):return len({sum((row>>j&1)<<i for i,row in enumerate(H+L))for j in range(n)})==n

def shard(args,task,parents,folder,k,start,total):
 data=''.join(' '.join(map(str,v['logical_rows']))+'\n'for v in parents)
 identity=dict(worker_sha256=sha(args.worker),n=task['n'],parent_k=k+1,check_rows=task['check_rows'],input_sha256=hashlib.sha256(data.encode()).hexdigest(),input_count=len(parents),global_parent_start=start,global_parent_end=start+len(parents),global_parent_count=total)
 path=folder/f'q{k:02}-shards'/f'parents-{start:08}.json'
 if path.exists():value=read(path);assert value['inputs']==identity;return value
 start=time.monotonic()
 if parents:
  command=[str(args.worker),'down',str(task['n']),str(k+1),*map(str,task['check_rows'])]
  if sys.platform.startswith('linux'):command=[sys.executable,str(D2/'baseline/projective_intervals/resource_runner.py'),str(args.worker_mib),*command]
  proc=process_control.start(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,separate_group=True)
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

def down(args,task,parents,folder,k):
 path=folder/f'q{k:02}-native.json';entries={};ranges=[];shards={};started=time.monotonic()
 work=list(range(0,len(parents),args.chunk_parents))
 # map returns in global-parent-range order. First insertion therefore retains
 # the same earliest parent representative independently of worker completion.
 def bounded_results(pool):
  iterator=iter(work)
  while batch:=list(islice(iterator,2*args.workers)):
   yield from zip(batch,pool.map(lambda start:shard(args,task,parents[start:start+args.chunk_parents],folder,k,start,len(parents)),batch),strict=True)
 with ThreadPoolExecutor(max_workers=args.workers)as pool:
  for start,value in bounded_results(pool):
   end=min(start+args.chunk_parents,len(parents));v=value['inputs']
   assert v['global_parent_start']==start and v['global_parent_end']==end and v['global_parent_count']==len(parents)
   assert value['footer']['kind']=='complete' and value['footer']['inputs']==end-start and value['footer']['distinct']==len(value['records'])
   ranges.append([start,end]);name=f'q{k:02}-shards/parents-{start:08}.json';shards[name]=sha(folder/name)
   assert len({tuple(r['key'])for r in value['records']})==len(value['records'])
   for r in value['records']:
    key=tuple(r['key'])
    if key in entries:assert entries[key]['automorphism_order']==r['automorphism_order'] and entries[key]['orbit_size']==r['orbit_size']
    else:entries[key]=r
    assert len(entries)<=args.maximum_children,'Merged child memory bound exceeded'
 records=[entries[key]for key in sorted(entries)]
 value=dict(schema='d2-rank2-parent-shard-union-v1',inputs=dict(worker_sha256=sha(args.worker),n=task['n'],parent_k=k+1,check_rows=task['check_rows'],parent_count=len(parents),parent_records_sha256=hashlib.sha256(json.dumps(parents,sort_keys=True,separators=(',',':')).encode()).hexdigest()),ranges=ranges,shards=shards,records=records,elapsed_seconds=time.monotonic()-started)
 if path.exists():
  old=read(path);assert {k:v for k,v in old.items()if k!='elapsed_seconds'}=={k:v for k,v in value.items()if k!='elapsed_seconds'};return old
 publish(path,value);return value

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('seed_proof',type=Path);p.add_argument('output',type=Path);p.add_argument('--minimum-k',type=int,default=1);p.add_argument('--seconds',type=int,default=300);p.add_argument('--worker',type=Path,default=D2/'baseline/selfdual_descent/build/worker');p.add_argument('--seed-worker-build',type=Path,default=D2/'baseline/selfdual_descent/build/worker.build.json');p.add_argument('--workers',type=int,default=2);p.add_argument('--chunk-parents',type=int,default=128);p.add_argument('--worker-mib',type=int,default=4096);p.add_argument('--maximum-children',type=int,default=2000000);a=p.parse_args();assert __debug__ and a.workers>0 and a.chunk_parents>0;a.worker=a.worker.resolve()
 seed=read(a.seed_proof);assert seed['schema']=='d2-rank2-maximal-common-rank-seeds-v1' and seed['t']in (1,2)
 current_build=read(a.worker.with_suffix('.build.json'));seed_build=read(a.seed_worker_build)
 assert current_build['binary_sha256']==sha(a.worker) and sha(a.seed_worker_build)==seed['native_build_sha256'] and seed_build['binary_sha256']==seed['native_sha256']
 current_sources=current_build['inputs']['sources'];seed_sources=seed_build['inputs']['sources']
 differences={name:[seed_sources.get(name),current_sources.get(name)]for name in set(seed_sources)|set(current_sources)if seed_sources.get(name)!=current_sources.get(name)}
 builder='distance_two_classification/baseline/selfdual_descent/build.py'
 assert not differences or differences=={builder:['3b057d0288e819596b33319723d522fb15d99f2feab8f60e88cc2df1175fdd14','34cfc2b3ae57954adefac25b7187037aa8e5a145f17131e3b0ba7dca756985a8']},'Compiled source closure differs'
 assert seed['producer_sha256']==sha(HERE/('t1_seeds.py'if seed['t']==1 else't2_six_seeds.py')) and seed['algebra_sha256']==sha(HERE/'algebra.py')
 task=seed['task'];n=task['n'];H=task['check_rows'];sizes=list(map(len,seed['fibres']));a.output.mkdir(parents=True,exist_ok=True);assert 1<=a.minimum_k<task['k']
 source_hashes={str(p.relative_to(D2)):sha(p)for p in(Path(__file__).resolve(),HERE/'algebra.py',HERE/'catalogues.py',D2/'baseline/staged_production/process_control.py',D2/'baseline/projective_intervals/resource_runner.py')}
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
