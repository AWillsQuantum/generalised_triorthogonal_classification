"""Finite positive-cohort run; complete physical/output claims are forbidden."""
import argparse,hashlib,json,os,pathlib,shutil,signal,subprocess,sys,time
H=pathlib.Path(__file__).resolve().parent
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def need(x,message):
 if not x:raise ValueError(message)
def main():
 p=argparse.ArgumentParser()
 for name in('manifest','plan','proof','checked','gmp_include','gmp_library','build','output'):p.add_argument('--'+name.replace('_','-'),type=pathlib.Path,required=True)
 for name in('manifest','plan','proof'):p.add_argument('--'+name+'-sha256',required=True)
 p.add_argument('--workers',type=int,default=64);p.add_argument('--seconds',type=int,default=3300);p.add_argument('--cxx',default='g++');a=p.parse_args();begun=time.monotonic()
 need(os.environ.get('SLURM_JOB_ID')and 0<a.seconds<=3600 and 1<=a.workers<=64,'Finite allocated invocation required')
 compiler=shutil.which(a.cxx);need(compiler is not None,'Compiler not found');os.environ['LD_LIBRARY_PATH']=str(a.gmp_library.parent)+':'+str(pathlib.Path(compiler).parent.parent/'lib64')+':'+os.environ.get('LD_LIBRARY_PATH','')
 for path,pin in((a.manifest,a.manifest_sha256),(a.plan,a.plan_sha256),(a.proof,a.proof_sha256)):need(sha(path)==pin,'Caller-pinned source/evidence changed')
 manifest=json.loads(a.manifest.read_bytes());need(all(sha(H/n)==digest for n,digest in manifest['sources'].items()),'Source closure changed');plan=json.loads(a.plan.read_bytes());proof=json.loads(a.proof.read_bytes())
 need(plan['schema']=='d2-unit-native-normalization-plan-v1'and plan['complete_physical_domain']is False and(plan['n'],plan['k'])==(30,11)and plan['producer_proof_sha256']==a.proof_sha256 and plan['independent_ancestry_sha256']is None and plan['plan_source_sha256']==sha(H/'plan.py'),'Only frozen explicit positive pilot/cohort plans are admitted')
 need(proof['schema']=='d2-projective-canonical-pilot-v1'and proof['complete_projective_unit_sector']is False and proof['ordered_logical_bytes_independently_compared']is True and proof['records']==plan['records'],'Positive source authority differs')
 need(len(proof['files'])==1,'One ordered physical stream required');name,digest=next(iter(proof['files'].items()));physical=a.proof.parent/name;need(digest==plan['input_sha256']and physical.stat().st_size==44*plan['records'],'Physical stream differs')
 def interrupt(*_):raise InterruptedError('Positive wrapper interrupted')
 for sig in(signal.SIGTERM,signal.SIGINT):signal.signal(sig,interrupt)
 def run(cmd):
  proc=subprocess.Popen(cmd,start_new_session=True)
  try:
   code=proc.wait(timeout=max(1,a.seconds-(time.monotonic()-begun)))
   if code:raise subprocess.CalledProcessError(code,cmd)
  finally:
   for sig in(signal.SIGTERM,signal.SIGKILL):
    try:os.killpg(proc.pid,sig)
    except ProcessLookupError:pass
    try:proc.wait(timeout=.3)
    except subprocess.TimeoutExpired:pass
   proc.wait()
 a.build.mkdir(parents=True,exist_ok=True);a.output.mkdir(parents=True,exist_ok=True);worker=a.build/'worker';checker=a.build/'audit'
 run([sys.executable,'-B',str(H/'build.py'),'--checked',str(a.checked),'--gmp-include',str(a.gmp_include),'--gmp-library',str(a.gmp_library),'--output',str(worker),'--cxx',a.cxx]);run([sys.executable,'-B',str(H/'build_audit.py'),'--output',str(checker),'--cxx',a.cxx])
 left=int(a.seconds-(time.monotonic()-begun));need(left>30,'Insufficient remaining allocation')
 command=[sys.executable,'-B',str(H/'run.py'),'--plan',str(a.plan),'--plan-sha256',a.plan_sha256,'--input',str(physical),'--output',str(a.output/'normalization'),'--worker',str(worker),'--worker-build-sha256',sha(worker.with_suffix('.build.json')),'--audit',str(checker),'--audit-build-sha256',sha(checker.with_suffix('.build.json')),'--workers',str(a.workers),'--memory-mib','3072','--total-memory-mib',str(a.workers*3072+4096),'--native-seconds','900','--seconds',str(left-10)]
 start=dict(schema='d2-unit11-positive-cohort-execution-start-v1',job_id=os.environ['SLURM_JOB_ID'],complete=False,source_manifest_sha256=a.manifest_sha256,plan_sha256=a.plan_sha256,proof_sha256=a.proof_sha256,command=command,scope='Selected positive witnesses only. Every interval requires full independent physical/basis replay. Global ancestry, absence and complete classification are not claimed.')
 target=a.output/f'execution-start-{os.environ["SLURM_JOB_ID"]}.json';need(not target.exists(),'Fresh execution record required');target.write_text(json.dumps(start,indent=2)+'\n');os.execv(sys.executable,command)
if __name__=='__main__':main()
