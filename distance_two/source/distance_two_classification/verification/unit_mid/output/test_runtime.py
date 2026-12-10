"""Isolated hostile runtime and immutable-checkpoint controls for stream_batch."""
import hashlib,json,os,pathlib,shutil,signal,subprocess,sys,time
H=pathlib.Path(__file__).resolve().parent
R=H.parents[2]
P=R/'staging/unit-mid-input-2d91eda77bdcf283'
W=R/'verification/intrinsic_normalization/normalize'
OUT=H/'runtime-validation'
OUT.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def enc(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def call(c,**kw):return subprocess.run(c,capture_output=True,text=True,**kw)
manifest=json.loads((P/'manifest.json').read_bytes())
corpus=OUT/'input';corpus.mkdir(exist_ok=True)
rows=(P/'registry-part00.jsonl').read_bytes().splitlines()[:8]
(corpus/'part.jsonl').write_bytes(b'\n'.join(rows)+b'\n')
m=dict(manifest);m['parts']={'test':dict(file='part.jsonl',kind='registry',records=8,sha256=sha(corpus/'part.jsonl'))}
(corpus/'manifest.json').write_bytes(enc(m));mh=sha(corpus/'manifest.json')
def command(out,worker=W):return [sys.executable,'-B',str(H/'stream_batch.py'),str(corpus),'test',str(out),'--worker',str(worker),'--workers','2','--chunk','2','--expected-manifest-sha256',mh]
checks=[]
good=OUT/'good';x=call(command(good),timeout=30);assert x.returncode==0,x.stderr
receipt=(good/'receipt.json').read_bytes();x=call(command(good),timeout=30);assert x.returncode==0 and (good/'receipt.json').read_bytes()==receipt
checks.append('real normalization and byte-identical resume')
bad=OUT/'bad';shutil.copytree(good,bad,dirs_exist_ok=True)
f=next((bad/'chunks').glob('*.jsonl'));data=json.loads(f.read_text().splitlines()[0]);data['normalization']['words'][0]^=1
lines=f.read_bytes().splitlines();lines[0]=enc(data).rstrip(b'\n');f.write_bytes(b'\n'.join(lines)+b'\n')
r=f.with_suffix('.receipt.json');v=json.loads(r.read_bytes());v['data_sha256']=sha(f);r.write_bytes(enc(v))
x=call(command(bad),timeout=30);assert x.returncode!=0
checks.append('coherently rebound chunk tensor rejected by basis replay')
x=call(command(OUT/'bad-pin')[:-1]+['0'*64],timeout=30);assert x.returncode!=0 and not (OUT/'bad-pin/receipt.json').exists();checks.append('external input manifest pin required')
fake=OUT/'hostile';fake.write_text('#!/usr/bin/env python3\nimport os,signal,time,pathlib\nsignal.signal(signal.SIGTERM,signal.SIG_IGN)\npid=os.fork()\npathlib.Path(os.environ["D2_HOSTILE_PIDS"]+"-"+str(os.getpid())).write_text(str(os.getpid()))\nwhile True:time.sleep(1)\n');fake.chmod(0o700)
fake.with_suffix('.build.json').write_bytes(enc(dict(binary_sha256=sha(fake),code_sha256=sha(H/'normalize.cpp'))))
def alive(pid):
 try:os.kill(pid,0);return True
 except ProcessLookupError:return False
for mode in ('native-deadline','whole-deadline','signal'):
 out=OUT/mode;prefix=str(OUT/(mode+'-pid'));env=dict(os.environ,D2_HOSTILE_PIDS=prefix)
 cmd=command(out,fake)+(['--native-seconds','.35'] if mode=='native-deadline' else ['--seconds','.35'] if mode=='whole-deadline' else ['--seconds','30'])
 p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,text=True)
 if mode=='signal':
  limit=time.monotonic()+5
  while not list(OUT.glob(mode+'-pid-*')):
   assert time.monotonic()<limit;time.sleep(.02)
  p.send_signal(signal.SIGTERM)
 p.communicate(timeout=10);assert p.returncode!=0 and not (out/'receipt.json').exists()
 time.sleep(.3)
 pids=[int(v.read_text()) for v in OUT.glob(mode+'-pid-*')]
 for pid in pids:
  if alive(pid):
   # macOS/Linux may retain adopted zombies briefly; they cannot execute.
   status=call(['ps','-p',str(pid),'-o','stat=']).stdout.strip();assert status.startswith('Z'),(mode,pid,status)
 checks.append(mode+' cleans resistant native descendants and publishes no final receipt')
result=dict(schema='d2-unit-mid-runtime-audit-v1',passed=True,checks=checks,runner_sha256=sha(H/'stream_batch.py'),test_sha256=sha(__file__),real_receipt_sha256=sha(good/'receipt.json'))
(OUT/'audit.json').write_bytes(enc(result));print(json.dumps(result))
