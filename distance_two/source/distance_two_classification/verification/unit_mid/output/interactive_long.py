"""Use one authentic CPU allocation to opportunistically finish pinned part jobs."""
import argparse,concurrent.futures,fcntl,hashlib,json,os,pathlib,signal,subprocess,time
import process_control
H=pathlib.Path(__file__).resolve().parent
def sha(p):
 with pathlib.Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,x):
 t=p.with_name(p.name+'.writing');t.write_text(json.dumps(x,sort_keys=True)+'\n');t.replace(p)
def main():
 p=argparse.ArgumentParser();p.add_argument('source',type=pathlib.Path);p.add_argument('corpus',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);p.add_argument('worker',type=pathlib.Path);p.add_argument('--manifest-sha256',required=True);p.add_argument('--seconds',type=int,default=1100);a=p.parse_args()
 assert os.environ.get('SLURM_JOB_ID') and os.environ.get('SLURM_STEP_ID') and int(os.environ['SLURM_CPUS_PER_TASK'])>=32
 assert sha(a.corpus/'manifest.json')==a.manifest_sha256
 manifest=json.loads((a.corpus/'manifest.json').read_bytes());sm=json.loads((a.source/'manifest.json').read_bytes())
 assert a.source.name=='unit-mid-'+sha(a.source/'manifest.json')[:16]
 for f,h in sm.items():assert sha(a.source/f)==h
 process_control.install_handlers();start=time.monotonic();deadline=start+a.seconds
 run=a.output/('allocation-'+os.environ['SLURM_JOB_ID']);run.mkdir(parents=True,exist_ok=True)
 save(run/'inputs.json',dict(schema='d2-unit-mid-interactive-execution-v1',job_id=os.environ['SLURM_JOB_ID'],host=os.uname().nodename,source_manifest_sha256=sha(a.source/'manifest.json'),input_manifest_sha256=a.manifest_sha256,controller_sha256=sha(__file__),process_control_sha256=sha(H/'process_control.py'),workers=4,native_workers_per_part=3,seconds=a.seconds))
 tags=sorted(manifest['parts'],key=lambda x:({'k12':0,'registry':1,'k11':2,'k10':3}[x.split('-')[0]],x))
 def work(tag):
  folder=a.output/tag;folder.mkdir(parents=True,exist_ok=True)
  with (folder/'lock').open('a') as lock:
   try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   except BlockingIOError:return dict(part=tag,status='busy')
   if (folder/'receipt.json').exists():
    r=json.loads((folder/'receipt.json').read_bytes());i=r['identity'];assert r['complete'] and i['manifest_sha256']==a.manifest_sha256 and i['part']==tag and r['output_sha256']==sha(folder/'answers.jsonl')
    return dict(part=tag,status='already-complete',receipt_sha256=sha(folder/'receipt.json'))
  left=deadline-time.monotonic()-2
  if left<5:return dict(part=tag,status='deadline')
  cmd=[os.environ.get('D2_PYTHON','python3'),'-B',str(a.source/'stream_batch.py'),str(a.corpus),tag,str(folder),'--worker',str(a.worker),'--workers','3','--chunk','256','--seconds',str(min(1000,left)),'--native-seconds','600','--expected-manifest-sha256',a.manifest_sha256]
  with (run/(tag+'.log')).open('w') as log:
   child=process_control.start(cmd,stdout=log,stderr=subprocess.STDOUT,separate_group=True)
   timed_out=False
   try:child.wait(timeout=left+1)
   except subprocess.TimeoutExpired:timed_out=True
   finally:
    if child.poll() is None:
     os.killpg(child.pid,signal.SIGTERM)
     try:child.wait(timeout=1)
     except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait()
    process_control.finished(child)
  if timed_out:return dict(part=tag,status='checkpointed-deadline')
  if child.returncode:
   text=(run/(tag+'.log')).read_text()
   if 'BlockingIOError' in text:return dict(part=tag,status='busy')
   if 'deadline exhausted' in text or 'TimeoutExpired' in text:return dict(part=tag,status='checkpointed-deadline')
   raise RuntimeError(tag+' failed: '+text[-3000:])
  return dict(part=tag,status='complete',receipt_sha256=sha(folder/'receipt.json'))
 records=[]
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  todo=iter(tags);pending={}
  for _ in range(4):
   tag=next(todo,None)
   if tag:pending[pool.submit(work,tag)]=tag
  while pending:
   done,_=concurrent.futures.wait(pending,return_when=concurrent.futures.FIRST_COMPLETED)
   for future in done:
    pending.pop(future);v=future.result();records.append(v);save(run/'progress.json',dict(records=records));print(json.dumps(v),flush=True)
    tag=next(todo,None)
    if tag:pending[pool.submit(work,tag)]=tag
 # Preserve the allocation for already-running secondary scientific steps.
 own=os.environ['SLURM_JOB_ID']+'.'+os.environ['SLURM_STEP_ID']
 while time.monotonic()<start+1170:
  steps=subprocess.check_output(['squeue','--steps','--jobs='+os.environ['SLURM_JOB_ID'],'-h','-o','%i'],text=True).split()
  if not [x for x in steps if x not in (own,os.environ['SLURM_JOB_ID']+'.extern')]:break
  time.sleep(5)
 save(run/'receipt.json',dict(schema='d2-unit-mid-interactive-execution-result-v1',job_id=os.environ['SLURM_JOB_ID'],elapsed_seconds=time.monotonic()-start,records=records,controller_sha256=sha(__file__),scientific_scope='Execution only; immutable per-part receipts remain authority. Busy or deadline statuses do not claim completed normalization.'))
if __name__=='__main__':main()
