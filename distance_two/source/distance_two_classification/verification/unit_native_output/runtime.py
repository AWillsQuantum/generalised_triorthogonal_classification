"""Adversarial finite deadline/SIGTERM controls with a resistant descendant."""
import hashlib,json,os,pathlib,signal,subprocess,sys,time
H=pathlib.Path(__file__).resolve().parent
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def alive(pid):
 p=subprocess.run(['ps','-o','stat=','-p',str(pid)],capture_output=True,text=True)
 return bool(p.stdout.strip())and not p.stdout.strip().startswith('Z')
def main():
 out=pathlib.Path(sys.argv[1]).resolve();out.mkdir(parents=True,exist_ok=False);worker=H/'build-v2/worker';audit=H/'build-v2/audit';mock=out/'mock'
 mock.write_text('#!'+sys.executable+'\n'+'''import os,signal,time
if os.environ.get('D2_TEST_HOSTILE')=='1':
 signal.signal(signal.SIGTERM,signal.SIG_IGN)
 child=os.fork()
 if child==0:
  signal.signal(signal.SIGTERM,signal.SIG_IGN)
  while True:time.sleep(1)
 with open(os.environ['D2_TEST_PIDS'],'a')as f:f.write(str(os.getpid())+' '+str(child)+'\\n');f.flush()
 while True:time.sleep(1)
else:
 import sys
 os.execv(os.environ['D2_REAL_WORKER'],[os.environ['D2_REAL_WORKER'],*sys.argv[1:]])
''');mock.chmod(0o755)
 build=json.loads(worker.with_suffix('.build.json').read_bytes());build['binary_sha256']=sha(mock);build['test_only_substitute']=True;mock.with_suffix('.build.json').write_text(json.dumps(build))
 plan=H/'pilot-plan.json';data=H/'validation-v2/real30.bin';env=dict(os.environ,DYLD_LIBRARY_PATH='/tmp/gt-coverage-venv/lib/python3.12/site-packages/gmpy2.libs',D2_TEST_HOSTILE='1',D2_REAL_WORKER=str(worker.resolve()))
 cases=[]
 for mode in('native_deadline','whole_deadline','parent_sigterm'):
  campaign=out/mode;pids=out/(mode+'.pids');env['D2_TEST_PIDS']=str(pids)
  cmd=list(map(str,[sys.executable,'-B',H/'run.py','--plan',plan,'--plan-sha256',sha(plan),'--input',data,'--worker',mock,'--worker-build-sha256',sha(mock.with_suffix('.build.json')),'--audit',audit,'--audit-build-sha256',sha(audit.with_suffix('.build.json')),'--output',campaign,'--workers',2,'--local-no-address-cap','--seconds',.6 if mode=='whole_deadline'else 10,'--native-seconds',.6 if mode=='native_deadline'else 10]))
  begun=time.monotonic();p=subprocess.Popen(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  if mode=='parent_sigterm':
   for _ in range(500):
    if pids.exists()and pids.read_text().strip():break
    time.sleep(.01)
   else:raise AssertionError('hostile process not spawned')
   p.send_signal(signal.SIGTERM)
  stdout,stderr=p.communicate(timeout=8);assert p.returncode!=0 and time.monotonic()-begun<8
  assert pids.exists();children=[int(x)for x in pids.read_text().split()]
  for _ in range(200):
   if not any(alive(x)for x in children):break
   time.sleep(.01)
  else:raise AssertionError('resistant child survived')
  assert not list((campaign/'chunks').glob('*.json'))and not list(campaign.glob('shard-*.json'))
  good=dict(env,D2_TEST_HOSTILE='0');cmd[cmd.index('--seconds')+1]='30';cmd[cmd.index('--native-seconds')+1]='10';subprocess.run(cmd,env=good,capture_output=True,check=True,timeout=30)
  assert len(list((campaign/'chunks').glob('*.json')))==8
  cases.append(dict(mode=mode,hostile_returncode=p.returncode,all_descendants_terminated=True,resume_complete=True))
 report=dict(schema='d2-unit-native-normalization-runtime-controls-v1',status='PASS',cases=cases,test_only_substituted_executable=True,sources={n:sha(H/n)for n in('run.py','resource_exec.py','process_control.py','runtime.py')},mock_sha256=sha(mock),native_build_sha256=sha(worker.with_suffix('.build.json')),audit_build_sha256=sha(audit.with_suffix('.build.json')))
 (out/'audit.json').write_text(json.dumps(report,indent=2)+'\n');print(out/'audit.json')
if __name__=='__main__':main()
