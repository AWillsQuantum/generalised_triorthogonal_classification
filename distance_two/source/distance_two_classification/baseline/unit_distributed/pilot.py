"""Bounded range-cost pilot on four separated portions of a complete parent index."""
import argparse,json,os,signal,sys,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed

def main():
 p=argparse.ArgumentParser();p.add_argument('program',type=Path);p.add_argument('index',type=Path);p.add_argument('output',type=Path);p.add_argument('--worker',type=Path,required=True);p.add_argument('--seconds',type=int,default=1200);p.add_argument('--range-seconds',type=int,default=300);a=p.parse_args();sys.path.insert(0,str(a.program.resolve()));import driver,indexed
 driver.initialize_process_control();signal.signal(signal.SIGALRM,lambda s,f:os.kill(os.getpid(),signal.SIGTERM));signal.alarm(a.seconds);index=indexed.read_index(a.index);m=len(index['segments']);ids=sorted(set([0,m//3,2*m//3,m-1]));a.output.mkdir(parents=True,exist_ok=False);inputs=dict(schema='d2-unit-indexed-cost-pilot-v1',index_sha256=driver.digest(a.index),worker_sha256=driver.digest(a.worker),segment_ids=ids,range_seconds=a.range_seconds,seconds=a.seconds,pilot_source_sha256=driver.digest(__file__));driver.atomic_json(a.output/'inputs.json',inputs);start=time.monotonic();results=[]
 def one(i):return i,indexed.shard(a.worker,a.index,i,a.output/f'shard-{i:06}.jsonl','on',a.range_seconds)
 with ThreadPoolExecutor(max_workers=min(4,len(ids))) as pool:
  pending={pool.submit(one,i):i for i in ids}
  for future in as_completed(pending):
   try:i,info=future.result();result=dict(segment_id=i,state='complete',elapsed_seconds=info['elapsed_seconds'],statistics=info['statistics'],child_orbits=info['header']['orbit_count'])
   except Exception as error:result=dict(segment_id=pending[future],state='failed',error=str(error))
   results.append(result);driver.atomic_json(a.output/'progress.json',dict(inputs=inputs,results=results));print(json.dumps(result),flush=True)
 signal.alarm(0);result=dict(inputs=inputs,results=results,elapsed_seconds=time.monotonic()-start,passed=all(r['state']=='complete' for r in results));driver.atomic_json(a.output/'result.json',result);return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
