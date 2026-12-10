"""Real-byte, frozen-resume, provenance and interruption controls for splitting."""
import fcntl,hashlib,importlib.util,json,shutil,signal,subprocess,sys,time
from pathlib import Path
H=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('split',H/'split_interval.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,x):p.write_bytes(m.packed(x))
def call(cmd,ok=True):
 r=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
 if ok and r.returncode:raise RuntimeError(r.stderr)
 if not ok and r.returncode==0:raise AssertionError('Invalid input accepted')
 return r
O=H/'split-controls-v1';O.mkdir(exist_ok=False)
source=H;inp=H/'validation-v1/real30.bin';worker=H/'build-v2/worker';auditor=H/'build-v2/audit'
body=inp.read_bytes();ranges=[dict(first=f,count=c,sha256=hashlib.sha256(body[f*44:(f+c)*44]).hexdigest())for f,c in((0,128),(128,896))]
plan=dict(schema='d2-unit-native-normalization-plan-v1',n=30,k=11,records=1024,chunk=896,input_sha256=sha(inp),ranges=ranges,scope='Finite actual1024-record regression only',complete_physical_domain=False)
write(O/'plan.json',plan)
def ordinary(c):return[sys.executable,'-B',str(H/'run.py'),'--plan',str(O/'plan.json'),'--plan-sha256',sha(O/'plan.json'),'--input',str(inp),'--output',str(c),'--worker',str(worker),'--worker-build-sha256',sha(worker.with_suffix('.build.json')),'--audit',str(auditor),'--audit-build-sha256',sha(auditor.with_suffix('.build.json')),'--workers','1','--memory-mib','3072','--total-memory-mib','4096','--seconds','80','--native-seconds','60','--local-no-address-cap']
reference=O/'reference';call(ordinary(reference))
def create(name):
 c=O/name;(c/'chunks').mkdir(parents=True);shutil.copyfile(reference/'identity.json',c/'identity.json')
 for ext in('.bin','.json'):shutil.copyfile(reference/'chunks'/('000000000'+ext),c/'chunks'/('000000000'+ext))
 return c
def split(c):return[sys.executable,'-B',str(H/'split_interval.py'),'--source',str(source),'--plan',str(O/'plan.json'),'--plan-sha256',sha(O/'plan.json'),'--input',str(inp),'--campaign',str(c),'--identity-sha256',sha(c/'identity.json'),'--worker',str(worker),'--audit',str(auditor),'--recovery',str(c/'split-evidence'),'--range-id','1','--block','127','--workers','2','--memory-mib','3072','--total-memory-mib','8192','--seconds','80','--native-seconds','60','--local-no-address-cap']
def flag(cmd,name,value):cmd=list(cmd);cmd[cmd.index(name)+1]=str(value);return cmd
checks={}
c=create('normal');call(split(c));expected=reference/'chunks/000000001.bin';actual=c/'chunks/000000001.bin'
assert actual.read_bytes()==expected.read_bytes();checks['896_nonzero_ordinal_records_byte_equal']=True
rp=c/'chunks/000000001.json';old=rp.read_bytes();call(ordinary(c));assert rp.read_bytes()==old;checks['frozen_runner_accepts_and_preserves_receipt']=True
call(split(c));assert rp.read_bytes()==old;checks['idempotent_completed_recovery']=True
checks['original_header_and_ordinals']=m.checked_body(actual,30,11,128,896)==expected.read_bytes()[64:]
c=create('native_timeout');call(flag(split(c),'--native-seconds',0.001),False);assert not(c/'chunks/000000001.json').exists();call(split(c));assert(c/'chunks/000000001.bin').read_bytes()==expected.read_bytes();checks['native_timeout_then_exact_resume']=True
c=create('whole_timeout');call(flag(split(c),'--seconds',0.001),False);assert not(c/'chunks/000000001.json').exists();checks['whole_timeout_no_publication']=True
c=create('wrong_identity');call(flag(split(c),'--identity-sha256','0'*64),False);checks['wrong_identity_rejected']=True
c=create('wrong_plan');call(flag(split(c),'--plan-sha256','0'*64),False);checks['wrong_plan_rejected']=True
c=create('lock');lock=(c/'chunks/000000001.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);call(split(c),False);lock.close();checks['original_range_lock_respected']=True
c=create('parent_term');cmd=flag(split(c),'--block',32);proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
limit=time.monotonic()+30
while not list((c/'split-evidence').glob('sub-*.json')) and proc.poll()is None and time.monotonic()<limit:time.sleep(.01)
assert proc.poll()is None;proc.send_signal(signal.SIGTERM);proc.communicate(timeout=10);assert proc.returncode!=0 and not(c/'chunks/000000001.json').exists()
committed={p.name:sha(p)for p in(c/'split-evidence').glob('sub-*.json')};assert committed
call(cmd);assert(c/'chunks/000000001.bin').read_bytes()==expected.read_bytes();assert all(sha(c/'split-evidence'/n)==v for n,v in committed.items());checks['parent_term_retains_complete_subranges_and_resumes']=True
c=create('coherent_ordinal');shutil.copytree(O/'normal/split-evidence',c/'split-evidence')
bp=c/'split-evidence/sub-000000.bin';data=bytearray(bp.read_bytes());data[71]^=1;bp.write_bytes(data);receipt=bp.with_suffix('.json');v=m.read(receipt);v['data_sha256']=sha(bp);write(receipt,v)
call(split(c),False);assert not(c/'chunks/000000001.json').exists();checks['coherent_ordinal_tamper_rejected']=True
assert all(checks.values())
proof=dict(status='PASS',schema='d2-unit-native-split-controls-v1',checks=checks,input_sha256=sha(inp),reference_output_sha256=sha(expected),
 sources={p.name:sha(p)for p in(H/'split_interval.py',Path(__file__))},builds={p.name:sha(p)for p in(worker.with_suffix('.build.json'),auditor.with_suffix('.build.json'))},
 repaired_receipt_sha256=sha(O/'normal/chunks/000000001.json'),recombination_sha256=sha(O/'normal/split-evidence/recombination.json'))
write(O/'audit.json',proof);print(json.dumps(dict(status='PASS',checks=len(checks),sha256=sha(O/'audit.json'))))
