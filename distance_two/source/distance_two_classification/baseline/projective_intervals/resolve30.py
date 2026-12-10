"""Resolve a pinned n30 projective lane, preserving exact projective-only semantics."""
import argparse,hashlib,json,sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(HERE));from prepare30 import INDEX_PIN,PROOF_PIN
sys.path.insert(0,str(D2/'baseline/projective_nonunit'));from resolve import one
from capture import encoded,publish,sha
sys.path.insert(0,str(D2/'baseline/indexed_domain'));from domain import Domain
from proofs import Proofs

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('lane','raw','capture','binary','output'):p.add_argument(name,type=Path)
 p.add_argument('--tensor',type=Path,default=D2/'baseline/length30_31/build-local/tensor-worker-length31')
 p.add_argument('--workers',type=int,default=2);p.add_argument('--maximum-intrinsic',type=int,default=8)
 p.add_argument('--verify-only',action='store_true');a=p.parse_args();assert __debug__ and a.workers>0 and 1<=a.maximum_intrinsic<=13
 for name in ('lane','raw','capture','binary','output','tensor'):setattr(a,name,getattr(a,name).resolve())
 lane=json.loads(a.lane.read_bytes());assert lane['schema']=='d2-projective-interval-lane-v1' and lane['length']==30
 assert lane['index_manifest_sha256']==INDEX_PIN and lane['proof_manifest_sha256']==PROOF_PIN
 for binary in (a.binary,a.tensor):assert sha(binary)==json.loads(binary.with_suffix('.build.json').read_bytes())['binary_sha256']
 a.output.mkdir(parents=True,exist_ok=True);selected=[];missing=[];deferred=[];inspected_candidates=0;seen=set()
 summary=dict(domain_sha256=lane['domain_sha256'],tensor_sha256=sha(a.tensor))
 with Domain(D2/'baseline/indexed_domain/validation30',lane['domain_sha256'],INDEX_PIN) as domain:
  proofs=Proofs(D2/'baseline/indexed_domain/proofs30',domain,expected_manifest_sha256=PROOF_PIN)
  for group in lane['groups']:
   folder=a.raw/group['check_space_id'];proof_file=folder/'complete.json'
   for task in group['tasks']:
    assert task['index'] not in seen;seen.add(task['index'])
    assert task==domain.lookup(task['index']) and not proofs.reason(task['index']) and task['supported'] and task['r']>=2
   if not proof_file.exists():missing.extend(t['index'] for t in group['tasks']);continue
   proof=json.loads(proof_file.read_bytes());v=proof['inputs']
   assert proof['schema']=='d2-coincident-column-projective-levels-v1'
   assert v['domain_sha256']==domain.domain_sha256 and v['index_manifest_sha256']==INDEX_PIN and v['proof_manifest_sha256']==PROOF_PIN
   assert v['lane_sha256']==sha(a.lane) and v['binary_sha256']==sha(a.binary) and v['build_sha256']==sha(a.binary.with_suffix('.build.json'))
   assert v['driver_sha256']==sha(a.capture)
   assert v['dependency_sha256']=={name:sha(a.capture.parent/name) for name in ('process_control.py','resource_runner.py')}
   assert v['required_tasks']==group['tasks'] and v['check_space_id']==group['check_space_id'] and v['n']==30
   assert v['target_k']==max(t['k'] for t in group['tasks']) and v['target_k']+v['r']<=15
   assert set(proof['levels'])=={f'q{k:02}.jsonl' for k in range(1,v['target_k']+1)}
   for task in group['tasks']:
    assert task['check_rows']==v['check_rows'] and task['r']==v['r']
    level=folder/f'q{task["k"]:02}.jsonl';assert sha(level)==proof['levels'][level.name]
    receipt=json.loads(level.with_suffix('.receipt.json').read_bytes())
    assert receipt['schema']=='d2-projective-interval-level-v1' and receipt['inputs']==v and receipt['k']==task['k'] and receipt['stdout_sha256']==sha(level)
    candidates=[json.loads(line) for line in level.open()];census=candidates.pop();assert census==receipt['projective_census']
    assert census['kind']=='projective_census' and census['mode']=='orbits' and all(census[f]==task[f] for f in ('n','r','k'))
    assert len(candidates)==census['nonzero_representatives'] and sum(c['orbit_size'] for c in candidates)==census['weighted_nonzero']
    assert census['nonzero_representatives']<=census['projective_representatives']<=census['visited_representatives']
    assert census['weighted_nonzero']<=census['weighted_projective']<=census['weighted_visited_subspaces']
    assert all(c['kind']=='raw_candidate' and all(c[f]==task[f] for f in ('n','r','k','check_rows')) for c in candidates)
    inspected_candidates+=len(candidates)
    if any(c['intrinsic_k']>a.maximum_intrinsic for c in candidates):deferred.append(task['index']);continue
    destination=a.output/f'projective-task-{task["index"]:06}.json'
    if a.verify_only and not destination.exists():deferred.append(task['index']);continue
    selected.append((task,a.raw,a.output,a.tensor,summary,a.verify_only or destination.exists()))
  proofs.close()
 with ProcessPoolExecutor(max_workers=a.workers) as pool:
  resolved=[]
  for item in pool.map(one,selected,chunksize=1):
   resolved.append(item)
   if len(resolved)%100==0:print(json.dumps(dict(resolved_tasks=len(resolved),total=len(selected))),flush=True)
 report=dict(schema='d2-indexed-projective-interval-resolution-v1',n=30,domain_sha256=lane['domain_sha256'],index_manifest_sha256=INDEX_PIN,proof_manifest_sha256=PROOF_PIN,lane_sha256=sha(a.lane),raw_directory=str(a.raw),capture_sha256=sha(a.capture),raw_binary_sha256=sha(a.binary),tensor_sha256=sha(a.tensor),maximum_intrinsic=a.maximum_intrinsic,source_sha256={str(path.relative_to(D2)):sha(path) for path in (Path(__file__),D2/'baseline/projective_nonunit/resolve.py',D2/'baseline/staged_production/candidate.py')},expected_tasks=len(seen),raw_complete_tasks=len(seen)-len(missing),raw_candidates=inspected_candidates,resolved_tasks=len(resolved),resolved_candidates=sum(c for _,_,c in resolved),missing_raw_tasks=missing,deferred_tasks=deferred,receipts={str(i):dict(sha256=h,candidates=c) for i,h,c in sorted(resolved)},semantics='Exact projective candidates and censuses only. No full isotropic census is asserted.')
 data=encoded(report);name='resolution-'+hashlib.sha256(data).hexdigest()[:16]+'.json';publish(a.output/name,data)
 print(json.dumps(dict(publication=str(a.output/name),**{k:report[k] for k in ('expected_tasks','raw_complete_tasks','raw_candidates','resolved_tasks','resolved_candidates','missing_raw_tasks','deferred_tasks')})),flush=True)
if __name__=='__main__':main()
