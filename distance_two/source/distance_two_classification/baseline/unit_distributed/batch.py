"""Bounded direct-native shard pool; immutable segment-index partition across nodes."""
import argparse,json,os,signal,time
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
import driver,indexed

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('index',type=Path);p.add_argument('output',type=Path);p.add_argument('--worker',type=Path,required=True);p.add_argument('--workers',type=int,default=4);p.add_argument('--memory-gib',type=int,default=32);p.add_argument('--worker-memory-gib',type=int,default=4);p.add_argument('--shards',type=int,default=1);p.add_argument('--shard-index',type=int,default=0);p.add_argument('--filter',choices=['on','off'],default='on');p.add_argument('--segment-seconds',type=int,default=600);p.add_argument('--seconds',type=int,default=3600);a=p.parse_args()
 if min(a.workers,a.memory_gib,a.worker_memory_gib,a.shards,a.segment_seconds,a.seconds)<1 or a.workers*a.worker_memory_gib>a.memory_gib or not 0<=a.shard_index<a.shards:raise ValueError('Invalid resources')
 driver.initialize_process_control();signal.signal(signal.SIGALRM,lambda s,f:os.kill(os.getpid(),signal.SIGTERM));signal.alarm(a.seconds);index=indexed.read_index(a.index);ids=[i for i in range(len(index['segments'])) if i%a.shards==a.shard_index];a.output.mkdir(parents=True,exist_ok=True);began=time.monotonic();worker_hash=driver.digest(a.worker);index_hash=driver.digest(a.index)
 inputs=dict(schema='d2-distributed-shard-batch-v1',index_sha256=index_hash,worker_sha256=worker_hash,segment_ids=ids,filter=a.filter,options={k:str(v) if isinstance(v,Path) else v for k,v in vars(a).items()},sources={str(Path(name)):driver.digest(Path(__file__).parent/name) for name in ['batch.py','indexed.py','driver.py']})
 run=a.output/f'run-{time.time_ns()}-{os.getpid()}';run.mkdir();driver.atomic_json(run/'inputs.json',inputs)
 def one(i):
  path=a.output/f'shard-{i:06}.jsonl';receipt=path.with_suffix('.receipt.json');segment=index['segments'][i]
  if receipt.exists():
   info=json.loads(receipt.read_text())
   if info['worker_sha256']!=worker_hash or info['index_sha256']!=index_hash or info['segment_id']!=i or info['filter']!=a.filter or info['segment_sha256']!=segment['sha256'] or info['stdout_sha256']!=driver.digest(path):raise ValueError('Existing shard identity differs')
   return dict(segment_id=i,state='cached',receipt_sha256=driver.digest(receipt))
  info=indexed.shard(a.worker,a.index,i,path,a.filter,a.segment_seconds)
  return dict(segment_id=i,state='complete',receipt_sha256=driver.digest(receipt),elapsed_seconds=info['elapsed_seconds'],child_orbits=info['header']['orbit_count'])
 results=[]
 with ThreadPoolExecutor(max_workers=a.workers) as pool:
  futures={pool.submit(one,i):i for i in ids}
  for future in as_completed(futures):
   try:result=future.result()
   except Exception as error:result=dict(segment_id=futures[future],state='failed',error=str(error))
   results.append(result);driver.atomic_json(run/'progress.json',dict(completed=len(results),assigned=len(ids),results=results));print(json.dumps(result),flush=True)
 signal.alarm(0);passed=all(x['state']in('cached','complete') for x in results);driver.atomic_json(run/'result.json',dict(passed=passed,inputs=inputs,results=results,elapsed_seconds=time.monotonic()-began));return 0 if passed else 1
if __name__=='__main__':raise SystemExit(main())
