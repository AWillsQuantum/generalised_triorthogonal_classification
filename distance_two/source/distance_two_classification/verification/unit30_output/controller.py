"""Bounded execution-only scheduler for immutable unit30 normalization parts."""
import argparse,concurrent.futures,hashlib,json,os,pathlib,signal,sys,time
import process_control
H=pathlib.Path(__file__).resolve().parent
def sha(p):
 with pathlib.Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(path,value):
 data=(json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode();tmp=path.with_name(path.name+'.writing');tmp.write_bytes(data);tmp.replace(path)
def main():
 p=argparse.ArgumentParser();p.add_argument('source',type=pathlib.Path);p.add_argument('input',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);p.add_argument('worker',type=pathlib.Path);p.add_argument('--manifest-sha256',required=True);p.add_argument('--workers',type=int,default=8);p.add_argument('--seconds',type=int,default=1100);a=p.parse_args()
 assert os.environ.get('SLURM_JOB_ID') and os.environ.get('SLURM_STEP_ID') and 1<=a.workers<=8 and int(os.environ['SLURM_CPUS_PER_TASK'])>=2*a.workers
 assert sha(a.input/'manifest.json')==a.manifest_sha256;manifest=json.loads((a.input/'manifest.json').read_bytes());assert a.source.name=='unit30-normalization-'+sha(a.source/'manifest.json')[:16]
 for name,digest in json.loads((a.source/'manifest.json').read_bytes()).items():assert sha(a.source/name)==digest
 process_control.install_handlers();begun=time.monotonic();deadline=begun+a.seconds;run=a.output/('step-'+os.environ['SLURM_JOB_ID']+'-'+os.environ['SLURM_STEP_ID']);run.mkdir(parents=True,exist_ok=False)
 identity=dict(job_id=os.environ['SLURM_JOB_ID'],step_id=os.environ['SLURM_STEP_ID'],source_manifest_sha256=sha(a.source/'manifest.json'),input_manifest_sha256=a.manifest_sha256,controller_sha256=sha(__file__),workers=a.workers,native_workers_per_part=1,seconds=a.seconds)
 save(run/'inputs.json',identity)
 def work(tag):
  left=deadline-time.monotonic()-2
  if left<=2:return dict(part=tag,status='deadline')
  cmd=[sys.executable,'-B',str(a.source/'stream_batch.py'),str(a.input),tag,str(a.output/tag),'--worker',str(a.worker),'--workers','1','--chunk','64','--seconds',str(left),'--native-seconds','300','--expected-manifest-sha256',a.manifest_sha256]
  with (run/(tag+'.log')).open('w')as log:
   child=process_control.start(cmd,stdout=log,stderr=log,separate_group=True)
   try:child.wait(timeout=left+1)
   except TimeoutError:pass
   except __import__('subprocess').TimeoutExpired:pass
   finally:
    if child.poll()is None:
     os.killpg(child.pid,signal.SIGTERM)
     try:child.wait(timeout=2)
     except __import__('subprocess').TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait()
    process_control.finished(child)
  receipt=a.output/tag/'receipt.json'
  return dict(part=tag,status='complete'if receipt.exists()else'checkpointed',returncode=child.returncode,receipt_sha256=sha(receipt)if receipt.exists()else None)
 tags=sorted(manifest['parts'],key=lambda tag:(not tag.startswith('registry'),tag));records=[]
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers)as pool:
  for answer in pool.map(work,tags):records.append(answer);save(run/'progress.json',records);print(json.dumps(answer),flush=True)
 save(run/'receipt.json',dict(schema='d2-unit30-normalization-execution-v1',identity=identity,records=records,elapsed_seconds=time.monotonic()-begun,complete=all(r['status']=='complete'for r in records),scope='Execution only. Per-part scientifically verified immutable receipts remain authoritative.'))
if __name__=='__main__':main()
