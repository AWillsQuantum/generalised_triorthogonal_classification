"""Small exact native-range unions, published only after independent set replay."""
import argparse,fcntl,hashlib,io,json,shutil,struct,tempfile,time
from math import factorial
from pathlib import Path
import zstandard
from common import arguments,budget,context,packed,publish,run,sha,worker_identity

class HashedReader:
 def __init__(self,stream):self.stream=stream;self.digest=hashlib.sha256();self.size=0
 def read(self,size=-1):
  body=self.stream.read(size);self.digest.update(body);self.size+=len(body);return body

def convert(path,rp,entry,number,n,k,domain,storage_source,target,deadline):
 r=json.loads(rp.read_bytes());order=factorial(n)
 expected=dict(domain=domain,start=entry['start'],count=entry['count'],payload_sha256=entry['payload_sha256'])
 if(r['schema']!='d2-projective-native-zstd-v1'or r['native']['inputs']!=expected or r['storage_source_sha256']!=storage_source
    or r['storage']['codec']!='zstandard'or r['storage']['level']!=3):raise ValueError('Original native receipt identity changed')
 digest=hashlib.sha256();encoded=hashlib.sha256();raw_bytes=lines=count=0;previous=None;footer=None;key_struct=struct.Struct('>'+str(k+3)+'I')
 with path.open('rb')as source,target.open('xb')as output:
  hashed=HashedReader(source)
  with zstandard.ZstdDecompressor().stream_reader(hashed,read_across_frames=True,closefd=False)as decoded,io.BufferedReader(decoded,buffer_size=1<<20)as reader:
   while line:=reader.readline(1<<20):
    if not line.endswith(b'\n')or footer is not None:raise ValueError('Truncated native line or record after footer')
    digest.update(line);raw_bytes+=len(line);lines+=1
    if raw_bytes>r['storage']['raw_bytes']:raise ValueError('Decoded size exceeds original receipt')
    row=json.loads(line)
    if row.get('kind')=='projective_complete':footer=row;continue
    key=row.get('key');aut=row.get('automorphism_order');weight=row.get('orbit_size');logical=row.get('logical_rows')
    if(row.get('kind')!='projective_orbit'or not isinstance(key,list)or len(key)!=k+3 or key[:2]!=[n|(1<<8)|(k<<16),(1<<n)-1]
       or any(type(v)is not int or not 0<=v<1<<n for v in key[2:])or type(aut)is not int or aut<=0 or type(weight)is not int or aut*weight!=order
       or not isinstance(logical,list)or len(logical)!=k or any(type(v)is not int or not 0<v<1<<n for v in logical)):raise ValueError('Malformed original canonical flag')
    kb=key_struct.pack(*key)
    if previous is not None and kb<=previous:raise ValueError('Original native keys are not strictly increasing')
    previous=kb;data=kb+aut.to_bytes(16,'big');output.write(data);encoded.update(data);count+=1
    if count%8192==0:budget(deadline)
  if hashed.digest.hexdigest()!=r['storage']['compressed_sha256']or hashed.size!=r['storage']['compressed_bytes']:raise ValueError('Original compressed bytes changed')
 required=dict(kind='projective_complete',input_orbits=entry['count'],input_projective_orbits=entry['count'],input_projective_mass=entry['mass'],support_order=order,
               distinct_projective_orbits=count,admissible_functionals=entry['admissible_functionals'],weighted_incidence=entry['weighted_incidence'])
 if(footer!=r['footer']or any(footer.get(name)!=value for name,value in required.items())or digest.hexdigest()!=r['native']['output_sha256']
    or raw_bytes!=r['storage']['raw_bytes']or lines!=r['storage']['lines']):raise ValueError('Original native digest/footer differs')
 return dict(range_id=number,start=entry['start'],count=entry['count'],payload_sha256=entry['payload_sha256'],receipt_sha256=sha(rp),compressed_sha256=r['storage']['compressed_sha256'],
             native_sha256=digest.hexdigest(),occurrences=count,encoded_sha256=encoded.hexdigest(),encoded_bytes=target.stat().st_size,footer=footer)

