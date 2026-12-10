"""Finite, source-pinned independent-platform replay of the541 intrinsic13 tensors."""
import argparse,concurrent.futures,fcntl,hashlib,json,os,pathlib,signal,subprocess,sys,time
import process_control
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def packed(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def save(p,v):
 body=packed(v)
 if p.exists():assert p.read_bytes()==body;return
 temp=p.with_name('.'+p.name+'.building');temp.write_bytes(body);temp.replace(p)
def main():
 p=argparse.ArgumentParser();p.add_argument('--snapshot',type=pathlib.Path,required=True);p.add_argument('--snapshot-sha',required=True);p.add_argument('--verify-only',action='store_true');p.add_argument('--worker',type=pathlib.Path);p.add_argument('--output',type=pathlib.Path);p.add_argument('--workers',type=int,default=2);p.add_argument('--seconds',type=int,default=1500);a=p.parse_args()
 assert __debug__ and 1<=a.workers<=2 and 0<a.seconds<=1500
 begun=time.monotonic();deadline=begun+a.seconds;manifest=a.snapshot/'manifest.json';assert sha(manifest)==a.snapshot_sha;m=json.loads(manifest.read_bytes())
 for name,digest in m['files'].items():assert sha(a.snapshot/name)==digest
 if a.verify_only:return
 def budget():
  if time.monotonic()>=deadline or process_control.STOP.is_set():raise TimeoutError('Finite crossover deadline')
 assert a.worker is not None and a.output is not None
 build=a.worker.with_suffix('.build.json');b=json.loads(build.read_bytes());assert sha(a.worker)==b['binary_sha256']and b['inputs']['manifest_sha256']==m['normalizer_manifest_sha256']and b['inputs']['source_sha256']=='88a42223fdebc963336b7a69c59d84e0ab90e317e3631f9d4a3d9a752e7da996'
 a.output.mkdir(parents=True,exist_ok=True);lock=(a.output/'run.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);process_control.install_handlers()
 lines=(a.snapshot/'tensors.txt').read_bytes().splitlines(keepends=True);assert len(lines)==541 and all(x.startswith(b'13 ')and x.endswith(b'\n')for x in lines)
 identity=dict(snapshot_sha256=a.snapshot_sha,worker_sha256=sha(a.worker),build_sha256=sha(build),input_sha256=sha(a.snapshot/'tensors.txt'));save(a.output/'identity.json',identity)
 def one(first):
  budget();payload=b''.join(lines[first:first+8]);count=min(8,len(lines)-first);inputs=dict(identity=identity,first=first,count=count,payload_sha256=hashlib.sha256(payload).hexdigest());path=a.output/f'{first:06}.json'
  if path.exists():v=json.loads(path.read_bytes());assert v['inputs']==inputs;return first,v
  proc=process_control.start([sys.executable,str(a.snapshot/'resource_exec.py'),'6144','0',str(a.worker)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,separate_group=True)
  start=time.monotonic()
  try:
   out,err=proc.communicate(input=payload,timeout=min(180,max(.01,deadline-time.monotonic())))
   if proc.returncode:raise RuntimeError(err.decode(errors='replace')[-3000:])
  finally:
   try:os.killpg(proc.pid,signal.SIGKILL)
   except ProcessLookupError:pass
   proc.wait();process_control.finished(proc)
  result=[json.loads(x)for x in out.splitlines()];assert len(result)==count and all(x['q']==13 and type(x['bounded'])is bool and x['bounded']==(x['primal_points']<=2048)for x in result)
  v=dict(inputs=inputs,records=result,seconds=time.monotonic()-start);budget();save(path,v);return first,v
 completed={};iterator=iter(range(0,len(lines),8))
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers)as pool:
  active={}
  def fill():
   while len(active)<2*a.workers:
    first=next(iterator,None)
    if first is None:break
    budget();active[pool.submit(one,first)]=first
  fill()
  while active:
   done,_=concurrent.futures.wait(active,timeout=max(.01,deadline-time.monotonic()),return_when=concurrent.futures.FIRST_COMPLETED);budget()
   for f in done:
    first,v=f.result();completed[first]=v;del active[f]
   print(json.dumps(dict(completed_chunks=len(completed),total_chunks=(len(lines)+7)//8)),flush=True);fill()
 result=[row for first in sorted(completed)for row in completed[first]['records']];assert len(result)==541 and sha(a.worker)==identity['worker_sha256']and sha(build)==identity['build_sha256'];budget()
 save(a.output/'complete.json',dict(schema='d2-rank2-intrinsic13-cross-platform-v1',status='PASS',identity=identity,records=result,chunks={f'{i:06}.json':sha(a.output/f'{i:06}.json')for i in sorted(completed)},scope='Exact complete input replay on a second compiled platform. Independent basis/physical comparison to the local publication follows separately.'))
if __name__=='__main__':main()
