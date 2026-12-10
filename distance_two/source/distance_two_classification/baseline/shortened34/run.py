"""Finite compressed execution of unchanged exhaustive shortened-check extensions."""
import argparse,concurrent.futures,fcntl,hashlib,io,json,os,pathlib,signal,subprocess,sys,tempfile,threading,time
import zstandard
import process_control
H=pathlib.Path(__file__).resolve().parent
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def enc(x):return(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()
def save(p,x):
 b=enc(x)
 if p.exists():
  assert p.read_bytes()==b;return
 t=p.with_name(p.name+'.writing-'+str(os.getpid()));t.write_bytes(b);t.replace(p)
def stop(p):
 for s in(signal.SIGTERM,signal.SIGKILL):
  try:os.killpg(p.pid,s)
  except ProcessLookupError:pass
  try:p.wait(timeout=.3)
  except subprocess.TimeoutExpired:continue
 p.wait();process_control.finished(p)
def footer(row,part,children):
 assert row['kind']=='range_complete'and(row['n'],row['parent_rank'],row['parent_total'],row['start'],row['count'],row['children'])==(34,part['r']-1,part['count'],0,part['count'],children)
 assert type(row['tested'])is int and type(row['feasible'])is int and row['tested']>=row['feasible']>=children and row['cpu_seconds']>=0
def validate(lines,part,consume):
 previous=None;count=0;last=None
 for line in lines:
  assert line.endswith(b'\n')and len(line)<=1<<20 and last is None;consume(line);row=json.loads(line)
  if row['kind']=='range_complete':last=row;continue
  assert row['kind']=='child';key=tuple(row['check_rows']);assert len(key)==part['r']and all(type(v)is int and 0<v<1<<34 for v in key)and(previous is None or key>previous);previous=key;count+=1
 assert last is not None;footer(last,part,count);return last,count
def main():
 p=argparse.ArgumentParser();p.add_argument('--input',type=pathlib.Path,required=True);p.add_argument('--manifest-sha256',required=True);p.add_argument('--output',type=pathlib.Path,required=True);p.add_argument('--worker',type=pathlib.Path,required=True);p.add_argument('--workers',type=int,default=24);p.add_argument('--seconds',type=float,default=2100);p.add_argument('--native-seconds',type=float,default=180);p.add_argument('--memory-mib',type=int,default=1024);p.add_argument('--shards',type=int,default=1);p.add_argument('--shard',type=int,default=0);p.add_argument('--local-no-address-cap',action='store_true');a=p.parse_args()
 assert __debug__ and 1<=a.workers<=64 and a.seconds>0 and a.native_seconds>0 and a.memory_mib>=256 and 1<=a.shards<=4096 and 0<=a.shard<a.shards;started=time.monotonic();deadline=started+a.seconds;failure=threading.Event();process_control.install_handlers()
 def remaining():
  t=deadline-time.monotonic()
  if t<=0 or failure.is_set()or process_control.STOP.is_set():raise TimeoutError('Finite shortened check deadline')
  return t
 manifest=a.input/'manifest.json';assert sha(manifest)==a.manifest_sha256;m=json.loads(manifest.read_bytes());assert m['schema']=='d2-shortened-check-input-v1'and m['n']==34 and m['ranks']==[8,9]and m['complete_parent_domain'];assert sha(a.worker)==m['native_worker_sha256']and sha(a.worker.with_suffix('.build.json'))==m['native_build_sha256']
 expected={8:0,9:0}
 for i,part in enumerate(m['parts']):assert part['id']==i and part['r']in expected and part['first']==expected[part['r']]and 0<part['count']<=m['chunk'];expected[part['r']]+=part['count']
 assert all(expected[r]==m['parent_sources'][str(r)]['records']for r in expected)
 sources={n:sha(H/n)for n in('run.py','prepare.py','process_control.py','resource_exec.py')};identity=dict(schema='d2-shortened-check-execution-v1',manifest_sha256=a.manifest_sha256,native_worker_sha256=sha(a.worker),native_build_sha256=sha(a.worker.with_suffix('.build.json')),sources=sources)
 a.output.mkdir(parents=True,exist_ok=True);save(a.output/'identity.json',identity);identity_sha=sha(a.output/'identity.json');partsdir=a.output/'parts';partsdir.mkdir(exist_ok=True)
 def run_one(part):
  remaining();source=a.input/part['file'];assert sha(source)==part['sha256'];stem=f"r{part['r']}-{part['first']:09d}-{part['count']:04d}";lock=(partsdir/(stem+'.lock')).open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);target=partsdir/(stem+'.jsonl.zst');receipt=partsdir/(stem+'.receipt.json');claim=dict(identity_sha256=identity_sha,part=part)
  try:
   if receipt.exists():
    old=json.loads(receipt.read_bytes());assert old['inputs']==claim and sha(target)==old['compressed_sha256'];digest=hashlib.sha256();size=0
    def consume(line):
     nonlocal size
     remaining();size+=len(line);assert size<=old['raw_bytes'];digest.update(line)
    with target.open('rb')as f,zstandard.ZstdDecompressor().stream_reader(f,read_across_frames=True)as decoded,io.BufferedReader(decoded)as stream:final,count=validate(iter(lambda:stream.readline(1<<20),b''),part,consume)
    assert final==old['footer']and digest.hexdigest()==old['native_stdout_sha256']and size==old['raw_bytes'];remaining();return part['id']
   if target.exists():target.replace(target.with_name(target.name+'.uncommitted-'+str(time.time_ns())))
   temporary=target.with_name('.'+target.name+'.building-'+str(os.getpid()));error=target.with_name('.'+target.name+'.stderr-'+str(os.getpid()));temporary.unlink(missing_ok=True);proc=None;timer=None;expired=threading.Event();begin=time.monotonic()
   try:
    with temporary.open('wb')as raw,error.open('wb')as err:
     command=[sys.executable,str(H/'resource_exec.py'),str(a.memory_mib),'1'if a.local_no_address_cap else'0',str(a.worker.resolve()),str(source.resolve()),'0',str(part['count'])]
     with process_control.LOCK:remaining();proc=process_control.start(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=err,separate_group=True)
     def expire():expired.set();stop(proc)
     timer=threading.Timer(min(a.native_seconds,remaining()),expire);timer.daemon=True;timer.start();digest=hashlib.sha256();size=0
     with zstandard.ZstdCompressor(level=3).stream_writer(raw,closefd=False)as compressed:
      def consume(line):
       nonlocal size
       remaining();size+=len(line)
       if size>1<<30:raise ValueError('Explicit native range byte budget exceeded')
       compressed.write(line);digest.update(line)
      final,count=validate(iter(lambda:proc.stdout.readline(1<<20),b''),part,consume)
     proc.wait();timer.cancel();timer.join()
     if expired.is_set():raise TimeoutError('Native range deadline')
     if proc.returncode:raise RuntimeError('Native failed: '+error.read_text(errors='replace')[-4096:])
     raw.flush()
    remaining();assert sha(source)==part['sha256'];record=dict(schema='d2-shortened-check-native-zstd-v1',inputs=claim,codec='zstandard',level=3,compressed_sha256=sha(temporary),compressed_bytes=temporary.stat().st_size,native_stdout_sha256=digest.hexdigest(),raw_bytes=size,footer=final,wall_seconds=time.monotonic()-begin)
    if target.exists():assert sha(target)==record['compressed_sha256'];temporary.unlink()
    else:temporary.replace(target)
    save(receipt,record);return part['id']
   finally:
    if timer is not None:timer.cancel();timer.join()
    if proc is not None:stop(proc)
    temporary.unlink(missing_ok=True);error.unlink(missing_ok=True)
  finally:fcntl.flock(lock,fcntl.LOCK_UN);lock.close()
 assigned=m['parts'][a.shard::a.shards];todo=iter(assigned);pending={};completed=[];pool=concurrent.futures.ThreadPoolExecutor(max_workers=a.workers)
 try:
  while True:
   while len(pending)<2*a.workers:
    part=next(todo,None)
    if part is None:break
    remaining();pending[pool.submit(run_one,part)]=part['id']
   if not pending:break
   done,_=concurrent.futures.wait(pending,timeout=min(1,remaining()),return_when=concurrent.futures.FIRST_COMPLETED)
   for f in done:completed.append(f.result());del pending[f]
   if done:print(json.dumps(dict(completed=len(completed),assigned=len(assigned),seconds=time.monotonic()-started)),flush=True)
 except BaseException:
  failure.set()
  with process_control.LOCK:active=[p for p,_ in process_control.ACTIVE.values()]
  for child in active:stop(child)
  raise
 finally:
  for f in pending:f.cancel()
  pool.shutdown(wait=True,cancel_futures=True)
 assert sorted(completed)==[p['id']for p in assigned];remaining();report=dict(schema='d2-shortened-check-native-lane-v1',identity_sha256=identity_sha,complete_assigned_parts=True,shard=a.shard,shards=a.shards,part_ids=sorted(completed),scope='Complete extensions of assigned padded parents only; global distinct-key union and independent rank-census audit remain required.')
 save(a.output/f'lane-{a.shard:03d}-of-{a.shards:03d}.json',report);save(a.output/f'run-{time.time_ns()}.json',dict(workers=a.workers,memory_mib_per_process=a.memory_mib,address_space_enforced=sys.platform.startswith('linux'),seconds=time.monotonic()-started,report_sha256=sha(a.output/f'lane-{a.shard:03d}-of-{a.shards:03d}.json')))
if __name__=='__main__':main()
