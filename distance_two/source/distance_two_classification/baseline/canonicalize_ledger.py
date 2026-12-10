"""Checkpoint independent tensor results for one completed raw candidate ledger."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time


def digest_bytes(value):
    return hashlib.sha256(value).hexdigest()


def atomic(path,value):
    tmp=path.with_name(path.name+f'.tmp-{os.getpid()}')
    tmp.write_text(json.dumps(value,indent=2)+'\n')
    tmp.replace(path)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ledger',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--k',type=int,required=True)
    p.add_argument('--worker',type=Path,required=True)
    p.add_argument('--raw-worker',type=Path,required=True)
    p.add_argument('--jobs',type=int,default=4)
    p.add_argument('--seconds',type=int,default=3600)
    args=p.parse_args()
    if not 1<=args.jobs<=4:
        raise ValueError('This fallback permits at most four concurrent tensor workers')
    args.output.mkdir(parents=True,exist_ok=True)
    records=list(map(json.loads,args.ledger.read_text().splitlines()))
    candidates=[r for r in records if r['kind']=='raw_candidate' and r['k']==args.k]
    census=next(r for r in records if r['kind']=='census' and r['k']==args.k)
    assert len(candidates)==census['nonzero_representatives']
    assert sum(r['orbit_size'] for r in candidates)==census['weighted_nonzero']
    shared=dict(ledger_path=str(args.ledger),ledger_sha256=digest_bytes(args.ledger.read_bytes()),
                raw_worker_sha256=digest_bytes(args.raw_worker.read_bytes()),
                tensor_worker_sha256=digest_bytes(args.worker.read_bytes()),
                tensor_build_manifest_sha256=digest_bytes(args.worker.with_suffix('.build.json').read_bytes()),
                driver_sha256=digest_bytes(Path(__file__).read_bytes()))
    atomic(args.output/'manifest.json',dict(inputs=shared,candidate_count=len(candidates),census=census))
    stop=args.output/'STOP'
    def run(item):
        index,candidate=item
        stem=args.output/f'candidate-{index:04d}'
        inputs=dict(shared,candidate_index=index,candidate=candidate,
                    candidate_sha256=digest_bytes(json.dumps(candidate,sort_keys=True,separators=(',',':')).encode()))
        path=stem.with_suffix('.json')
        if path.exists():
            existing=json.loads(path.read_text())
            if existing['inputs']!=inputs:
                raise ValueError(f'Existing candidate cache differs: {path}')
            return True
        if stop.exists():
            return False
        started=time.monotonic()
        command=[str(args.worker),str(candidate['k']),*map(str,candidate['logical_rows'])]
        with stem.with_suffix('.stdout.partial').open('w') as stdout,stem.with_suffix('.stderr').open('w') as stderr:
            process=subprocess.Popen(command,stdout=stdout,stderr=stderr)
            atomic(stem.with_suffix('.running.json'),dict(inputs=inputs,pid=process.pid,command=command))
            stopped=False
            while process.poll() is None:
                if stop.exists() or time.monotonic()-started>args.seconds:
                    process.terminate()
                    stopped=True
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                    break
                time.sleep(.2)
        if process.returncode!=0:
            atomic(stem.with_suffix('.failure.json'),dict(inputs=inputs,exit_code=process.returncode,
                                                        stopped=stopped,seconds=time.monotonic()-started))
            return False
        canonical=json.loads(stem.with_suffix('.stdout.partial').read_text())
        assert canonical['intrinsic_k']==candidate['intrinsic_k']
        expected='lexicographic' if candidate['intrinsic_k']<=6 else 'pairing-product-graph-v1'
        assert canonical['canonicalization']==expected
        atomic(path,dict(inputs=inputs,canonical=canonical,seconds=time.monotonic()-started))
        print('complete',index,'intrinsic',candidate['intrinsic_k'],flush=True)
        return True
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        completed=list(pool.map(run,enumerate(candidates)))
    atomic(args.output/'summary.json',dict(completed=sum(completed),expected=len(candidates),complete=all(completed)))
    print('Canonical cache complete',sum(completed),'/',len(candidates),flush=True)


if __name__=='__main__':
    main()
