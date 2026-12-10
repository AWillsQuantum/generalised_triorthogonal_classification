"""Read-only independent basis/cache/physical audit of a pinned bridge publication."""
import argparse,hashlib,json,sys
from pathlib import Path
from audit30_bridge_independent import replay,sha,read
H=Path(__file__).resolve().parent;D=H.parents[1];sys.path.insert(0,str(D/'verification'));from audit_cutoff import verify_matrix

def value_hash(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('publication',type=Path);p.add_argument('pin');p.add_argument('output',type=Path);p.add_argument('--reference',type=Path);p.add_argument('--level-audit',type=Path,required=True);a=p.parse_args();assert __debug__ and not a.output.exists() and sha(a.publication)==a.pin
 report=read(a.publication);assert report['status']=='PASS';level_audit=read(a.level_audit);assert level_audit['status']=='PASS' and sha(a.level_audit)==report['audit_sha256'];folder=a.publication.parent;anchors=set();frontiers={};registries={};sources={};receipts={};count=0
 tensor=D/'baseline/length30_31/build-local/tensor-worker-length31';tb=tensor.with_suffix('.build.json');tbuild=read(tb);group=D/'baseline/grouped_levels/build-final/group-worker';gb=group.with_suffix('.build.json');gbuild=read(gb)
 assert sha(tb)==report['context']['tensor_build_sha256'] and sha(tensor)==tbuild['binary_sha256']==report['context']['tensor_sha256']
 assert sha(gb)==report['context']['group_build_sha256'] and sha(group)==gbuild['binary_sha256']==report['context']['group_worker_sha256']
 for name,digest in tbuild['inputs']['sources'].items():assert sha(D.parent/name)==digest
 for name,digest in gbuild['inputs']['native_sources'].items():assert sha(D.parent/'code/code/native'/name)==digest
 assert sha(D/'verification/spanning_tensor/group.cpp')==gbuild['inputs']['source_sha256']
 compiled=dict(tensor_binary_sha256=sha(tensor),tensor_build_sha256=sha(tb),group_binary_sha256=sha(group),group_build_sha256=sha(gb))
 for idx,claim in report['receipts'].items():
  path=folder/f'bridge-task-{int(idx):08}.json';assert sha(path)==claim['sha256'];doc=read(path);assert doc['schema']=='d2-explicit-tensor-projective-level-task-v1' and doc['task']['index']==int(idx) and doc['task']['n']==30
  level=level_audit['tasks'][idx];assert sha(D/level['raw_path'])==level['raw_sha256'] and sha((D/level['raw_path']).with_suffix('.receipt.json'))==level['capture_receipt_sha256'];assert level['task']==doc['task'] and level['raw_sha256']==doc['raw_level_sha256'] and level['capture_receipt_sha256']==doc['capture_proof_sha256']
  for name,digest in doc['context']['source_sha256'].items():
   if name not in sources:assert sha(D/name)==digest;sources[name]=digest
   else:assert sources[name]==digest
  assert doc['context']==report['context'];refsha=None
  if a.reference:
   reference=a.reference/f'projective-task-{int(idx):06}.json';prior=read(reference);refsha=sha(reference)
   for key in('task','domain_sha256','raw_level_sha256','capture_proof_sha256','projective_census','candidates'):assert prior[key]==doc[key]
  memberpath,memberhash=doc['tensor_basis_evidence'];assert sha(D/memberpath)==memberhash;member=read(D/memberpath);identity=member['identity']
  for key,value in [('context',doc['context']),('task',doc['task']),('domain_sha256',doc['domain_sha256']),('raw_sha256',doc['raw_level_sha256']),('capture_proof_sha256',doc['capture_proof_sha256'])]:assert identity[key]==value
  assert len(member['members'])==len(doc['candidates'])==len(doc['width_evidence'])==claim['candidates']
  census=doc['projective_census'];assert census['nonzero_representatives']==len(doc['candidates']) and sum(r['orbit_size']for r in doc['candidates'])==census['weighted_nonzero']
  for row,(tag,basis),(widthfile,wdigest)in zip(doc['candidates'],member['members'],doc['width_evidence'],strict=True):
   verify_matrix(row);replay(row,tag,basis);count+=1;assert all(row[k]==doc['task'][k]for k in('n','k','r','check_rows'))
   raw={k:row[k]for k in('n','k','r','logical_rows','check_rows','intrinsic_k','d_Z','error_coefficient','orbit_size')};raw['kind']='raw_candidate'
   assert sha(D/widthfile)==wdigest;width=read(D/widthfile);wi=width['inputs'];assert width['schema']=='d2-staged-width-result-v1' and wi['operation']=='width' and wi['raw_record_sha256']==value_hash(raw)
   assert wi['full_matrix_sha256']==value_hash({k:raw[k]for k in('n','k','r','logical_rows','check_rows')}) and wi['raw_level_stdout_sha256']==doc['raw_level_sha256'] and wi['domain_sha256']==doc['domain_sha256']
   assert width['result_sha256']==value_hash(width['result']) and width['result']=={k:row[k]for k in('N','w','generator_matrix_rows','schedule')}
   for name,digest in wi['source_sha256'].items():
    source=D/'baseline/staged_production'/name if '/'not in name else D/name if name.startswith('baseline/')else D.parent/name
    if str(source)not in sources:assert sha(source)==digest;sources[str(source)]=digest
    else:assert sources[str(source)]==digest
   af,ah=doc['tensor_anchor_evidence'][tag];assert sha(D/af)==ah;anchor=read(D/af);assert anchor['tag']==tag and anchor['context']==doc['context']
   assert all(row[k]==anchor['result'][k]for k in('intrinsic_k','canonicalization','output_words'))
   if af in anchors:continue
   anchors.add(af)
   if anchor['kind']=='verified-registry':
    name=anchor['registry'];regpath=D/'baseline/tensor_bridge'/name;assert sha(regpath)==anchor['registry_sha256']==doc['context']['registry_sha256'][name]
    if name not in registries:registries[name]=read(regpath)
    registry=registries[name];entry=anchor['registry_anchor'];assert registry['groups'][tag]==entry
    source=entry['source']
    if source not in frontiers:assert sha(D/'results'/source)==registry['frontier_sources'][source];frontiers[source]=read(D/'results'/source)['protocols']
    old=frontiers[source][entry['index']];physical=dict(logical_rows=[int(s[::-1],2)for s in old['generator_matrix_rows'][:old['k']]],intrinsic_k=old['intrinsic_k']);replay(physical,tag,entry['basis'])
    assert all(old[k]==entry[k]for k in('intrinsic_k','canonicalization','output_words','output_id'))
   else:
    assert anchor['kind']=='direct-legacy-canonicalization';replay(anchor['raw'],tag,anchor['basis']);cache=(D/af).parent/'direct-canonical.json';assert sha(cache)==anchor['canonical_cache_sha256'];c=read(cache);assert c['schema']=='d2-staged-canonical-result-v1' and c['result']==anchor['result'] and c['result_sha256']==value_hash(c['result'])
    assert c['inputs']['raw_record_sha256']==value_hash(anchor['raw']) and c['inputs']['tensor_worker_sha256']==doc['context']['tensor_sha256']
  receipts[idx]=dict(sha256=sha(path),ordinary_reference_sha256=refsha,candidates=len(doc['candidates']))
 assert count==report['resolved_candidates'] and len(receipts)==report['resolved_tasks']
 result=dict(schema='d2-independent-projective-n30-level-bridge-audit-v1',passed=True,publication_sha256=a.pin,level_audit_sha256=sha(a.level_audit),tasks=len(receipts),candidates=count,distinct_anchors=len(anchors),verifier_sha256=sha(__file__),dependency_sha256={str(p.relative_to(D)):sha(p)for p in(H/'audit30_bridge_independent.py',D/'verification/audit_cutoff.py',D/'verification/audit_through25.py')},compiled=compiled,bound_sources=sources,receipts=receipts,scope='Every candidate physical matrix, literal/rank schedule, intrinsic common basis, exact source anchor basis and canonical/width cache binding is replayed independently. Complete raw-domain coverage remains the separately pinned producer/audit claim; no extra task is invented. Canonical key and width-optimality algorithms are inherited from bound reviewed implementations.')
 a.output.write_text(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n');print({k:result[k]for k in('passed','tasks','candidates','distinct_anchors')})
if __name__=='__main__':main()
