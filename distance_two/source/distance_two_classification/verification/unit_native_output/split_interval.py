"""Recover one pinned interval using unchanged native per-record computations.

Durable subintervals retain every absolute ordinal and 80-byte record. Only the
64-byte interval header changes during concatenation. The original full-range
checker must pass. An explicit split_recovery proof distinguishes this execution
from a single original worker call; no shard or classification is published.
"""
import argparse,concurrent.futures,fcntl,hashlib,importlib.util,json,os
from pathlib import Path
import signal,struct,subprocess,sys,threading,time

RUN_SOURCES=('run.py','resource_exec.py','process_control.py','worker.cpp',
             'normalize_pinned.cpp','build.py','audit.cpp','build_audit.py')
FIELDS=('n','k','first','count','zero','intrinsic_less_than_physical','bounded','unsupported')
HEADER=struct.Struct('>8sIIQQII24s')
def need(v,msg):
 if not v:raise ValueError(msg)
def sha(p,check=lambda:None):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  while b:=f.read(8<<20):check();h.update(b)
 return h.hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
def packed(x):return(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()
def save(p,x):
 b=packed(x)
 if p.exists():need(p.read_bytes()==b,'Conflicting immutable checkpoint: '+str(p))
 else:
  t=p.with_name(p.name+'.writing-'+str(os.getpid()));t.write_bytes(b);t.replace(p)
def header(n,k,first,count):return HEADER.pack(b'D2UNO11\0',n,k,first,count,1,80,b'\0'*24)
def checked_body(p,n,k,first,count):
 need(p.stat().st_size==64+80*count,'Wrong normalized byte count')
 with p.open('rb')as f:need(f.read(64)==header(n,k,first,count),'Wrong normalized header');body=f.read()
 for i in range(count):need(int.from_bytes(body[80*i:80*i+8],'big')==first+i,'Wrong absolute ordinal')
 return body

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in('source','plan','input','campaign','worker','audit','recovery'):p.add_argument('--'+name,type=Path,required=True)
 p.add_argument('--plan-sha256',required=True);p.add_argument('--identity-sha256',required=True)
 p.add_argument('--range-id',type=int,required=True);p.add_argument('--block',type=int,default=256)
 p.add_argument('--workers',type=int,default=8);p.add_argument('--seconds',type=float,default=3300)
 p.add_argument('--native-seconds',type=float,default=900);p.add_argument('--memory-mib',type=int,default=3072)
 p.add_argument('--total-memory-mib',type=int,default=28672);p.add_argument('--local-no-address-cap',action='store_true');a=p.parse_args()
 need(1<=a.workers<=64 and 1<=a.block<=16384 and a.seconds>0 and 0<a.native_seconds<=a.seconds and
      a.memory_mib>=256 and a.workers*a.memory_mib+512<=a.total_memory_mib,'Invalid finite resource bounds')
 began=time.monotonic();deadline=began+a.seconds;failed=threading.Event();control=None
 def remaining():
  v=deadline-time.monotonic()
  if v<=0 or failed.is_set()or(control is not None and control.STOP.is_set()):raise TimeoutError('Finite split deadline or failed peer')
  return v
 ip=a.campaign/'identity.json';need(sha(ip,remaining)==a.identity_sha256,'Original execution pin differs');identity=read(ip)
 need(identity['schema']=='d2-unit-native-normalization-execution-v1','Wrong original identity schema')
 need(identity['sources']=={f:sha(a.source/f,remaining)for f in RUN_SOURCES},'Frozen source closure differs')
 spec=importlib.util.spec_from_file_location('split_process_control',a.source/'process_control.py')
 control=importlib.util.module_from_spec(spec);spec.loader.exec_module(control);control.install_handlers()
 need(sha(a.plan,remaining)==a.plan_sha256==identity['plan_sha256'],'Original plan pin differs');plan=read(a.plan)
 need(plan['schema']=='d2-unit-native-normalization-plan-v1','Wrong plan schema');n,k=plan['n'],plan['k']
 need(8<=n<=30 and n%2==0 and 1<=k<=min(11,n//2-1),'Invalid physical domain')
 need(a.input.stat().st_size==plan['records']*4*k and sha(a.input,remaining)==plan['input_sha256']==identity['input_sha256'],'Changed full corpus')
 offset=0
 for r in plan['ranges']:
  need(r['first']==offset and 0<r['count']<=plan['chunk'],'Original plan coverage differs');offset+=r['count']
 need(offset==plan['records']and 0<=a.range_id<len(plan['ranges']),'Invalid original interval');original=plan['ranges'][a.range_id]
 for name,path,schema,files in(
  ('worker',a.worker,'d2-unit-native-normalization-build-v1',('worker.cpp','normalize_pinned.cpp','build.py')),
  ('audit',a.audit,'d2-unit-native-normalization-audit-build-v1',('audit.cpp','build_audit.py'))):
  receipt=path.with_suffix('.build.json');need(sha(receipt,remaining)==identity['native'][name]['build_sha256'],'Native build pin differs');b=read(receipt)
  need(b['schema']==schema and sha(path,remaining)==b['binary_sha256']==identity['native'][name]['binary_sha256'],'Native binary differs')
  need(b['inputs']['sources']=={f:sha(a.source/f,remaining)for f in files},'Native compiled sources differ')
 def slice_hash(first,count):
  with a.input.open('rb')as f:f.seek(first*4*k);body=f.read(count*4*k)
  need(len(body)==count*4*k,'Truncated physical slice');remaining();return hashlib.sha256(body).hexdigest()
 need(slice_hash(original['first'],original['count'])==original['sha256'],'Original physical interval differs')
 subranges=[dict(first=f,count=min(a.block,original['first']+original['count']-f))for f in range(original['first'],original['first']+original['count'],a.block)]
 for r in subranges:r['sha256']=slice_hash(r['first'],r['count'])
 claim=dict(identity_sha256=a.identity_sha256,range_id=a.range_id,range=original)
 recovery_identity=dict(schema='d2-unit-native-split-execution-v1',original_claim=claim,controller_sha256=sha(Path(__file__).resolve()),
  original_sources=identity['sources'],native=identity['native'],subranges=subranges,plan_sha256=a.plan_sha256,input_sha256=plan['input_sha256'])
 base=a.campaign/'chunks'/f'{a.range_id:09}';lock=base.with_suffix('.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 need(a.recovery.resolve()!=base.parent.resolve() and base.parent.resolve()not in a.recovery.resolve().parents,'Recovery evidence must be outside chunks')
 a.recovery.mkdir(parents=True,exist_ok=True);save(a.recovery/'identity.json',recovery_identity);recovery_pin=sha(a.recovery/'identity.json')
 def stop(proc):
  # Always kill the group, including when its leader exits before a descendant.
  for sig in(signal.SIGTERM,signal.SIGKILL):
   try:os.killpg(proc.pid,sig)
   except ProcessLookupError:pass
   if sig==signal.SIGTERM:
    try:proc.wait(timeout=.3)
    except subprocess.TimeoutExpired:pass
  proc.wait();control.finished(proc)
 def execute(binary,args):
  command=[sys.executable,str(a.source/'resource_exec.py'),str(a.memory_mib),'1'if a.local_no_address_cap else'0',str(binary.resolve()),*map(str,args)]
  with control.LOCK:remaining();proc=control.start(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,separate_group=True)
  try:
   out,err=proc.communicate(timeout=min(a.native_seconds,remaining()));need(proc.returncode==0,'Native split/replay failed: '+err[-4096:]);result=json.loads(out);remaining();return result
  finally:stop(proc)
 def replay(path,r):
  checked_body(path,n,k,r['first'],r['count']);result=execute(a.audit,[a.input,path])
  need(result['status']=='PASS'and tuple(result[x]for x in('n','k','first','count'))==(n,k,r['first'],r['count']),'Wrong replay scope');return result
 def task(i):
  remaining();r=subranges[i];path=a.recovery/f'sub-{i:06}.bin';rp=path.with_suffix('.json')
  subclaim=dict(recovery_identity_sha256=recovery_pin,subrange_id=i,range=r)
  if rp.exists():
   value=read(rp);need(value['schema']=='d2-unit-native-split-range-v1'and value['inputs']==subclaim and value['data_sha256']==sha(path,remaining),'Changed split checkpoint')
   need(replay(path,r)==value['independent_replay'],'Cached split replay differs');return value
  temp=path.with_name(path.name+'.building-'+str(os.getpid()));temp.unlink(missing_ok=True)
  try:
   summary=execute(a.worker,[n,k,r['first'],r['count'],a.input,temp]);result=replay(temp,r)
   need(all(summary[f]==result[f]for f in FIELDS),'Split count/scope disagreement')
   need(slice_hash(r['first'],r['count'])==r['sha256'],'Physical subrange changed')
   value=dict(schema='d2-unit-native-split-range-v1',inputs=subclaim,data_sha256=sha(temp,remaining),summary=summary,independent_replay=result);remaining()
   if path.exists():need(sha(path,remaining)==value['data_sha256'],'Conflicting split output');temp.unlink()
   else:temp.replace(path)
   save(rp,value);return value
  finally:temp.unlink(missing_ok=True)
 temp=base.with_name(base.name+'.split-building-'+str(os.getpid()));pool=None;pending={}
 try:
  if base.with_suffix('.json').exists():
   value=read(base.with_suffix('.json'));need(value['inputs']==claim and value['data_sha256']==sha(base.with_suffix('.bin'),remaining),'Existing original result differs')
   need(replay(base.with_suffix('.bin'),original)==value['independent_replay'],'Existing original replay differs')
   print(json.dumps(dict(status='PASS',preserved_existing=True,range_id=a.range_id)));return
  pool=concurrent.futures.ThreadPoolExecutor(max_workers=a.workers);iterator=iter(range(len(subranges)));values={}
  while True:
   while len(pending)<2*a.workers:
    i=next(iterator,None)
    if i is None:break
    remaining();pending[pool.submit(task,i)]=i
   if not pending:break
   done,_=concurrent.futures.wait(pending,timeout=min(1,remaining()),return_when=concurrent.futures.FIRST_COMPLETED)
   for f in done:values[pending.pop(f)]=f.result()
  need(sorted(values)==list(range(len(subranges))),'Incomplete split union')
  with temp.open('wb')as out:
   out.write(header(n,k,original['first'],original['count']))
   for i,r in enumerate(subranges):
    path=a.recovery/f'sub-{i:06}.bin';need(sha(path,remaining)==values[i]['data_sha256'],'Split bytes changed');out.write(checked_body(path,n,k,r['first'],r['count']))
  result=replay(temp,original);totals={f:sum(v['summary'][f]for v in values.values())for f in FIELDS[3:]}
  need(all(result[f]==v for f,v in totals.items()),'Recombined counts differ')
  need(slice_hash(original['first'],original['count'])==original['sha256'],'Original input slice changed')
  summary=dict(schema='d2-unit-native-normalization-split-summary-v1',n=n,k=k,first=original['first'],**totals,
   maximum_selected_points=max(v['summary']['maximum_selected_points']for v in values.values()),
   checked_bliss_peak_words=max(v['summary']['checked_bliss_peak_words']for v in values.values()),
   summed_native_wall_seconds=sum(v['summary']['wall_seconds']for v in values.values()))
  proof=dict(schema='d2-unit-native-split-recombination-v1',status='PASS',original_claim=claim,recovery_identity_sha256=recovery_pin,
   controller_sha256=sha(Path(__file__).resolve()),subreceipts=[dict(subrange_id=i,sha256=sha(a.recovery/f'sub-{i:06}.json'))for i in range(len(subranges))],
   data_sha256=sha(temp,remaining),independent_full_interval_replay=result,
   scope='Gap-free unchanged native records and original full-interval checker. No shard/classification completeness claim.')
  save(a.recovery/'recombination.json',proof)
  value=dict(schema='d2-unit-native-normalization-range-v1',inputs=claim,data_sha256=proof['data_sha256'],summary=summary,independent_replay=result,
   split_recovery=dict(schema='d2-unit-native-split-admission-v1',controller_sha256=proof['controller_sha256'],recovery_identity_sha256=recovery_pin,
    proof_sha256=sha(a.recovery/'recombination.json'),evidence_relative_to_campaign=os.path.relpath(a.recovery,a.campaign)))
  remaining();final=base.with_suffix('.bin')
  if final.exists():need(sha(final,remaining)==proof['data_sha256'],'Conflicting original bytes');temp.unlink()
  else:temp.replace(final)
  save(base.with_suffix('.json'),value)
  print(json.dumps(dict(status='PASS',range_id=a.range_id,subranges=len(subranges),records=original['count'],data_sha256=proof['data_sha256'],receipt_sha256=sha(base.with_suffix('.json')),seconds=time.monotonic()-began)))
 except BaseException:
  failed.set()
  with control.LOCK:active=[proc for proc,_ in control.ACTIVE.values()]
  for proc in active:stop(proc)
  raise
 finally:
  for f in pending:f.cancel()
  if pool is not None:pool.shutdown(wait=True,cancel_futures=True)
  temp.unlink(missing_ok=True);fcntl.flock(lock,fcntl.LOCK_UN);lock.close()
if __name__=='__main__':main()
