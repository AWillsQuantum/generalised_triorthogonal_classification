"""Jointly reserve local disk for bounded bucket workers, then assemble."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import threading
import time

def sha(path):
 with Path(path).open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def stop(process):
 if process.poll()is not None:return
 try:os.killpg(process.pid,signal.SIGTERM)
 except ProcessLookupError:return
 try:process.wait(timeout=2)
 except subprocess.TimeoutExpired:
  try:os.killpg(process.pid,signal.SIGKILL)
  except ProcessLookupError:pass
  process.wait()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--pipeline',type=Path,required=True);p.add_argument('--pipeline-sha256',required=True)
 p.add_argument('--workers',type=int,default=8);p.add_argument('--maximum-local-total-gib',type=int,default=128);p.add_argument('--seconds',type=int,default=6900)
 p.add_argument('arguments',nargs=argparse.REMAINDER);a=p.parse_args();args=a.arguments[1:]if a.arguments[:1]==['--']else a.arguments
 if min(a.workers,a.maximum_local_total_gib,a.seconds)<=0 or sha(a.pipeline)!=a.pipeline_sha256:raise ValueError('Wrong pipeline or resource budget')
 if not args:raise ValueError('Supply the pipeline campaign and common arguments after --')
 campaign=Path(args[0]);index=Path(args[args.index('--index')+1]);idx=json.loads(index.read_bytes());k=idx['k'];base=campaign/f'q{k:02}-bucket-union';manifest=base/'partition/manifest.json'
 if sha(manifest)!=args[args.index('--expected-partition-sha256')+1]:raise ValueError('Wrong completed immutable partition')
 part=json.loads(manifest.read_bytes());local=Path(args[args.index('--local-root')+1])if'--local-root'in args else Path(os.environ.get('SLURM_TMPDIR','/tmp'))
 required=[5*x['bytes']+(1<<30)for x in part['buckets']];joint=sum(sorted(required,reverse=True)[:a.workers]);free=shutil.disk_usage(local).free
 if joint>a.maximum_local_total_gib*2**30 or joint>free*3//4:raise ValueError(f'Joint local disk reservation insufficient: {joint} required, {free} free')
 lock=(base/'batch.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 logs=base/'batch-logs';logs.mkdir(exist_ok=True);active={};results=[];next_bucket=0;stop_event=threading.Event();deadline=time.monotonic()+a.seconds
 signal.signal(signal.SIGTERM,lambda *_:stop_event.set());signal.signal(signal.SIGINT,lambda *_:stop_event.set())
 def command(phase,extra):
  rest=args.copy()
  if'--seconds'in rest:
   at=rest.index('--seconds');del rest[at:at+2]
  return[sys.executable,'-B',str(a.pipeline.resolve()),phase,*rest,'--seconds',str(max(1,int(deadline-time.monotonic()))),*extra]
 try:
  while next_bucket<len(part['buckets'])or active:
   if stop_event.is_set()or time.monotonic()>=deadline:raise TimeoutError('Finite batch interrupted; completed bucket receipts retained')
   while next_bucket<len(part['buckets'])and len(active)<a.workers:
    i=next_bucket;log=(logs/f'bucket-{i:03}-{time.time_ns()}.log').open('wb');proc=subprocess.Popen(command('bucket',['--bucket',str(i)]),stdout=log,stderr=subprocess.STDOUT,start_new_session=True);active[i]=(proc,log);next_bucket+=1
   for i,(proc,log)in list(active.items()):
    code=proc.poll()
    if code is None:continue
    log.close();del active[i]
    if code:raise RuntimeError(f'Bucket {i} failed ({code}); see {log.name}')
    receipt=base/f'bucket-{i:03}-unique.receipt.json';results.append(dict(bucket=i,receipt_sha256=sha(receipt)));print(json.dumps(dict(kind='bucket_complete',bucket=i)),flush=True)
   stop_event.wait(.05)
  digest=hashlib.sha256()
  for i in range(len(part['buckets'])):digest.update((base/f'bucket-{i:03}-unique.receipt.json').read_bytes())
  ordered_hash=digest.hexdigest();report=dict(schema='d2-projective-bucket-batch-v1',pipeline_sha256=a.pipeline_sha256,batch_sha256=sha(Path(__file__).resolve()),
   partition_sha256=sha(manifest),workers=a.workers,joint_local_bytes_reserved=joint,local_free_bytes_at_start=free,
   ordered_bucket_receipts_sha256=ordered_hash,buckets=sorted(results,key=lambda x:x['bucket']),slurm_job_id=os.environ.get('SLURM_JOB_ID'))
  report_path=base/f'bucket-set-{ordered_hash[:16]}.json'
  if report_path.exists():
   old=json.loads(report_path.read_bytes())
   if old['ordered_bucket_receipts_sha256']!=ordered_hash:raise ValueError('Conflicting immutable bucket set')
  else:
   temp=report_path.with_suffix('.building');temp.write_text(json.dumps(report,sort_keys=True,indent=2)+'\n');temp.replace(report_path)
  log=(logs/f'assemble-{time.time_ns()}.log').open('wb');proc=subprocess.Popen(command('assemble',['--expected-bucket-receipts-sha256',ordered_hash]),stdout=log,stderr=subprocess.STDOUT,start_new_session=True);active[-1]=(proc,log)
  while proc.poll()is None:
   if stop_event.wait(.05)or time.monotonic()>=deadline:raise TimeoutError('Assembly interrupted; complete buckets retained')
  log.close();del active[-1]
  if proc.returncode:raise RuntimeError(f'Assembly failed ({proc.returncode}); see {log.name}')
  report['proof_sha256']=sha(campaign/f'q{k:02}-ledger.proof.json');print(json.dumps(report),flush=True)
 finally:
  for proc,log in active.values():stop(proc);log.close()

if __name__=='__main__':main()
