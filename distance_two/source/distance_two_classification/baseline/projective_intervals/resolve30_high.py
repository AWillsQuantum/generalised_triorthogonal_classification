"""Bounded original-GQ11 resolution of the eight nonalternating n30 candidates."""
import hashlib,json,os,signal,subprocess,sys,threading,time
from pathlib import Path
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(D2/'baseline/projective_nonunit'));from resolve import one
from candidate import process_control
sys.path.insert(0,str(D2/'baseline/indexed_domain'));from domain import Domain
sys.path.insert(0,str(HERE));from prepare30 import INDEX_PIN

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def main():
 source=D2/'analysis/n30-projective-high-intrinsic.json';auditpath=D2/'verification/projective_nonunit/n30-pm-half-physical-audit.json'
 audit=read(auditpath);assert audit['status']=='PASS' and audit['complete_lane']
 raw_root=Path(audit['raw_root']);output=D2/'results/laptop/projective30-high-original';output.mkdir(exist_ok=True,parents=True)
 tensor=D2/'baseline/length30_31/build-local/tensor-worker-length31';assert sha(tensor)==read(tensor.with_suffix('.build.json'))['binary_sha256']
 domain_sha=read(HERE/'domain30/perlmutter.json')['domain_sha256'];checks={c['check_space_id']:c for c in audit['evidence']}
 tasks=[]
 with Domain(D2/'baseline/indexed_domain/validation30',domain_sha,INDEX_PIN) as domain:
  for item in read(source):
   nonalternating=[row for row in item['high'] if not row['alternating']]
   if not nonalternating:continue
   task=item['task'];assert task==domain.lookup(task['index']) and task['k']==11 and all(v['intrinsic_k']==11 for v in nonalternating)
   level=D2/item['raw_path'];assert sha(level)==checks[task['check_space_id']]['levels'][level.name]['raw_sha256']
   raw=[json.loads(line) for line in level.open()][:-1]
   assert len(raw)==item['all_candidates']==len(nonalternating)
   assert all(row['raw']==raw[row['candidate_index']] for row in nonalternating)
   assert all(any((a&b).bit_count()%2 for a in row['logical_rows'] for b in row['logical_rows']) for row in raw)
   tasks.append(task)
 assert len(tasks)==5 and sum(read(source)[i]['all_candidates'] for i in range(len(read(source))) if any(not r['alternating'] for r in read(source)[i]['high']))==8
 process_control.install_handlers();stop=threading.Event();reason=[]
 def timed_out(signum,frame):reason.append('task1800sdeadline');os.kill(os.getpid(),signal.SIGTERM)
 signal.signal(signal.SIGALRM,timed_out)
 def monitor():
  while not stop.wait(.5):
   with process_control.LOCK:pids=[p.pid for p,_ in process_control.ACTIVE.values() if p.poll() is None]
   if not pids:continue
   try:
    rss=subprocess.check_output(['/bin/ps','-o','rss=','-p',','.join(map(str,pids))],text=True,timeout=2)
    if sum(int(v) for v in rss.split())>10*1024*1024:
     reason.append('nativeRSS10GiBlimit');os.kill(os.getpid(),signal.SIGTERM);return
   except (subprocess.CalledProcessError,subprocess.TimeoutExpired,ValueError):continue
 threading.Thread(target=monitor,daemon=True).start();results=[];start=time.monotonic()
 for task in tasks:
  signal.alarm(1800)
  result=one((task,raw_root,output,tensor,dict(domain_sha256=domain_sha),False));results.append(result)
  signal.alarm(0);print(json.dumps(dict(task=task['index'],candidates=result[2],elapsed_seconds=time.monotonic()-start)),flush=True)
 stop.set()
 report=dict(schema='d2-n30-high-original-resolution-v1',status='PASS',source_sha256=sha(Path(__file__)),high_input_sha256=sha(source),physical_audit_sha256=sha(auditpath),domain_sha256=domain_sha,index_manifest_sha256=INDEX_PIN,tensor_sha256=sha(tensor),tensor_build_sha256=sha(tensor.with_suffix('.build.json')),task_count=len(results),candidate_count=sum(c for _,_,c in results),receipts={str(i):[h,c]for i,h,c in results},execution=dict(native_workers=1,rss_limit_gib=10,task_deadline_seconds=1800,elapsed_seconds=time.monotonic()-start),scope='Original immutable pairing-product-graph-v1 canonicalization for all eight nonalternating intrinsic11 candidates. Alternating q11/q12 tasks are not included.')
 path=output/'publication.json';assert not path.exists();path.write_text(json.dumps(report,indent=2)+'\n');print(path,flush=True)
if __name__=='__main__':main()