def main():
 p=argparse.ArgumentParser(description=__doc__);arguments(p);p.add_argument('--range-ids',type=int,nargs='+',required=True);a=p.parse_args()
 if a.seconds<=0 or a.maximum_temporary_gib<=0:raise ValueError('Positive finite budgets required')
 started=time.monotonic();deadline=started+a.seconds;index,campaign,identity,old=context(a);n,k=index['n'],index['k']
 ids=sorted(a.range_ids)
 if len(set(ids))!=len(ids)or not ids or len(ids)>128 or ids[0]<0 or ids[-1]>=len(index['ranges']):raise ValueError('Invalid bounded leaf range set')
 native=worker_identity(a.worker,a.build_sha256);audit=worker_identity(a.audit_worker,a.audit_build_sha256,True)
 contract=dict(identity=identity,range_ids=ids,native=native,independent=audit);name='leaf-'+hashlib.sha256(packed(ids)).hexdigest()[:20]
 a.output.mkdir(parents=True,exist_ok=True);a.scratch.mkdir(parents=True,exist_ok=True);target=a.output/name
 lock=(a.output/(name+'.lock')).open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 if target.exists():
  r=json.loads((target/'manifest.json').read_bytes())
  if r['contract']!=contract or sha(target/'union.bin')!=r['union_sha256']or sha(target/'independent.json')!=r['independent_sha256']:raise ValueError('Existing leaf changed')
  print(json.dumps(dict(reused=True,leaf=name,sha256=sha(target/'manifest.json'))));return
 sources=[];estimated=0
 for number in ids:
  e=index['ranges'][number];path=a.campaign/f'q{k:02}-parts-zstd'/f"{e['start']:09}-{e['count']:05}.jsonl.zst";rp=path.with_suffix('.receipt.json');r=json.loads(rp.read_bytes())
  estimated+=(r['storage']['lines']-1)*identity['record_bytes'];sources.append((number,e,path,rp))
 required=2*estimated+(1<<28)
 if required>a.maximum_temporary_gib*2**30 or required>shutil.disk_usage(a.scratch).free or estimated+(1<<28)>shutil.disk_usage(a.output).free:raise ValueError('Insufficient bounded leaf storage')
 temporary=Path(tempfile.mkdtemp(prefix='.'+name+'-',dir=a.scratch));publication=Path(tempfile.mkdtemp(prefix='.'+name+'-',dir=a.output));parts=[]
 try:
  paths=[]
  for number,e,path,rp in sources:
   budget(deadline);encoded=temporary/f'range-{number:06}.bin';parts.append(convert(path,rp,e,number,n,k,identity['original']['domain'],index['sources']['storage.py'],encoded,deadline));paths.append(encoded)
  actual=sum(r['encoded_bytes']for r in parts)
  if actual!=estimated:raise ValueError('Native fixed-record length changed from original receipt')
  output=temporary/'union.bin';result=run(old,[str(a.worker.resolve()),'set-union',str(k+3),str(output),*map(str,paths)],deadline)
  if output.stat().st_size!=result['unique']*identity['record_bytes']:raise ValueError('Exact union record length differs')
  checked=run(old,[str(a.audit_worker.resolve()),str(n),str(k),str(output),*map(str,paths)],deadline)
  if checked['status']!='PASS'or checked['unique']!=result['unique']or checked['occurrences']!=sum(r['occurrences']for r in parts):raise ValueError('Independent source union differs')
  for path,part in zip(paths,parts,strict=True):
   budget(deadline)
   if sha(path)!=part['encoded_sha256']:raise ValueError('Converted source changed during audit')
  digest=sha(output);shutil.copyfile(output,publication/'union.bin')
  if sha(publication/'union.bin')!=digest:raise ValueError('Published union copy differs')
  publish(publication/'independent.json',packed(checked))
  report=dict(schema='d2-distributed-compact-leaf-v1',coverage='selected_original_native_ranges_only',contract=contract,range_ids=ids,parts=parts,
              original_occurrences=sum(r['occurrences']for r in parts),unique=result['unique'],union_sha256=digest,independent_sha256=sha(publication/'independent.json'),elapsed_seconds=time.monotonic()-started,
              replay_contract='Each temporary sorted source can be regenerated exactly from its retained original native compressed stream. No temporary source is authoritative; all original digests and exact conversion hashes are retained.')
  budget(deadline);publish(publication/'manifest.json',packed(report));publication.replace(target);print(json.dumps(dict(leaf=name,unique=result['unique'],sha256=sha(target/'manifest.json'))),flush=True)
 finally:
  shutil.rmtree(temporary)
  if publication.exists():shutil.rmtree(publication)
if __name__=='__main__':main()
