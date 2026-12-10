"""Parallel, bounded, source-replayed conversion of zstd ranges to exact key records.

Every original stdout digest remains retained. Partitioning creates no scientific
coverage claim until all disjoint partitions and the exact union are verified.
"""
import argparse,fcntl,hashlib,io,json,os,shutil,struct,tempfile,time,zlib
from math import factorial
from pathlib import Path
import zstandard
from core import budget,common_arguments,context,packed,publish,sha

class HashedReader:
 def __init__(self,stream):self.stream=stream;self.digest=hashlib.sha256();self.size=0
 def read(self,size=-1):
  body=self.stream.read(size);self.digest.update(body);self.size+=len(body);return body

def main():
 p=argparse.ArgumentParser(description=__doc__);common_arguments(p);p.add_argument('--shard',type=int,required=True);p.add_argument('--maximum-spool-gib',type=int,default=32);a=p.parse_args()
 if a.seconds<=0 or not 0<=a.shard<a.shards or a.maximum_spool_gib<=0:raise ValueError('Invalid finite partition')
 started=time.monotonic();deadline=started+a.seconds;index,campaign,identity,old=context(a);n,k=index['n'],index['k'];order=factorial(n)
 a.output.mkdir(parents=True,exist_ok=True);target=a.output/f'partition-{a.shard:03}';lock=(a.output/f'partition-{a.shard:03}.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assigned=list(range(a.shard,len(index['ranges']),a.shards))
 if target.exists():
  report=json.loads((target/'manifest.json').read_bytes())
  if report['identity']!=identity or report['range_ids']!=assigned:raise ValueError('Existing partition identity changed')
  for b in report['buckets']:
   budget(deadline)
   if sha(target/b['file'])!=b['sha256']:raise ValueError('Existing partition bytes changed')
  budget(deadline);print(json.dumps(dict(reused=True,partition=a.shard,sha256=sha(target/'manifest.json'))));return
 if shutil.disk_usage(a.output).free<a.maximum_spool_gib*2**30:raise ValueError('Insufficient free disk for the configured partition budget')
 for stale in a.output.glob(f'.partition-{a.shard:03}-*'):
  if stale.is_dir():shutil.rmtree(stale)
 temporary=Path(tempfile.mkdtemp(prefix=f'.partition-{a.shard:03}-',dir=a.output));streams=[]
 try:
  streams=[(temporary/f'bucket-{i:03}.bin').open('wb',buffering=1<<20)for i in range(a.buckets)]
  hashes=[hashlib.sha256()for _ in streams];counts=[0]*a.buckets;parts=[];occurrences=spool_bytes=0;key_struct=struct.Struct('>'+str(k+3)+'I')
  for number in assigned:
   budget(deadline);entry=index['ranges'][number];path=a.campaign/f'q{k:02}-parts-zstd'/f"{entry['start']:09}-{entry['count']:05}.jsonl.zst";rp=path.with_suffix('.receipt.json');r=json.loads(rp.read_bytes())
   expected=dict(domain=identity['domain'],start=entry['start'],count=entry['count'],payload_sha256=entry['payload_sha256'])
   if(r['schema']!='d2-projective-native-zstd-v1' or r['native']['inputs']!=expected or r['storage_source_sha256']!=index['sources']['storage.py']
     or r['storage']['codec']!='zstandard' or r['storage']['level']!=3):raise ValueError('Wrong original compressed native receipt')
   digest=hashlib.sha256();raw_bytes=lines=local=0;previous=None;footer=None
   with path.open('rb')as source:
    hashed=HashedReader(source)
    with zstandard.ZstdDecompressor().stream_reader(hashed,read_across_frames=True,closefd=False)as decoded,io.BufferedReader(decoded,buffer_size=1<<20)as reader:
     while line:=reader.readline(1<<20):
      if not line.endswith(b'\n'):raise ValueError('Truncated or overlong native line')
      if footer is not None:raise ValueError('Native record after terminal footer')
      digest.update(line);raw_bytes+=len(line);lines+=1
      if raw_bytes>r['storage']['raw_bytes']:raise ValueError('Decoded bytes exceed receipt bound')
      row=json.loads(line)
      if row.get('kind')=='projective_complete':footer=row;continue
      key=row.get('key');aut=row.get('automorphism_order');weight=row.get('orbit_size');logical=row.get('logical_rows')
      if(row.get('kind')!='projective_orbit' or not isinstance(key,list)or len(key)!=k+3 or key[:2]!=[n|(1<<8)|(k<<16),(1<<n)-1]
         or any(type(v)is not int or not 0<=v<1<<n for v in key[2:])or type(aut)is not int or aut<=0 or type(weight)is not int or aut*weight!=order
         or not isinstance(logical,list)or len(logical)!=k or any(type(v)is not int or not 0<v<1<<n for v in logical)):raise ValueError('Malformed native canonical flag')
      key_bytes=key_struct.pack(*key)
      if previous is not None and key_bytes<=previous:raise ValueError('Native keys not strictly increasing')
      previous=key_bytes;record=key_bytes+aut.to_bytes(16,'big');bucket=zlib.crc32(key_bytes)&(a.buckets-1)
      streams[bucket].write(record);hashes[bucket].update(record);counts[bucket]+=1;spool_bytes+=len(record);local+=1;occurrences+=1
      if local%8192==0:
       budget(deadline)
       if spool_bytes>a.maximum_spool_gib*2**30:raise ValueError('Partition exceeds explicit spool budget')
    if hashed.digest.hexdigest()!=r['storage']['compressed_sha256']or hashed.size!=r['storage']['compressed_bytes']:raise ValueError('Original compressed file changed')
   required=dict(kind='projective_complete',input_orbits=entry['count'],input_projective_orbits=entry['count'],input_projective_mass=entry['mass'],support_order=order,
    distinct_projective_orbits=local,admissible_functionals=entry['admissible_functionals'],weighted_incidence=entry['weighted_incidence'])
   if(footer!=r['footer']or any(footer.get(name)!=value for name,value in required.items())or digest.hexdigest()!=r['native']['output_sha256']
      or raw_bytes!=r['storage']['raw_bytes']or lines!=r['storage']['lines']):raise ValueError('Decoded native output/footer binding failed')
   parts.append(dict(range_id=number,start=entry['start'],count=entry['count'],receipt_sha256=sha(rp),compressed_sha256=r['storage']['compressed_sha256'],native_sha256=digest.hexdigest(),occurrences=local))
   print(json.dumps(dict(kind='compact_range',shard=a.shard,range_id=number,occurrences=local)),flush=True)
  for stream in streams:stream.close()
  budget(deadline)
  report=dict(schema='d2-projective-compact-partition-v1',identity=identity,shard=a.shard,range_ids=assigned,parts=parts,
   buckets=[dict(bucket=i,file=f'bucket-{i:03}.bin',sha256=hashes[i].hexdigest(),bytes=counts[i]*identity['record_bytes'],occurrences=counts[i])for i in range(a.buckets)],
   native_occurrences=occurrences,spool_bytes=spool_bytes,wall_seconds=time.monotonic()-started)
  publish(temporary/'manifest.json',packed(report));temporary.replace(target);print(json.dumps(dict(partition=a.shard,sha256=sha(target/'manifest.json'))),flush=True)
 finally:
  for stream in streams:stream.close()
  if temporary.exists():shutil.rmtree(temporary)
if __name__=='__main__':main()
