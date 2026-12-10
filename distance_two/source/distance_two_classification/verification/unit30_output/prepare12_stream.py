"""Stream an externally pinned unit30/k12 ledger into bounded normalization parts.

Intrinsic<12 flags are listed separately under the strict-even shortening
reduction. Final task admission still requires the independent raw ancestry
audit and through29 certification; this preparer alone makes no such claim.
"""
import argparse,collections,hashlib,json,pathlib
H=pathlib.Path(__file__).resolve().parent
PIN='451e343acb267d84564378a0f2a7a880a349da3d1cf1bd18eaf31dc33c0e1c35'
RAW='a9c08044c1584d7fa40cca9ffdf3b567b54223e9bbd315cb109fdee0edcc5878'
def sha(p):
 with pathlib.Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def encode(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def main():
 p=argparse.ArgumentParser();p.add_argument('raw',type=pathlib.Path);p.add_argument('proof',type=pathlib.Path);p.add_argument('registry',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);p.add_argument('--registry-sha256',required=True);p.add_argument('--part-size',type=int,default=10000);a=p.parse_args()
 assert __debug__ and not a.output.exists() and sha(a.proof)==PIN and sha(a.registry)==a.registry_sha256 and 1<=a.part_size<=20000
 proof=json.loads(a.proof.read_bytes());assert proof['raw_sha256']==RAW and proof['census']['nonzero_representatives']==3854825
 a.output.mkdir(parents=True);full=a.output/'full';pilot=a.output/'pilot';full.mkdir();pilot.mkdir()
 registry=json.loads(a.registry.read_bytes());assert len(registry)==2945 and len({v['output_id']for v in registry})==len(registry) and all(v['q']==12 and v['index']==i for i,v in enumerate(registry))
 parts={};partrows=[];sample=[[]for _ in range(8)];count=kept=weight=0;hist=collections.Counter();digest=hashlib.sha256();footer=None
 def flush():
  if not partrows:return
  tag=f'k12-part{len(parts):04d}';path=full/(tag+'.jsonl');path.write_bytes(b''.join(map(encode,partrows)))
  parts[tag]=dict(file=path.name,kind='physical',k=12,records=len(partrows),first_raw_index=partrows[0]['index'],last_raw_index=partrows[-1]['index'],sha256=sha(path));partrows.clear()
 with (full/'degenerate-indices.jsonl').open('wb')as omitted,a.raw.open('rb')as stream:
  for line in stream:
   digest.update(line);row=json.loads(line)
   if row['kind']=='projective_census':assert footer is None;footer=row;continue
   assert footer is None and row['kind']=='raw_candidate' and (row['n'],row['r'],row['k'],row['check_rows'])==(30,1,12,[(1<<30)-1])
   assert row['d_Z']==2 and row['error_coefficient']==435 and len(row['logical_rows'])==12 and all(0<=x<1<<30 for x in row['logical_rows'])
   q=row['intrinsic_k'];assert 1<=q<=12;hist[q]+=1;weight+=row['orbit_size'];record=dict(index=count,raw=row)
   if q==12:
    partrows.append(record);kept+=1
    if count%997==0:sample[(count//997)%8].append(record)
    if len(partrows)==a.part_size:flush()
   else:omitted.write(encode(dict(index=count,intrinsic_k=q,raw_record_sha256=hashlib.sha256(encode(row)).hexdigest())))
   count+=1
   if count%100000==0:print(json.dumps(dict(scanned=count,nondegenerate=kept,parts=len(parts))),flush=True)
 flush();assert digest.hexdigest()==RAW and footer==proof['census'] and count==footer['nonzero_representatives'] and weight==footer['weighted_nonzero']
 common=dict(schema='d2-unit30-normalization-inputs-v1',n=30,k=12,raw_sha256=RAW,proof_sha256=PIN,normalizer_source_sha256=sha(H/'normalize.cpp'),preparer_sha256=sha(__file__),source_registry_sha256=a.registry_sha256,census=footer,intrinsic_distribution=dict(hist),canonicalized_physical=kept,omitted_degenerate=count-kept,omission_scope='Every omitted positive flag has physicalk12>intrinsicq. The reviewed strict-even unit reduction yields a same-output projective exactd2 witness at n<=28,N=w=q+1. Final Pareto admission requires the independent physical ancestry audit and the completed through29 certificate.')
 for root,partdict,blocks in [(full,parts,None),(pilot,{},sample)]:
  if blocks is not None:
   for i,block in enumerate(blocks):
    assert block;tag=f'k12-pilot{i:02d}';path=root/(tag+'.jsonl');path.write_bytes(b''.join(map(encode,block)));partdict[tag]=dict(file=path.name,kind='physical',k=12,records=len(block),sha256=sha(path))
  (root/'registry.json').write_bytes(encode(registry));tag='registry-part00';path=root/(tag+'.jsonl');path.write_bytes(b''.join(map(encode,registry)));partdict[tag]=dict(file=path.name,kind='registry',records=len(registry),sha256=sha(path))
  m=dict(common,parts=partdict,registry_sha256=sha(root/'registry.json'),pilot_only=blocks is not None)
  if blocks is None:m['degenerate_indices_sha256']=sha(full/'degenerate-indices.jsonl')
  (root/'manifest.json').write_bytes(encode(m))
 summary=dict(passed=True,physical=count,intrinsic=dict(hist),full_parts=len(parts),full_manifest_sha256=sha(full/'manifest.json'),pilot_manifest_sha256=sha(pilot/'manifest.json'),pilot_physical=sum(map(len,sample)),preparer_sha256=sha(__file__))
 (a.output/'preparation.json').write_bytes(encode(summary));print(json.dumps(summary),flush=True)
if __name__=='__main__':main()
