"""Bounded exact bucket union and explicitly versioned canonical-row publication."""
import argparse,fcntl,hashlib,json,os,shutil,struct,subprocess,tempfile,threading,time
from pathlib import Path
from core import REPRESENTATIVE,build_identity,budget,call,common_arguments,context,packed,publish,sha

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('phase',choices=('collect','bucket','assemble'));common_arguments(p)
 p.add_argument('--partition-set-sha256');p.add_argument('--partitions-sha256');p.add_argument('--bucket',type=int)
 p.add_argument('--bucket-set-sha256');p.add_argument('--compact-worker',type=Path);p.add_argument('--records-per-run',type=int,default=2000000)
 p.add_argument('--maximum-local-gib',type=int,default=40);a=p.parse_args()
 if a.seconds<=0 or a.maximum_local_gib<=0:raise ValueError('Invalid finite reduction resources')
 deadline=time.monotonic()+a.seconds;index,campaign,identity,old=context(a);n,k=index['n'],index['k'];a.output.mkdir(parents=True,exist_ok=True)
 manifest=a.output/'partitions.json'
 if a.phase=='collect':
  lock=(a.output/'collect.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  paths=[a.output/f'partition-{i:03}'/'manifest.json'for i in range(a.shards)];digest=hashlib.sha256()
  for path in paths:digest.update(path.read_bytes())
  if digest.hexdigest()!=a.partition_set_sha256:raise ValueError('Wrong caller-pinned ordered partition set')
  reports=[];parts=[];occurrences=spool_bytes=0
  for i,path in enumerate(paths):
   budget(deadline);r=json.loads(path.read_bytes());assigned=list(range(i,len(index['ranges']),a.shards))
   if(r['schema']!='d2-projective-compact-partition-v1'or r['identity']!=identity or r['shard']!=i or r['range_ids']!=assigned
      or [x['range_id']for x in r['parts']]!=assigned or [x['bucket']for x in r['buckets']]!=list(range(a.buckets))):raise ValueError('Incomplete or conflicting partition contract')
   for entry,b in zip(assigned,r['parts'],strict=True):
    original=index['ranges'][entry]
    if(b['start'],b['count'])!=(original['start'],original['count']):raise ValueError('Partition parent range differs')
   if(sum(x['occurrences']for x in r['parts'])!=r['native_occurrences']or sum(x['bytes']for x in r['buckets'])!=r['spool_bytes']
      or any(x['bytes']!=x['occurrences']*identity['record_bytes']for x in r['buckets'])):raise ValueError('Partition count or fixed-record length differs')
   parts+=r['parts'];occurrences+=r['native_occurrences'];spool_bytes+=r['spool_bytes'];reports.append(dict(file=str(path.relative_to(a.output)),sha256=sha(path),buckets=r['buckets']))
  parts.sort(key=lambda x:x['range_id'])
  if[x['range_id']for x in parts]!=list(range(len(index['ranges']))):raise ValueError('Missing or duplicate global native range')
  result=dict(schema='d2-projective-compact-partition-union-v1',identity=identity,partition_set_sha256=digest.hexdigest(),partitions=reports,parts=parts,
   native_occurrences=occurrences,spool_bytes=spool_bytes,expected_projective_mass=index['expected_child_projective_mass'])
  budget(deadline);publish(manifest,packed(result));print(json.dumps(dict(partitions_sha256=sha(manifest),native_occurrences=occurrences,spool_bytes=spool_bytes)));return
 if a.partitions_sha256!=sha(manifest):raise ValueError('Wrong caller-pinned complete partition manifest')
 data=json.loads(manifest.read_bytes())
 if data['schema']!='d2-projective-compact-partition-union-v1'or data['identity']!=identity:raise ValueError('Wrong compact partition identity')
 if a.compact_worker is None:raise ValueError('Compact native sorter/decoder required')
 native=build_identity(a.compact_worker);bucket_identity=dict(identity=identity,partitions_sha256=sha(manifest),native=native)
 def bucket_file(i):return a.output/f'bucket-{i:03}-unique.bin'
 def bucket_receipt(i):return bucket_file(i).with_suffix('.receipt.json')
 if a.phase=='bucket':
  if a.bucket is None or not 0<=a.bucket<a.buckets:raise ValueError('Invalid exact bucket')
  lock=(a.output/f'bucket-{a.bucket:03}.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  output=bucket_file(a.bucket);rp=bucket_receipt(a.bucket);inputs=[];occurrences=size=0
  for part in data['partitions']:
   budget(deadline);path=a.output/part['file'];r=json.loads(path.read_bytes())
   if sha(path)!=part['sha256']or r['identity']!=identity:raise ValueError('Changed partition receipt')
   b=part['buckets'][a.bucket];source=path.parent/b['file']
   if sha(source)!=b['sha256']or source.stat().st_size!=b['bytes']:raise ValueError('Changed partition binary bytes')
   inputs.append(dict(file=str(source.relative_to(a.output)),sha256=b['sha256'],bytes=b['bytes']));occurrences+=b['occurrences'];size+=b['bytes']
  contract=dict(identity=bucket_identity,bucket=a.bucket,inputs=inputs)
  if rp.exists():
   r=json.loads(rp.read_bytes())
   if r['contract']!=contract or sha(output)!=r['output_sha256']or output.stat().st_size!=r['unique']*identity['record_bytes']:raise ValueError('Changed completed exact bucket')
   budget(deadline);print(json.dumps(dict(bucket=a.bucket,reused=True,unique=r['unique'])));return
  required=2*size+(1<<30)
  if required>a.maximum_local_gib*2**30 or required>shutil.disk_usage(a.output).free*3//4:raise ValueError('Insufficient bounded sort scratch')
  for stale in a.output.glob(f'.bucket-{a.bucket:03}-*'):
   if stale.is_dir():shutil.rmtree(stale)
  temporary=Path(tempfile.mkdtemp(prefix=f'.bucket-{a.bucket:03}-',dir=a.output));scratch=temporary/'runs';scratch.mkdir();target=temporary/'unique.bin'
  try:
   result=call(old,[str(a.compact_worker.resolve()),'union',str(k+3),str(a.records_per_run),str(target),str(scratch),*[str(a.output/x['file'])for x in inputs]],deadline)
   if result['occurrences']!=occurrences or target.stat().st_size!=result['unique']*identity['record_bytes']:raise ValueError('Native sorted union count mismatch')
   for entry in inputs:
    budget(deadline)
    if sha(a.output/entry['file'])!=entry['sha256']:raise ValueError('Partition mutated during sort')
   record=dict(schema='d2-projective-compact-bucket-v1',contract=contract,output_sha256=sha(target),**result)
   if output.exists():
    if sha(output)!=record['output_sha256']:raise ValueError('Existing uncommitted output differs')
   else:target.replace(output)
   budget(deadline);publish(rp,packed(record));print(json.dumps(dict(bucket=a.bucket,unique=result['unique'],sha256=record['output_sha256'])));return
  finally:shutil.rmtree(temporary)
 # Fully pinned disjoint bucket union. Decode canonical physical rows only here.
 lock=(a.output/'assemble.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 digest=hashlib.sha256();receipts=[];expected_count=0
 for i in range(a.buckets):
  budget(deadline);path=bucket_receipt(i);body=path.read_bytes();digest.update(body);r=json.loads(body)
  if r['schema']!='d2-projective-compact-bucket-v1'or r['contract']['identity']!=bucket_identity or r['contract']['bucket']!=i:raise ValueError('Wrong completed bucket identity')
  if sha(bucket_file(i))!=r['output_sha256']:raise ValueError('Changed completed bucket bytes')
  expected_count+=r['unique'];receipts.append(dict(file=path.name,sha256=sha(path),output_sha256=r['output_sha256']))
 if digest.hexdigest()!=a.bucket_set_sha256:raise ValueError('Wrong caller-pinned ordered bucket set')
 required=expected_count*(2048+identity['record_bytes'])+(1<<30)
 if required>a.maximum_local_gib*2**30 or required>shutil.disk_usage(a.output).free*3//4:raise ValueError('Insufficient bounded final publication space')
 for stale in a.output.glob('.assemble-*'):
  if stale.is_dir():shutil.rmtree(stale)
 temporary=Path(tempfile.mkdtemp(prefix='.assemble-',dir=a.output));merged=temporary/'unique.bin';ledger=temporary/f'q{k:02}-ledger.jsonl';raw=temporary/f'q{k:02}-raw.jsonl';logical=temporary/f'q{k:02}-logical-u32be.bin';process=None;timer=None
 try:
  result=call(old,[str(a.compact_worker.resolve()),'merge',str(k+3),str(merged),*[str(bucket_file(i))for i in range(a.buckets)]],deadline)
  if result['unique']!=expected_count:raise ValueError('Disjoint bucket count mismatch')
  process=old.process_control.start([str(a.compact_worker.resolve()),'decode',str(n),str(k),str(merged)],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,separate_group=True)
  expired=threading.Event()
  def expire():expired.set();old.stop(process)
  timer=threading.Timer(max(.01,deadline-time.monotonic()),expire);timer.daemon=True;timer.start()
  count=mass=nonzero=nonzero_mass=0;intrinsic_counts={}
  logical_struct=struct.Struct('>'+str(k)+'I')
  with ledger.open('wb')as lf,raw.open('wb')as rf,logical.open('wb')as wf:
   while line:=process.stdout.readline(1<<20):
    if not line.endswith(b'\n'):raise ValueError('Truncated native decoded flag')
    record=json.loads(line);flag=record['flag'];rank=record['intrinsic_k'];count+=1;mass+=flag['orbit_size'];lf.write(packed(flag));wf.write(logical_struct.pack(*flag['logical_rows']));intrinsic_counts[rank]=intrinsic_counts.get(rank,0)+1
    if rank:
     rf.write(packed(dict(kind='raw_candidate',n=n,k=k,r=1,intrinsic_k=rank,d_Z=2,error_coefficient=n*(n-1)//2,
      orbit_size=flag['orbit_size'],logical_rows=flag['logical_rows'],check_rows=[(1<<n)-1])));nonzero+=1;nonzero_mass+=flag['orbit_size']
    if count%8192==0:budget(deadline)
   process.wait();timer.cancel();timer.join()
   if expired.is_set():raise TimeoutError('Finite native decoder deadline exhausted')
   if process.returncode:raise RuntimeError(process.stderr.read().decode(errors='replace')[-4096:])
   if count!=expected_count or mass!=index['expected_child_projective_mass']:raise ValueError('Projective union count/mass differs from exact parent incidence')
   census=dict(kind='projective_census',coverage='all_projective_unit_isotropic_orbits',n=n,k=k,r=1,quotient_dimension=n-2,
    projective_representatives=count,weighted_projective=mass,nonzero_representatives=nonzero,weighted_nonzero=nonzero_mass);rf.write(packed(census))
  budget(deadline)
  proof=dict(schema='d2-projective-descent-canonical-key-complete-v1',n=n,k=k,check_rows=[(1<<n)-1],domain=identity['domain'],representative_rule=REPRESENTATIVE,
   input_orbits=index['parent_count'],projective_orbits=count,projective_mass=mass,weighted_parent_incidence=index['child_weighted_incidence'],child_upper_extension_count=index['child_extension_count'],
   expected_projective_mass=mass,census=census,intrinsic_counts=intrinsic_counts,ledger_sha256=sha(ledger),raw_sha256=sha(raw),canonical_records_sha256=sha(merged),
   logical_records=dict(file=logical.name,sha256=sha(logical),records=count,bytes_per_record=4*k,encoding='big-endian uint32 logical row masks in canonical-key order'),
   execution_provenance=dict(kind='d2-projective-compact-external-union-v1',identity=identity,partitions_sha256=sha(manifest),bucket_set_sha256=digest.hexdigest(),bucket_receipts=receipts,native=native,
    trust_scope='The source-audited original marked canonicalizer supplies canonical key and exact automorphism order. This reducer preserves those pairs, derives equivalent canonical physical representatives, and checks the exact projective mass. Independent ancestry replay is a separate certificate.'))
  for source,target in((merged,a.output/f'q{k:02}-canonical.bin'),(ledger,a.output/ledger.name),(raw,a.output/raw.name),(logical,a.output/logical.name)):
   if target.exists():
    if sha(target)!=sha(source):raise ValueError('Changed immutable final output')
   else:source.replace(target)
  publish(a.output/f'q{k:02}-ledger.proof.json',packed(proof));print(json.dumps(census),flush=True)
 finally:
  if timer is not None:timer.cancel();timer.join()
  if process is not None:old.stop(process);old.process_control.finished(process)
  shutil.rmtree(temporary)
if __name__=='__main__':main()
