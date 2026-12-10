"""Checkpoint finite disjoint native intervals, with independent compiled replay.

Failed/time-limited batches remain incomplete. They are never relabeled as the
mathematical unsupported branch. No final classification is published here.
"""
import argparse,concurrent.futures,fcntl,hashlib,json,os,pathlib,signal,subprocess,sys,threading,time
import process_control
H=pathlib.Path(__file__).resolve().parent
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def encode(x):return (json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()
def read(p):return json.loads(p.read_bytes())
def save(p,x):
 b=encode(x)
 if p.exists():
  if p.read_bytes()!=b:raise ValueError('Conflicting immutable checkpoint')
  return
 t=p.with_name(p.name+'.writing-'+str(os.getpid()));t.write_bytes(b);t.replace(p)
def sources():return {x:sha(H/x)for x in('run.py','resource_exec.py','process_control.py','worker.cpp','normalize_pinned.cpp','build.py','audit.cpp','build_audit.py')}
def stop(p):
 for sig in(signal.SIGTERM,signal.SIGKILL):
  try:os.killpg(p.pid,sig)
  except ProcessLookupError:pass
  try:p.wait(timeout=.3)
  except subprocess.TimeoutExpired:continue
 p.wait();process_control.finished(p)
def main():
 p=argparse.ArgumentParser();
 for name in('plan','input','output','worker','audit'):p.add_argument('--'+name,type=pathlib.Path,required=True)
 p.add_argument('--plan-sha256',required=True);p.add_argument('--worker-build-sha256',required=True);p.add_argument('--audit-build-sha256',required=True);p.add_argument('--shards',type=int,default=1);p.add_argument('--shard',type=int,default=0);p.add_argument('--workers',type=int,default=2);p.add_argument('--memory-mib',type=int,default=3072);p.add_argument('--total-memory-mib',type=int,default=8192);p.add_argument('--seconds',type=float,default=1800);p.add_argument('--native-seconds',type=float,default=180);p.add_argument('--local-no-address-cap',action='store_true');a=p.parse_args()
 assert __debug__ and 1<=a.workers<=64 and 1<=a.shards<=4096 and 0<=a.shard<a.shards and a.seconds>0 and a.native_seconds>0 and a.memory_mib>=256 and a.workers*a.memory_mib+512<=a.total_memory_mib
 begun=time.monotonic();deadline=begun+a.seconds;failed=threading.Event()
 def remaining():
  value=deadline-time.monotonic()
  if value<=0 or process_control.STOP.is_set() or failed.is_set():raise TimeoutError('Finite interval campaign deadline or failed peer')
  return value
 process_control.install_handlers();assert sha(a.plan)==a.plan_sha256;plan=read(a.plan);assert plan['schema']=='d2-unit-native-normalization-plan-v1' and sha(a.input)==plan['input_sha256'];n,k=plan['n'],plan['k'];assert 8<=n<=30 and n%2==0 and 1<=k<=min(11,n//2-1) and a.input.stat().st_size==plan['records']*4*k
 first=0
 for r in plan['ranges']:
  assert r['first']==first and 0<r['count']<=plan['chunk'];first+=r['count']
 assert first==plan['records']
 native={}
 for name,path,schema,files in(('worker',a.worker,'d2-unit-native-normalization-build-v1',('worker.cpp','normalize_pinned.cpp','build.py')),('audit',a.audit,'d2-unit-native-normalization-audit-build-v1',('audit.cpp','build_audit.py'))):
  receipt=path.with_suffix('.build.json');assert sha(receipt)==getattr(a,name+'_build_sha256');build=read(receipt);assert build['schema']==schema and build['binary_sha256']==sha(path) and build['inputs']['sources']=={x:sha(H/x)for x in files};native[name]=dict(binary_sha256=sha(path),build_sha256=sha(receipt))
 identity=dict(schema='d2-unit-native-normalization-execution-v1',plan_sha256=a.plan_sha256,input_sha256=plan['input_sha256'],sources=sources(),native=native)
 a.output.mkdir(parents=True,exist_ok=True);save(a.output/'identity.json',identity);identity_sha=sha(a.output/'identity.json');chunks=a.output/'chunks';chunks.mkdir(exist_ok=True)
 def physical_slice(r):
  with a.input.open('rb')as f:f.seek(r['first']*4*k);body=f.read(r['count']*4*k)
  assert len(body)==r['count']*4*k and hashlib.sha256(body).hexdigest()==r['sha256']
 def execute(binary,args):
  command=[sys.executable,str(H/'resource_exec.py'),str(a.memory_mib),'1'if a.local_no_address_cap else'0',str(binary.resolve()),*map(str,args)]
  with process_control.LOCK:
   remaining();proc=process_control.start(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,separate_group=True)
  try:
   stdout,stderr=proc.communicate(timeout=min(a.native_seconds,remaining()))
   if proc.returncode:raise RuntimeError('Native interval/replay failed: '+stderr[-4096:])
   return json.loads(stdout)
  finally:stop(proc)
 def task(i):
  remaining();r=plan['ranges'][i];base=chunks/f'{i:09d}';lock=base.with_suffix('.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  try:
   physical_slice(r);path=base.with_suffix('.bin');receipt=base.with_suffix('.json');claim=dict(identity_sha256=identity_sha,range_id=i,range=r)
   if receipt.exists():
    value=read(receipt);assert value['inputs']==claim and value['data_sha256']==sha(path);result=execute(a.audit,[a.input,path]);assert result==value['independent_replay'];physical_slice(r);remaining();return i
   temp=base.with_name(base.name+'.building-'+str(os.getpid()));temp.unlink(missing_ok=True)
   try:
    summary=execute(a.worker,[n,k,r['first'],r['count'],a.input,temp]);result=execute(a.audit,[a.input,temp]);physical_slice(r)
    for field in('n','k','first','count','zero','intrinsic_less_than_physical','bounded','unsupported'):assert summary[field]==result[field]
    assert result['status']=='PASS' and(result['n'],result['k'],result['first'],result['count'])==(n,k,r['first'],r['count'])
    value=dict(schema='d2-unit-native-normalization-range-v1',inputs=claim,data_sha256=sha(temp),summary=summary,independent_replay=result)
    remaining()
    if path.exists():assert sha(path)==value['data_sha256'];temp.unlink()
    else:temp.replace(path)
    save(receipt,value);return i
   finally:temp.unlink(missing_ok=True)
  finally:fcntl.flock(lock,fcntl.LOCK_UN);lock.close()
 assigned=list(range(a.shard,len(plan['ranges']),a.shards));completed=[];pending={};iterator=iter(assigned);pool=concurrent.futures.ThreadPoolExecutor(max_workers=a.workers)
 try:
  while True:
   while len(pending)<2*a.workers:
    i=next(iterator,None)
    if i is None:break
    remaining();pending[pool.submit(task,i)]=i
   if not pending:break
   done,_=concurrent.futures.wait(pending,timeout=min(1,remaining()),return_when=concurrent.futures.FIRST_COMPLETED)
   for f in done:completed.append(f.result());del pending[f]
 except BaseException:
  failed.set()
  with process_control.LOCK:active=[p for p,_ in process_control.ACTIVE.values()]
  for proc in active:stop(proc)
  raise
 finally:
  for f in pending:f.cancel()
  pool.shutdown(wait=True,cancel_futures=True)
 assert sorted(completed)==assigned;remaining();report=dict(schema='d2-unit-native-normalization-shard-v1',identity_sha256=identity_sha,shard=a.shard,shards=a.shards,complete_assigned_ranges=True,range_ids=assigned,receipts=[dict(range_id=i,sha256=sha(chunks/f'{i:09d}.json'))for i in assigned],scope=plan['scope'])
 save(a.output/f'shard-{a.shard:04d}-of-{a.shards:04d}.json',report);save(a.output/f'run-{time.time_ns()}.json',dict(workers=a.workers,memory_mib_per_native=a.memory_mib,total_memory_mib=a.total_memory_mib,address_space_enforced=sys.platform.startswith('linux'),elapsed_seconds=time.monotonic()-begun,report_sha256=sha(a.output/f'shard-{a.shard:04d}-of-{a.shards:04d}.json')));print(json.dumps(dict(complete_assigned=True,ranges=len(assigned),seconds=time.monotonic()-begun)))
if __name__=='__main__':main()
