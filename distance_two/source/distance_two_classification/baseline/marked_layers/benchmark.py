"""Compare isolated raw enumeration runtimes and exact census records."""
import json,os,subprocess,time,resource,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
base=HERE.parent
env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs',D2_PREFIX_THREADS='1')
summary=[]
for n,q,checks in [(22,10,[4194303]),(24,11,[16777215])]:
 item={'n':n,'q':q,'checks':checks,'runs':{}}
 for tag,worker in [('full',base/'raw-prefix-worker-q13'),('layers',HERE/'raw-worker-layers')]:
  dest=HERE/f'benchmark-n{n}-{tag}.jsonl'
  before=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.monotonic()
  with dest.open('w') as output:
   try:p=subprocess.run([str(worker),str(n),str(q),*map(str,checks)],stdout=output,stderr=subprocess.PIPE,text=True,env=env,timeout=120)
   except subprocess.TimeoutExpired:
    item['runs'][tag]={'timeout':True,'wall_seconds':time.monotonic()-start};continue
  after=resource.getrusage(resource.RUSAGE_CHILDREN)
  records=[json.loads(x) for x in dest.read_text().splitlines()]
  item['runs'][tag]={'timeout':False,'exit_code':p.returncode,'stderr':p.stderr,'wall_seconds':time.monotonic()-start,'CPU_seconds':after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,'candidate_count':sum(x['kind']=='raw_candidate' for x in records),'censuses':[x for x in records if x['kind']=='census'],'binary_sha256':hashlib.sha256(worker.read_bytes()).hexdigest(),'output_sha256':hashlib.sha256(dest.read_bytes()).hexdigest()}
  print(json.dumps({'n':n,'tag':tag,**{k:v for k,v in item['runs'][tag].items() if k!='censuses'}}),flush=True)
 if all(not x.get('timeout') for x in item['runs'].values()):
  item['census_equal']=item['runs']['full']['censuses']==item['runs']['layers']['censuses']
  if not item['census_equal']:raise RuntimeError('Census mismatch')
 summary.append(item)
 (HERE/'benchmark.json').write_text(json.dumps(summary,indent=2)+'\n')
