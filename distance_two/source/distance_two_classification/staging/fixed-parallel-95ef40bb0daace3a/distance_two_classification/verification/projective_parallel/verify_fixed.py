"""Independent fixed-byte replay with explicitly authenticated parallel ancestry.

The ordered physical-byte, rank, range and mass checks are preserved from the
frozen original verifier. Only the reviewed ancestry source namespace differs.
"""
import argparse,collections,hashlib,importlib.util,json,signal,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
ORIGINAL_VERIFY_SHA='1a11152eb8d49e89938e18c1078451f5454f5a7d1e1da5b926189cc28d10522a'
PARALLEL_RELEASE_SHA='1f897cc2f0c1bcf1317d0ec4b0b790e8a85e91dd2f6c9edcc7c1dac021a54d62'

def authenticate():
 def digest(p):
  with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
 original=HERE.parent/'projective_distributed/verify_fixed.py'
 manifest=HERE/'replay-source-manifest.json'
 if digest(original)!=ORIGINAL_VERIFY_SHA or digest(manifest)!=PARALLEL_RELEASE_SHA:
  raise ValueError('Frozen fixed verifier or reviewed parallel source manifest changed')
 for name,value in json.loads(manifest.read_bytes())['files'].items():
  if digest(HERE.parent/name)!=value:raise ValueError('Reviewed parallel source closure changed: '+name)
authenticate()
spec=importlib.util.spec_from_file_location('d2_fixed_parallel_ancestry',HERE/'replay_union.py')
parallel=importlib.util.module_from_spec(spec);spec.loader.exec_module(parallel)
budget,interrupt,pin,publish,sha=parallel.budget,parallel.interrupt,parallel.pin,parallel.publish,parallel.sha

