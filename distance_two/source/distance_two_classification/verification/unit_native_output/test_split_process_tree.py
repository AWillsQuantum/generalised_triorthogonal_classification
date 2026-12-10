"""Hostile runtime-only wrapper controls; native scientific sources are unchanged."""
import hashlib,importlib.util,json,os,shutil,signal,subprocess,sys,time
from pathlib import Path
H=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('s',H/'split_interval.py');s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
O=H/'split-process-controls-v1';O.mkdir(exist_ok=False)
source=O/'source';source.mkdir()
for name in s.RUN_SOURCES:shutil.copyfile(H/name,source/name)
prefix='''import os,signal,time
r,w=os.pipe()
pid=os.fork()
if pid==0:
 os.close(r)
 signal.signal(signal.SIGTERM,signal.SIG_IGN)
 fd=os.open(os.environ['D2_SPLIT_CONTROL_PIDS'],os.O_CREAT|os.O_WRONLY|os.O_APPEND,0o600)
 os.write(fd,(str(os.getpid())+'\\n').encode());os.close(fd)
 null=os.open(os.devnull,os.O_RDWR)
 for target in (0,1,2):os.dup2(null,target)
 os.write(w,b'1');os.close(w)
 time.sleep(120);os._exit(0)
os.close(w);assert os.read(r,1)==b'1';os.close(r)
'''
(source/'resource_exec.py').write_text(prefix+(H/'resource_exec.py').read_text())
base=H/'split-controls-v1';identity=s.read(base/'reference/identity.json')
identity['sources']={name:s.sha(source/name)for name in s.RUN_SOURCES}
def write(p,v):p.write_bytes(s.packed(v))
def command(c):return[sys.executable,'-B',str(H/'split_interval.py'),'--source',str(source),'--plan',str(base/'plan.json'),'--plan-sha256',s.sha(base/'plan.json'),'--input',str(H/'validation-v1/real30.bin'),'--campaign',str(c),'--identity-sha256',s.sha(c/'identity.json'),'--worker',str(H/'build-v2/worker'),'--audit',str(H/'build-v2/audit'),'--recovery',str(c/'split-evidence'),'--range-id','1','--block','64','--workers','2','--seconds','80','--native-seconds','60','--memory-mib','3072','--total-memory-mib','8192','--local-no-address-cap']
def alive(pid):
 p=subprocess.run(['ps','-p',str(pid),'-o','stat='],capture_output=True,text=True)
 return bool(p.stdout.strip())and not p.stdout.strip().startswith('Z')
checks={}
for mode in ('success','native_timeout','parent_sigterm'):
 c=O/mode;(c/'chunks').mkdir(parents=True);write(c/'identity.json',identity);pidfile=c/'pids.txt'
 env=dict(os.environ,D2_SPLIT_CONTROL_PIDS=str(pidfile));cmd=command(c)
 if mode=='native_timeout':cmd[cmd.index('--native-seconds')+1]='0.1'
 proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True,env=env)
 if mode=='parent_sigterm':
  deadline=time.monotonic()+20
  while not pidfile.exists()and proc.poll()is None and time.monotonic()<deadline:time.sleep(.01)
  assert proc.poll()is None;proc.send_signal(signal.SIGTERM)
 out,err=proc.communicate(timeout=90)
 assert (proc.returncode==0)==(mode=='success'),err
 assert pidfile.exists();pids=list(map(int,pidfile.read_text().split()));assert pids
 deadline=time.monotonic()+5
 while any(alive(pid)for pid in pids)and time.monotonic()<deadline:time.sleep(.05)
 assert not any(alive(pid)for pid in pids),(mode,pids)
 if mode=='success':assert(c/'chunks/000000001.bin').read_bytes()==(base/'reference/chunks/000000001.bin').read_bytes()
 else:assert not(c/'chunks/000000001.json').exists()
 checks[mode]=dict(status='PASS',resistant_descendants=len(pids),all_terminated=True)
proof=dict(status='PASS',schema='d2-unit-native-split-process-controls-v1',test_only_modified_runtime_wrapper=True,
 checks=checks,sources={str(p.relative_to(H)):s.sha(p)for p in(Path(__file__),H/'split_interval.py',source/'resource_exec.py')})
write(O/'audit.json',proof);print(json.dumps(dict(status='PASS',sha256=s.sha(O/'audit.json'))))
