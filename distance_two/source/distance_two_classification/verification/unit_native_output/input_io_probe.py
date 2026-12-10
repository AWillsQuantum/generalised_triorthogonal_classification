"""Finite read/copy timing only; no scientific input or classification admission."""
import argparse,hashlib,json,os,pathlib,signal,socket,tempfile,time
def main():
 p=argparse.ArgumentParser();p.add_argument('source',type=pathlib.Path);p.add_argument('--source-sha256',required=True);p.add_argument('--bytes',type=int,default=1<<30);p.add_argument('--seconds',type=int,default=500);p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args()
 assert os.environ.get('SLURM_JOB_ID')and not a.output.exists()and 0<a.bytes<=2<<30 and 0<a.seconds<=600
 started=time.monotonic();deadline=started+a.seconds
 def stop(*_):raise InterruptedError('Finite I/O probe interrupted')
 for s in(signal.SIGTERM,signal.SIGINT):signal.signal(s,stop)
 def budget():
  if time.monotonic()>=deadline:raise TimeoutError('Finite I/O probe deadline')
 stat=a.source.stat();assert stat.st_size>=a.bytes
 local=pathlib.Path('/tmp/distance_two_classification/unit11-io-probe')/os.environ['SLURM_JOB_ID'];local.mkdir(parents=True,exist_ok=False)
 stages=[];expected=None
 def measure(name,path,destination=None):
  nonlocal expected
  budget();start=time.monotonic();cpu=time.process_time();digest=hashlib.sha256();remaining=a.bytes;target=destination.open('xb')if destination else None
  try:
   with path.open('rb')as source:
    while remaining:
     budget();body=source.read(min(8<<20,remaining));assert body;remaining-=len(body);digest.update(body)
     if target:target.write(body)
   if target:target.flush();os.fsync(target.fileno())
  finally:
   if target:target.close()
  elapsed=time.monotonic()-start;value=digest.hexdigest()
  if expected is None:expected=value
  else:assert value==expected
  stage=dict(name=name,bytes=a.bytes,seconds=elapsed,cpu_seconds=time.process_time()-cpu,megabytes_per_second=a.bytes/elapsed/1e6,prefix_sha256=value);stages.append(stage);print(json.dumps(stage),flush=True)
  a.output.parent.mkdir(parents=True,exist_ok=True);a.output.with_suffix('.progress.json').write_text(json.dumps(dict(complete=False,stages=stages),indent=2)+'\n')
 measure('shared_first',a.source);measure('shared_repeat',a.source);measure('shared_copy_and_fsync',a.source,local/'prefix.bin');measure('local_first',local/'prefix.bin');measure('local_repeat',local/'prefix.bin')
 after=a.source.stat();assert(stat.st_size,stat.st_mtime_ns,stat.st_ino)==(after.st_size,after.st_mtime_ns,after.st_ino);budget()
 value=dict(schema='d2-unit11-allocated-input-io-probe-v1',status='PASS',scope='Performance only. A source-authority whole-file hash is recorded, but only the bounded prefix is read and independently compared in this probe. No scientific corpus or output completeness is asserted.',job_id=os.environ['SLURM_JOB_ID'],hostname=socket.gethostname(),source=str(a.source),source_authority_sha256=a.source_sha256,full_source_bytes=stat.st_size,prefix_bytes=a.bytes,prefix_sha256=expected,local_directory=str(local),filesystem_cache_state='Uncontrolled; no cache eviction or system settings changed.',stages=stages,total_seconds=time.monotonic()-started,source_sha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest())
 temp=a.output.with_suffix('.writing');temp.write_text(json.dumps(value,indent=2)+'\n');os.link(temp,a.output);temp.unlink();print(json.dumps(value),flush=True)
if __name__=='__main__':main()
