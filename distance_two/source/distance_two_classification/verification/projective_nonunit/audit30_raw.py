"""Independent physical verification of a bound complete/partial n30 raw lane."""
import argparse,hashlib,json
from collections import Counter
from itertools import combinations_with_replacement
from math import comb
from pathlib import Path
D2=Path(__file__).resolve().parents[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rank(values):
 basis={}
 for value in values:
  while value:
   bit=(value&-value).bit_length()-1
   if bit not in basis:basis[bit]=value;break
   value^=basis[bit]
 return len(basis)
def physical(row):
 n,k,r=row['n'],row['k'],row['r'];logical=row['logical_rows'];checks=row['check_rows'];rows=logical+checks
 assert n==30 and row['d_Z']==2 and k+r<=15 and len(logical)==k and len(checks)==r
 assert all(type(v)is int and 0<v<(1<<n) for v in rows) and rank(rows)==k+r
 columns=[sum(((v>>j)&1)<<i for i,v in enumerate(rows)) for j in range(n)]
 assert len(set(columns))==n
 syndromes=Counter(c>>k for c in columns);assert 0 not in syndromes
 coefficient=sum(comb(m,2) for m in syndromes.values());assert coefficient>0 and coefficient==row['error_coefficient']
 for i,j,h in combinations_with_replacement(range(k+r),3):
  if h>=k:assert (rows[i]&rows[j]&rows[h]).bit_count()%2==0
 pairs=[a&b for a,b in combinations_with_replacement(logical,2)]
 contractions=[sum(((v&p).bit_count()%2)<<i for i,p in enumerate(pairs)) for v in logical]
 assert rank(contractions)==row['intrinsic_k']>0 and type(row['orbit_size'])is int and row['orbit_size']>0

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('lane','raw','capture','binary','output'):p.add_argument(name,type=Path)
 a=p.parse_args();assert __debug__ and not a.output.exists()
 lane=json.loads(a.lane.read_bytes());audit_path=D2/'verification/indexed_domain/n30-nonunit-lanes-audit.json';audit=json.loads(audit_path.read_bytes())
 assert audit['passed'] and audit['input_sha256'][str(a.lane.resolve().relative_to(D2))]==sha(a.lane)
 assert sha(a.binary)==json.loads(a.binary.with_suffix('.build.json').read_bytes())['binary_sha256']
 groups=[];missing=[];tasks=[];counts=Counter();candidate_count=0;level_count=0
 for group in lane['groups']:
  folder=a.raw/group['check_space_id'];proof_file=folder/'complete.json'
  if not proof_file.exists():missing.extend(t['index'] for t in group['tasks']);continue
  proof=json.loads(proof_file.read_bytes());v=proof['inputs']
  assert proof['schema']=='d2-coincident-column-projective-levels-v1' and v['domain_sha256']==audit['domain_sha256']
  assert v['index_manifest_sha256']==audit['index_manifest_sha256'] and v['proof_manifest_sha256']==audit['proof_manifest_sha256']
  assert v['lane_sha256']==sha(a.lane) and v['required_tasks']==group['tasks']
  assert v['binary_sha256']==sha(a.binary) and v['build_sha256']==sha(a.binary.with_suffix('.build.json')) and v['driver_sha256']==sha(a.capture)
  assert v['dependency_sha256']=={name:sha(a.capture.parent/name) for name in ('process_control.py','resource_runner.py')}
  assert v['target_k']==max(t['k'] for t in group['tasks']) and v['check_space_id']==group['check_space_id']
  assert set(proof['levels'])=={f'q{k:02}.jsonl' for k in range(1,v['target_k']+1)}
  levels={}
  for k in range(1,v['target_k']+1):
   path=folder/f'q{k:02}.jsonl';assert sha(path)==proof['levels'][path.name]
   receipt=json.loads(path.with_suffix('.receipt.json').read_bytes());assert receipt['schema']=='d2-projective-interval-level-v1' and receipt['inputs']==v and receipt['k']==k and receipt['stdout_sha256']==sha(path)
   rows=[json.loads(line) for line in path.open()];census=rows.pop()
   assert census==receipt['projective_census'] and census['kind']=='projective_census' and census['mode']=='orbits'
   assert (census['n'],census['r'],census['k'])==(30,v['r'],k)
   assert len(rows)==census['nonzero_representatives'] and sum(c['orbit_size'] for c in rows)==census['weighted_nonzero']
   assert census['nonzero_representatives']<=census['projective_representatives']<=census['visited_representatives']
   assert census['weighted_nonzero']<=census['weighted_projective']<=census['weighted_visited_subspaces']
   for row in rows:
    assert row['kind']=='raw_candidate' and row['n']==30 and row['r']==v['r'] and row['k']==k and row['check_rows']==v['check_rows']
    physical(row);counts[row['intrinsic_k']]+=1
   levels[path.name]=dict(raw_sha256=sha(path),receipt_sha256=sha(path.with_suffix('.receipt.json')),candidates=len(rows))
   candidate_count+=len(rows);level_count+=1
  tasks.extend(t['index'] for t in group['tasks']);groups.append(dict(check_space_id=group['check_space_id'],capture_proof_sha256=sha(proof_file),levels=levels))
 result=dict(schema='d2-independent-projective-n30-raw-audit-v1',status='PASS',source_sha256=sha(Path(__file__)),lane_audit_sha256=sha(audit_path),lane_sha256=sha(a.lane),raw_root=str(a.raw.resolve()),binary_sha256=sha(a.binary),capture_source_sha256=sha(a.capture),complete_lane=not missing,verified_checks=len(groups),verified_levels=level_count,verified_retained_tasks=len(tasks),verified_candidates=candidate_count,intrinsic_distribution=dict(counts),missing_tasks=missing,retained_task_indices=tasks,evidence=groups,scope='Exact distance2 physical witness and bound projective-census audit. No full isotropic census or unresolved task completeness is inferred.')
 a.output.write_text(json.dumps(result,separators=(',',':'))+'\n');print({k:v for k,v in result.items() if k not in ('evidence','missing_tasks','retained_task_indices','scope')})
if __name__=='__main__':main()
