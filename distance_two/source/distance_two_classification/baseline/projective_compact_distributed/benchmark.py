"""Finite portable-development benchmark on a pinned, completed range cohort."""
import argparse,concurrent.futures,hashlib,json,os,resource,signal,subprocess,sys,threading,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
STOP=threading.Event()
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def packed(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in('plan','campaign','producer','compressed_package','native_worker','parent','parent_audit','output'):p.add_argument('--'+key.replace('_','-'),type=Path,required=True)
 p.add_argument('--plan-sha256',required=True);p.add_argument('--workers',type=int,default=8);p.add_argument('--seconds',type=int,default=900);a=p.parse_args();start=time.monotonic();deadline=start+a.seconds
 if a.seconds<=0 or not 1<=a.workers<=16 or sha(a.plan)!=a.plan_sha256:raise ValueError('Wrong finite benchmark contract')
 plan=json.loads(a.plan.read_bytes());index=a.campaign/'q11-parent-index.json'
 for path,pin in((index,plan['index_sha256']),(a.campaign/'campaign.json',plan['campaign_sha256']),(a.parent_audit,plan['parent_audit_sha256'])):
  if sha(path)!=pin:raise ValueError('Changed benchmark source authority')
 for item in plan['receipts']:
  if sha(a.campaign/'q11-parts-zstd'/item['receipt'])!=item['receipt_sha256']:raise ValueError('Changed completed native receipt')
 for sig in(signal.SIGTERM,signal.SIGINT):signal.signal(sig,lambda *_:STOP.set())
 a.output.mkdir(parents=True,exist_ok=True)
 def call(command,label):
  if STOP.is_set()or time.monotonic()>=deadline:raise TimeoutError('Finite benchmark deadline/stop')
  logfile=a.output/(label+'.log');began=time.monotonic()
  with logfile.open('xb')as log:
   child=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
   try:
    while child.poll()is None:
     if STOP.is_set()or time.monotonic()>=deadline:raise TimeoutError('Finite benchmark deadline/stop')
     time.sleep(.1)
    if child.returncode:raise ValueError('Benchmark child failed: '+str(logfile))
   finally:
    try:os.killpg(child.pid,signal.SIGTERM)
    except ProcessLookupError:pass
    # Leaf workers have their own process groups; let their reviewed handlers
    # reap those children before forcing this controller's direct group.
    if child.poll()is None:time.sleep(2)
    try:os.killpg(child.pid,signal.SIGKILL)
    except ProcessLookupError:pass
    child.wait()
  return dict(command=command,seconds=time.monotonic()-began,log_sha256=sha(logfile))
 build=a.output/'build';worker=build/'stream';audit=build/'audit';verify=HERE.parents[1]/'verification/projective_distributed'
 calls=[call([sys.executable,'-B',str(HERE/'build.py'),'--output',str(worker)],'build-stream'),call([sys.executable,'-B',str(verify/'build.py'),'--output',str(audit)],'build-audit')]
 workerpin=sha(worker.with_suffix('.build.json'));auditpin=sha(audit.with_suffix('.build.json'));published=a.output/'leaves';scratch=a.output/'temporary'
 common=[str(index),str(a.campaign),str(published),'--index-sha256',plan['index_sha256'],'--campaign-sha256',plan['campaign_sha256'],'--compressed-package',str(a.compressed_package),'--producer',str(a.producer),'--producer-manifest-sha256',plan['producer_manifest_sha256'],'--native-worker',str(a.native_worker),'--worker',str(worker),'--build-sha256',workerpin,'--audit-worker',str(audit),'--audit-build-sha256',auditpin,'--scratch',str(scratch),'--maximum-temporary-gib','8']
 def one(pair):
  number,ids=pair;remaining=max(1,int(deadline-time.monotonic()))
  rec=call([sys.executable,'-B',str(HERE/'leaf.py'),*common,'--range-ids',*map(str,ids),'--seconds',str(remaining)],f'leaf-{number:03}')
  name='leaf-'+hashlib.sha256(packed(ids)).hexdigest()[:20];leaf=published/name;receipt=a.output/f'source-{number:03}.json'
  args={'index':index,'campaign':a.campaign,'parent':a.parent,'leaf':leaf,'parent-audit':a.parent_audit,'native-worker':a.native_worker,'audit-worker':audit,'scratch':scratch,'output':receipt}
  command=[sys.executable,'-B',str(verify/'replay_leaf.py')]
  for key,value in args.items():command+=['--'+key,str(value)]
  for key,value in dict(index=plan['index_sha256'],campaign=plan['campaign_sha256'],leaf=sha(leaf/'manifest.json'),**{'parent-audit':plan['parent_audit_sha256'],'audit-build':auditpin}).items():command+=['--'+key+'-sha256',value]
  command+=['--seconds',str(max(1,int(deadline-time.monotonic())))];replay=call(command,f'replay-{number:03}')
  result=dict(range_ids=ids,leaf=rec,source_replay=replay,manifest_sha256=sha(leaf/'manifest.json'),source_audit_sha256=sha(receipt),leaf_directory=name)
  print(json.dumps(dict(finished=number,range_ids=ids,seconds=rec['seconds']+replay['seconds'])),flush=True);return result
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers)as pool:
  try:leaves=list(pool.map(one,enumerate(plan['groups'])))
  except BaseException:STOP.set();raise
 children=[published/x['leaf_directory']/'manifest.json'for x in leaves];authority=a.output/'authority.json';authority.write_bytes(packed(dict(index_sha256=plan['index_sha256'],range_ids=sorted(x for group in plan['groups']for x in group))))
 command=[sys.executable,'-B',str(HERE/'combine.py'),*common,'--children',*map(str,children),'--children-sha256',hashlib.sha256(b''.join(x.read_bytes()for x in children)).hexdigest(),'--authority',str(authority),'--authority-sha256',sha(authority),'--seconds',str(max(1,int(deadline-time.monotonic())))]
 calls.append(call(command,'combine'));usage=resource.getrusage(resource.RUSAGE_CHILDREN)
 result=dict(schema='d2-distributed-reduction-development-benchmark-v1',status='PASS',scope='Fixed completed native range cohort only; portability, original-source replay, exact-set composition and resource benchmark. No full q11 completeness claim.',plan_sha256=a.plan_sha256,calls=calls,leaves=leaves,seconds=time.monotonic()-start,children_user_seconds=usage.ru_utime,children_system_seconds=usage.ru_stime,children_maxrss=usage.ru_maxrss,workers=a.workers,source_sha256=sha(Path(__file__).resolve()))
 (a.output/'benchmark.json').write_bytes(packed(result));print(json.dumps(dict(status='PASS',seconds=result['seconds'],children_user_seconds=usage.ru_utime)),flush=True)
if __name__=='__main__':main()