def fixed_sources():
 authenticate()
 return {**parallel.sources(),'projective_distributed/verify_fixed.py':ORIGINAL_VERIFY_SHA,
         'projective_parallel/replay-source-manifest.json':PARALLEL_RELEASE_SHA,
         'projective_parallel/verify_fixed.py':sha(Path(__file__).resolve())}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('proof',type=Path);p.add_argument('--proof-sha256',required=True);p.add_argument('--ancestry-sha256',required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--seconds',type=float,default=1800);p.add_argument('--allow-partial',action='store_true');a=p.parse_args();started=time.monotonic();deadline=started+a.seconds
 if a.seconds<=0 or a.output.exists():raise ValueError('Fresh immutable audit and finite budget required')
 for sig in(signal.SIGTERM,signal.SIGINT):signal.signal(sig,interrupt)
 pin(a.proof,a.proof_sha256);proof=json.loads(a.proof.read_bytes());folder=a.proof.parent;n,k=proof['n'],proof['k']
 complete=proof['complete_projective_unit_sector'];expected_schema='d2-projective-distributed-fixed-complete-v1'if complete else'd2-projective-distributed-fixed-cohort-v1'
 if proof['schema']!=expected_schema or(not complete and not a.allow_partial)or not 8<=n<=30 or n%2 or not 1<=k<n//2 or proof['check_rows']!=[(1<<n)-1]or proof['representative_rule']!='canonical-full-rref-drop-leading-row-unit-v1':raise ValueError('Wrong fixed scope or partial scope not explicitly permitted')
 if proof['ancestry']['sha256']!=a.ancestry_sha256:raise ValueError('Caller-pinned independent ancestry required')
 ancestry_path=folder/proof['ancestry']['file'];pin(ancestry_path,a.ancestry_sha256);cert=json.loads(ancestry_path.read_bytes());index_path=folder/proof['coverage']['index_file'];pin(index_path,proof['coverage']['index_sha256']);index=json.loads(index_path.read_bytes())
 if cert['schema']!='d2-distributed-independent-union-v1'or cert['status']!='PASS'or cert['complete_projective_unit_sector']!=complete or cert['sources']not in(parallel.original_union_sources(),parallel.sources()):raise ValueError('Unknown/incomplete independent ancestry implementation')
 if(cert['index_sha256']!=proof['coverage']['index_sha256']or(complete and cert['range_ids']!=list(range(len(index['ranges']))))or cert['range_ids']!=proof['coverage']['range_ids']or proof['coverage']['range_count']!=len(cert['range_ids'])or proof['coverage']['global_range_count']!=len(index['ranges'])or(cert['n'],cert['k'])!=(n,k)
    or cert['unique']!=proof['projective_orbits']or cert['projective_mass']!=proof['projective_mass']or(complete and cert['projective_mass']!=index['expected_child_projective_mass'])or cert['intrinsic_counts']!=proof['intrinsic_counts']
    or proof['weighted_parent_incidence']!=cert['selected_parent_incidence']or proof['child_upper_extension_count']!=index['child_extension_count']or index['child_extension_count']!=(1<<(n-2-2*k))-1
    or index['child_weighted_incidence']!=index['child_extension_count']*index['expected_child_projective_mass']or proof['expected_projective_mass']!=(index['expected_child_projective_mass']if complete else None)):raise ValueError('Census/incidence/coverage differs')
 if proof['parent_ancestry_audit_sha256']!=cert['parent_audit_sha256']or proof['parent_ledger_sha256']!=cert['parent_ledger_sha256']or proof['parent_proof_sha256']!=cert['parent_proof_sha256']:raise ValueError('Parent ancestry differs')
 if proof['union_manifest']['sha256']!=cert['union_manifest_sha256']:raise ValueError('Producer union link differs')
 pin(folder/proof['union_manifest']['file'],cert['union_manifest_sha256'])
 records=proof['projective_orbits'];cb=4*(k+3)+16;lb=4*k;roles=[('canonical_records',cb),('logical_records',lb),('rank_records',1)];paths={}
 for role,size in roles:
  value=proof[role];path=folder/value['file'];pin(path,value['sha256'])
  if value['records']!=records or value['bytes_per_record']!=size or path.stat().st_size!=records*size:raise ValueError('Wrong fixed record length/count')
  paths[role]=path
 if proof['canonical_records']['sha256']!=cert['union_sha256']or proof['rank_records']['sha256']!=cert['ranks_sha256']:raise ValueError('Fixed input is not independently physically certified')
 counts=collections.Counter();seen=0
 with paths['canonical_records'].open('rb')as canonical,paths['logical_records'].open('rb')as logical,paths['rank_records'].open('rb')as ranks:
  while block:=canonical.read(cb*65536):
   budget(deadline)
   if len(block)%cb:raise ValueError('Truncated canonical input')
   number=len(block)//cb;expected=b''.join(block[offset+12:offset+12+lb]for offset in range(0,len(block),cb));actual=logical.read(number*lb)
   if actual!=expected:raise ValueError('Logical rows differ from the exact certified ordered full-RREF complement')
   sidecar=ranks.read(number)
   if len(sidecar)!=number or any(x>k for x in sidecar):raise ValueError('Invalid ordered rank sidecar')
   counts.update(sidecar);seen+=number
  if logical.read(1)or ranks.read(1):raise ValueError('Trailing fixed output records')
 if seen!=records or {str(x):v for x,v in counts.items()}!=cert['intrinsic_counts']:raise ValueError('Intrinsic rank/count replay differs')
 for role,_ in roles:pin(paths[role],proof[role]['sha256'])
 pin(a.proof,a.proof_sha256);budget(deadline)
 result=dict(schema='d2-distributed-fixed-independent-v1',status='PASS',complete_projective_unit_sector=complete,n=n,k=k,projective_orbits=records,projective_mass=cert['projective_mass'],intrinsic_counts=cert['intrinsic_counts'],proof_sha256=a.proof_sha256,ancestry_sha256=a.ancestry_sha256,index_sha256=cert['index_sha256'],range_ids=cert['range_ids'],canonical_records_sha256=proof['canonical_records']['sha256'],logical_records_sha256=proof['logical_records']['sha256'],rank_records_sha256=proof['rank_records']['sha256'],sources=fixed_sources(),seconds=time.monotonic()-started,scope='Exact ordered logical-byte and intrinsic-sidecar replay against the independently physically certified canonical-key union. '+('Complete projective unit sector.'if complete else'Selected-source discovery cohort only; no global absence/completeness claim.')+' No all-isotropic census is asserted.')
 publish(a.output,result);print(json.dumps(dict(status='PASS',records=records,seconds=result['seconds'])))
if __name__=='__main__':main()
