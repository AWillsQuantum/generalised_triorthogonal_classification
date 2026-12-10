"""Mass-verified ALL unit-containing selforthogonal block codes, then minweight-four filter."""
import argparse,hashlib,json,os,signal,subprocess,sys,time
from concurrent.futures import ThreadPoolExecutor
from math import factorial,prod
from pathlib import Path
from algebra import rref,rank,complement,minimum_weight,symplectic_quotient
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]
sys.path.insert(0,str(D2/'baseline/staged_production'));import process_control

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def packed(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def publish(p,v):
 data=packed(v)
 if p.exists():assert p.read_bytes()==data;return
 p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+f'.tmp-{os.getpid()}');tmp.write_bytes(data);tmp.replace(p)
def mass(n,k):
 numerator=prod((1<<(n-2-j))-(1<<j)for j in range(k));denominator=prod((1<<k)-(1<<j)for j in range(k));assert numerator%denominator==0;return numerator//denominator

def native(worker,mode,n,k,rows,path,seconds):
 data=''.join(' '.join(map(str,row))+'\n'for row in rows);identity=dict(worker_sha256=sha(worker),mode=mode,n=n,parent_logical_dimension=k,input_sha256=hashlib.sha256(data.encode()).hexdigest())
 if path.exists():
  value=read(path);assert value['inputs']==identity;return value
 start=time.monotonic();proc=process_control.start([str(worker),mode,str(n),str(k),str((1<<n)-1)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,separate_group=True)
 try:
  output,error=proc.communicate(input=data,timeout=seconds)
  if proc.returncode:raise RuntimeError(error[-3000:])
 finally:
  try:os.killpg(proc.pid,signal.SIGKILL)
  except ProcessLookupError:pass
  proc.wait();process_control.finished(proc)
 records=[json.loads(line)for line in output.splitlines()];footer=records.pop()
 assert footer['kind']=='complete' and footer['inputs']==len(rows) and footer['distinct']==len(records) and footer['support_order']==factorial(n)
 assert len({tuple(r['key'])for r in records})==len(records)
 value=dict(inputs=identity,records=records,footer=footer,elapsed_seconds=time.monotonic()-start);publish(path,value);return value

def one(args,n,source):
 unit=(1<<n)-1;initial=[complement(rows,[unit])for rows in source['classes'][str(n)]]
 previous=None;levels=[]
 for t in range(min(args.maximum_t,n//2-1)+1):
  d=n//2-t;k=d-1
  if k==0:
   value=dict(records=[dict(key=['unit',n],logical_rows=[],automorphism_order=factorial(n),orbit_size=1)],footer=dict(support_order=factorial(n)))
  elif t==0:value=native(args.worker,'seed',n,k,initial,args.output/f'n{n:02}-t{t:02}-native.json',args.seconds)
  else:value=native(args.worker,'down',n,k+1,[r['logical_rows']for r in previous],args.output/f'n{n:02}-t{t:02}-native.json',args.seconds)
  records=value['records'];assert sum(r['orbit_size']for r in records)==mass(n,k)
  selected=[]
  for record in records:
   D=rref([unit,*record['logical_rows']]);assert len(D)==d and rank(D+[unit])==d and all((a&b).bit_count()%2==0 for a in D for b in D)
   assert record['automorphism_order']*record['orbit_size']==factorial(n)
   if minimum_weight(D)>=4:selected.append(dict(rows=D,automorphism_order=record['automorphism_order'],labelled_orbit_size=record['orbit_size'],quotient_basis=symplectic_quotient(D,n)))
  entry=dict(n=n,t=t,dimension=d,complete_classes=len(records),complete_labelled_mass=mass(n,k),minimum_weight4_classes=len(selected),minimum_weight4_labelled_mass=sum(c['labelled_orbit_size']for c in selected),codes=selected)
  publish(args.output/f'n{n:02}-t{t:02}.json',entry);levels.append(entry);previous=records
 return n,levels

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);p.add_argument('--maximum-size',type=int,default=22);p.add_argument('--maximum-t',type=int,default=1);p.add_argument('--workers',type=int,default=2);p.add_argument('--seconds',type=int,default=300)
 p.add_argument('--source',type=Path,default=D2/'results/saturated-n30/small-catalogues.json');p.add_argument('--worker',type=Path,default=D2/'baseline/selfdual_descent/build/worker');a=p.parse_args();assert __debug__ and a.maximum_size%2==0 and 4<=a.maximum_size<=22 and 0<=a.maximum_t<=4 and a.workers>0
 a.output=a.output.resolve();a.worker=a.worker.resolve();a.output.mkdir(parents=True,exist_ok=True);assert sha(a.worker)==read(a.worker.with_suffix('.build.json'))['binary_sha256'];source=read(a.source);assert source['schema']=='d2-selfdual-small-catalogues-v1'
 process_control.install_handlers();summary=[]
 with ThreadPoolExecutor(max_workers=a.workers)as pool:
  for n,levels in pool.map(lambda n:one(a,n,source),range(4,a.maximum_size+1,2)):
   summary.extend({key:v for key,v in e.items()if key!='codes'}for e in levels);print(n,[(e['t'],e['complete_classes'],e['minimum_weight4_classes'])for e in levels],flush=True)
 publication=dict(schema='d2-rank2-gluing-block-catalogues-v1',status='PASS',source_catalogue_sha256=sha(a.source),native_sha256=sha(a.worker),native_build_sha256=sha(a.worker.with_suffix('.build.json')),source_sha256={str(path.relative_to(D2)):sha(path)for path in(Path(__file__),HERE/'algebra.py',D2/'baseline/staged_production/process_control.py')},levels=summary,files={p.name:sha(p)for p in sorted(a.output.glob('n*.json'))},scope='All selforthogonal unit-containing parents are retained at every codimension, including weight-two parents. Minimum-weight-four codes are a separate final filter; no gluing census yet.')
 publish(a.output/'publication.json',publication)
if __name__=='__main__':main()
