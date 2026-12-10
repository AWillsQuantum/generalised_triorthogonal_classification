"""Check the exact disjoint n30 r3..8 task union and immutable resolution chain."""
import hashlib,json
from pathlib import Path
D2=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_bytes())
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
lanes=['baseline/projective_intervals/domain30/'+v+'.json'for v in('laptop','engaging','perlmutter')]+['baseline/projective_intervals/domain30-wide/laptop.json']
parents=read(D2/'verification/indexed_domain/n30-nonunit-lanes-audit.json');assert parents['passed']
expected={};evidence={'verification/indexed_domain/n30-nonunit-lanes-audit.json':sha(D2/'verification/indexed_domain/n30-nonunit-lanes-audit.json')}
for rel in lanes:
 p=D2/rel;assert sha(p)==parents['input_sha256'][rel];evidence[rel]=sha(p)
 for g in read(p)['groups']:
  for t in g['tasks']:
   assert t['index']not in expected and t['n']==30 and 3<=t['r']<=8;expected[t['index']]=t
roots=[('projective30-r5plus-bridge-final','c7c0b52fb731df47'),('projective30-r4-bridge','87b72ea72b77064c'),('projective30-engaging-bridge','d8b250ecd4485114'),('projective30-pm-half-bridge','80ede1046192cf60')]
covered={};candidate_total=0
for name,digest in roots:
 folder=D2/'results/laptop'/name;p=folder/f'publication-{digest}.json';pub=read(p);assert sha(p).startswith(digest) and not pub['missing_raw_tasks'];evidence[str(p.relative_to(D2))]=sha(p)
 for key,info in pub['receipts'].items():
  idx=int(key);assert idx in expected and idx not in covered
  path=folder/f'bridge-task-{idx:08}.json';assert sha(path)==info['sha256'];doc=read(path);assert doc['task']==expected[idx] and doc['context']==pub['context']
  assert doc['domain_sha256']==parents['domain_sha256'] and doc['schema']=='d2-explicit-tensor-projective-task-v1'
  count=len(doc['candidates']);assert count==info['candidates']==doc['projective_census']['nonzero_representatives'];assert sum(c['orbit_size']for c in doc['candidates'])==doc['projective_census']['weighted_nonzero']
  assert all(all(c[k]==expected[idx][k]for k in('n','r','k','check_rows'))for c in doc['candidates'])
  candidate_total+=count;covered[idx]=dict(kind='explicit_tensor_and_optimal_width',receipt=str(path.relative_to(D2)),sha256=sha(path),candidates=count)
folder=D2/'results/laptop/projective30-high-original';p=folder/'publication.json';pub=read(p);assert pub['status']=='PASS';evidence[str(p.relative_to(D2))]=sha(p)
p=D2/'verification/projective_nonunit/n30-high-original-audit.json';audit=read(p);assert audit['status']=='PASS' and audit['publication_sha256']==sha(folder/'publication.json');evidence[str(p.relative_to(D2))]=sha(p)
for key,(digest,count)in pub['receipts'].items():
 idx=int(key);path=folder/f'projective-task-{idx:06}.json';assert idx not in covered and sha(path)==digest;doc=read(path);assert doc['task']==expected[idx] and len(doc['candidates'])==count
 candidate_total+=count;covered[idx]=dict(kind='original_canonicalization_and_optimal_width',receipt=str(path.relative_to(D2)),sha256=digest,candidates=count)
p=D2/'results/n30-high-alternating-dominance.json';dominance=read(p);assert dominance['status']=='PASS' and dominance['dependency_satisfied'];evidence[str(p.relative_to(D2))]=sha(p)
for item in dominance['tasks']:
 t=item['task'];idx=t['index'];assert idx not in covered and t==expected[idx];count=len(item['witnesses']);assert count==item['projective_census']['nonzero_representatives']
 candidate_total+=count;covered[idx]=dict(kind='constructive_strict_pareto_dominance',receipt=str(p.relative_to(D2)),sha256=sha(p),candidates=count)
assert set(covered)==set(expected) and len(covered)==7256 and candidate_total==232436
report=dict(schema='d2-n30-ranks3-through8-pareto-coverage-v1',status='PASS',complete_within_stated_scope=True,scope=dict(n=30,check_ranks=[3,4,5,6,7,8],exact_distance=2,retained_tasks=7256,raw_nonzero_projective_representatives=232436,resolved_tasks=7254,constructively_dominated_tasks=2,resolved_candidates=232430,constructively_dominated_candidates=6),domain_sha256=parents['domain_sha256'],index_manifest_sha256=parents['index_manifest_sha256'],proof_manifest_sha256=parents['proof_manifest_sha256'],evidence=evidence,task_coverage={str(k):v for k,v in sorted(covered.items())},producer_sha256=sha(Path(__file__)),limitations='Rank1 and rank2 length30 tasks are outside this statement. This preserves complete target-specific projective censuses and certifies Pareto coverage; it does not replace those with zero full isotropic census counts or assert contiguous completion through30.')
p=D2/'results/n30-ranks3-through8-coverage.json';assert not p.exists();p.write_text(json.dumps(report,sort_keys=True,separators=(',',':'))+'\n');print(p,report['scope'])
