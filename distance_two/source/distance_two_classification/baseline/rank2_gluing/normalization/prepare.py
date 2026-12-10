"""Freeze a finite audited rank-two raw cohort in bounded normalization parts."""
import argparse,hashlib,json,math,os
from pathlib import Path
HERE=Path(__file__).resolve().parent;D2=HERE.parents[2]
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def encode(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--audit',type=Path,action='append',required=True);p.add_argument('--raw-folder',type=Path,action='append',required=True);p.add_argument('--records-per-part',type=int,default=20000);p.add_argument('--maximum-k',type=int,default=12);a=p.parse_args()
 assert __debug__ and len(a.audit)==len(a.raw_folder) and 1<=a.records_per_part<=100000 and 4<=a.maximum_k<=12
 domainpath=D2/'data/rank2-maximal-seeds30.json';domain=read(domainpath);domainpin=sha(domainpath)
 assert domainpin=='32fea355420ebddace5d2e31a7a5ebc9667ac7bfbc103223685f4298964e8b4a'
 temp=D2/'staging'/f'rank2-normalization-input.building-{os.getpid()}';temp.mkdir()
 parts={};levels={};audits={};seen=set();physical_count=0
 for auditpath,folder in zip(a.audit,a.raw_folder,strict=True):
  auditpath=auditpath.resolve();folder=folder.resolve();audit=read(auditpath)
  assert audit['schema']=='d2-rank2-descent-union-independent-audit-v1' and audit['status']=='PASS' and audit['seed_domain_sha256']==domainpin
  assert audit['source_sha256']==sha(D2/'verification/rank2_gluing/audit_union.py')
  h=audit['check_space_id'];assert h not in seen;seen.add(h);group=next(g for g in domain['groups']if g['check_space_id']==h)
  audits[str(auditpath.relative_to(D2))]=sha(auditpath)
  for level in audit['levels']:
   k=level['k']
   if k>a.maximum_k:continue
   proofpath=folder/f'q{k:02}-proof.json';proof=read(proofpath);rawpath=folder/f'q{k:02}-raw.jsonl';tag=f'{h}-k{k:02}'
   assert sha(proofpath)==level['proof_sha256'] and sha(rawpath)==proof['raw_sha256']
   assert proof['inputs']['seed_domain_sha256']==domainpin and proof['complete_nonalternating_projective_level']
   count=proof['nonalternating_orbits'];assert count==level['orbits']
   number=math.ceil(count/a.records_per_part);names=[f'{tag}-p{i:03}'for i in range(number)]
   streams=[(temp/(name+'.jsonl')).open('wb')for name in names];sizes=[0]*number;weight=observed=0
   try:
    with rawpath.open()as source:
     for i,line in enumerate(source):
      raw=json.loads(line);assert raw['kind']=='raw_candidate' and (raw['n'],raw['k'],raw['r'],raw['check_rows'])==(30,k,2,group['check_rows'])
      part=i%number;streams[part].write(encode(dict(index=i,raw=raw)));sizes[part]+=1;weight+=raw['orbit_size'];observed+=1
   finally:
    for stream in streams:stream.close()
   assert observed==count and weight==proof['weighted_nonalternating'];physical_count+=observed
   for i,name in enumerate(names):parts[name]=dict(kind='physical',level=tag,k=k,check_space_id=h,part=i,parts=number,file=name+'.jsonl',records=sizes[i],sha256=sha(temp/(name+'.jsonl')))
   task=next((t for t in group['tasks']if t['k']==k),None)
   levels[tag]=dict(task=task,n=30,r=2,k=k,check_space_id=h,check_rows=group['check_rows'],raw_path=str(rawpath.relative_to(D2)),raw_sha256=sha(rawpath),proof_path=str(proofpath.relative_to(D2)),proof_sha256=sha(proofpath),records=count,weighted_nonalternating=weight,part_tags=names)
 manifest=dict(schema='d2-rank2-union-normalization-manifest-v1',normalizer_source_sha256=sha(HERE/'normalize.cpp'),seed_domain_sha256=domainpin,parts=parts,levels=levels,independent_raw_audits=audits,check_spaces=sorted(seen),physical_records=physical_count,preparer_sha256=sha(Path(__file__).resolve()),scope='Exactly the named independently audited nonalternating rank-two n30 raw levels. Normalization coverage and unresolved fallback branches remain explicit; no unnamed H or full isotropic census is claimed.')
 (temp/'manifest.json').write_bytes(encode(manifest));final=D2/'staging'/('rank2-normalization-input-'+sha(temp/'manifest.json')[:16]);assert not final.exists();temp.replace(final)
 print(json.dumps(dict(input=str(final),sha256=sha(final/'manifest.json'),records=physical_count,parts=len(parts),groups=len(seen))),flush=True)
if __name__=='__main__':main()
