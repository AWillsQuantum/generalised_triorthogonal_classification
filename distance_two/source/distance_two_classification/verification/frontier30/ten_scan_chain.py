"""Authenticate an ordered nested-source chain of exact q10 restriction partitions."""
import hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
FROZEN={
 'verification/frontier30/seal_ten.py':'cd6575f3d54ce3ee22fae7399855329bd7210accbdebcf8f5252c91979eec605',
 'verification/alternating_catalog10/partition_compact.py':'8b6cc673c42c51742a07bc00bf02735231784140154602448e6499bc0e7c4e88',
 'verification/alternating_catalog10/audit_partition.py':'c24d9ec6ff3abda828931af8c992e947cdae7892747c63c23088d3149610e3d4',
 'verification/alternating_catalog10/collect_partition.py':'12f3bbd8974e5e666ace80c83ba92cf9447a4c529430d8f9593d829af1ee839f',
 'verification/alternating_catalog10/check_arrays.py':'00332c2c36e76707f1976662627bcec9a6d90baa65faf96efc8ceebb7eb41f78'}

def sha(path):
 with path.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def need(ok,message):
 if not ok:raise ValueError(message)
def read(path):return json.loads(path.read_bytes())
def frozen_sources():
 for name,digest in FROZEN.items():need(sha(D2/name)==digest,'Frozen original check changed: '+name)
 return dict(FROZEN)
def resolve(name):
 p=Path(name);need(not p.is_absolute()and'..'not in p.parts,'Expected repository-relative chain evidence')
 return D2/p

def links(records,final_range_ids,parent_audit_sha256):
 """Pure chain logic; tests may supply a small explicit final range universe.

 The production gate always supplies exactly range(7529) and the certified
 n30/q12 parent audit hash. No command-line small-scope admission exists.
 """
 need(1<=len(records)<=64,'Expected a bounded nonempty nested scan chain')
 previous=None;common=None;scanned=0;stages=[];seen=set()
 for number,record in enumerate(records):
  part,audit,scan,anc=(record[k]for k in('partition','partition_audit','scan','ancestry'))
  source=part['source'];ids=source['range_ids'];last=number==len(records)-1
  need(part['schema']=='d2-length30-compact-restriction-parts-v1'and source['type']=='d2-distributed-compact-union-v1'
       and source['physical_checked']is True,'Wrong physical source/partition scope')
  need(anc['schema']=='d2-distributed-independent-union-v1'and anc['status']=='PASS'and(anc['n'],anc['k'])==(30,11)
       and anc['parent_audit_sha256']==parent_audit_sha256,'Independent source ancestry is missing or inconsistent')
  need(source['manifest_sha256']==anc['union_manifest_sha256']and source['union_sha256']==anc['union_sha256']
       and source['unique']==anc['unique']and ids==anc['range_ids']and anc['projective_mass']>0,'Partition source differs from independently certified union')
  need(ids==sorted(set(ids))and set(ids)<=set(final_range_ids),'Invalid source range authority')
  identity=tuple(anc[k]for k in('index_sha256','campaign_sha256','native_worker_sha256','native_build_sha256','parent_audit_sha256','parent_ledger_sha256','parent_proof_sha256'))
  if common is None:common=identity
  need(identity==common,'Nested cohorts have different original physical identities')
  need(source['manifest_sha256']not in seen,'Duplicate source stage');seen.add(source['manifest_sha256'])
  if previous is None:
   need(part['excluded_cohort']is None and part['parents_in_cohort']==0,'Initial scan leaves an unexplained cohort gap')
  else:
   need(part['excluded_cohort']==previous,'Excluded cohort is not the preceding complete source')
   need(set(previous['range_ids'])<set(ids),'Source ranges do not strictly extend the preceding stage')
   need(part['parents_in_cohort']==previous['unique'],'Excluded source cardinality differs')
  need(anc['complete_projective_unit_sector']is last,'Only the last chain source may claim full coverage')
  need(source['coverage']==('complete_original_native_range_union'if last else'partial_original_native_range_union'),'Wrong source completeness label')
  if last:need(ids==final_range_ids,'Final ancestry lacks the entire original range domain')
  need(audit['status']=='PASS'and audit['covered']==source['unique']and audit['remaining']==part['parents_in_parts']
       and audit['excluded']==part['parents_in_cohort']and audit['partition_parts']==len(part['parts']), 'Independent slice partition census differs')
  need(scan['status']=='PASS'and scan['complete_partition']is True and scan['sample']==part['parents_in_parts']
       and scan['excluded_parents']==part['parents_in_cohort']and scan['hyperplanes']==2047*scan['sample'], 'Restriction scan is partial or has the wrong domain')
  need(part['parents_in_parts']>=0 and part['parents_in_cohort']>=0
       and part['parents_in_parts']+part['parents_in_cohort']==source['unique'],'Source minus cohort cardinality does not close')
  need(sum(p['parents']for p in part['parts'])==part['parents_in_parts']
       and sum(p['excluded']for p in part['parts'])==part['parents_in_cohort'],'Part totals differ')
  scanned+=scan['sample'];previous=source
  stages.append(dict(stage=number,source_manifest_sha256=source['manifest_sha256'],source_union_sha256=source['union_sha256'],
                     source_unique=source['unique'],source_projective_mass=anc['projective_mass'],source_range_ids=ids,
                     excluded_unique=part['parents_in_cohort'],scanned_unique=scan['sample'],scan_sha256=record.get('scan_sha256'),
                     partition_sha256=record.get('partition_sha256'),partition_audit_sha256=record.get('partition_audit_sha256'),
                     ancestry_sha256=record.get('ancestry_sha256')))
 need(scanned==previous['unique'],'Nested differences do not exhaust the final physical parent set')
 return dict(schema='d2-ten-nested-physical-scan-closure-v1',status='PASS',complete_physical_restriction_domain=True,
             n=30,parent_logical_k=11,normal_count_per_parent=2047,stages=stages,physical_parents=scanned,
             final_union_sha256=previous['union_sha256'],final_manifest_sha256=previous['manifest_sha256'],
             final_projective_mass=records[-1]['ancestry']['projective_mass'],final_range_ids=final_range_ids,
             original_identity=dict(zip(('index_sha256','campaign_sha256','native_worker_sha256','native_build_sha256','parent_audit_sha256','parent_ledger_sha256','parent_proof_sha256'),common,strict=True)),
             proof='Each independently replayed partition is S_i minus S_(i-1), with S_-1 empty; exact excluded-source equality binds the adjacent sets including all canonical key and Aut bytes. These disjoint differences telescope to the independently certified complete final source. Original native ranges are ancestry labels, not disjointness claims about deduplicated physical keys.')

