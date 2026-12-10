"""Memory-bounded direct original GQ11 anchors with explicit physical basis replay."""
import argparse,hashlib,json,os,signal,subprocess,sys,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));import process_control

def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def packed(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def publish(p,v):
 data=packed(v)
 if p.exists():assert p.read_bytes()==data;return
 p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+f'.tmp-{os.getpid()}');tmp.write_bytes(data);tmp.replace(p)
def rank(rows):
 piv={}
 for x in rows:
  while x:
   b=x.bit_length()-1
   if b not in piv:piv[b]=x;break
   x^=piv[b]
 return len(piv)
def combine(rows,v):
 x=0
 for i,r in enumerate(rows):
  if v>>i&1:x^=r
 return x
def coefficients(rows):
 bits=[]
 for i,r in enumerate(rows):
  bits.append(r.bit_count()%2)
  for j in range(i):bits.append((r&rows[j]).bit_count()%2)
  for j in range(i):
   for k in range(j+1,i):bits.append((r&rows[j]&rows[k]).bit_count()%2)
 return[sum(v<<j for j,v in enumerate(bits[a:a+64]))for a in range(0,len(bits),64)]
def one(a,target,identity):
 path=a.output/f'anchor-{target["index"]:04}.json';key=dict(identity=identity,target=target)
 if path.exists():
  value=read(path);assert value['identity']==identity and value['target']==target
 else:
  raw=target['raw'];assert raw['n']==30 and raw['r']==2 and raw['k']==raw['intrinsic_k']==11
  command=[str(a.worker),'--witness','11',*map(str,raw['logical_rows'])]
  if sys.platform.startswith('linux'):command=[sys.executable,str(HERE/'resource_runner.py'),str(a.worker_mib),*command]
  started=time.monotonic();proc=process_control.start(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,separate_group=True)
  try:
   stdout,stderr=proc.communicate(timeout=a.seconds)
   if proc.returncode:raise RuntimeError(stderr[-2000:])
   result=json.loads(stdout)
  finally:
   try:os.killpg(proc.pid,signal.SIGKILL)
   except ProcessLookupError:pass
   proc.wait();process_control.finished(proc)
  value=dict(schema='d2-original-rank2-q11-anchor-v1',**key,result=result,elapsed_seconds=time.monotonic()-started)
 result=value['result'];raw=target['raw'];basis=result['witness']['basis_in_logical_rows']
 assert result['intrinsic_k']==11 and result['canonicalization']=='pairing-product-graph-v1' and len(basis)==rank(basis)==11 and all(0<b<2**11 for b in basis)
 assert coefficients([combine(raw['logical_rows'],b)for b in basis])==result['output_words']
 value['output_id']='GQ11_'+''.join(f'{v:016x}'for v in result['output_words']);publish(path,value);print(target['index'],value['elapsed_seconds'],flush=True);return target['index'],sha(path)
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in('targets','worker','output'):p.add_argument(name,type=Path)
 p.add_argument('--workers',type=int,default=1);p.add_argument('--first',type=int,default=0);p.add_argument('--last',type=int,default=11);p.add_argument('--seconds',type=int,default=300);p.add_argument('--worker-mib',type=int,default=12288);a=p.parse_args();assert __debug__ and a.workers>0;a.worker=a.worker.resolve();a.output.mkdir(parents=True,exist_ok=True)
 doc=read(a.targets);assert doc['status']=='PASS' and len(doc['targets'])==11;assert 0<=a.first<a.last<=11
 assert read(a.worker.with_suffix('.build.json'))['binary_sha256']==sha(a.worker)
 identity=dict(targets_sha256=sha(a.targets),binary_sha256=sha(a.worker),build_sha256=sha(a.worker.with_suffix('.build.json')),source_sha256={name:sha(HERE/name)for name in('fallback11.py','process_control.py','resource_runner.py')})
 process_control.install_handlers();results=[]
 with ThreadPoolExecutor(max_workers=a.workers)as pool:
  for start in range(a.first,a.last,2*a.workers):results.extend(pool.map(lambda t:one(a,t,identity),doc['targets'][start:min(start+2*a.workers,a.last)]))
 publish(a.output/'publication.json',dict(schema='d2-original-rank2-q11-anchors-v1',status='PASS',identity=identity,first=a.first,last=a.last,receipts={str(i):d for i,d in results},scope='Direct original pairing-graph IDs and explicitly replayed physical bases for exactly this finite target interval. No protocol census or width result is asserted.'))
if __name__=='__main__':main()
