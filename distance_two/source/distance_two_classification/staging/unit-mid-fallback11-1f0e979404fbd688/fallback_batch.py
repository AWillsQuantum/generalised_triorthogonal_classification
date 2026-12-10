"""Finite checkpointed legacy calls for exactly the unresolved intrinsic11 records."""
import concurrent.futures,hashlib,json,os,pathlib,signal,subprocess,sys,time
import process_control
H=pathlib.Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def save(p,v):
 data=(json.dumps(v,sort_keys=True)+'\n').encode()
 if p.exists():assert p.read_bytes()==data;return
 t=p.with_name(p.name+'.writing');t.write_bytes(data);t.replace(p)
def rank(xs):
 piv={}
 for x in xs:
  while x:
   b=x.bit_length()-1
   if b not in piv:piv[b]=x;break
   x^=piv[b]
 return len(piv)
def replay(rows,basis):
 assert len(rows)==len(basis)==11 and rank(basis)==11 and all(0<b<2048 for b in basis)
 vs=[]
 for bits in basis:
  v=0
  for i,row in enumerate(rows):
   if bits>>i&1:v^=row
  vs.append(v)
 out=[]
 for k,c in enumerate(vs):
  out.append(c.bit_count()%2);out.extend((a&c).bit_count()%2 for a in vs[:k]);out.extend((vs[i]&vs[j]&c).bit_count()%2 for i in range(k) for j in range(i+1,k))
 return [sum(b<<j for j,b in enumerate(out[s:s+64])) for s in range(0,len(out),64)]
def main():
 inputs,binary,output=map(pathlib.Path,sys.argv[1:]);assert os.environ.get('SLURM_JOB_ID') and os.environ.get('SLURM_STEP_ID');output.mkdir(parents=True,exist_ok=True)
 process_control.install_handlers();data=json.loads(inputs.read_bytes());build=json.loads(binary.with_suffix('.build.json').read_bytes());assert build['binary_sha256']==sha(binary)
 identity=dict(input_sha256=sha(inputs),binary_sha256=sha(binary),build_sha256=sha(binary.with_suffix('.build.json')),driver_sha256=sha(__file__),cleanup_sha256=sha(H/'process_control.py'))
 save(output/'inputs.json',identity);deadline=time.monotonic()+1000
 def run(record):
  index=record['index'];raw=record['raw'];target=output/f'{index}.json'
  assert raw['k']==raw['intrinsic_k']==11 and raw['n']==28 and raw['r']==1
  if target.exists():
   old=json.loads(target.read_bytes());assert old['identity']==identity and old['raw']==raw and old['index']==index and old['result']['output_words']==replay(raw['logical_rows'],old['result']['witness']['basis_in_logical_rows'])
   return dict(index=index,status='already-complete',sha256=sha(target))
  left=deadline-time.monotonic()-2
  if left<=1:return dict(index=index,status='deadline')
  resource=output/f'{index}.resource-{os.environ["SLURM_JOB_ID"]}.txt'
  cmd=['/usr/bin/time','-v','-o',str(resource),str(binary),'--witness','11',*map(str,raw['logical_rows'])]
  begun=time.monotonic();p=process_control.start(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,separate_group=True)
  try:
   out,err=p.communicate(timeout=min(300,left))
   if p.returncode:raise RuntimeError(err)
  except subprocess.TimeoutExpired:return dict(index=index,status='timeout')
  finally:
   try:os.killpg(p.pid,signal.SIGTERM)
   except ProcessLookupError:pass
   try:p.wait(timeout=.5)
   except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
   process_control.finished(p)
  result=json.loads(out);assert result['intrinsic_k']==11 and result['canonicalization']=='pairing-product-graph-v1' and result['output_words']==replay(raw['logical_rows'],result['witness']['basis_in_logical_rows'])
  save(target,dict(identity=identity,index=index,raw=raw,result=result))
  save(output/f'{index}.execution.json',dict(job=os.environ['SLURM_JOB_ID'],step=os.environ['SLURM_STEP_ID'],seconds=time.monotonic()-begun,result_sha256=sha(target),resource_sha256=sha(resource)))
  answer=dict(index=index,status='complete',sha256=sha(target));print(json.dumps(answer),flush=True);return answer
 with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:results=list(pool.map(run,data['records']))
 save(output/('execution-'+os.environ['SLURM_JOB_ID']+'.json'),dict(identity=identity,results=results,complete=all(v['status']in('complete','already-complete') for v in results)))
if __name__=='__main__':main()
