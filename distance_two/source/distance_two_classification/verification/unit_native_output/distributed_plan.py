"""Adapt a pinned distributed fixed corpus to the frozen normalization plan.

The same byte-level worker is used for complete corpora and explicit discovery
cohorts. A partial corpus can never acquire a complete-domain claim here.
"""
import argparse,hashlib,json,os,pathlib,tempfile
H=pathlib.Path(__file__).resolve().parent
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def need(condition,message):
 if not condition:raise ValueError(message)
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in('input','proof','audit','output'):p.add_argument('--'+name,type=pathlib.Path,required=True)
 for name in('proof','audit'):p.add_argument('--'+name+'-sha256',required=True)
 p.add_argument('--allow-cohort',action='store_true');p.add_argument('--chunk',type=int,default=65536);a=p.parse_args()
 need(1<=a.chunk<=65536 and not a.output.exists(),'Fresh output and supported chunk required')
 need(sha(a.proof)==a.proof_sha256 and sha(a.audit)==a.audit_sha256,'Caller-pinned evidence changed')
 proof=json.loads(a.proof.read_bytes());audit=json.loads(a.audit.read_bytes());n,k=proof['n'],proof['k'];complete=proof['complete_projective_unit_sector']
 need(type(complete)is bool and 8<=n<=30 and n%2==0 and 1<=k<=min(11,n//2-1),'Unsupported fixed corpus')
 need(proof['schema']==('d2-projective-distributed-fixed-complete-v1'if complete else'd2-projective-distributed-fixed-cohort-v1'),'Wrong producer schema')
 need(complete or a.allow_cohort,'Partial corpus requires explicit --allow-cohort')
 need(audit['schema']=='d2-distributed-fixed-independent-v1'and audit['status']=='PASS'and audit['complete_projective_unit_sector']==complete and(audit['n'],audit['k'])==(n,k)and audit['proof_sha256']==a.proof_sha256,'Wrong independent ordered-byte audit')
 need(proof['check_rows']==[(1<<n)-1]and proof['representative_rule']=='canonical-full-rref-drop-leading-row-unit-v1','Wrong physical representation')
 logical=proof['logical_records'];count=logical['records'];digest=logical['sha256'];coverage=proof['coverage'];ids=coverage['range_ids']
 need(type(count)is int and count>=0 and logical['file']==a.input.name and logical['bytes_per_record']==4*k and logical['encoding']=='big-endian uint32 logical row masks in canonical-key order','Wrong logical records')
 need(ids==sorted(set(ids))and all(type(x)is int and 0<=x<coverage['global_range_count']for x in ids)and coverage['range_count']==len(ids),'Invalid range authority')
 need(not complete or ids==list(range(coverage['global_range_count'])),'Complete claim lacks full range coverage')
 need(complete or proof['expected_projective_mass']is None,'Partial mass must not imply full incidence coverage')
 need(audit['projective_orbits']==proof['projective_orbits']==count and audit['logical_records_sha256']==digest and audit['canonical_records_sha256']==proof['canonical_records']['sha256']and audit['rank_records_sha256']==proof['rank_records']['sha256'],'Independent fixed bytes/count differ')
 need(audit['range_ids']==ids and audit['index_sha256']==coverage['index_sha256']and audit['ancestry_sha256']==proof['ancestry']['sha256']and audit['intrinsic_counts']==proof['intrinsic_counts']and audit['projective_mass']==proof['projective_mass'],'Independent coverage/census differs')
 need(sum(proof['intrinsic_counts'].values())==count and a.input.stat().st_size==4*k*count,'Wrong census/file length')
 ranges=[];entire=hashlib.sha256()
 with a.input.open('rb')as f:
  for first in range(0,count,a.chunk):
   number=min(a.chunk,count-first);body=f.read(number*4*k);need(len(body)==number*4*k,'Truncated physical stream');entire.update(body);ranges.append(dict(first=first,count=number,sha256=hashlib.sha256(body).hexdigest()))
  need(not f.read(1),'Trailing physical data')
 need(entire.hexdigest()==digest,'Physical stream digest differs')
 scope=('All projective unit-check physical flags, including zero and degenerate outputs. Normalization is not yet an output classification or Pareto certificate.'if complete else'Explicit selected-source discovery cohort only: positive output witnesses, with no global absence or physical/output completeness claim. Later global output equivalence requires exact keys or explicit basis witnesses.')
 plan=dict(schema='d2-unit-native-normalization-plan-v1',scope=scope,complete_physical_domain=complete,n=n,k=k,records=count,bytes_per_input_record=4*k,input_sha256=digest,producer_proof_sha256=a.proof_sha256,independent_ancestry_sha256=a.audit_sha256,chunk=a.chunk,ranges=ranges,plan_source_sha256=sha(pathlib.Path(__file__).resolve()),distributed_fixed_evidence=dict(producer_schema=proof['schema'],ordered_byte_audit_schema=audit['schema'],coverage=coverage,canonical_records_sha256=proof['canonical_records']['sha256'],rank_records_sha256=proof['rank_records']['sha256'],intrinsic_counts=proof['intrinsic_counts'],source_ancestry_sha256=proof['ancestry']['sha256']))
 a.output.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile(prefix='.'+a.output.name,dir=a.output.parent,delete=False)as f:f.write((json.dumps(plan,sort_keys=True,separators=(',',':'))+'\n').encode());temporary=pathlib.Path(f.name)
 try:os.link(temporary,a.output)
 finally:temporary.unlink()
 print(json.dumps(dict(records=count,ranges=len(ranges),complete_physical_domain=complete,plan_sha256=sha(a.output))))
if __name__=='__main__':main()
