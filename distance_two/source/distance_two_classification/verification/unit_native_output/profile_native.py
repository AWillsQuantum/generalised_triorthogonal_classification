"""Finite measured allocated-node controls for the frozen native worker."""
import argparse,hashlib,json,os,pathlib,signal,subprocess,time
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser()
 for n in('worker','audit','input','output'):p.add_argument('--'+n,type=pathlib.Path,required=True)
 p.add_argument('--worker-build-sha256',required=True);p.add_argument('--audit-build-sha256',required=True)
 a=p.parse_args();assert os.environ.get('SLURM_JOB_ID')and not a.output.exists()
 for label in('worker','audit'):
  path=getattr(a,label);receipt=path.with_suffix('.build.json');assert sha(receipt)==getattr(a,label+'_build_sha256');assert json.loads(receipt.read_bytes())['binary_sha256']==sha(path)
 a.output.mkdir(parents=True)
 step=dict(job_id=os.environ['SLURM_JOB_ID'],step_id=os.environ.get('SLURM_STEP_ID'),affinity=sorted(os.sched_getaffinity(0)),worker_build_sha256=a.worker_build_sha256,audit_build_sha256=a.audit_build_sha256,source_sha256=sha(pathlib.Path(__file__).resolve()),scope='Positive timing controls on an allocated node. Other assigned workers may contend for CPU, so CPU and wall times are both retained.')
 (a.output/'step.json').write_text(json.dumps(step,indent=2)+'\n');print(json.dumps(step),flush=True)
 def invoke(command,seconds):
  proc=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
  try:
   stdout,stderr=proc.communicate(timeout=seconds)
   if proc.returncode:raise RuntimeError(stderr)
   return stdout,stderr
  finally:
   for sig in(signal.SIGTERM,signal.SIGKILL):
    try:os.killpg(proc.pid,sig)
    except ProcessLookupError:pass
    if sig==signal.SIGTERM:time.sleep(.2)
   proc.wait()
 cases=[]
 for label,first,count in [('head128',0,128),('middle1024',11700000,1024),('tail64',23390944,64)]:
  start=time.monotonic();fixed=a.output/(label+'.fixed');resources=a.output/(label+'.resources.txt')
  out,err=invoke(['/usr/bin/time','-v','-o',str(resources),str(a.worker),'30','11',str(first),str(count),str(a.input),str(fixed)],90)
  summary=json.loads(out);audit=json.loads(invoke([str(a.audit),str(a.input),str(fixed)],20)[0]);assert audit['status']=='PASS'
  report=dict(label=label,first=first,count=count,summary=summary,audit=audit,seconds=time.monotonic()-start,fixed_sha256=sha(fixed),resources_sha256=sha(resources))
  (a.output/(label+'.json')).write_text(json.dumps(report,indent=2)+'\n');cases.append(report);print(json.dumps(report),flush=True)
 result=dict(schema='d2-unit11-allocated-native-profile-v1',status='PASS',step=step,cases=cases)
 (a.output/'profile.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
