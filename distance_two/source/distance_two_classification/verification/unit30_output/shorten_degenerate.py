"""Construct and check the shorter witnesses for every degenerate unit30/k13 flag."""
from pathlib import Path
import collections,json,sys
H=Path(__file__).resolve().parent;D=H.parents[1];sys.path.insert(0,str(D/'verification/alternating_reduction'));import audit_even as prior
sys.path.insert(0,str(H));import collect
sha=collect.sha;read=collect.read;encode=collect.encode
rawpath=D/'results/engaging/projective-unit30-seed-e73a8c3d260f67e2/q13-raw.jsonl';assert sha(rawpath)=='4374127815240b6cd7944d821ee382418048fa3e71cf0830854bcf386fa7a838'
witnesses={};counts=collections.Counter()
for i,line in enumerate(rawpath.open()):
 r=json.loads(line)
 if r['kind']!='raw_candidate' or r['intrinsic_k']==13:continue
 q=r['intrinsic_k'];v=prior.force(30,r['check_rows'],r['logical_rows'],q);assert v['n']<=28 and v['N']==v['w']==q+1<14
 assert prior.tensor(v['logical_rows'])==prior.tensor([r['logical_rows'][j]for j in v['selected_indices']])
 literal=prior.literal_witness(v);assert literal['schedule']['width']==q+1;witnesses[str(i)]=literal;counts[(q,v['n'])]+=1
assert len(witnesses)==192
receipts={}
for q in (11,12):
 path=D/f'results/unit-mid-q{q}-v1/unit{q}-pareto-task.json';a=read(path);assert a['task_complete_for_pareto'];receipts[str(q)]=dict(path=str(path.relative_to(D)),sha256=sha(path),identity_sha256=a['identity_sha256'])
report=dict(schema='d2-unit30-degenerate-strict-shortening-v1',passed=True,raw_sha256=sha(rawpath),witnesses=witnesses,counts=[dict(intrinsic=q,n=n,count=c)for(q,n),c in sorted(counts.items())],source_sha256=sha(__file__),dependency_sha256={str(p.relative_to(D)):sha(p)for p in (D/'verification/alternating_reduction/audit.py',D/'verification/alternating_reduction/audit_even.py',D/'verification/alternating_reduction/PROOF.md',D/'verification/alternating_reduction/STRICT_EVEN.md',D/'verification/unit30_output/collect.py',D/'verification/audit_through25.py')},width_source_sha256=sha(D.parent/'research/verification/width.py'),complete_intrinsic_tasks_at28=receipts,scope='All 192 degenerate physical k13 flags have explicit projective exact-distance-two unit witnesses at even input length at most28 and N=w=q+1<14. Their outputs are strictly dominated within exact-distance-two; no canonical ID or invented physical census is needed for the exclusion.')
out=H/'degenerate13-shortening-v2.json';assert not out.exists();out.write_bytes(encode(report));print(json.dumps(dict(passed=True,witnesses=len(witnesses),counts=report['counts'],sha256=sha(out))))
