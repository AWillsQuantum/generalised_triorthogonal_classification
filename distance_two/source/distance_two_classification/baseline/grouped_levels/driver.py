"""Process published immutable tasks independently with bounded node resources."""
import argparse
from collections import deque
import atexit,json,os,signal,subprocess,sys,threading,time
from pathlib import Path
from common import helpers,save,sha
HERE=Path(__file__).resolve().parent

def stop_group(process):
 was_running=process.poll() is None
 for sig in [signal.SIGTERM,signal.SIGKILL]:
  try:os.killpg(process.pid,sig)
  except ProcessLookupError:pass
  if sig==signal.SIGTERM and was_running:
   # Level cleanup kills its own detached native groups after 0.2 s.
   try:process.wait(timeout=2)
   except subprocess.TimeoutExpired:pass

def install_driver_handlers(control):
 # The outer driver must let a level finish its reviewed nested cleanup.
 # Reusing the inner 0.2 s SIGKILL delay at this outer layer creates a race.
 exit_signal=[signal.SIGTERM]
 def stop(signum,frame):exit_signal[0]=signum;control.STOP.set()
 def cleanup():
  control.STOP.wait()
  with control.LOCK:active=list(control.ACTIVE.values())
  for process,group in active:
   try:os.killpg(process.pid,signal.SIGTERM)
   except ProcessLookupError:pass
  deadline=time.monotonic()+2
  for process,group in active:
   try:process.wait(timeout=max(.001,deadline-time.monotonic()))
   except subprocess.TimeoutExpired:pass
  for process,group in active:
   try:os.killpg(process.pid,signal.SIGKILL)
   except ProcessLookupError:pass
  os._exit(128+exit_signal[0])
 thread=threading.Thread(target=cleanup,daemon=True);thread.start()
 atexit.register(lambda:thread.join() if control.STOP.is_set() else None)
 signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('domain',type=Path);p.add_argument('campaign',type=Path)
 p.add_argument('--selection',type=Path);p.add_argument('--task-index',type=int,action='append');p.add_argument('--raw-worker',type=Path,required=True);p.add_argument('--tensor',type=Path,required=True);p.add_argument('--group-worker',type=Path,required=True);p.add_argument('--helpers-root',type=Path,default=HERE.parents[1]/'verification/spanning_tensor')
 p.add_argument('--shards',type=int,default=1);p.add_argument('--shard-index',type=int,default=0);p.add_argument('--level-workers',type=int,default=16);p.add_argument('--cpus',type=int,default=32);p.add_argument('--memory-gib',type=int,default=64);p.add_argument('--group-workers',type=int,default=1);p.add_argument('--tensor-workers',type=int,default=1);p.add_argument('--cap',type=int,default=256);p.add_argument('--seconds',type=float,default=14400);p.add_argument('--level-seconds',type=float,default=10800);p.add_argument('--operation-seconds',type=float,default=3600);p.add_argument('--watch',action='store_true');p.add_argument('--poll-seconds',type=float,default=30);a=p.parse_args()
 if min(a.shards,a.level_workers,a.cpus,a.memory_gib,a.group_workers,a.tensor_workers,a.seconds,a.level_seconds,a.operation_seconds,a.poll_seconds)<1 or not 0<=a.shard_index<a.shards:raise ValueError('Invalid resource limits')
 m=helpers(a.helpers_root);control=m['process_control'];install_driver_handlers(control);signal.signal(signal.SIGALRM,lambda s,f:os.kill(os.getpid(),signal.SIGTERM));signal.setitimer(signal.ITIMER_REAL,a.seconds)
 domain=json.loads(a.domain.read_text());dh=sha(a.domain);raw_hash=sha(a.raw_worker);tasks={t['index']:t for t in domain['tasks']};available_mode=not a.selection and not a.task_index
 if a.selection:
  selection=json.loads(a.selection.read_text());indices=selection['task_indices']
  if selection['manifest_sha256']!=dh or selection['selected_count']!=len(indices) or len(set(indices))!=len(indices):raise ValueError('Unbound task selection')
 else:indices=list(tasks)
 if a.task_index:
  if not set(a.task_index)<=set(indices):raise ValueError('Task outside selection')
  indices=a.task_index
 if len(set(indices))!=len(indices):raise ValueError('Duplicate selected task')
 checks={c['id']:c for c in domain['check_spaces']}
 if any(i not in tasks or not tasks[i]['supported'] for i in indices):raise ValueError('Invalid or unsupported selected task')
 for i in indices:
  t=tasks[i]
  if t['check_space_id'] not in checks or any(t[k]!=checks[t['check_space_id']][k] for k in ('n','r','check_rows')) or not 1<=t['k']<=13:raise ValueError('Task/check mismatch or unsupported tensor dimension')
 indices=sorted(i for i in indices if i%a.shards==a.shard_index);a.campaign=a.campaign.resolve();a.campaign.mkdir(parents=True,exist_ok=True)
 runid=f'{time.time_ns()}-{os.getpid()}-shard{a.shard_index:04d}';logs=a.campaign/'grouped-runs'/runid;logs.mkdir(parents=True)
 metadata=dict(schema='d2-compact-grouped-run-v1',domain_sha256=dh,selection_sha256=sha(a.selection) if a.selection else None,task_indices=indices,available_mode=available_mode,options={k:str(v) if isinstance(v,Path) else v for k,v in vars(a).items()},sources={f:sha(HERE/f) for f in ['driver.py','level.py','common.py']})
 save(logs/'inputs.json',metadata);finished={};active={};waiting=set(indices);queued=deque();seen=set();used_cpu=used_memory=0;peak_cpu=peak_memory=peak_levels=0;last_scan=-1e20;started=time.monotonic()
 try:
  while waiting or queued or active:
   now=time.monotonic()
   if now-last_scan>=a.poll_seconds or last_scan<0:
    for i in sorted(waiting):
     task=tasks[i];receipt=a.campaign/'raw-cache'/task['check_space_id']/f'q{task["k"]:02}.receipt.json'
     if not receipt.exists():continue
     data=json.loads(receipt.read_text());source=data['inputs']
     if source['domain_sha256']!=dh or source['worker_sha256']!=raw_hash or any(task[k]!=source[k] for k in ('check_space_id','n','r','k','check_rows')):raise ValueError('Published raw task has inconsistent identity')
     # Conservative phase-maximum reservation. Hard RAM/CPU limits remain Slurm's allocation.
     q=task['k'];tensor_reserve={14:64,13:24,12:12,11:6,10:2}.get(q,1)
     memory=1+max(2*a.group_workers,tensor_reserve*a.tensor_workers,1);cpu=1+max(a.group_workers,a.tensor_workers)
     if (a.campaign/f'task-{i:06}-orbits.json').exists():memory=1;cpu=1 # Child validates and preserves the existing receipt.
     if memory>a.memory_gib or cpu>a.cpus:finished[i]=dict(state='deferred_resources',required_gib=memory,required_cpus=cpu)
     else:queued.append(dict(task=i,memory=memory,cpu=cpu))
     seen.add(i)
    waiting-=seen;last_scan=now
   scheduled=True
   while scheduled and queued and len(active)<a.level_workers:
    scheduled=False
    for _ in range(len(queued)):
     job=queued.popleft()
     if used_memory+job['memory']>a.memory_gib or used_cpu+job['cpu']>a.cpus:queued.append(job);continue
     command=[sys.executable,'-B',str(HERE/'level.py'),str(a.domain),str(a.campaign),'--task',str(job['task']),'--raw-worker',str(a.raw_worker),'--tensor',str(a.tensor),'--group-worker',str(a.group_worker),'--helpers-root',str(a.helpers_root),'--group-workers',str(a.group_workers),'--tensor-workers',str(a.tensor_workers),'--cap',str(a.cap),'--seconds',str(a.level_seconds),'--operation-seconds',str(a.operation_seconds)]
     log=(logs/f'task-{job["task"]:06}.log').open('w');process=control.start(command,separate_group=True,stdout=log,stderr=subprocess.STDOUT);active[process.pid]=(process,job,time.monotonic(),log);used_memory+=job['memory'];used_cpu+=job['cpu'];peak_cpu=max(peak_cpu,used_cpu);peak_memory=max(peak_memory,used_memory);peak_levels=max(peak_levels,len(active));scheduled=True;break
   for pid,(process,job,begin,log) in list(active.items()):
    timeout=time.monotonic()-begin>a.level_seconds
    if process.poll() is None and not timeout:continue
    if timeout:stop_group(process)
    code=process.wait();stop_group(process);control.finished(process);log.close();finished[job['task']]=dict(state='timeout' if timeout else 'complete' if code==0 else 'busy' if code==75 else 'failed',exit_code=code,elapsed_seconds=time.monotonic()-begin);used_memory-=job['memory'];used_cpu-=job['cpu'];del active[pid];save(logs/'progress.json',dict(finished=finished,active_tasks=[j[1]['task'] for j in active.values()],waiting_raw=len(waiting)));print(json.dumps(dict(task=job['task'],**finished[job['task']])),flush=True)
   if not active and not queued:
    if not a.watch or not waiting:break
   time.sleep(.1 if active or queued else min(1,a.poll_seconds))
 finally:
  for process,job,begin,log in active.values():stop_group(process);process.wait();control.finished(process);log.close()
 signal.setitimer(signal.ITIMER_REAL,0)
 complete=all(x['state']=='complete' for x in finished.values()) and (not waiting or available_mode)
 save(logs/'result.json',dict(inputs=metadata,finished=finished,waiting_raw_tasks=sorted(waiting),processed_available_complete=complete,peak_reserved_cpus=peak_cpu,peak_reserved_gib=peak_memory,peak_active_levels=peak_levels,elapsed_seconds=time.monotonic()-started))
 return 0 if complete else 1

if __name__=='__main__':raise SystemExit(main())
