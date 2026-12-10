from pathlib import Path
import hashlib,json,os,shutil,signal,subprocess,sys,tarfile,tempfile,time
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];D2=ROOT/'distance_two_classification';PROD=D2/'baseline/projective_descent';DISK=D2/'baseline/projective_disk'
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
source=HERE/('validation-'+sha(HERE/'pipeline.py')[:12])/'n16';out=HERE/'batch-audit.json';cases=[]
with tempfile.TemporaryDirectory(prefix='d2-bucket-batch-test-')as td:
 work=Path(td);package=work/'range';package.mkdir()
 with tarfile.open(D2/'staging/projective-ranges-9ff980ec315f544b.tar.gz')as archive:archive.extractall(package,filter='data')
 campaign=work/'campaign';shutil.copytree(source,campaign,symlinks=True);base=campaign/'q06-bucket-union'
 common=[str(campaign),'--index',str(campaign/'index.json'),'--index-sha256',sha(campaign/'index.json'),'--range-package',str(package/'distance_two_classification/baseline/projective_ranges'),'--range-manifest-sha256','9ff980ec315f544bbc894edf534d359486fd4d3809f16d7e57caa8c8ff098c20','--producer',str(PROD),'--producer-manifest-sha256',sha(PROD/'production-source-manifest.json'),'--worker',str(PROD/'build/worker'),'--buckets','4','--validator',str(DISK/'build/physical'),'--validator-source',str(DISK),'--expected-partition-sha256',sha(base/'partition/manifest.json')]
 cmd=[sys.executable,str(HERE/'batch.py'),'--pipeline',str(HERE/'pipeline.py'),'--pipeline-sha256',sha(HERE/'pipeline.py'),'--workers','2','--maximum-local-total-gib','4','--seconds','30','--',*common]
 before={p.name:sha(p)for p in campaign.glob('q06-*.json*')};r=subprocess.run(cmd,capture_output=True,text=True);assert r.returncode==0,r.stdout+r.stderr;assert before=={p.name:sha(p)for p in campaign.glob('q06-*.json*')};cases.append('complete exact parallel resume and assembly')
 fail=cmd.copy();fail[fail.index('--maximum-local-total-gib')+1]='1';r=subprocess.run(fail,capture_output=True,text=True);assert r.returncode;cases.append('joint disk ceiling rejected before workers')
 # Replace only test validator identity; incomplete scientific outputs must not publish.
 for p in base.glob('bucket-*-unique*'):p.unlink()
 for p in campaign.glob('q06-ledger.proof.json'):p.unlink()
 for p in base.glob('bucket-set-*.json'):p.unlink()
 fake=work/'fake-physical';pidfile=work/'pids.txt';fake.write_text('#!'+sys.executable+'\nimport os,signal,subprocess,sys,time\nsignal.signal(signal.SIGTERM,signal.SIG_IGN)\np=subprocess.Popen([sys.executable,"-c","import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(100)"])\nwith open(os.environ["D2_BATCH_TEST_PIDS"],"a")as f:f.write(str(p.pid)+"\\n")\ntime.sleep(100)\n');fake.chmod(0o700);build=json.loads((DISK/'build/physical.build.json').read_bytes());build['binary_sha256']=sha(fake);fake.with_suffix('.build.json').write_text(json.dumps(build))
 hostile=cmd.copy();hostile[hostile.index('--validator')+1]=str(fake);env=os.environ.copy();env['D2_BATCH_TEST_PIDS']=str(pidfile);process=subprocess.Popen(hostile,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 end=time.monotonic()+5
 while not pidfile.exists()and time.monotonic()<end:time.sleep(.02)
 assert pidfile.exists();process.send_signal(signal.SIGTERM);process.communicate(timeout=10);assert process.returncode and not(campaign/'q06-ledger.proof.json').exists()
 for pid in map(int,pidfile.read_text().splitlines()):
  state=subprocess.run(['ps','-p',str(pid),'-o','stat='],capture_output=True,text=True).stdout.strip();assert not state or state.startswith('Z'),state
 cases.append('batch-only SIGTERM cleans resistant native descendants')
 # Any completed empty test buckets bind the fake binary and cannot cross-reuse.
 for p in base.glob('bucket-*-unique*'):p.unlink()
 r=subprocess.run(cmd,capture_output=True,text=True);assert r.returncode==0,r.stdout+r.stderr
 for suffix in['ledger.jsonl','raw.jsonl']:assert sha(campaign/f'q06-{suffix}')==sha(source/f'q06-{suffix}')
 cases.append('exact retry after termination')
report=dict(passed=True,batch_sha256=sha(HERE/'batch.py'),pipeline_sha256=sha(HERE/'pipeline.py'),test_sha256=sha(Path(__file__)),cases=cases);out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
