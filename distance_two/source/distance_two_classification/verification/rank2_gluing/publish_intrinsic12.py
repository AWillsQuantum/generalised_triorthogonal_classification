"""Publish the complete nonalternating intrinsic12 distance-two sector through30."""
import argparse,csv,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(D2/'verification/projective_nonunit'))
from audit30_bridge_independent import replay,rank
sys.path.insert(0,str(D2/'verification'));from audit_cutoff import verify_matrix
sys.path.insert(0,str(D2/'verification/intrinsic_normalization'));from independent_audit import image
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def encode(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def coordinates(word,basis):
 pivots={}
 for i,value in enumerate(basis):
  coefficients=1<<i
  while value:
   bit=value.bit_length()-1
   if bit in pivots:value^=pivots[bit][0];coefficients^=pivots[bit][1]
   else:pivots[bit]=(value,coefficients);break
 result=0
 while word:
  bit=word.bit_length()-1;value,coefficients=pivots[bit];word^=value;result^=coefficients
 return result

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--anchors-audit',type=Path,default=HERE/'original12-complete-audit.json');p.add_argument('--output',type=Path,default=D2/'results/rank2-intrinsic12-v1');a=p.parse_args();assert not a.output.exists()
 evidence={}
 def admitted(rel):
  path=D2/rel;evidence[rel]=sha(path);return read(path)
 scope=admitted('verification/rank2_gluing/intrinsic12-scope-review.json');assert scope['status']=='PASS'
 for name,digest in scope['evidence'].items():assert sha(D2/name)==digest;evidence[name]=digest
 domain=admitted('data/rank2-maximal-seeds30.json');assert domain['status']=='PASS'
 relevant=admitted('verification/rank2_gluing/intrinsic12-domain-audit.json');assert relevant['status']=='PASS' and relevant['maximal_t1_flags']==169
 assert relevant['seed_admission_sha256']==evidence['data/rank2-maximal-seeds30.json']
 normal=admitted('results/rank2-all-maximal-normalized-bases.json');width=admitted('results/rank2-all-maximal-widths.json')
 assert normal['seed_domain_sha256']==evidence['data/rank2-maximal-seeds30.json'] and width['raw_source_sha256']==evidence['results/rank2-all-maximal-normalized-bases.json']
 assert normal['status']==width['status']=='PASS' and len(normal['raw'])==len(width['candidates'])==755
 targets_path=D2/'baseline/rank2_anchors/targets.json';targets=admitted('baseline/rank2_anchors/targets.json')
 anchors_audit=read(a.anchors_audit);assert anchors_audit['status']=='PASS' and anchors_audit['q']==12 and anchors_audit['complete_target_interval'] and anchors_audit['verified_targets']==99
 assert anchors_audit['targets_sha256']==sha(targets_path) and anchors_audit['distinct_output_ids']==99
 evidence[str(a.anchors_audit.resolve().relative_to(D2))]=sha(a.anchors_audit)
 anchors={}
 for rel,digest in anchors_audit['receipts'].items():
  assert sha(D2/rel)==digest;value=read(D2/rel);i=value['target']['index']
  if i in anchors:assert anchors[i][0]['output_id']==value['output_id']
  else:anchors[i]=(value,rel,digest)
 assert set(anchors)==set(range(99))
 t1=admitted('results/rank2-gluing-n30-t1/publication.json');seed_raw=[]
 for h,digest in t1['proofs'].items():
  path=D2/'results/rank2-gluing-n30-t1'/h/'proof.json';assert sha(path)==digest;seed=read(path)
  seed_raw.extend(seed['raw_candidates'])
 assert len(seed_raw)==169
 source12=[r for r in seed_raw if r['intrinsic_k']==12];assert len(source12)==154
 groups={tag:members for tag,members in normal['groups'].items()if tag.startswith('12_')}
 assert len(groups)==99 and sum(map(len,groups.values()))==154
 indices=[member['candidate']for members in groups.values()for member in members]
 assert len(set(indices))==154 and sorted(encode(normal['raw'][i])for i in indices)==sorted(encode(r)for r in source12)
 for idx in indices:
  binding=normal['bindings'][idx];seedpath=D2/binding['proof'];assert sha(seedpath)==binding['proof_sha256']
  assert read(seedpath)['raw_candidates'][binding['index']]==normal['raw'][idx]
 bindings={(b['proof'],b['proof_sha256'],b['index']):i for i,b in enumerate(normal['bindings'])};classes={};protocols=[]
 for target in targets['targets']:
  i=target['index'];anchor,ref,digest=anchors[i];assert anchor['target']==target
  tag=target['normalized_key'];assert tag in groups and tag not in classes
  seed_binding=target['seed_binding'];idx=bindings[seed_binding['proof'],seed_binding['proof_sha256'],seed_binding['index']]
  raw=normal['raw'][idx];assert raw==target['raw'] and raw['k']==raw['intrinsic_k']==12 and raw['r']==2 and raw['n']==30
  assert any((x&y).bit_count()%2 for x in raw['logical_rows']for y in raw['logical_rows'])
  result=anchor['result'];canonical_basis=result['witness']['basis_in_logical_rows'];normal_basis=target['normalized_physical_basis']
  legacy_tag='12_'+''.join(f'{v:016x}'for v in result['output_words']);replay(raw,legacy_tag,canonical_basis);replay(raw,tag,normal_basis)
  legacy_to_normal=[coordinates(v,canonical_basis)for v in normal_basis];expected=[int(tag[3:][j:j+16],16)for j in range(0,len(tag[3:]),16)]
  assert rank(legacy_to_normal)==12 and image(12,result['output_words'],legacy_to_normal)==expected
  members=groups[tag]
  for member in members:replay(normal['raw'][member['candidate']],tag,member['physical_basis'])
  w=width['candidates'][idx];assert w['index']==idx and w['N']==14 and w['w']==13
  candidate=dict(raw,kind='candidate',intrinsic_k=12,output_id=anchor['output_id'],output_words=result['output_words'],canonicalization=result['canonicalization'],**{key:w[key]for key in('N','w','generator_matrix_rows','schedule')})
  verify_matrix(candidate);assert candidate['output_id']=='GQ'+legacy_tag
  protocols.append(candidate)
  classes[tag]=dict(output_id=candidate['output_id'],output_words=result['output_words'],canonicalization=result['canonicalization'],legacy_to_normal=legacy_to_normal,physical_members=members,representative_index=idx,anchor_receipt=ref,anchor_receipt_sha256=digest)
 assert len({row['output_id']for row in protocols})==99
 # Independent finite overlap check with every retained n30 rank>=3 task
 # whose physical dimension could contain an intrinsic12 output.
 coverage=admitted('results/n30-ranks3-through8-coverage.json');assert coverage['status']=='PASS' and coverage['complete_within_stated_scope']
 tasks={}
 for rel in ('baseline/projective_intervals/domain30/engaging.json','baseline/projective_intervals/domain30/perlmutter.json','baseline/projective_intervals/domain30/laptop.json','baseline/projective_intervals/domain30-wide/laptop.json'):
  lane=admitted(rel);assert evidence[rel]==coverage['evidence'][rel]
  for group in lane['groups']:
   for task in group['tasks']:
    if task['k']>=12:assert task['index']not in tasks;tasks[task['index']]=task
 prior_rows=0;prior_q12=0;overlap=[]
 for idx,task in sorted(tasks.items()):
  entry=coverage['task_coverage'][str(idx)];path=D2/entry['receipt'];assert sha(path)==entry['sha256'];document=read(path)
  if 'candidates'in document:rows=document['candidates']
  else:rows=[w['raw']for t in document['tasks']if t['task']['index']==idx for w in t['witnesses']]
  assert len(rows)==entry['candidates']
  for raw in rows:
   assert raw['k']+raw['r']==15 and all((x&y).bit_count()%2==0 for x in raw['logical_rows']for y in raw['logical_rows'])
   prior_rows+=1;prior_q12+=raw['intrinsic_k']==12
  overlap.append(dict(task=task,receipt=entry['receipt'],receipt_sha256=entry['sha256'],physical_candidates=len(rows),all_alternating=True))
 assert len(tasks)==107 and prior_rows==prior_q12==1
 assert set(tasks)=={v['task']['index']for v in relevant['records']if v['conclusion']=='saturated_N15_tensor_is_alternating'}
 a.output.mkdir(parents=True)
 identity=dict(schema='d2-nonalternating-intrinsic12-output-identity-v1',exact_distance=2,maximum_length=30,intrinsic_dimension=12,classes=classes,normalizer_source_sha256=normal['native_source_sha256'],normalizer_binary_sha256=normal['native_sha256'],raw_source_sha256=evidence['results/rank2-all-maximal-normalized-bases.json'],scope='Exact original GQ12 identities for every nonalternating intrinsic12 class admitting an exact-distance2 protocol of length at most30. These classes are distinct from the alternating intrinsic12 sector.')
 (a.output/'identity.json').write_bytes(encode(identity))
 protocols.sort(key=lambda r:r['output_id'])
 frontier=dict(schema='d2-nonalternating-intrinsic12-frontier-v1',complete_for_pareto_in_stated_sector=True,minimum_length=1,maximum_length=30,exact_distance=2,intrinsic_dimension=12,output_condition='nonalternating cubic tensor',output_equivalence='CNOT+S',minimised_costs=['n','N','w'],protocols=protocols,identity_sha256=sha(a.output/'identity.json'),scope='All99 nonalternating intrinsic12 outputs first occur at n30. Each has the unique Pareto triple (n,N,w)=(30,14,13) within this sector. This is not a complete distance-two classification through30.')
 (a.output/'frontier.json').write_bytes(encode(frontier))
 with(a.output/'frontier.csv').open('w',newline='')as f:
  writer=csv.DictWriter(f,fieldnames=['output_id','d_Z','n','N','w','intrinsic_k','k','r']);writer.writeheader();writer.writerows({key:row[key]for key in writer.fieldnames}for row in protocols)
 certificate=dict(schema='d2-nonalternating-intrinsic12-sector-certification-v1',status='PASS',complete_for_pareto_in_stated_sector=True,maximum_length=30,exact_distance=2,intrinsic_dimension=12,output_condition='nonalternating',maximal_t1_flags=169,intrinsic12_flags=154,output_classes=99,frontier_triples=99,first_input_length=30,pareto_triple=[30,14,13],evidence=evidence,identity_sha256=sha(a.output/'identity.json'),frontier_sha256=sha(a.output/'frontier.json'),csv_sha256=sha(a.output/'frontier.csv'),higher_rank_overlap=dict(retained_physical_k_at_least12_tasks=107,physical_candidates=1,intrinsic12_candidates=1,all_alternating=True,tasks=overlap),width_optimality='For the final processed column, rank(R restricted to the measured prefix)=N and rank(H on the remaining singleton)=1 by full support. The exact live-row formula therefore gives k+1>=13. Every selected witness attains13. Nonalternation requires r>=2 and k>=12, hence N>=14. The independently reviewed scope proof excludes n<=29 and every other physical (r,k) atn30, including degenerate higher-k flags.',source_sha256={str(path.relative_to(D2)):sha(path)for path in(Path(__file__).resolve(),D2/'verification/audit_cutoff.py',D2/'verification/projective_nonunit/audit30_bridge_independent.py',D2/'verification/intrinsic_normalization/independent_audit.py')},scope='Complete only for nonalternating intrinsic12 outputs, exact distance2 and n<=30. Alternating outputs and other intrinsic dimensions are outside this certificate. No zero full-isotropic census is invented.')
 (a.output/'certification.json').write_bytes(encode(certificate));print(99,sha(a.output/'certification.json'),flush=True)
if __name__=='__main__':main()
