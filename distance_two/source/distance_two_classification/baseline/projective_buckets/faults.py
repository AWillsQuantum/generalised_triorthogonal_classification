from pathlib import Path
import hashlib,json,os,shutil,signal,subprocess,sys,tarfile,tempfile,time
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];D2=ROOT/'distance_two_classification';PROD=D2/'baseline/projective_descent';DISK=D2/'baseline/projective_disk';pipeline=HERE/'pipeline.py'
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(p,x):p.write_text(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n')
source=HERE/('validation-'+sha(pipeline)[:12])/'n16';assert(source/'q06-ledger.proof.json').exists();faults=[]
with tempfile.TemporaryDirectory(prefix='d2-bucket-faults-')as td:
 work=Path(td);package=work/'range-source';package.mkdir()
 with tarfile.open(D2/'staging/projective-ranges-9ff980ec315f544b.tar.gz')as archive:archive.extractall(package,filter='data')
 def args(campaign,phase):
  base=campaign/'q06-bucket-union';pm=base/'partition/manifest.json';digest=hashlib.sha256()
  for i in range(4):digest.update((base/f'bucket-{i:03}-unique.receipt.json').read_bytes())
  return[sys.executable,str(pipeline),phase,str(campaign),'--index',str(campaign/'index.json'),'--index-sha256',sha(campaign/'index.json'),'--range-package',str(package/'distance_two_classification/baseline/projective_ranges'),'--range-manifest-sha256','9ff980ec315f544bbc894edf534d359486fd4d3809f16d7e57caa8c8ff098c20','--producer',str(PROD),'--producer-manifest-sha256',sha(PROD/'production-source-manifest.json'),'--worker',str(PROD/'build/worker'),'--buckets','4','--validator',str(DISK/'build/physical'),'--validator-source',str(DISK),'--expected-partition-sha256',sha(pm),'--expected-bucket-receipts-sha256',digest.hexdigest(),'--seconds','30']
 def copy(name):
  p=work/name;shutil.copytree(source,p,symlinks=True);return p
 def failure(cmd):
  run=subprocess.run(cmd,capture_output=True,text=True);assert run.returncode,run.stdout
 for name in ['partition pin','ordered receipt pin','corrupted partition bytes','coherent physical cache']:
  campaign=copy(name.replace(' ','-'));base=campaign/'q06-bucket-union';bucket=next(i for i in range(4)if json.loads((base/f'bucket-{i:03}-unique.receipt.json').read_bytes())['projective_orbits']);cmd=args(campaign,'assemble'if 'pin'in name else'bucket');cmd+=['--bucket',str(bucket)]
  if name=='partition pin':cmd[cmd.index('--expected-partition-sha256')+1]='0'*64
  elif name=='ordered receipt pin':cmd[cmd.index('--expected-bucket-receipts-sha256')+1]='0'*64
  elif name=='corrupted partition bytes':
   path=base/f'partition/bucket-{bucket:03}.jsonl';path.write_bytes(path.read_bytes()+b'\n')
  else:
   path=base/f'bucket-{bucket:03}-unique.jsonl';rows=[json.loads(line)for line in path.read_text().splitlines()];rows[0]['flag']['logical_rows'][0]^=rows[0]['flag']['logical_rows'][1];path.write_text(''.join(json.dumps(x)+'\n'for x in rows));receipt=path.with_suffix('.receipt.json');obj=json.loads(receipt.read_bytes());obj['output_sha256']=sha(path);write(receipt,obj)
  failure(cmd);faults.append(name)
 # Deadline and parent-only termination with a signal-resistant native tree.
 for mode in ['deadline','parent SIGTERM']:
  campaign=copy(mode.replace(' ','-'));base=campaign/'q06-bucket-union';bucket=next(i for i in range(4)if json.loads((base/f'bucket-{i:03}-unique.receipt.json').read_bytes())['projective_orbits']);cmd=args(campaign,'bucket');cmd+=['--bucket',str(bucket)]
  out=base/f'bucket-{bucket:03}-unique.jsonl';receipt=out.with_suffix('.receipt.json');expected=sha(out);out.unlink();receipt.unlink()
  fake=work/('validator-'+mode.replace(' ','-'));pidfile=fake.with_suffix('.pid');fake.write_text('#!'+sys.executable+'\nimport os,signal,subprocess,sys,time\nsignal.signal(signal.SIGTERM,signal.SIG_IGN)\np=subprocess.Popen([sys.executable,"-c","import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(100)"])\nopen(os.environ["D2_BUCKET_PID_FILE"],"w").write(str(p.pid))\ntime.sleep(100)\n');fake.chmod(0o700);build=json.loads((DISK/'build/physical.build.json').read_bytes());build['binary_sha256']=sha(fake);write(fake.with_suffix('.build.json'),build)
  cmd[cmd.index('--validator')+1]=str(fake)
  if mode=='deadline':cmd[cmd.index('--seconds')+1]='1'
  env=os.environ.copy();env['D2_BUCKET_PID_FILE']=str(pidfile);process=subprocess.Popen(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  end=time.monotonic()+5
  while not pidfile.exists()and time.monotonic()<end:time.sleep(.02)
  assert pidfile.exists()
  if mode=='parent SIGTERM':process.send_signal(signal.SIGTERM)
  stdout,stderr=process.communicate(timeout=10);assert process.returncode and not receipt.exists()
  pid=int(pidfile.read_text());state=subprocess.run(['ps','-p',str(pid),'-o','stat='],capture_output=True,text=True).stdout.strip();assert not state or state.startswith('Z'),state
  retry=cmd.copy();retry[retry.index('--validator')+1]=str(DISK/'build/physical');retry[retry.index('--seconds')+1]='30';run=subprocess.run(retry,capture_output=True,text=True);assert run.returncode==0,run.stdout+run.stderr;assert sha(out)==expected
  faults.append(mode+' resistant tree cleaned and exact retry')
report=dict(passed=True,pipeline_sha256=sha(pipeline),fault_source_sha256=sha(Path(__file__)),cases=faults);write(HERE/'fault-audit.json',report);print(json.dumps(report))
