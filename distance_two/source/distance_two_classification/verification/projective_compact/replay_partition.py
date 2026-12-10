"""Independent exact original-zstd to binary-partition replay; no producer imports.

This certifies one explicitly selected partition, not the completed child union.
The final audit must combine every partition, independent exact bucket-membership
audits and a global ledger/census replay, rooted in the pinned parent audit.
"""
import argparse,hashlib,io,json,time,zlib
from math import factorial
from pathlib import Path
import zstandard
HERE=Path(__file__).resolve().parent
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in('index','campaign','parent','partition','parent_audit','native_worker','output'):p.add_argument('--'+name.replace('_','-'),type=Path,required=True)
 for name in('index','campaign','partition','parent_audit'):p.add_argument('--'+name.replace('_','-')+'-sha256',required=True)
 p.add_argument('--seconds',type=float,default=3600);a=p.parse_args();start=time.monotonic();deadline=start+a.seconds
 if a.seconds<=0 or a.output.exists():raise ValueError('Fresh immutable audit output and finite positive budget required')
 def budget():
  if time.monotonic()>deadline:raise TimeoutError('Independent partition audit deadline')
 for path,pin in((a.index,a.index_sha256),(a.campaign/'campaign.json',a.campaign_sha256),(a.partition/'manifest.json',a.partition_sha256),(a.parent_audit,a.parent_audit_sha256)):
  if sha(path)!=pin:raise ValueError('Wrong caller-pinned evidence')
 index=json.loads(a.index.read_bytes());campaign=json.loads((a.campaign/'campaign.json').read_bytes());part=json.loads((a.partition/'manifest.json').read_bytes());ancestry=json.loads(a.parent_audit.read_bytes())
 n,k=index['n'],index['k'];order=factorial(n);identity=part['identity'];domain=campaign['domain'];unit=(1<<n)-1
 if(index['schema']!='d2-projective-parent-range-index-v1'or campaign['schema']!='d2-projective-compressed-campaign-v1'or part['schema']!='d2-projective-compact-partition-v1'
   or not 8<=n<=32 or n%2 or not 1<=k<n//2 or domain['n']!=n or domain['k']!=k or domain['check_rows']!=[unit]
   or campaign['index_sha256']!=a.index_sha256 or identity['index_sha256']!=a.index_sha256 or identity['campaign_sha256']!=a.campaign_sha256 or identity['domain']!=domain
   or identity['representative_rule']!='canonical-full-rref-drop-leading-row-unit-v1' or identity['key_words']!=k+3 or identity['record_bytes']!=4*(k+3)+16):raise ValueError('Wrong independent replay scope')
 levels=[x for x in ancestry['levels']if(x['n'],x['k'])==(n,k+1)]
 if ancestry['status']!='PASS'or len(levels)!=1 or levels[0]['proof_sha256']!=index['source']['proof_sha256']or levels[0]['ledger_sha256']!=index['source']['ledger_sha256']or a.parent_audit_sha256!=index['parent_ancestry_audit_sha256']:raise ValueError('Parent trust root mismatch')
 if sha(a.parent.with_suffix('.proof.json'))!=index['source']['proof_sha256']or a.parent.stat().st_size!=index['ledger_bytes']:raise ValueError('Wrong parent proof/size')
 if sha(a.native_worker)!=domain['worker_sha256']or sha(a.native_worker.with_suffix('.build.json'))!=domain['build_sha256']:raise ValueError('Wrong source-audited native producer')
 build=json.loads(a.native_worker.with_suffix('.build.json').read_bytes())
 if build['schema']!='d2-projective-descent-build-v1'or build['binary_sha256']!=domain['worker_sha256']:raise ValueError('Wrong native build receipt')
 shards,buckets=identity['shards'],identity['buckets'];shard=part['shard']
 if not 1<=shards<=64 or not 0<=shard<shards or not 1<=buckets<=256 or buckets&(buckets-1):raise ValueError('Unsupported finite partition layout')
 assigned=list(range(shard,len(index['ranges']),shards))
 if part['range_ids']!=assigned or[x['range_id']for x in part['parts']]!=assigned or[x['bucket']for x in part['buckets']]!=list(range(buckets)):raise ValueError('Selected range coverage differs')
 start_id=offset=0
 for r in index['ranges']:
  if r['start']!=start_id or r['offset']!=offset or not 0<r['count']<=512:raise ValueError('Parent index is not gap-free')
  start_id+=r['count'];offset+=r['bytes']
 if start_id!=index['parent_count']or offset!=index['ledger_bytes']:raise ValueError('Incomplete full parent index')
 streams=[];hashes=[];bucket_counts=[0]*buckets;parts=[];observed_mass=observed_incidence=occurrences=0
 try:
  for b in part['buckets']:
   path=a.partition/b['file']
   if path.stat().st_size!=b['bytes']:raise ValueError('Wrong partition byte length')
   streams.append(path.open('rb'));hashes.append(hashlib.sha256())
  with a.parent.open('rb')as parent:
   for number,listed in zip(assigned,part['parts'],strict=True):
    budget();entry=index['ranges'][number];parent.seek(entry['offset']);body=parent.read(entry['bytes'])
    if hashlib.sha256(body).hexdigest()!=entry['sha256']:raise ValueError('Changed original parent slice')
    parents=[json.loads(x)for x in body.splitlines()]
    if len(parents)!=entry['count']:raise ValueError('Wrong original parent count')
    payload=b'';mass=incidence=forms=0
    for row in parents:
     logical=row['logical_rows'];weight=row['orbit_size']
     if len(logical)!=k+1 or row['automorphism_order']*weight!=order or weight<=0:raise ValueError('Invalid source-parent row/weight')
     payload+=(' '.join(map(str,logical))+'\n').encode();columns=[sum(((logical[i]>>j)&1)<<i for i in range(k+1))for j in range(n)]
     if len(set(columns))!=n:raise ValueError('Source parent is not projective')
     forbidden={columns[i]^columns[j]for i in range(n)for j in range(i)};admissible=(1<<(k+1))-1-len(forbidden)
     mass+=weight;forms+=admissible;incidence+=weight*admissible
    if(hashlib.sha256(payload).hexdigest()!=entry['payload_sha256']or(mass,forms,incidence)!=(entry['mass'],entry['admissible_functionals'],entry['weighted_incidence'])):raise ValueError('Independent parent incidence/payload replay differs')
    observed_mass+=mass;observed_incidence+=incidence
    source=a.campaign/f'q{k:02}-parts-zstd'/f"{entry['start']:09}-{entry['count']:05}.jsonl.zst";rp=source.with_suffix('.receipt.json');receipt=json.loads(rp.read_bytes())
    inputs=dict(domain=domain,start=entry['start'],count=entry['count'],payload_sha256=entry['payload_sha256'])
    if(receipt['schema']!='d2-projective-native-zstd-v1'or receipt['native']['inputs']!=inputs or receipt['storage_source_sha256']!=index['sources']['storage.py']
      or receipt['storage']['codec']!='zstandard'or receipt['storage']['level']!=3 or sha(rp)!=listed['receipt_sha256']or sha(source)!=receipt['storage']['compressed_sha256']
      or source.stat().st_size!=receipt['storage']['compressed_bytes']or listed['compressed_sha256']!=receipt['storage']['compressed_sha256']):raise ValueError('Original native range binding differs')
    raw_digest=hashlib.sha256();raw_bytes=lines=local=0;previous=None;footer=None
    with source.open('rb')as zf,zstandard.ZstdDecompressor().stream_reader(zf,read_across_frames=True)as reader,io.BufferedReader(reader,buffer_size=1<<20)as decoded:
     while line:=decoded.readline(1<<20):
      if not line.endswith(b'\n')or footer is not None:raise ValueError('Invalid terminal native stream')
      raw_digest.update(line);raw_bytes+=len(line);lines+=1
      if raw_bytes>receipt['storage']['raw_bytes']:raise ValueError('Decoded native bound exceeded')
      row=json.loads(line)
      if row['kind']=='projective_complete':footer=row;continue
      key=row['key'];aut=row['automorphism_order']
      if(row['kind']!='projective_orbit'or len(key)!=k+3 or key[:2]!=[n+256+65536*k,unit]or any(type(x)is not int or not 0<x<=unit for x in key[2:])
         or type(aut)is not int or aut<=0 or aut*row['orbit_size']!=order or len(row['logical_rows'])!=k):raise ValueError('Malformed original canonical flag')
      exact=b''.join(x.to_bytes(4,'big')for x in key)
      if previous is not None and exact<=previous:raise ValueError('Original native keys are not strictly ordered')
      previous=exact;encoded=exact+aut.to_bytes(16,'big');bucket=zlib.crc32(exact)&(buckets-1);actual=streams[bucket].read(len(encoded))
      if actual!=encoded:raise ValueError('Binary partition is not the exact original canonical key/Aut stream')
      hashes[bucket].update(actual);bucket_counts[bucket]+=1;occurrences+=1;local+=1
      if local%8192==0:budget()
    required=dict(kind='projective_complete',input_orbits=len(parents),input_projective_orbits=len(parents),input_projective_mass=mass,support_order=order,
     distinct_projective_orbits=local,admissible_functionals=forms,weighted_incidence=incidence)
    if(footer!=receipt['footer']or any(footer.get(x)!=v for x,v in required.items())or raw_digest.hexdigest()!=receipt['native']['output_sha256']or raw_digest.hexdigest()!=listed['native_sha256']
       or raw_bytes!=receipt['storage']['raw_bytes']or lines!=receipt['storage']['lines']or local!=listed['occurrences']):raise ValueError('Original decoded bytes or independent footer incidence differs')
    parts.append(dict(range_id=number,receipt_sha256=sha(rp),native_sha256=raw_digest.hexdigest(),occurrences=local))
  for i,(stream,b)in enumerate(zip(streams,part['buckets'],strict=True)):
   if stream.read(1)or hashes[i].hexdigest()!=b['sha256']or bucket_counts[i]!=b['occurrences']or b['bytes']!=bucket_counts[i]*identity['record_bytes']:raise ValueError('Trailing, missing or changed partition key records')
 finally:
  for stream in streams:stream.close()
 if occurrences!=part['native_occurrences']:raise ValueError('Wrong partition occurrence census')
 budget();result=dict(schema='d2-projective-compact-independent-partition-v1',status='PASS',scope='Selected partition only; native canonical key and Aut semantics rely on the separately source-audited original worker.',
  index_sha256=a.index_sha256,campaign_sha256=a.campaign_sha256,partition_sha256=a.partition_sha256,parent_audit_sha256=a.parent_audit_sha256,parent_ledger_sha256=index['source']['ledger_sha256'],
  native_worker_sha256=domain['worker_sha256'],native_build_sha256=domain['build_sha256'],shard=shard,shards=shards,range_ids=assigned,parts=parts,native_occurrences=occurrences,
  selected_parent_mass=observed_mass,selected_parent_incidence=observed_incidence,bucket_occurrences=bucket_counts,verifier_sha256=sha(Path(__file__).resolve()),seconds=time.monotonic()-start)
 a.output.parent.mkdir(parents=True,exist_ok=True);temporary=a.output.with_name('.'+a.output.name+'.building');temporary.write_text(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n');temporary.replace(a.output);print(json.dumps(dict(status='PASS',shard=shard,native_occurrences=occurrences,seconds=result['seconds'])))
if __name__=='__main__':main()
