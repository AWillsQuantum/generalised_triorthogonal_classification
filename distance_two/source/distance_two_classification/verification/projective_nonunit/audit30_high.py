"""Independent matrix/schedule/cache audit of original intrinsic11 n30 receipts."""
import hashlib,json,sys
from pathlib import Path
D2=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(Path(__file__).parent));from audit30_raw import physical
sys.path.insert(0,str(D2/'verification'));from audit_cutoff import verify_matrix

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def value_hash(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
root=D2/'results/laptop/projective30-high-original';publication=read(root/'publication.json')
assert publication['status']=='PASS' and publication['task_count']==5 and publication['candidate_count']==8
assert set(map(int,publication['receipts']))=={2697,2793,3141,3237,3249}
assert publication['high_input_sha256']==sha(D2/'analysis/n30-projective-high-intrinsic.json')
audit=D2/'verification/projective_nonunit/n30-pm-half-physical-audit.json';assert sha(audit)==publication['physical_audit_sha256']
rawroot=Path(read(audit)['raw_root']);count=0;outputs=set();evidence={}
for idx,(digest,total) in publication['receipts'].items():
 path=root/f'projective-task-{int(idx):06}.json';assert sha(path)==digest;doc=read(path);task=doc['task']
 assert task['index']==int(idx) and task['k']==11 and task['n']==30 and task['r']==3
 level=rawroot/task['check_space_id']/'q11.jsonl';proof=read(level.parent/'complete.json')
 assert sha(level)==doc['raw_level_sha256']==proof['levels'][level.name]
 assert sha(level.parent/'complete.json')==doc['capture_proof_sha256']
 raw=[json.loads(line) for line in level.open()];census=raw.pop();assert census==doc['projective_census'] and len(raw)==len(doc['candidates'])==total
 for r,c,bindings in zip(raw,doc['candidates'],doc['cache_bindings'],strict=True):
  assert all(c[k]==v for k,v in r.items() if k!='kind');physical(r);verify_matrix(c)
  assert c['intrinsic_k']==11 and c['canonicalization']=='pairing-product-graph-v1'
  assert any((a&b).bit_count()%2 for a in r['logical_rows']for b in r['logical_rows'])
  assert c['w']==12==c['k']+1 and c['N']==14
  for operation,(relative,expected_sha) in bindings.items():
   p=root/relative;assert sha(p)==expected_sha;cache=read(p);inputs=cache['inputs'];result=cache['result']
   assert cache['schema']==f'd2-staged-{operation}-result-v1' and cache['result_sha256']==value_hash(result)
   assert inputs['raw_record_sha256']==value_hash(r) and inputs['full_matrix_sha256']==value_hash({key:r[key]for key in ('n','k','r','logical_rows','check_rows')})
   assert inputs['raw_level_stdout_sha256']==sha(level) and inputs['raw_worker_sha256']==proof['inputs']['binary_sha256'] and inputs['domain_sha256']==publication['domain_sha256']
   if operation=='canonical':assert inputs['tensor_worker_sha256']==publication['tensor_sha256']
   assert all(c[key]==v for key,v in result.items())
  outputs.add(c['output_id']);count+=1
 evidence[idx]=digest
assert count==8
sources=[Path(__file__),Path(__file__).with_name('audit30_raw.py'),D2/'verification/audit_cutoff.py',D2/'verification/audit_through25.py',D2/'baseline/projective_intervals/resolve30_high.py',D2/'baseline/projective_nonunit/resolve.py',D2/'baseline/staged_production/candidate.py',D2/'baseline/staged_production/raw_stage.py',D2/'baseline/staged_production/process_control.py']
report=dict(schema='d2-independent-high-n30-original-audit-v1',status='PASS',publication_sha256=sha(root/'publication.json'),task_receipts=evidence,candidates=8,distinct_outputs=len(outputs),output_ids=sorted(outputs),physical_scope=dict(n=30,r=3,k=11,N=14,w=12),width_optimality='For any order the final inclusive rotation cut has full prefix row rankN and nonzero suffix check rank1; therefore peak>=N+1-r=k+1=12. Every replayed literal schedule achieves12.',source_sha256={str(p.relative_to(D2)):sha(p)for p in sources},scope='Five exact nonalternating task receipts only. Original GQ11 scheme and IDs; no assertion about the two alternating high-dimensional tasks or full length30 coverage.')
out=Path(__file__).with_name('n30-high-original-audit.json');assert not out.exists();out.write_text(json.dumps(report,indent=2)+'\n');print(out)
