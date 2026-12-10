"""Finite per-target legacy q13 canonicalization with atomic result and basis proof."""
import argparse,concurrent.futures,fcntl,hashlib,json,os,signal,subprocess,time
from pathlib import Path
import process_control
H=Path(__file__).resolve().parent

def sha(p):
 with Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(path,v):
 data=(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
 if path.exists():assert path.read_bytes()==data;return
 tmp=path.with_name(path.name+'.writing-'+str(os.getpid()));tmp.write_bytes(data);tmp.replace(path)
def replay(rows,basis):
 assert len(rows)==len(basis)==13 and all(0<b<8192 for b in basis);pivots={}
 for x in basis:
  while x:
   bit=x.bit_length()-1
   if bit not in pivots:pivots[bit]=x;break
   x^=pivots[bit]
 assert len(pivots)==13
 values=[]
 for bits in basis:
  word=0
  for j,row in enumerate(rows):
   if bits>>j&1:word^=row
  values.append(word)
 bits=[]
 for c,row in enumerate(values):
  bits.append(row.bit_count()%2);bits.extend((x&row).bit_count()%2 for x in values[:c]);bits.extend((values[a]&values[b]&row).bit_count()%2 for a in range(c)for b in range(a+1,c))
 return [sum(x<<j for j,x in enumerate(bits[first:first+64]))for first in range(0,len(bits),64)]
def main():
 p=argparse.ArgumentParser();p.add_argument('input',type=Path);p.add_argument('binary',type=Path);p.add_argument('output',type=Path);p.add_argument('--expected-input-sha256',required=True);p.add_argument('--workers',type=int,default=8);p.add_argument('--seconds',type=int,default=3500);p.add_argument('--native-seconds',type=int,default=1200);a=p.parse_args()
 assert __debug__ and 1<=a.workers<=8 and sha(a.input)==a.expected_input_sha256 and os.environ.get('SLURM_STEP_ID');process_control.install_handlers();data=json.loads(a.input.read_bytes());build=json.loads(a.binary.with_suffix('.build.json').read_bytes());assert build['binary_sha256']==sha(a.binary)
 identity=dict(input_sha256=sha(a.input),binary_sha256=sha(a.binary),build_sha256=sha(a.binary.with_suffix('.build.json')),driver_sha256=sha(__file__),cleanup_sha256=sha(H/'process_control.py'));a.output.mkdir(parents=True,exist_ok=True);save(a.output/'inputs.json',identity);deadline=time.monotonic()+a.seconds
 def run(record):
  index=record['index'];raw=record['raw'];assert raw['n']==30 and raw['r']==1 and raw['k']==raw['intrinsic_k']==13 and raw['check_rows']==[(1<<30)-1]
  target=a.output/f'{index}.json'
  with (a.output/f'{index}.lock').open('a')as lock:
   try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   except BlockingIOError:return dict(index=index,status='busy')
   if target.exists():
    old=json.loads(target.read_bytes());assert old['identity']==identity and old['index']==index and old['raw']==raw and old['result']['output_words']==replay(raw['logical_rows'],old['result']['witness']['basis_in_logical_rows']);return dict(index=index,status='already-complete')
   left=deadline-time.monotonic()-2
   if left<=1:return dict(index=index,status='deadline')
   resource=a.output/f'{index}.resource-{os.environ["SLURM_JOB_ID"]}-{os.environ["SLURM_STEP_ID"]}.txt';cmd=['/usr/bin/time','-v','-o',str(resource),str(a.binary),'--witness','13',*map(str,raw['logical_rows'])];begun=time.monotonic();child=process_control.start(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,separate_group=True)
   try:
    stdout,stderr=child.communicate(timeout=min(left,a.native_seconds))
    if child.returncode:raise RuntimeError(stderr)
   except subprocess.TimeoutExpired:return dict(index=index,status='timeout')
   finally:
    try:os.killpg(child.pid,signal.SIGTERM)
    except ProcessLookupError:pass
    try:child.wait(timeout=.5)
    except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait()
    process_control.finished(child)
   result=json.loads(stdout);assert result['intrinsic_k']==13 and result['canonicalization']=='line-product-graph-v2' and result['output_words']==replay(raw['logical_rows'],result['witness']['basis_in_logical_rows']);save(target,dict(identity=identity,index=index,raw=raw,result=result));save(a.output/f'{index}.execution.json',dict(job=os.environ['SLURM_JOB_ID'],step=os.environ['SLURM_STEP_ID'],seconds=time.monotonic()-begun,result_sha256=sha(target),resource_sha256=sha(resource)));answer=dict(index=index,status='complete',sha256=sha(target));print(json.dumps(answer),flush=True);return answer
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers)as pool:results=list(pool.map(run,data['records']))
 save(a.output/('execution-'+os.environ['SLURM_JOB_ID']+'-'+os.environ['SLURM_STEP_ID']+'.json'),dict(identity=identity,records=results,complete=all(v['status']in('complete','already-complete')for v in results)))
if __name__=='__main__':main()
