"""Genuine n16 fixed publication controls for the parallel ancestry adapter."""
import argparse,ast,hashlib,json,shutil,subprocess,sys
from pathlib import Path
H=Path(__file__).resolve().parent;V=H.parent;D=V.parent;B=D/'baseline/projective_compact_distributed'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def packed(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False);calls=[]
 def call(command,ok=True):
  command=list(map(str,command));r=subprocess.run(command,capture_output=True,text=True,timeout=60);calls.append(dict(command=command,returncode=r.returncode,stdout=r.stdout[-2000:],stderr=r.stderr[-2000:]))
  if (r.returncode==0)!=ok:raise AssertionError(calls[-1])
 index=D/'baseline/projective_compressed/validation/final-v1/index.json';worker=B/'build-export/export'
 originals={True:B/'validation/n16-complete-v2/published/union-9f55f18cf633b23dff07',False:V/'projective_distributed/wrapper-validation-v1/partial-union/union-27a36f7f94f61b7b3fa7'}
 proofs={};audits={}
 for complete in (True,False):
  tag='complete'if complete else'partial';union=originals[complete];ancestry=H/'replay-validation-v1'/('full-4.json'if complete else'partial.json');out=a.output/tag
  command=[sys.executable,'-B',B/'publish_fixed.py','--index',index,'--index-sha256',sha(index),'--union',union,'--union-sha256',sha(union/'manifest.json'),'--ancestry',ancestry,'--ancestry-sha256',sha(ancestry),'--worker',worker,'--build-sha256',sha(worker.with_suffix('.build.json')),'--output',out]
  if not complete:command+=['--partial']
  call(command);proof=out/'q06-fixed.proof.json';proofs[complete]=proof;audit=a.output/(tag+'-audit.json');audits[complete]=audit
  verify=[sys.executable,'-B',H/'verify_fixed.py',proof,'--proof-sha256',sha(proof),'--ancestry-sha256',sha(ancestry),'--output',audit]
  if not complete:call(verify,False);verify+=['--allow-partial']
  call(verify)
  plan=[sys.executable,'-B',V/'unit_native_output/distributed_plan.py','--input',out/'q06-logical-u32be.bin','--proof',proof,'--proof-sha256',sha(proof),'--audit',audit,'--audit-sha256',sha(audit),'--output',a.output/(tag+'-plan.json')]
  if not complete:call(plan,False);plan+=['--allow-cohort']
  call(plan);assert json.loads((a.output/(tag+'-plan.json')).read_bytes())['complete_physical_domain']is complete
 # Original complete ancestry remains accepted without changing scientific fields.
 original=B/'validation/n16-fixed-v1/q06-fixed.proof.json';op=json.loads(original.read_bytes());oa=a.output/'original-ancestry-audit.json'
 call([sys.executable,'-B',H/'verify_fixed.py',original,'--proof-sha256',sha(original),'--ancestry-sha256',op['ancestry']['sha256'],'--output',oa])
 original_result=json.loads(oa.read_bytes());parallel_result=json.loads(audits[True].read_bytes())
 for key in ('complete_projective_unit_sector','n','k','projective_orbits','projective_mass','intrinsic_counts','index_sha256','range_ids','canonical_records_sha256','logical_records_sha256','rank_records_sha256'):
  assert original_result[key]==parallel_result[key]
 rejected=[]
 def fault(name,mutate):
  out=a.output/name;shutil.copytree(proofs[True].parent,out);proof=out/'q06-fixed.proof.json';value=json.loads(proof.read_bytes());mutate(out,value);proof.write_bytes(packed(value));call([sys.executable,'-B',H/'verify_fixed.py',proof,'--proof-sha256',sha(proof),'--ancestry-sha256',value['ancestry']['sha256'],'--output',a.output/(name+'-audit.json')],False);rejected.append(name)
 def bytes_changed(role):
  def change(out,value):
   p=out/value[role]['file'];body=bytearray(p.read_bytes());body[-1]^=1;p.write_bytes(body);value[role]['sha256']=sha(p)
  return change
 for role in ('logical_records','canonical_records','rank_records'):fault('coherent-'+role,bytes_changed(role))
 def unknown_source(out,value):
  p=out/value['ancestry']['file'];cert=json.loads(p.read_bytes());cert['sources']['projective_parallel/replay_union.py']='0'*64;p.write_bytes(packed(cert));value['ancestry']['sha256']=sha(p)
 fault('unknown-ancestry-source',unknown_source)
 fault('coverage-gap',lambda out,p:p['coverage'].update(range_ids=[0,1],range_count=2))
 fault('mass-change',lambda out,p:p.update(projective_mass=p['projective_mass']+1))
 fault('parent-change',lambda out,p:p.update(parent_proof_sha256='0'*64))
 fault('scope-change',lambda out,p:p.update(complete_projective_unit_sector=False,schema='d2-projective-distributed-fixed-cohort-v1',expected_projective_mass=None))
 # The actual ordered replay body and all census/range checks stay unchanged.
 old=(V/'projective_distributed/verify_fixed.py').read_text();new=(H/'verify_fixed.py').read_text();start=' if(cert[\'index_sha256\']';stop=' result=dict('
 assert old[old.index(start):old.index(stop)]==new[new.index(start):new.index(stop)]
 result=dict(schema='d2-parallel-fixed-adapter-controls-v1',status='PASS',scope='Genuine n16 complete and partial physical domains; no synthetic full n30 certificate.',records=2,partial_same_mass_remains_incomplete=True,original_and_parallel_scientific_fields_equal=True,unchanged_ordered_replay_and_census_body=True,unchanged_normalization_plan_accepts_explicitly_pinned_audit=True,rejected=rejected,calls=calls,sources={str(p.relative_to(V)):sha(p)for p in(H/'verify_fixed.py',H/'test_fixed.py',H/'replay-source-manifest.json',V/'projective_distributed/verify_fixed.py',V/'unit_native_output/distributed_plan.py')})
 (a.output/'audit.json').write_bytes(packed(result));print(json.dumps(dict(status='PASS',faults=len(rejected)+2)))
if __name__=='__main__':main()
