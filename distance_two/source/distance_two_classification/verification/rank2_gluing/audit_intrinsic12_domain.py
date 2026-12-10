"""Replay every relevant n30 check-space exclusion and complete t1 admission."""
import hashlib,json,sys
from pathlib import Path
D2=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D2/'baseline/indexed_domain'))
from domain import Domain
from proofs import Proofs,verify_analysis,independently_applicable,reasons
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
source=D2/'data/rank2-maximal-seeds30.json';admission=read(source);root=D2/'baseline/indexed_domain'
t1path=D2/'results/rank2-gluing-n30-t1/publication.json';t1=read(t1path);records=[];positive=set();totals={2:0,3:0};retained={2:0,3:0}
with Domain(root/'validation30',admission['domain_sha256'],admission['index_manifest_sha256'])as domain:
 proofs=Proofs(root/'proofs30',domain,expected_manifest_sha256=admission['proof_manifest_sha256'])
 try:
  for ordinal,first,last,body in domain.connection.execute('SELECT ordinal,task_start,task_stop,body FROM checks WHERE n=30 AND r IN(2,3) ORDER BY ordinal'):
   H=json.loads(body);r=H['r'];totals[r]+=1;assert first+11<last
   task=domain.lookup(first+11);assert task['k']==12 and task['check_space_id']==H['id']
   entry=proofs.connection.execute('SELECT retained_mask,body FROM proofs WHERE ordinal=?',(ordinal,)).fetchone();assert entry
   mask,data=entry;data=json.loads(data);verify_analysis(H,data);why=reasons(task,data);assert why==independently_applicable(task,data)
   assert bool(mask&(1<<11))==(not bool(why))
   item=dict(task=task,original_proof_reasons=why)
   if why:item['conclusion']='certified_no_required_nonzero_projective_protocol'
   else:
    retained[r]+=1
    if r==3:item['conclusion']='saturated_N15_tensor_is_alternating'
    elif H['id'] in admission['unit_containing_h']:item['conclusion']='unit_in_H_tensor_is_alternating'
    else:
     h=H['id'];path=D2/'results/rank2-gluing-n30-t1'/h/'proof.json';assert sha(path)==t1['proofs'][h];seed=read(path)
     assert seed['task']==task;item['seed_proof_sha256']=sha(path);item['maximal_t1_flags']=seed['representatives']
     if not seed['representatives']:assert seed['exact_labelled_seed_mass']==0;item['conclusion']='no_projective_t1_maximal_flag'
     else:item['conclusion']='complete_positive_t1_maximal_flags';positive.add(h)
   records.append(item)
 finally:proofs.close()
assert retained[3]==107 and sum(item.get('maximal_t1_flags',0)for item in records if item['conclusion']=='complete_positive_t1_maximal_flags')==169
assert len(positive)==7
report=dict(schema='d2-intrinsic12-relevant-domain-audit-v1',status='PASS',exact_distance=2,n=30,intrinsic_dimension=12,source_sha256=sha(Path(__file__).resolve()),seed_admission_sha256=sha(source),t1_publication_sha256=sha(t1path),index_manifest_sha256=admission['index_manifest_sha256'],proof_manifest_sha256=admission['proof_manifest_sha256'],domain_sha256=admission['domain_sha256'],check_spaces_by_rank=totals,retained_by_rank=retained,complete_positive_t1_H=sorted(positive),maximal_t1_flags=169,records=records,dependencies={str(p.relative_to(D2)):sha(p)for p in(root/'domain.py',root/'proofs.py',root/'json_stream.py',D2/'analysis/propose_logical_pruning.py',D2/'analysis/verify_logical_pruning.py')},scope='Every length30 rank2 orrank3 check space and physical k12 task is present or has independently replayed exclusion reasons. Retained rank3 tasks are saturated alternating. Exactly seven rank2 H have positive common-rank2 maximal flags, totaling169. Higher physical k and other lengths/ranks use the separately reviewed scope theorem.')
out=Path(__file__).with_name('intrinsic12-domain-audit.json');assert not out.exists();out.write_text(json.dumps(report,indent=2)+'\n');print(totals,retained,169)
