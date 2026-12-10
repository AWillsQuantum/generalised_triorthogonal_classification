"""Restore opaque canonical bytes and extract raw44; no classification admission."""
import argparse,fcntl,hashlib,json,os,pathlib,signal,subprocess,sys,tempfile,time
CODEC_MANIFEST='005e563742d4e70cfaa8fc0aafc038f62767eeccb0029627fd90864571401c1b'
def sha(path):
 with path.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def need(ok,message):
 if not ok:raise ValueError(message)
def main():
 p=argparse.ArgumentParser()
 for name in('codec','transport','library','output'):p.add_argument('--'+name,type=pathlib.Path,required=True)
 for name in('manifest','canonical','logical'):p.add_argument('--'+name+'-sha256',required=True)
 p.add_argument('--records',type=int,required=True);p.add_argument('--seconds',type=int,default=900);p.add_argument('--cxx',default='g++');a=p.parse_args();need(0<a.seconds<=3600 and a.records>0,'Wrong finite restoration scope');start=time.monotonic();deadline=start+a.seconds;a.output.mkdir(parents=True,exist_ok=True);lock=(a.output/'restore.lock').open('a')
 def stop(*_):raise InterruptedError('Restore interrupted')
 for sig in(signal.SIGTERM,signal.SIGINT):signal.signal(sig,stop)
 def left():
  value=deadline-time.monotonic();need(value>0,'Restore deadline');return value
 while True:
  left()
  try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);break
  except BlockingIOError:time.sleep(min(.2,left()))
 def run(command):
  proc=subprocess.Popen(command,start_new_session=True)
  try:
   code=proc.wait(timeout=left());need(code==0,'Frozen codec failed')
  finally:
   for sig in(signal.SIGTERM,signal.SIGKILL):
    try:os.killpg(proc.pid,sig)
    except ProcessLookupError:pass
    try:proc.wait(timeout=.3)
    except subprocess.TimeoutExpired:pass
   proc.wait()
 need(sha(a.codec/'production-source-manifest.json')==CODEC_MANIFEST,'Wrong reviewed codec release');release=json.loads((a.codec/'production-source-manifest.json').read_bytes())
 for name,pin in release['sources'].items():need(sha(a.codec/name)==pin,'Changed codec source')
 manifest=a.transport/'manifest.json';need(sha(manifest)==a.manifest_sha256,'Wrong sealed transport');m=json.loads(manifest.read_bytes());need(m['schema']=='d2-canonical72-complete-transport-manifest-v1'and m['status']=='PASS'and m['complete']is True and m['source_sha256']==a.canonical_sha256 and m['records']==a.records and m['source_bytes']==72*a.records,'Wrong ordered canonical byte domain')
 run([sys.executable,'-B',str(a.codec/'build.py'),str(a.library),'--cxx',a.cxx]);canonical=a.output/'canonical.bin'
 run([sys.executable,'-B',str(a.codec/'codec.py'),'restore',str(a.transport),str(canonical),'--manifest-sha256',a.manifest_sha256,'--library',str(a.library)])
 need(canonical.stat().st_size==72*a.records and sha(canonical)==a.canonical_sha256,'Restored canonical bytes differ');logical=a.output/'q11-logical-u32be.bin'
 if logical.exists():need(logical.stat().st_size==44*a.records and sha(logical)==a.logical_sha256,'Existing raw44 differs')
 else:
  temporary=None
  try:
   with tempfile.NamedTemporaryFile(prefix='.raw44-',dir=a.output,delete=False)as out:
    temporary=pathlib.Path(out.name);digest=hashlib.sha256();count=0
    with canonical.open('rb',buffering=8<<20)as source:
     while body:=source.read(72*65536):
      left();need(len(body)%72==0,'Truncated canonical record');piece=b''.join(body[i+12:i+56]for i in range(0,len(body),72));count+=len(body)//72;digest.update(piece);out.write(piece)
    out.flush();os.fsync(out.fileno())
   need(count==a.records and temporary.stat().st_size==44*a.records and digest.hexdigest()==a.logical_sha256,'Raw44 extraction does not equal independently pinned bytes');os.link(temporary,logical)
  finally:
   if temporary is not None:temporary.unlink(missing_ok=True)
 left();authority=dict(transport_manifest_sha256=a.manifest_sha256,canonical_sha256=a.canonical_sha256,logical_sha256=a.logical_sha256,records=a.records,codec_manifest_sha256=CODEC_MANIFEST,extractor_sha256=sha(pathlib.Path(__file__)))
 receipt=a.output/'restoration-v2.json';result=dict(schema='d2-unit11-exact-byte-restoration-v1',status='PASS',authority=authority,canonical_bytes=72*a.records,logical_bytes=44*a.records,logical_file=logical.name,classification_complete=False,scope='Exact byte transport and fixed record projection only. The original final complete physical proof and independent audit must separately authenticate these raw44 bytes before full normalization.',seconds=time.monotonic()-start)
 if receipt.exists():need(json.loads(receipt.read_bytes())['authority']==authority,'Existing restoration authority differs')
 else:
  temp=receipt.with_suffix('.writing');temp.write_text(json.dumps(result,indent=2)+'\n');os.link(temp,receipt);temp.unlink()
 print(json.dumps(result),flush=True)
if __name__=='__main__':main()
