"""Reproducible local fault, cache, sharding and resource regression."""
import argparse,json,os,signal,sqlite3,subprocess,sys,time,zipfile
from pathlib import Path
from common import save,sha,packed
from verify import verify
HERE=Path(__file__).resolve().parent;D2=HERE.parents[1]

def main():
 p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--tensor',type=Path,required=True);p.add_argument('--raw-worker',type=Path,required=True);p.add_argument('--group-worker',type=Path,required=True);a=p.parse_args();a.output=a.output.resolve();a.output.mkdir(parents=True,exist_ok=False)
 tensor=a.tensor.resolve();raw=a.raw_worker.resolve();group=a.group_worker.resolve();domain=D2/'baseline/staged-regression-domain.json';helper=D2/'verification/spanning_tensor';source=D2/'baseline/marked_layers/production-validation16';reference=json.loads((source/'task-000002-orbits.json').read_text());results=[]
 wrapper=a.output/'fault-tensor';wrapper.write_text('#!'+sys.executable+'\n'+'''import os,signal,subprocess,sys,time
from pathlib import Path
marker=Path(os.environ['D2_GROUP_FAULT_MARKER'])
if marker.exists():
 child=subprocess.Popen([sys.executable,'-c',"import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(600)"])
 marker.with_suffix('.pid').write_text(str(child.pid))
 while True:time.sleep(.05)
os.execv('''+repr(str(tensor))+''',['tensor',*sys.argv[1:]])
''');wrapper.chmod(0o700);save(wrapper.with_suffix('.build.json'),dict(schema='explicit-fault-test-wrapper',binary_sha256=sha(wrapper),underlying_tensor_sha256=sha(tensor)))
 def campaign(name):
  c=a.output/name;c.mkdir();(c/'raw-cache').symlink_to((source/'raw-cache').resolve(),target_is_directory=True);return c
 def command(c,operation='20'):
  return [sys.executable,'-B',str(HERE/'level.py'),str(domain),str(c),'--task','2','--raw-worker',str(raw),'--tensor',str(wrapper),'--group-worker',str(group),'--operation-seconds',operation,'--seconds','30']
 def alive(pid):
  x=subprocess.run(['ps','-p',str(pid),'-o','stat='],capture_output=True,text=True);return x.returncode==0 and x.stdout.strip() and not x.stdout.strip().startswith('Z')
 for mode in ['operation_timeout','parent_SIGTERM','driver_timeout','driver_SIGTERM']:
  c=campaign(mode);marker=c/'fault';marker.touch();env=dict(os.environ,D2_GROUP_FAULT_MARKER=str(marker));log=(c/'failure.log').open('w');cmd=command(c,'1' if mode=='operation_timeout' else '20')
  if mode.startswith('driver_'):cmd=[sys.executable,'-B',str(HERE/'driver.py'),str(domain),str(c),'--task-index','2','--raw-worker',str(raw),'--tensor',str(wrapper),'--group-worker',str(group),'--memory-gib','3','--cpus','2','--seconds','30','--level-seconds','1' if mode=='driver_timeout' else '20','--operation-seconds','20']
  proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,env=env,start_new_session=True)
  deadline=time.monotonic()+10
  while not marker.with_suffix('.pid').exists():
   if proc.poll() is not None or time.monotonic()>deadline:raise AssertionError('Fault worker did not start')
   time.sleep(.02)
  child=int(marker.with_suffix('.pid').read_text())
  if mode.endswith('SIGTERM'):proc.send_signal(signal.SIGTERM)
  code=proc.wait(timeout=10);log.close();assert code!=0 and not (c/'task-000002-orbits.json').exists()
  time.sleep(.3);assert not alive(child),('Orphan survived',child)
  db_path=next(c.glob('grouped-levels/*/state.sqlite'));db=sqlite3.connect(db_path);before=db.execute('SELECT phase,idx,body,digest FROM records').fetchall();db.close();assert before and all(v[0]=='group' for v in before)
  marker.unlink();subprocess.run(command(c),check=True,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  final=c/'task-000002-orbits.json';actual=json.loads(final.read_text());assert actual['candidates']==reference['candidates'] and actual['census']==reference['census']
  db=sqlite3.connect(db_path);after=db.execute("SELECT phase,idx,body,digest FROM records WHERE phase='group'").fetchall();db.close();assert before==after
  verified=verify(domain,c,2,helper,True,None)
  original=final.read_bytes();archive=c/actual['grouping_evidence']['archive_path'];original_archive=archive.read_bytes()
  final.unlink();archive.unlink();subprocess.run(command(c),check=True,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True);assert final.read_bytes()==original and archive.read_bytes()==original_archive
  # Complete receipts are immutable even when another run uses a different execution budget.
  subprocess.run(command(c,'2'),check=True,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True);assert final.read_bytes()==original
  archive.write_bytes(original_archive[:-1]+bytes([original_archive[-1]^1]))
  try:verify(domain,c,2,helper)
  except ValueError:pass
  else:raise AssertionError('Archive tamper accepted')
  archive.write_bytes(original_archive)
  corrupt=json.loads(original);corrupt['candidates'][0]['w']+=1;save(final,corrupt)
  rejected=subprocess.run(command(c),env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  assert rejected.returncode!=0 and json.loads(final.read_text())==corrupt
  final.write_bytes(original)
  results.append(dict(mode=mode,child_killed=True,committed_group_rows_preserved=len(before),exact_resume=True,deterministic_archive=True,existing_receipt_preserved=True,tamper_rejected=True,verification=verified))
 # Every task is assigned by immutable index; three GiB admits one default level only.
 c=campaign('two_shards');selection=json.loads((D2/'baseline/staged_production/test-selection.json').read_text());indices=[0,1,2,40,41,42];selected=a.output/'selection.json';save(selected,dict(schema='d2-task-selection-v1',manifest_sha256=sha(domain),selected_count=len(indices),task_indices=indices))
 for shard in range(2):
  cmd=[sys.executable,'-B',str(HERE/'driver.py'),str(domain),str(c),'--selection',str(selected),'--raw-worker',str(raw),'--tensor',str(tensor),'--group-worker',str(group),'--shards','2','--shard-index',str(shard),'--level-workers','4','--cpus','8','--memory-gib','3','--seconds','60','--operation-seconds','20','--level-seconds','30']
  subprocess.run(cmd,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
 logs=[json.loads(f.read_text()) for f in c.glob('grouped-runs/*/result.json')];assert len(logs)==2 and all(x['peak_active_levels']<=1 and x['peak_reserved_gib']<=3 and x['processed_available_complete'] for x in logs)
 for i in indices:
  actual=json.loads((c/f'task-{i:06}-orbits.json').read_text());expected=json.loads((source/f'task-{i:06}-orbits.json').read_text());assert actual['candidates']==expected['candidates'] and actual['census']==expected['census']
 result=dict(passed=True,faults=results,shards=2,sharded_tasks=len(indices),single_memory_slot=True,sources={f:sha(HERE/f) for f in ['common.py','level.py','driver.py','verify.py','test_faults.py']});save(a.output/'audit.json',result);print(json.dumps(dict(passed=True,fault_modes=len(results),sharded_tasks=len(indices))))
if __name__=='__main__':main()
