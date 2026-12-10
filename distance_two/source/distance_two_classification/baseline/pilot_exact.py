"""Measure selected logical tasks without width search, at concurrency at most two."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import threading
import time

HERE=Path(__file__).resolve().parent


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--domain',type=Path,default=HERE/'tasks21-24.json')
    p.add_argument('--worker',type=Path,default=HERE/'worker-exact')
    p.add_argument('--output',type=Path,default=HERE/'exact-performance')
    p.add_argument('--seconds',type=int,default=180)
    p.add_argument('indices',type=int,nargs='*',default=[30,33,1288,1292,1358])
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    tasks=json.loads(args.domain.read_text())['tasks']
    def measure(index):
        task=tasks[index]
        stem=args.output/f'task-{index:06d}'
        command=[str(args.worker),str(task['n']),str(task['k']),'orbits',*map(str,task['check_rows'])]
        timed_out=False
        with stem.with_suffix('.jsonl').open('w') as stdout,stem.with_suffix('.stderr').open('w') as stderr:
            started=time.monotonic()
            process=subprocess.Popen(command,stdout=stdout,stderr=stderr)
            def terminate():
                nonlocal timed_out
                timed_out=True
                try:
                    process.terminate()
                except ProcessLookupError:
                    pass
            timer=threading.Timer(args.seconds,terminate)
            timer.start()
            _,status,usage=os.wait4(process.pid,0)
            timer.cancel()
            process.returncode=os.waitstatus_to_exitcode(status)
        rows=[]
        for line in stem.with_suffix('.jsonl').read_text().splitlines():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                pass
        result=dict(task=task,command=command,worker_sha256=hashlib.sha256(args.worker.read_bytes()).hexdigest(),
                    wall_seconds=time.monotonic()-started,user_seconds=usage.ru_utime,system_seconds=usage.ru_stime,
                    max_rss_native_units=usage.ru_maxrss,rss_units='bytes on macOS; KiB on Linux',
                    returncode=process.returncode,timed_out=timed_out,
                    completed_candidate_records=sum(x['kind']=='candidate' for x in rows),
                    census=next((x for x in rows if x['kind']=='census'),None))
        stem.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps(result),flush=True)
        return result
    with ThreadPoolExecutor(max_workers=2) as pool:
        records=list(pool.map(measure,args.indices))
    (args.output/'summary.json').write_text(json.dumps(records,indent=2)+'\n')


if __name__=='__main__':
    main()
