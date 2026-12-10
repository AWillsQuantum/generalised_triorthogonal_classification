"""Space-bounded exact projective union via immutable hash buckets.

Native range order determines representatives. Hashing only partitions exact
canonical keys; it never replaces a key comparison or changes the orbit domain.
"""
import argparse
import fcntl
import hashlib
import heapq
import importlib.util
import json
from math import factorial
import os
from pathlib import Path
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
import zlib

HERE=Path(__file__).resolve().parent

def sha(path):
 with Path(path).open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def packed(value):return(json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()
def keybytes(row):return struct.pack('>'+str(len(row['key']))+'Q',*row['key'])
def publish(path,body):
 if path.exists():
  if path.read_bytes()!=body:raise ValueError('Existing immutable artifact differs: '+str(path))
  return
 with tempfile.NamedTemporaryFile(dir=path.parent,delete=False)as stream:stream.write(body);temp=Path(stream.name)
 temp.replace(path)

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('phase',choices=['partition','bucket','assemble']);p.add_argument('campaign',type=Path)
 p.add_argument('--index',type=Path,required=True);p.add_argument('--index-sha256',required=True)
 p.add_argument('--range-package',type=Path,required=True);p.add_argument('--range-manifest-sha256',required=True)
 p.add_argument('--producer',type=Path,required=True);p.add_argument('--producer-manifest-sha256',required=True);p.add_argument('--worker',type=Path,required=True)
 p.add_argument('--buckets',type=int,default=64);p.add_argument('--bucket',type=int);p.add_argument('--maximum-spool-gib',type=int,default=220)
 p.add_argument('--local-root',type=Path,default=Path(os.environ.get('SLURM_TMPDIR','/tmp')));p.add_argument('--maximum-local-gib',type=int,default=32)
 p.add_argument('--validator',type=Path);p.add_argument('--validator-source',type=Path);p.add_argument('--seconds',type=int,default=7200)
 p.add_argument('--expected-partition-sha256');p.add_argument('--expected-bucket-receipts-sha256')
 a=p.parse_args()
 if a.seconds<=0 or a.buckets<=0 or a.buckets>256 or a.buckets&(a.buckets-1)or min(a.maximum_spool_gib,a.maximum_local_gib)<=0:raise ValueError('Invalid finite resource limits')
 deadline=time.monotonic()+a.seconds
 def budget():
  if time.monotonic()>=deadline:raise TimeoutError('Finite phase budget exhausted; immutable completed artifacts retained')
 manifest=a.range_package.parents[2]/'manifest.json'
 if sha(manifest)!=a.range_manifest_sha256:raise ValueError('Wrong frozen range package')
 root=a.range_package.parents[2]
 for name,digest in json.loads(manifest.read_bytes())['sources'].items():
  if sha(root/name)!=digest:raise ValueError('Frozen range dependency changed')
 spec=importlib.util.spec_from_file_location('frozen_range_common',a.range_package/'common.py');common=importlib.util.module_from_spec(spec);spec.loader.exec_module(common)
 old=common.load_producer(a.producer,a.producer_manifest_sha256);old.process_control.install_handlers()
 if sha(a.index)!=a.index_sha256:raise ValueError('Wrong independently verified complete parent index')
 index=json.loads(a.index.read_bytes())
 if index['sources']!=common.source_hashes()or index['producer_manifest_sha256']!=a.producer_manifest_sha256:raise ValueError('Index source identity changed')
 n,k=index['n'],index['k'];domain=common.native_identity(old,a.worker,n,k,index['source']);order=factorial(n)
 identity=dict(schema='d2-projective-bucket-union-input-v1',index_sha256=a.index_sha256,domain=domain,buckets=a.buckets,
  sources={'pipeline.py':sha(Path(__file__).resolve())},range_manifest_sha256=a.range_manifest_sha256,
  representative_rule='first native record in ascending global parent ranges',partition_rule='crc32 of complete big-endian key modulo power-of-two bucket count')
 a.campaign.mkdir(parents=True,exist_ok=True);base=a.campaign/f'q{k:02}-bucket-union';base.mkdir(exist_ok=True)
 lockname=a.phase+(('-'+str(a.bucket))if a.phase=='bucket'else'');lock=(base/(lockname+'.lock')).open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 partition=base/'partition';pm=partition/'manifest.json'
 if a.phase=='partition':
  # A killed partition has no manifest and is derived state. The phase lock
  # proves no live writer owns these task-local temporary directories.
  for stale in base.glob('.partition-*'):
   if stale.is_dir():shutil.rmtree(stale)
  if pm.exists():
   data=json.loads(pm.read_bytes())
   if data['identity']!=identity:raise ValueError('Existing partition differs')
   for item in data['buckets']:
    if sha(partition/item['file'])!=item['sha256']:raise ValueError('Existing immutable bucket changed')
   print('Existing exact partition verified');return
  total_native=sum((a.campaign/f'q{k:02}-parts'/f"{x['start']:09d}-{x['count']:05d}.jsonl").stat().st_size for x in index['ranges'])
  if total_native>a.maximum_spool_gib*2**30 or total_native>shutil.disk_usage(base).free*3//4:raise ValueError('Partition disk budget insufficient')
  temp=Path(tempfile.mkdtemp(prefix='.partition-',dir=base));streams=[]
  try:
   streams=[(temp/f'bucket-{i:03}.jsonl').open('wb',buffering=1<<20)for i in range(a.buckets)]
   hashes=[hashlib.sha256()for _ in streams];sizes=[0]*a.buckets;counts=[0]*a.buckets;inventory=[];parent=offset=mass=incidence=0
   for number,entry in enumerate(index['ranges']):
    budget()
    if entry['start']!=parent or entry['offset']!=offset:raise ValueError('Index range coverage gap')
    parent+=entry['count'];offset+=entry['bytes'];mass+=entry['mass'];incidence+=entry['weighted_incidence']
    dest=a.campaign/f'q{k:02}-parts'/f"{entry['start']:09d}-{entry['count']:05d}.jsonl";rp=dest.with_suffix('.receipt.json');receipt=json.loads(rp.read_bytes())
    expected=dict(domain=domain,start=entry['start'],count=entry['count'],payload_sha256=entry['payload_sha256'])
    if receipt['inputs']!=expected:raise ValueError('Native range belongs to another parent assignment')
    digest=hashlib.sha256();previous=None;footer=None;records=0
    with dest.open('rb')as stream:
     for line in stream:
      digest.update(line);row=json.loads(line)
      if footer is not None:raise ValueError('Trailing native output')
      if row['kind']=='projective_complete':footer=row;continue
      if row['kind']!='projective_orbit'or len(row['logical_rows'])!=k or len(row['key'])!=k+3 or row['key'][0]!=n+256+(k<<16):raise ValueError('Wrong native flag domain')
      if row['automorphism_order']<=0 or row['orbit_size']<=0 or row['automorphism_order']*row['orbit_size']!=order:raise ValueError('Wrong native orbit weight')
      key=keybytes(row)
      if previous is not None and key<=previous:raise ValueError('Native keys not strictly ordered')
      previous=key;bucket=zlib.crc32(key)&(a.buckets-1);streams[bucket].write(line);hashes[bucket].update(line);sizes[bucket]+=len(line);counts[bucket]+=1;records+=1
    if(digest.hexdigest()!=receipt['output_sha256']or footer is None or footer['input_orbits']!=entry['count']or footer['input_projective_orbits']!=entry['count']
       or footer['input_projective_mass']!=entry['mass']or footer['admissible_functionals']!=entry['admissible_functionals']or footer['weighted_incidence']!=entry['weighted_incidence']
       or footer['support_order']!=order or footer['distinct_projective_orbits']!=records or not records<=footer['visited_child_orbits']<=entry['admissible_functionals']):raise ValueError('Native footer or hash differs from exact index')
    inventory.append(dict(output=str(dest.relative_to(a.campaign)),receipt=str(rp.relative_to(a.campaign)),output_sha256=digest.hexdigest(),receipt_sha256=sha(rp)))
    if number%100==0:print(json.dumps(dict(kind='partition_progress',ranges=number+1,total=len(index['ranges']))),flush=True)
   if(parent!=index['parent_count']or offset!=index['ledger_bytes']or mass!=index['parent_mass']or incidence!=index['child_weighted_incidence']):raise ValueError('Incomplete parent partition')
   for stream in streams:stream.close()
   buckets=[dict(bucket=i,file=f'bucket-{i:03}.jsonl',sha256=hashes[i].hexdigest(),bytes=sizes[i],occurrences=counts[i])for i in range(a.buckets)]
   result=dict(schema='d2-projective-native-partition-v1',identity=identity,parent_count=parent,parent_mass=mass,weighted_incidence=incidence,
    parts=inventory,buckets=buckets,native_bytes=total_native,spool_bytes=sum(sizes),native_occurrences=sum(counts),expected_child_mass=index['expected_child_projective_mass'])
   (temp/'manifest.json').write_bytes(packed(result));temp.replace(partition);print(json.dumps({key:result[key]for key in('parent_count','native_bytes','spool_bytes','native_occurrences')}),flush=True)
  finally:
   for stream in streams:stream.close()
   if temp.exists():shutil.rmtree(temp)
  return
 if a.expected_partition_sha256 is None or sha(pm)!=a.expected_partition_sha256:raise ValueError('Partition is not pinned to the completed producer artifact')
 data=json.loads(pm.read_bytes())
 if data['identity']!=identity or [x['bucket']for x in data['buckets']]!=list(range(a.buckets)):raise ValueError('Wrong immutable partition')
 def validator_identity():
  if a.validator is None or a.validator_source is None:raise ValueError('Physical validator required')
  bp=a.validator.with_suffix('.build.json');vb=json.loads(bp.read_bytes())
  if vb['schema']!='d2-projective-physical-build-v1'or vb['binary_sha256']!=sha(a.validator)or vb['inputs']['sources']!={name:sha(a.validator_source/name)for name in('physical.cpp','build.py')}:raise ValueError('Physical verifier identity changed')
  return dict(binary_sha256=sha(a.validator),build_sha256=sha(bp),sources=vb['inputs']['sources'])
 validator=validator_identity();bucket_identity=dict(identity=identity,partition_sha256=sha(pm),validator=validator)
 if a.phase=='bucket':
  if a.bucket is None or not 0<=a.bucket<a.buckets:raise ValueError('Bucket outside complete partition')
  item=data['buckets'][a.bucket];source=partition/item['file'];out=base/f'bucket-{a.bucket:03}-unique.jsonl';receipt_path=out.with_suffix('.receipt.json')
  prior_receipt=None
  if receipt_path.exists():
   receipt=json.loads(receipt_path.read_bytes())
   if receipt['identity']!=bucket_identity or receipt['bucket']!=a.bucket or receipt['source_sha256']!=item['sha256']or sha(out)!=receipt['output_sha256']:raise ValueError('Existing bucket result changed')
   # Replay immutable source rows, including their earliest occurrence order,
   # before treating a resumed derived bucket as complete.
   prior_receipt=receipt
  required=5*item['bytes']+(1<<30)
  if required>a.maximum_local_gib*2**30 or required>shutil.disk_usage(a.local_root).free*3//4:raise ValueError('Bucket local disk budget insufficient')
  campaign_tag=hashlib.sha256(str(a.campaign.resolve()).encode()).hexdigest()[:12]
  local_prefix=f'd2-projective-bucket-{campaign_tag}-{a.index_sha256[:12]}-{a.bucket:03}-'
  for stale in a.local_root.glob(local_prefix+'*'):
   if stale.is_dir():shutil.rmtree(stale)
  for stale in base.glob(out.name+'.building-*'):stale.unlink()
  temporary=Path(tempfile.mkdtemp(prefix=local_prefix,dir=a.local_root));target=out.with_name(out.name+'.building-'+str(os.getpid()))
  try:
   db=sqlite3.connect(temporary/'dedup.sqlite');db.executescript('PRAGMA journal_mode=OFF;PRAGMA synchronous=OFF;PRAGMA cache_size=-65536;CREATE TABLE flags(key BLOB PRIMARY KEY,body BLOB NOT NULL,aut TEXT NOT NULL,weight TEXT NOT NULL);CREATE TRIGGER conflict BEFORE INSERT ON flags WHEN EXISTS(SELECT 1 FROM flags WHERE key=NEW.key AND(aut<>NEW.aut OR weight<>NEW.weight)) BEGIN SELECT RAISE(ABORT,"conflicting exact weights");END;')
   digest=hashlib.sha256();occ=0
   with source.open('rb')as stream:
    for line in stream:
     if occ%8192==0:budget()
     digest.update(line);row=json.loads(line);key=keybytes(row)
     if zlib.crc32(key)&(a.buckets-1)!=a.bucket:raise ValueError('Flag assigned to wrong bucket')
     db.execute('INSERT OR IGNORE INTO flags VALUES(?,?,?,?)',(key,line,str(row['automorphism_order']),str(row['orbit_size'])));occ+=1
   if digest.hexdigest()!=item['sha256']or occ!=item['occurrences']:raise ValueError('Partition bucket changed')
   db.commit();count=mass=nonzero=nonzero_mass=0;cursor=db.execute('SELECT body FROM flags ORDER BY key')
   with target.open('wb')as stream:
    while True:
     budget();batch=[json.loads(x[0])for x in cursor.fetchmany(8192)]
     if not batch:break
     payload=''.join(' '.join(map(str,x['logical_rows']))+'\n'for x in batch).encode();process=old.process_control.start([str(a.validator.resolve()),str(n),str(k)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,separate_group=True)
     try:
      result,error=process.communicate(payload,timeout=min(120,max(1,deadline-time.monotonic())))
      if process.returncode:raise ValueError(error.decode(errors='replace'))
     finally:
      if process.poll()is None:old.stop(process)
      old.process_control.finished(process)
     ranks=list(map(int,result.splitlines()))
     if len(ranks)!=len(batch):raise ValueError('Physical validation truncated')
     for row,rank in zip(batch,ranks,strict=True):
      if not 0<=rank<=k:raise ValueError('Impossible intrinsic rank')
      stream.write(packed(dict(flag=row,intrinsic_k=rank)));count+=1;mass+=row['orbit_size']
      if rank:nonzero+=1;nonzero_mass+=row['orbit_size']
   db.close();database_bytes=(temporary/'dedup.sqlite').stat().st_size
   if prior_receipt is not None and sha(target)!=prior_receipt['output_sha256']:raise ValueError('Resumed bucket differs from immutable earliest-origin replay')
   target.replace(out)
   receipt=dict(schema='d2-projective-unique-bucket-v1',identity=bucket_identity,bucket=a.bucket,source_sha256=item['sha256'],output_sha256=sha(out),
    projective_orbits=count,projective_mass=mass,nonzero_orbits=nonzero,nonzero_mass=nonzero_mass,sqlite_bytes=database_bytes,required_local_bytes=required)
   publish(receipt_path,packed(receipt));print(json.dumps(receipt),flush=True)
  finally:
   if target.exists():target.unlink()
   shutil.rmtree(temporary)
  return
 # Complete union: exact hash partitions are disjoint; heap merge restores the
 # original unsigned-vector global key order and retains all zero outputs.
 receipt_digest=hashlib.sha256()
 for i in range(a.buckets):receipt_digest.update((base/f'bucket-{i:03}-unique.receipt.json').read_bytes())
 if a.expected_bucket_receipts_sha256 is None or receipt_digest.hexdigest()!=a.expected_bucket_receipts_sha256:raise ValueError('Completed bucket receipts differ from the caller-pinned ordered set')
 streams=[];digests=[];receipts=[];previous_by_bucket=[None]*a.buckets;observed=[dict(count=0,mass=0,nonzero=0,nonzero_mass=0)for _ in range(a.buckets)]
 def advance(i):
  line=streams[i].readline()
  if not line:return None
  digests[i].update(line);record=json.loads(line);row=record['flag'];key=tuple(row['key'])
  if(previous_by_bucket[i]is not None and key<=previous_by_bucket[i])or zlib.crc32(keybytes(row))&(a.buckets-1)!=i:raise ValueError('Bucket keys misordered or misplaced')
  previous_by_bucket[i]=key;return(key,i,record)
 ledger=a.campaign/f'q{k:02}-ledger.jsonl';raw=a.campaign/f'q{k:02}-raw.jsonl';temps=[p.with_name(p.name+'.building-'+str(os.getpid()))for p in(ledger,raw)]
 try:
  heap=[]
  for i in range(a.buckets):
   path=base/f'bucket-{i:03}-unique.jsonl';rp=path.with_suffix('.receipt.json');receipt=json.loads(rp.read_bytes())
   if(receipt['identity']!=bucket_identity or receipt['bucket']!=i or receipt['source_sha256']!=data['buckets'][i]['sha256']):raise ValueError('Bucket receipt contract differs')
   receipts.append(receipt);streams.append(path.open('rb'));digests.append(hashlib.sha256());value=advance(i)
   if value:heapq.heappush(heap,value)
  previous=None;count=mass=nonzero=nonzero_mass=0
  with temps[0].open('wb')as lf,temps[1].open('wb')as rf:
   while heap:
    if count%8192==0:budget()
    key,i,record=heapq.heappop(heap);row=record['flag'];rank=record['intrinsic_k']
    if not isinstance(rank,int)or not 0<=rank<=k or row['automorphism_order']<=0 or row['orbit_size']<=0 or row['automorphism_order']*row['orbit_size']!=order:raise ValueError('Invalid completed bucket rank or weight')
    if previous is not None and key<=previous:raise ValueError('Duplicate or unordered exact key across buckets')
    previous=key;lf.write(packed(row));count+=1;mass+=row['orbit_size'];observed[i]['count']+=1;observed[i]['mass']+=row['orbit_size']
    if rank:
     rf.write(packed(dict(kind='raw_candidate',n=n,k=k,r=1,intrinsic_k=rank,d_Z=2,error_coefficient=n*(n-1)//2,orbit_size=row['orbit_size'],logical_rows=row['logical_rows'],check_rows=[(1<<n)-1])))
     nonzero+=1;nonzero_mass+=row['orbit_size'];observed[i]['nonzero']+=1;observed[i]['nonzero_mass']+=row['orbit_size']
    nxt=advance(i)
    if nxt:heapq.heappush(heap,nxt)
   census=dict(kind='projective_census',coverage='all_projective_unit_isotropic_orbits',n=n,k=k,r=1,quotient_dimension=n-2,projective_representatives=count,weighted_projective=mass,nonzero_representatives=nonzero,weighted_nonzero=nonzero_mass);rf.write(packed(census))
  for i,(receipt,seen)in enumerate(zip(receipts,observed,strict=True)):
   if digests[i].hexdigest()!=receipt['output_sha256']or(seen['count'],seen['mass'],seen['nonzero'],seen['nonzero_mass'])!=(receipt['projective_orbits'],receipt['projective_mass'],receipt['nonzero_orbits'],receipt['nonzero_mass']):raise ValueError('Bucket hash or census differs')
  if mass!=index['expected_child_projective_mass']:raise ValueError('Complete child mass differs from independently indexed parent incidence')
  for temporary,target in zip(temps,(ledger,raw),strict=True):
   if target.exists():
    if sha(target)!=sha(temporary):raise ValueError('Existing immutable final output differs')
    temporary.unlink()
   else:temporary.replace(target)
  proof=dict(schema='d2-projective-descent-complete-v1',n=n,k=k,check_rows=[(1<<n)-1],domain=domain,input_orbits=index['parent_count'],projective_orbits=count,
   projective_mass=mass,weighted_parent_incidence=index['child_weighted_incidence'],child_upper_extension_count=index['child_extension_count'],expected_projective_mass=mass,
   census=census,parts=data['parts'],ledger_sha256=sha(ledger),raw_sha256=sha(raw),execution_provenance=dict(kind='d2-projective-external-bucket-union-v1',identity=identity,
    partition_manifest_sha256=sha(pm),validator=validator,bucket_receipts=[dict(file=str((base/f'bucket-{i:03}-unique.receipt.json').relative_to(a.campaign)),sha256=sha(base/f'bucket-{i:03}-unique.receipt.json'))for i in range(a.buckets)]))
  publish(ledger.with_suffix('.proof.json'),packed(proof));print(json.dumps(census),flush=True)
 finally:
  for stream in streams:stream.close()
  for temp in temps:
   if temp.exists():temp.unlink()

if __name__=='__main__':main()
