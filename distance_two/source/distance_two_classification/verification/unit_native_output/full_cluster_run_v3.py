"""Finite complete-corpus wrapper;128-record inner tail after frozen refinement."""
import argparse,hashlib,json,os,pathlib,shutil,signal,subprocess,sys,time
H=pathlib.Path(__file__).resolve().parent
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def need(ok,message):
 if not ok:raise ValueError(message)
def main():
 p=argparse.ArgumentParser()
 for name in('manifest','proof','audit','checked','gmp_include','gmp_library','build','output'):p.add_argument('--'+name.replace('_','-'),type=pathlib.Path,required=True)
 for name in('manifest','proof','audit'):p.add_argument('--'+name+'-sha256',required=True)
 p.add_argument('--workers',type=int,default=64);p.add_argument('--shards',type=int,default=1);p.add_argument('--shard',type=int,default=0);p.add_argument('--seconds',type=int,default=3300);p.add_argument('--cxx',default='g++');a=p.parse_args();started=time.monotonic()
 need(os.environ.get('SLURM_JOB_ID')and 0<a.seconds<=3600 and 1<=a.workers<=64,'Allocated finite production invocation required')
 compiler=shutil.which(a.cxx);need(compiler is not None,'Compiler not found');os.environ['LD_LIBRARY_PATH']=str(a.gmp_library.parent)+':'+str(pathlib.Path(compiler).parent.parent/'lib64')+':'+os.environ.get('LD_LIBRARY_PATH','')
 need(sha(a.manifest)==a.manifest_sha256,'Frozen source manifest changed');manifest=json.loads(a.manifest.read_bytes())
 need(all(sha(H/name)==digest for name,digest in manifest['sources'].items()),'Source closure changed')
 need(sha(a.proof)==a.proof_sha256 and sha(a.audit)==a.audit_sha256,'Caller-pinned physical evidence changed')
 proof=json.loads(a.proof.read_bytes());need(proof['n']==30 and proof['k']==11 and proof.get('complete_projective_unit_sector')is True,'This campaign requires the complete length30 physical dimension11 corpus')
 logical=a.proof.parent/proof['logical_records']['file'];a.output.mkdir(parents=True,exist_ok=True);a.build.mkdir(parents=True,exist_ok=True)
 def interrupt(*_):raise InterruptedError('Allocated wrapper interrupted')
 for sig in(signal.SIGTERM,signal.SIGINT):signal.signal(sig,interrupt)
 def run(cmd):
  proc=subprocess.Popen(cmd,start_new_session=True)
  try:
   code=proc.wait(timeout=max(1,a.seconds-(time.monotonic()-started)))
   if code:raise subprocess.CalledProcessError(code,cmd)
  finally:
   for sig in(signal.SIGTERM,signal.SIGKILL):
    try:os.killpg(proc.pid,sig)
    except ProcessLookupError:pass
    try:proc.wait(timeout=.3)
    except subprocess.TimeoutExpired:pass
   proc.wait()
 worker=a.build/'worker';checker=a.build/'audit'
 run([sys.executable,'-B',str(H/'build.py'),'--checked',str(a.checked),'--gmp-include',str(a.gmp_include),'--gmp-library',str(a.gmp_library),'--output',str(worker),'--cxx',a.cxx])
 run([sys.executable,'-B',str(H/'build_audit.py'),'--output',str(checker),'--cxx',a.cxx])
 plan=a.output/'plan.json';replayed=a.output/f'.plan-replay-{os.getpid()}.json';refined=a.output/f'.plan-refined-{os.getpid()}.json';nested=a.output/f'.plan-inner-tail-{os.getpid()}.json'
 try:
  run([sys.executable,'-B',str(H/'distributed_plan.py'),'--input',str(logical),'--proof',str(a.proof),'--proof-sha256',a.proof_sha256,'--audit',str(a.audit),'--audit-sha256',a.audit_sha256,'--chunk','16384','--output',str(replayed)])
  run([sys.executable,'-B',str(H/'refine_plan_v2.py'),'--base',str(replayed),'--base-sha256',sha(replayed),'--input',str(logical),'--head-records','262144','--head-chunk','1024','--tail-records','262144','--tail-chunk','1024','--output',str(refined)])
  run([sys.executable,'-B',str(H/'refine_plan_v2.py'),'--base',str(refined),'--base-sha256',sha(refined),'--input',str(logical),'--head-records','0','--head-chunk','1024','--tail-records','16384','--tail-chunk','128','--output',str(nested)])
  if plan.exists():need(plan.read_bytes()==nested.read_bytes(),'Existing plan differs from independently pinned deterministic reconstruction')
  else:os.link(nested,plan)
 finally:replayed.unlink(missing_ok=True);refined.unlink(missing_ok=True);nested.unlink(missing_ok=True)
 left=int(a.seconds-(time.monotonic()-started));need(left>30,'Insufficient allocated time after preparation')
 command=[sys.executable,'-B',str(H/'run.py'),'--plan',str(plan),'--plan-sha256',sha(plan),'--input',str(logical),'--output',str(a.output/'normalization'),'--worker',str(worker),'--worker-build-sha256',sha(worker.with_suffix('.build.json')),'--audit',str(checker),'--audit-build-sha256',sha(checker.with_suffix('.build.json')),'--workers',str(a.workers),'--shards',str(a.shards),'--shard',str(a.shard),'--memory-mib','3072','--total-memory-mib',str(a.workers*3072+4096),'--native-seconds','900','--seconds',str(left-10)]
 record=dict(schema='d2-unit11-full-cluster-normalization-execution-v3',job_id=os.environ['SLURM_JOB_ID'],source_manifest_sha256=a.manifest_sha256,proof_sha256=a.proof_sha256,audit_sha256=a.audit_sha256,plan_sha256=sha(plan),workers=a.workers,command=command,preparation_seconds=time.monotonic()-started,complete=False,scope='Execution-start receipt only. Completion requires frozen per-range/shard replay receipts. Complete physical-corpus authority is preserved; no classification is published here.')
 path=a.output/f'execution-start-{os.environ["SLURM_JOB_ID"]}-{a.shard:04d}.json';need(not path.exists(),'Immutable execution receipt already exists');path.write_text(json.dumps(record,indent=2)+'\n')
 # The audited controller becomes the Slurm process. Its own signal handlers
 # and finite shared deadline directly own every native process group.
 os.execv(sys.executable,command)
if __name__=='__main__':main()
