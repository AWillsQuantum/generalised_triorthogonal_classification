"""Real archived30-part checkpoint/replay and hostile harvest controls (no network)."""
import argparse,copy,hashlib,importlib.util,json,os
from pathlib import Path
import shutil,signal,subprocess,sys,threading,time
H=Path(__file__).resolve().parent;D=H.parents[1]
spec=importlib.util.spec_from_file_location('batch',H/'fetch_partition_batches.py');b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def packed(v):return(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False);calls=[];rejected=[]
 reg=D/'cluster/ten-parts-ad94f9e858b76b38-job.json';source=D/'results/engaging/ten-parts-ad94f9e858b76b38-tar';destination=a.output/'complete';work=destination.with_name(destination.name+'.harvest')
 base=[sys.executable,'-B',str(H/'fetch_partition_batches.py'),str(reg),'--registration-sha256',sha(reg),'--local-root',str(source),'--batch-parts','4','--workers','2','--seconds','120']
 def invoke(dest,extra=(),success=True):
  cmd=[*base,'--destination',str(dest),*extra];r=subprocess.run(cmd,capture_output=True,text=True,timeout=130);calls.append(dict(command=cmd,returncode=r.returncode,stdout=r.stdout[-4000:],stderr=r.stderr[-1500:]));assert(r.returncode==0)==success,calls[-1];return json.loads(r.stdout.splitlines()[-1])if success else r
 first=invoke(destination,['--maximum-new-batches','2']);assert not first['complete_registered_jobs']and first['jobs'][0]['covered']==8 and not destination.exists()
 saved={str(p.relative_to(work)):(sha(p),p.stat().st_mtime_ns)for p in work.glob('batch-*/verified.json')}
 resumed=invoke(destination);assert resumed['complete_registered_jobs']and resumed['jobs'][0]['reused_batches']==2 and resumed['jobs'][0]['new_batches']==6
 for name,value in saved.items():assert(sha(work/name),(work/name).stat().st_mtime_ns)==value
 reused=invoke(destination);assert reused['jobs'][0]['probes']==0 and reused['jobs'][0]['new_batches']==0 and reused['jobs'][0]['reused_batches']==8
 transport=read(source/'transport-receipt.json')
 for name,pin in transport['files'].items():assert sha(destination/name)==pin['sha256']
 # Original scientific collector yields byte-identical search and hits artifacts.
 audited=a.output/'scientific-audit';cmd=[sys.executable,'-B',str(H/'collect_partition.py'),str(D/'data/restriction30-pm62920946-parts'),str(D/'results/alternating10-targets-pm62918485'),str(audited),'--source',str(D/'staging/ten-parts-ad94f9e858b76b38'),str(destination),'--allow-selected-parts'];subprocess.run(cmd,check=True,capture_output=True)
 reference=D/'results/restriction30-engaging-first30-audited'
 for name in('search.json','hits.txt'):assert sha(audited/name)==sha(reference/name)
 identity=read(work/'identity.json');sample=next(work.glob('batch-*'))
 def batch_fault(name,mutate):
  folder=a.output/name;shutil.copytree(sample,folder);mutate(folder)
  try:b.verify_batch(folder,identity)
  except(ValueError,KeyError,OSError):rejected.append(name)
  else:raise AssertionError('Accepted '+name)
 def bad_gate(folder):
  path=folder/'request.json';r=read(path);r['seal_sha256'][str(r['parts'][0])]='0'*64;path.write_bytes(packed(r))
 batch_fault('gate-seal-rebind',bad_gate)
 def bad_bytes(folder):
  path=next((folder/'files').glob('part-*/scan/hits.txt'));path.write_bytes(path.read_bytes()+b'bad')
 batch_fault('changed-cached-file',bad_bytes)
 def bad_source(folder):
  path=folder/'files/transport-receipt.json';r=read(path);r['source_sha256']='0'*64;path.write_bytes(packed(r))
 batch_fault('unknown-tar-implementation',bad_source)
 batch_fault('missing-cached-file',lambda folder:next((folder/'files').glob('part-*/scan/hits.txt')).unlink())
 # Full final output must still match its unchanged batch checkpoints.
 victim=next(destination.glob('part-*/scan/hits.txt'));old=victim.read_bytes();victim.unlink();victim.write_bytes(old+b'changed')
 invoke(destination,success=False);rejected.append('changed-published-destination');victim.write_bytes(old)
 # A duplicated immutable batch cannot count the same part twice.
 duplicate=work/'batch-duplicate-control';shutil.copytree(sample,duplicate);invoke(destination,success=False);rejected.append('overlapping-completed-batches');shutil.rmtree(duplicate)
 # A wrongly bound remote completion seal is rejected before starting a tar fetch.
 badroot=a.output/'bad-source';(badroot/'part-00000').mkdir(parents=True);seal=read(source/'part-00000/complete.json');seal['plan_sha256']='0'*64;(badroot/'part-00000/complete.json').write_bytes(packed(seal));cmd=[*base,'--destination',str(a.output/'bad-gate-output')];cmd[cmd.index('--local-root')+1]=str(badroot);r=subprocess.run(cmd,capture_output=True,text=True,timeout=15);assert r.returncode and not(a.output/'bad-gate-output').exists();rejected.append('wrong-completion-authority')
 # Real interruption after at least one committed batch must preserve reusable progress.
 interrupted=a.output/'interrupted';cmd=[*base,'--destination',str(interrupted),'--workers','1'];proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
 line=proc.stdout.readline();assert 'batch_verified'in line,line;proc.send_signal(signal.SIGTERM);out,err=proc.communicate(timeout=15);assert proc.returncode and not interrupted.exists();resume=invoke(interrupted);assert resume['complete_registered_jobs']and resume['jobs'][0]['reused_batches']>=1
 # A resistant same-group grandchild is killed even if the direct child exits first.
 pidfile=a.output/'grandchild.pid';childcode='import os,signal,time;from pathlib import Path;signal.signal(signal.SIGTERM,signal.SIG_IGN);Path('+repr(str(pidfile))+').write_text(str(os.getpid()));time.sleep(60)';parentcode='import subprocess,sys,time;subprocess.Popen([sys.executable,"-c",'+repr(childcode)+'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(60)';controller=b.Children();fail=[]
 def runchild():
  try:controller.call([sys.executable,'-c',parentcode],30)
  except ValueError:fail.append(True)
 thread=threading.Thread(target=runchild);thread.start();end=time.monotonic()+5
 while not pidfile.exists():assert time.monotonic()<end;time.sleep(.01)
 controller.close();thread.join(5);assert not thread.is_alive()and fail
 pid=int(pidfile.read_text());ps=subprocess.run(['ps','-o','stat=','-p',str(pid)],capture_output=True,text=True);assert not ps.stdout.strip()or ps.stdout.strip().startswith('Z'),ps.stdout
 rejected.append('resistant-grandchild-cleanup')
 result=dict(schema='d2-q10-batch-harvest-controls-v1',status='PASS',source_sha256=sha(H/'fetch_partition_batches.py'),test_sha256=sha(Path(__file__)),tar_source_sha256=b.TAR_SHA,actual_archived_parts=30,exact_files=len(transport['files']),checkpoint_covered_parts=8,resume_old_batches=2,resume_new_batches=6,completed_reuse_probes=0,completed_reuse_transfers=0,completed_batch_mtime_and_sha_unchanged=True,signal_interruption_resumed=True,scientific_audit_sha256=sha(audited/'search.json'),scientific_hits_sha256=sha(audited/'hits.txt'),original_scientific_artifacts_byte_equal=True,rejected=rejected,calls=calls)
 (a.output/'audit.json').write_bytes(packed(result));print(json.dumps({k:v for k,v in result.items()if k!='calls'}))
if __name__=='__main__':main()
