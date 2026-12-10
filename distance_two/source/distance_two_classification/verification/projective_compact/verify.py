"""Independent compact exact-set, physical sidecar and final ancestry replay.

No producer union/decoder code is imported. Only the source-audited original
marked canonicalizer is trusted for its canonical keys and exact group orders.
"""
import argparse,hashlib,heapq,importlib.util,json,os,subprocess,tempfile,time
from math import factorial
from pathlib import Path
HERE=Path(__file__).resolve().parent
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def sources():return{name:sha(HERE/name)for name in('audit.cpp','build.py','replay_partition.py','verify.py')}
def save(p,value):
 if p.exists():raise ValueError('Immutable independent audit already exists')
 p.parent.mkdir(parents=True,exist_ok=True);temp=p.with_name('.'+p.name+'.building-'+str(os.getpid()))
 try:temp.write_text(json.dumps(value,sort_keys=True,separators=(',',':'))+'\n');temp.replace(p)
 finally:temp.unlink(missing_ok=True)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('phase',choices=('bucket','final'))
 for name in('index','compact','parent','parent_audit','audits','output'):p.add_argument('--'+name.replace('_','-'),type=Path,required=True)
 for name in('index','partitions','parent_audit'):p.add_argument('--'+name.replace('_','-')+'-sha256',required=True)
 p.add_argument('--worker',type=Path);p.add_argument('--bucket',type=int);p.add_argument('--bucket-receipt-sha256');p.add_argument('--producer-proof-sha256');p.add_argument('--audit-set-sha256')
 p.add_argument('--maximum-unique',type=int,default=4000000);p.add_argument('--seconds',type=float,default=3600);a=p.parse_args()
 started=time.monotonic();deadline=started+a.seconds
 if a.output.exists()or a.seconds<=0:raise ValueError('Fresh audit output and positive finite budget required')
 def budget():
  if time.monotonic()>=deadline:raise TimeoutError('Independent exact union audit deadline')
 pm=a.compact/'partitions.json'
 if sha(a.index)!=a.index_sha256 or sha(pm)!=a.partitions_sha256 or sha(a.parent_audit)!=a.parent_audit_sha256:raise ValueError('Caller-pinned evidence differs')
 index=read(a.index);partitions=read(pm);identity=partitions['identity'];n,k=index['n'],index['k'];order=factorial(n);size=4*(k+3)+16;buckets=identity['buckets'];shards=identity['shards']
 if(partitions['schema']!='d2-projective-compact-partition-union-v1'or identity['index_sha256']!=a.index_sha256 or identity['record_bytes']!=size
    or not 8<=n<=32 or n%2 or not 1<=k<n//2 or not 1<=buckets<=256 or buckets&(buckets-1)or not 1<=shards<=64
    or identity['representative_rule']!='canonical-full-rref-drop-leading-row-unit-v1'):raise ValueError('Unsupported independent audit scope')
 if a.phase=='bucket':
  if a.worker is None or a.bucket is None or not 0<=a.bucket<buckets or a.maximum_unique<=0:raise ValueError('Bounded audit worker/bucket required')
  b=a.bucket;receipt_path=a.compact/f'bucket-{b:03}-unique.receipt.json';path=a.compact/f'bucket-{b:03}-unique.bin'
  if sha(receipt_path)!=a.bucket_receipt_sha256:raise ValueError('Wrong caller-pinned unique bucket receipt')
  receipt=read(receipt_path)
  if(receipt['schema']!='d2-projective-compact-bucket-v1'or receipt['contract']['identity']['identity']!=identity
     or receipt['contract']['identity']['partitions_sha256']!=a.partitions_sha256 or receipt['contract']['bucket']!=b
     or sha(path)!=receipt['output_sha256']or path.stat().st_size!=receipt['unique']*size):raise ValueError('Wrong exact bucket identity')
  inputs=[];occurrences=0
  for part in partitions['partitions']:
   budget();manifest=a.compact/part['file'];r=read(manifest)
   if sha(manifest)!=part['sha256']or r['identity']!=identity:raise ValueError('Changed original compact partition')
   item=r['buckets'][b];source=manifest.parent/item['file']
   if sha(source)!=item['sha256']or source.stat().st_size!=item['bytes']:raise ValueError('Changed partition exact records')
   inputs.append(dict(file=str(source.relative_to(a.compact)),sha256=item['sha256'],bytes=item['bytes']));occurrences+=item['occurrences']
  if inputs!=receipt['contract']['inputs']or occurrences!=receipt['occurrences']:raise ValueError('Producer input union differs')
  build_path=a.worker.with_suffix('.build.json');build=read(build_path)
  if(build['schema']!='d2-projective-compact-independent-build-v1'or build['binary_sha256']!=sha(a.worker)
     or build['inputs']['sources']!={name:sha(HERE/name)for name in('audit.cpp','build.py')}):raise ValueError('Wrong independent membership/physical executable')
  # This frozen helper only manages process lifetimes; no scientific producer is imported.
  runtime=HERE.parents[1]/'baseline/staged_production/process_control.py';spec=importlib.util.spec_from_file_location('audit_runtime',runtime);control=importlib.util.module_from_spec(spec);spec.loader.exec_module(control);control.install_handlers()
  a.audits.mkdir(parents=True,exist_ok=True);rank_path=a.audits/f'bucket-{b:03}-ranks.bin'
  if rank_path.exists():raise ValueError('Fresh rank sidecar required')
  fd,name=tempfile.mkstemp(prefix=f'.bucket-{b:03}-ranks-',dir=a.audits);os.close(fd);temporary=Path(name);temporary.unlink();process=None
  try:
   command=[str(a.worker.resolve()),str(n),str(k),str(b),str(buckets),str(a.maximum_unique),str(path),*[str(a.compact/x['file'])for x in inputs],'--ranks',str(temporary)]
   process=control.start(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,separate_group=True)
   out,err=process.communicate(timeout=max(.01,deadline-time.monotonic()))
   if process.returncode:raise ValueError('Independent exact audit failed: '+err.decode(errors='replace')[-4096:])
   result=json.loads(out)
   if result['status']!='PASS'or(result['occurrences'],result['unique'])!=(occurrences,receipt['unique'])or temporary.stat().st_size!=result['unique']:raise ValueError('Exact independent membership/rank count differs')
   for x in inputs:
    budget()
    if sha(a.compact/x['file'])!=x['sha256']:raise ValueError('Input mutated during independent replay')
   if sha(path)!=receipt['output_sha256']:raise ValueError('Unique set mutated during audit')
   budget();rank_digest=sha(temporary);temporary.replace(rank_path)
   certificate=dict(schema='d2-projective-compact-independent-bucket-v1',status='PASS',index_sha256=a.index_sha256,partitions_sha256=a.partitions_sha256,
    parent_audit_sha256=a.parent_audit_sha256,bucket=b,bucket_receipt_sha256=a.bucket_receipt_sha256,unique_sha256=receipt['output_sha256'],inputs=inputs,
    exact_replay=result,ranks=dict(file=rank_path.name,sha256=rank_digest,bytes=result['unique']),sources=sources(),runtime_sha256=sha(runtime),
    native_worker_sha256=sha(a.worker),native_build_sha256=sha(build_path),seconds=time.monotonic()-started)
   save(a.output,certificate);print(json.dumps(dict(status='PASS',bucket=b,unique=result['unique'])));return
  finally:
   if process is not None:
    if process.poll()is None:control.stop(process)
    control.finished(process)
   temporary.unlink(missing_ok=True)
 # Full accounting and byte-for-byte final output replay, using independent
 # physical ranks bound to the unique-key order in each exact bucket audit.
 proof_path=a.compact/f'q{k:02}-ledger.proof.json'
 if a.producer_proof_sha256!=sha(proof_path):raise ValueError('Wrong caller-pinned final producer proof')
 proof=read(proof_path);ancestry=read(a.parent_audit);levels=[x for x in ancestry['levels']if(x['n'],x['k'])==(n,k+1)]
 if(ancestry['status']!='PASS'or len(levels)!=1 or levels[0]['proof_sha256']!=index['source']['proof_sha256']or levels[0]['ledger_sha256']!=sha(a.parent)
    or sha(a.parent.with_suffix('.proof.json'))!=index['source']['proof_sha256']or a.parent_audit_sha256!=index['parent_ancestry_audit_sha256']):raise ValueError('Certified full parent differs')
 if(proof['schema']!='d2-projective-descent-canonical-key-complete-v1'or proof['execution_provenance']['identity']!=identity
    or proof['execution_provenance']['partitions_sha256']!=a.partitions_sha256 or proof['representative_rule']!=identity['representative_rule']
    or(proof['n'],proof['k'],proof['check_rows'],proof['domain'],proof['input_orbits'])!=(n,k,[(1<<n)-1],identity['domain'],index['parent_count'])):raise ValueError('Wrong final representative/proof contract')
 audit_digest=hashlib.sha256();partition_audits=[];bucket_audits=[];range_ids=[];parent_mass=parent_incidence=occurrences=0
 for i in range(shards):
  path=a.audits/f'partition-{i:03}.json';body=path.read_bytes();audit_digest.update(body);r=json.loads(body)
  if(r['schema']!='d2-projective-compact-independent-partition-v1'or r['status']!='PASS'or r['index_sha256']!=a.index_sha256
     or r['partition_sha256']!=partitions['partitions'][i]['sha256']or r['shard']!=i or r['shards']!=shards or r['parent_audit_sha256']!=a.parent_audit_sha256
     or r['verifier_sha256']!=sha(HERE/'replay_partition.py')):raise ValueError('Independent range certificate differs')
  range_ids+=r['range_ids'];parent_mass+=r['selected_parent_mass'];parent_incidence+=r['selected_parent_incidence'];occurrences+=r['native_occurrences'];partition_audits.append(dict(file=path.name,sha256=sha(path)))
 if sorted(range_ids)!=list(range(len(index['ranges'])))or(parent_mass,parent_incidence,occurrences)!=(index['parent_mass'],index['child_weighted_incidence'],partitions['native_occurrences']):raise ValueError('Independent parent ranges are incomplete')
 streams=[];ranks=[];hashes=[];rank_hashes=[];heap=[];lasts=[None]*buckets;observed=[dict(unique=0,mass=0,hist={})for _ in range(buckets)]
 def advance(i):
  data=streams[i].read(size)
  if not data:
   if ranks[i].read(1):raise ValueError('Trailing independent rank sidecar')
   return
  rank=ranks[i].read(1)
  if len(data)!=size or len(rank)!=1 or rank[0]>k:raise ValueError('Truncated canonical record/rank')
  key=data[:-16]
  if lasts[i]is not None and key<=lasts[i]:raise ValueError('Unordered independent unique bucket')
  lasts[i]=key;hashes[i].update(data);rank_hashes[i].update(rank);heapq.heappush(heap,(key,i,data,rank[0]))
 try:
  for i in range(buckets):
   path=a.audits/f'bucket-{i:03}.json';body=path.read_bytes();audit_digest.update(body);r=json.loads(body)
   if(r['schema']!='d2-projective-compact-independent-bucket-v1'or r['status']!='PASS'or r['sources']!=sources()or r['bucket']!=i
      or r['index_sha256']!=a.index_sha256 or r['partitions_sha256']!=a.partitions_sha256 or r['parent_audit_sha256']!=a.parent_audit_sha256
      or sha(a.compact/f'bucket-{i:03}-unique.receipt.json')!=r['bucket_receipt_sha256']):raise ValueError('Independent exact bucket certificate differs')
   bucket_audits.append(r);streams.append((a.compact/f'bucket-{i:03}-unique.bin').open('rb'));ranks.append((a.audits/r['ranks']['file']).open('rb'));hashes.append(hashlib.sha256());rank_hashes.append(hashlib.sha256());advance(i)
  if audit_digest.hexdigest()!=a.audit_set_sha256:raise ValueError('Wrong caller-pinned complete independent audit set')
  paths=[a.compact/f'q{k:02}-canonical.bin',a.compact/f'q{k:02}-ledger.jsonl',a.compact/f'q{k:02}-logical-u32be.bin',a.compact/f'q{k:02}-raw.jsonl'];output_hashes=[hashlib.sha256()for _ in paths]
  count=mass=nonzero=nonzero_mass=0;previous=None
  with paths[0].open('rb')as canonical,paths[1].open('rb')as ledger,paths[2].open('rb')as logical,paths[3].open('rb')as raw:
   while heap:
    key,i,record,rank=heapq.heappop(heap)
    if previous is not None and key<=previous:raise ValueError('Duplicated or unordered global canonical union')
    previous=key;actual=canonical.read(size)
    if actual!=record:raise ValueError('Final canonical binary differs from independent complete bucket union')
    output_hashes[0].update(actual);words=[int.from_bytes(key[j:j+4],'big')for j in range(0,len(key),4)];rows=words[3:];aut=int.from_bytes(record[-16:],'big');weight=order//aut
    expected=dict(kind='projective_orbit',key=words,logical_rows=rows,automorphism_order=aut,orbit_size=weight)
    line=ledger.readline(1<<20);output_hashes[1].update(line)
    if json.loads(line)!=expected:raise ValueError('Final JSON ledger does not decode its exact canonical flag')
    logical_bytes=logical.read(4*k);output_hashes[2].update(logical_bytes)
    if logical_bytes!=key[12:]:raise ValueError('Fixed-width logical rows do not match canonical order/complement')
    count+=1;mass+=weight;seen=observed[i];seen['unique']+=1;seen['mass']+=weight;seen['hist'][str(rank)]=seen['hist'].get(str(rank),0)+1
    if rank:
     expected_raw=dict(kind='raw_candidate',n=n,k=k,r=1,intrinsic_k=rank,d_Z=2,error_coefficient=n*(n-1)//2,orbit_size=weight,logical_rows=rows,check_rows=[(1<<n)-1])
     line=raw.readline(1<<20);output_hashes[3].update(line)
     if json.loads(line)!=expected_raw:raise ValueError('Final raw candidate differs from independent physical rank/flag')
     nonzero+=1;nonzero_mass+=weight
    if count%8192==0:budget()
    advance(i)
   census=dict(kind='projective_census',coverage='all_projective_unit_isotropic_orbits',n=n,k=k,r=1,quotient_dimension=n-2,projective_representatives=count,weighted_projective=mass,nonzero_representatives=nonzero,weighted_nonzero=nonzero_mass)
   line=raw.readline(1<<20);output_hashes[3].update(line)
   if json.loads(line)!=census or any(s.read(1)for s in(canonical,ledger,logical,raw)):raise ValueError('Final census or stream termination differs')
  for i,(r,seen)in enumerate(zip(bucket_audits,observed,strict=True)):
   if(hashes[i].hexdigest()!=r['unique_sha256']or rank_hashes[i].hexdigest()!=r['ranks']['sha256']or seen['unique']!=r['exact_replay']['unique']
      or seen['mass']!=r['exact_replay']['projective_mass']or seen['hist']!=r['exact_replay']['intrinsic_counts']):raise ValueError('Independent unique/rank census changed')
  divisor=(1<<(n-2-2*k))-1
  if(parent_incidence!=mass*divisor or mass!=index['expected_child_projective_mass']or census!=proof['census']
     or(proof['projective_orbits'],proof['projective_mass'],proof['weighted_parent_incidence'],proof['child_upper_extension_count'],proof['expected_projective_mass'])!=(count,mass,parent_incidence,divisor,mass)):
   raise ValueError('Exact independent projective incidence/census fails')
  hist={}
  for seen in observed:
   for dim,number in seen['hist'].items():hist[dim]=hist.get(dim,0)+number
  if hist!=proof['intrinsic_counts']:raise ValueError('Producer intrinsic-rank histogram differs')
  if proof['logical_records']!=dict(file=paths[2].name,sha256=output_hashes[2].hexdigest(),records=count,bytes_per_record=4*k,encoding='big-endian uint32 logical row masks in canonical-key order'):
   raise ValueError('Producer fixed-width row contract differs')
  expected_hashes=[proof['canonical_records_sha256'],proof['ledger_sha256'],proof['logical_records']['sha256'],proof['raw_sha256']]
  if[h.hexdigest()for h in output_hashes]!=expected_hashes:raise ValueError('Final output digest differs from pinned proof')
  budget();result=dict(schema='d2-projective-compact-independent-ancestry-v1',status='PASS',n=n,k=k,producer_proof_sha256=a.producer_proof_sha256,parent_audit_sha256=a.parent_audit_sha256,
   index_sha256=a.index_sha256,partitions_sha256=a.partitions_sha256,independent_audit_set_sha256=a.audit_set_sha256,native_occurrences=occurrences,parent_mass=parent_mass,
   weighted_parent_incidence=parent_incidence,child_upper_extension_count=divisor,census=census,outputs={path.name:digest.hexdigest()for path,digest in zip(paths,output_hashes,strict=True)},
   partition_audits=partition_audits,bucket_audits=[dict(file=f'bucket-{i:03}.json',sha256=sha(a.audits/f'bucket-{i:03}.json'))for i in range(buckets)],sources=sources(),seconds=time.monotonic()-started,
   scope='Original canonical key and Aut semantics rely on the separately source-audited native marked canonicalizer. Independent original-byte/parent-incidence replay, exact full-key membership union, physical decoder/rank checks and final ordered output replay certify the complete projective unit sector, with zero outputs retained. No all-isotropic census or independent recanonicalization of every flag is claimed.')
  save(a.output,result);print(json.dumps(dict(status='PASS',n=n,k=k,projective_orbits=count,projective_mass=mass)))
 finally:
  for stream in streams+ranks:stream.close()
if __name__=='__main__':main()