def load(path,pin,bind):
 need(sha(path)==pin,'Caller-pinned scan chain changed');plan=read(path)
 need(plan['schema']=='d2-ten-nested-scan-chain-plan-v1'and 1<=len(plan['stages'])<=64,'Wrong nested scan plan schema')
 bind(path);frozen_sources();records=[]
 for entry in plan['stages']:
  folder=resolve(entry['partition']);scan=resolve(entry['scan']);ancestry=resolve(entry['ancestry'])
  paths={'partition':folder/'partition.json','partition_audit':folder/'independent-partition.json','scan':scan/'search.json','ancestry':ancestry}
  record=dict(partition_folder=folder,scan_folder=scan,ancestry_path=ancestry)
  for key,p in paths.items():
   need(bind(p)==entry[key+'_sha256'],'Pinned stage evidence differs: '+key)
   record[key]=read(p);record[key+'_sha256']=entry[key+'_sha256']
  part,audit,spec=record['partition'],record['partition_audit'],record['scan']
  need(part['code_sha256']==bind(D2/'verification/alternating_catalog10/partition_compact.py'), 'Unknown partition producer')
  need(audit['source_sha256']==bind(D2/'verification/alternating_catalog10/audit_partition.py'), 'Unknown independent partition replay')
  need(audit['partition_sha256']==spec['partition_sha256']==record['partition_sha256']
       and spec['partition_audit_sha256']==record['partition_audit_sha256'],'Independent partition/scan binding differs')
  records.append(record)
 parent_pin=bind(D2/'verification/projective_stream/n30-q12-audit.json')
 index_path=resolve(plan['index']);need(bind(index_path)==plan['index_sha256'],'Pinned original parent index changed')
 index=read(index_path)
 need(index['schema']=='d2-projective-parent-range-index-v1'and(index['n'],index['k'])==(30,11)
      and len(index['ranges'])==7529 and index['parent_ancestry_audit_sha256']==parent_pin,'Wrong complete original parent index')
 for record in records:
  anc=record['ancestry'];ids=anc['range_ids']
  need(anc['index_sha256']==plan['index_sha256']and anc['parent_ledger_sha256']==index['source']['ledger_sha256']
       and anc['parent_proof_sha256']==index['source']['proof_sha256'],'Source ancestry and original indexed parents differ')
  need(ids==sorted(set(ids))and all(type(i)is int and 0<=i<7529 for i in ids),'Invalid source range index')
  need(anc['selected_parent_mass']==sum(index['ranges'][i]['mass']for i in ids)
       and anc['selected_parent_incidence']==sum(index['ranges'][i]['weighted_incidence']for i in ids),'Source ancestry parent incidence differs')
 proof=links(records,list(range(7529)),parent_pin)
 need(proof['final_projective_mass']==index['expected_child_projective_mass'],'Final projective mass does not close against original parents')
 proof.update(plan_sha256=pin,index_sha256=plan['index_sha256'],sources=dict(frozen_sources(),**{str(Path(__file__).resolve().relative_to(D2)):sha(Path(__file__))}))
 return records,proof
