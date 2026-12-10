"""Original GQ11 IDs with explicit basis proofs for unresolved rank2 tensors."""
import argparse,concurrent.futures,hashlib,json,os,pathlib,signal,subprocess,sys,time
import process_control
import algebra as independent
H=pathlib.Path(__file__).resolve().parent;D=H.parents[2]
def sha(p):
 with pathlib.Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(pathlib.Path(p).read_bytes())
def encode(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def combine(rows,x):
 out=0
 for i,v in enumerate(rows):
  if x>>i&1:out^=v
 return out
def words(rows):
 bits=[(rows[a]&rows[b]&rows[c]).bit_count()%2 for a,b,c in independent.terms(len(rows))]
 return[sum(x<<j for j,x in enumerate(bits[i:i+64]))for i in range(0,len(bits),64)]
def publish(p,v):
 body=encode(v)
 if p.exists():assert p.read_bytes()==body;return
 tmp=p.with_name(p.name+'.writing-'+str(os.getpid()));tmp.write_bytes(body);tmp.replace(p)
def main():
 p=argparse.ArgumentParser();p.add_argument('packet',type=pathlib.Path);p.add_argument('--packet-sha256',required=True);p.add_argument('output',type=pathlib.Path);p.add_argument('--worker',type=pathlib.Path,required=True);p.add_argument('--worker-sha256',required=True);p.add_argument('--build-sha256',required=True);p.add_argument('--workers',type=int,default=6);p.add_argument('--seconds',type=int,default=300);p.add_argument('--worker-mib',type=int,default=12288);a=p.parse_args();assert __debug__ and 1<=a.workers<=16 and sha(a.packet)==a.packet_sha256 and 1024<=a.worker_mib<=32768
 packet=read(a.packet);assert packet['schema']=='d2-rank2-fallback-target-packet-v1';targets=packet['targets'];assert targets and all(t['q']==11 and t['raw']['intrinsic_k']==11 and t['raw']['n']==30 and t['raw']['r']==2 and 11<=t['raw']['k']<=12 for t in targets)
 assert len({(t['level'],t['index'])for t in targets})==len(targets)
 worker=a.worker.resolve();build=worker.with_suffix('.build.json');assert sha(worker)==read(build)['binary_sha256']==a.worker_sha256 and sha(build)==a.build_sha256;a.output.mkdir(parents=True,exist_ok=True);cache=a.output/'cache';cache.mkdir(exist_ok=True)
 sources={p.name:sha(p)for p in[H/'resolve_fallback_portable.py',H/'process_control.py',H/'algebra.py',H/'resource_runner.py']};identity=dict(binary_sha256=sha(worker),build_sha256=sha(build),sources=sources);env=dict(os.environ);process_control.install_handlers()
 def one(target):
  raw=target['raw'];binding=dict(n=30,r=2,k=raw['k'],q=11,check_rows=raw['check_rows'],logical_rows=raw['logical_rows'],identity=identity);digest=hashlib.sha256(encode(binding)).hexdigest();path=cache/(digest+'.json')
  if path.exists():v=read(path);assert v['inputs']==binding;result=v['result']
  else:
   start=time.monotonic();command=[str(worker),'--witness',str(raw['k']),*map(str,raw['logical_rows'])]
   if sys.platform.startswith('linux'):command=[sys.executable,str(H/'resource_runner.py'),str(a.worker_mib),*command]
   proc=process_control.start(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,separate_group=True,env=env)
   try:
    stdout,stderr=proc.communicate(timeout=a.seconds);assert proc.returncode==0,stderr[-2000:];result=json.loads(stdout)
   finally:
    try:os.killpg(proc.pid,signal.SIGKILL)
    except ProcessLookupError:pass
    proc.wait();process_control.finished(proc)
   execution=dict(direct_original_canonicalization=True,elapsed_seconds=time.monotonic()-start,worker_mib=a.worker_mib)
   v=dict(schema='d2-rank2-original-fallback-anchor-v1',inputs=binding,result=result,execution=execution)
  basis=result['witness']['basis_in_logical_rows'];assert result['intrinsic_k']==11 and result['canonicalization']=='pairing-product-graph-v1'and len(basis)==independent.rank(basis)==11 and all(0<b<1<<raw['k']for b in basis)
  assert words([combine(raw['logical_rows'],x)for x in basis])==result['output_words'];oid='GQ11_'+''.join(f'{x:016x}'for x in result['output_words']);publish(path,v)
  print(json.dumps(dict(level=target['level'],index=target['index'],output_id=oid)),flush=True);return dict(level=target['level'],index=target['index'],output_id=oid,output_words=result['output_words'],basis_in_logical_rows=basis,cache=path.name,cache_sha256=sha(path))
 records=[]
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers)as pool:
  for start in range(0,len(targets),2*a.workers):records.extend(pool.map(one,targets[start:start+2*a.workers]))
 report=dict(schema='d2-rank2-original-fallback-resolution-v1',status='PASS',input_packet_sha256=a.packet_sha256,input_audits=packet['input_audits'],records=records,original_output_classes=len({r['output_id']for r in records}),identity=identity,scope='Exactly the unresolved intrinsic11 records in the externally pinned finite packet, resolved by the unchanged original pairing graph with explicit physical basis replay. No search failure is treated as inequivalence.')
 publish(a.output/('publication-'+a.packet_sha256[:16]+'.json'),report);print(json.dumps(dict(status='PASS',records=len(records),classes=report['original_output_classes'])),flush=True)
if __name__=='__main__':main()
