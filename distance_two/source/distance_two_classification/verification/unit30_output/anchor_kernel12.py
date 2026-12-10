"""Bounded separate exact graph anchors only for unresolved finite descriptor ties."""
import argparse,hashlib,json,os,pathlib,signal,subprocess,tempfile,time
import collect,algebra
H=pathlib.Path(__file__).resolve().parent;sha=collect.sha;read=collect.read;encode=collect.encode
p=argparse.ArgumentParser();p.add_argument('equivalence',type=pathlib.Path);p.add_argument('cache',type=pathlib.Path);p.add_argument('--seconds',type=int,default=180);p.add_argument('--memory-gib',type=int,default=8);a=p.parse_args();assert 1<=a.seconds<=600 and 1<=a.memory_gib<=12
r=read(a.equivalence);native=H/'kernel_graph12';build=read(native.with_suffix('.build.json'));assert sha(native)==build['binary_sha256'] and sha(H/'kernel_graph12.cpp')==build['source_sha256'] and sha(H/'kernel_colors.hpp')==build['header_sha256'];a.cache.mkdir(parents=True,exist_ok=True)
inputs={}
for group in r['groups']:
 if not any(not m['found']for m in group['members']):continue
 for row in [group['reference']]+[m['record']for m in group['members']if not m['found']]:inputs[tuple(row['words'])]=row
for words,record in inputs.items():
 identity=dict(q=12,words=list(words),native_sha256=sha(native),build_sha256=sha(native.with_suffix('.build.json')));key=hashlib.sha256(encode(identity)).hexdigest();out=a.cache/(key+'.json')
 if out.exists():result=read(out);assert result['identity']==identity;print(json.dumps(dict(index=record.get('index'),reused=True)),flush=True);continue
 start=time.monotonic();peak=0
 with tempfile.TemporaryFile()as stdout,tempfile.TemporaryFile()as stderr:
  process=subprocess.Popen([str(native.resolve())],stdin=subprocess.PIPE,stdout=stdout,stderr=stderr,start_new_session=True)
  try:
   process.stdin.write((' '.join(map(str,[12,*words]))+'\n').encode());process.stdin.close()
   while process.poll()is None:
    if time.monotonic()-start>a.seconds:raise TimeoutError('Finite graph anchor deadline')
    rss=subprocess.run(['ps','-o','rss=','-p',str(process.pid)],capture_output=True,text=True).stdout.strip();peak=max(peak,int(rss or 0))
    if peak>a.memory_gib*(1<<20):raise MemoryError('Finite graph anchor memory bound')
    time.sleep(.2)
   stdout.seek(0);stderr.seek(0);answer=json.loads(stdout.read());assert process.returncode==0,stderr.read().decode(errors='replace')
  finally:
   if process.poll()is None:
    os.killpg(process.pid,signal.SIGKILL);process.wait()
 assert len(answer['basis'])==collect.rank(answer['basis'])==12 and algebra.image(12,list(words),answer['basis'])==answer['words']
 result=dict(schema='d2-q12-residual-kernel-graph-anchor-v1',identity=identity,answer=answer,seconds=time.monotonic()-start,peak_rss_kib=peak,driver_sha256=sha(pathlib.Path(__file__)));out.write_bytes(encode(result));print(json.dumps(dict(index=record.get('index'),seconds=result['seconds'],peak_rss_kib=peak,path=str(out))),flush=True)
