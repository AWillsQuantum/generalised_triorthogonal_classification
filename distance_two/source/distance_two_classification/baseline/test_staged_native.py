"""Reconstruct original native records from raw-prefix and standalone tensor workers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

HERE=Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw-worker',type=Path,default=HERE/'raw-prefix-worker')
    p.add_argument('--tensor-worker',type=Path,default=HERE/'tensor-worker')
    p.add_argument('--reference',type=Path,default=HERE/'through16-graph')
    p.add_argument('--augmentation-threads',type=int,default=4)
    p.add_argument('--output',type=Path,default=HERE/'staged-native-regression.json')
    args=p.parse_args()
    environment=dict(os.environ,D2_PREFIX_THREADS=str(args.augmentation_threads))
    checks=json.loads((HERE/'check-spaces-through16.json').read_text())['check_spaces']
    comparisons=candidates=0
    started=time.monotonic()
    for check in checks:
        command=[str(args.raw_worker),str(check['n']),str(check['n']//2-check['r']+1),*map(str,check['check_rows'])]
        native=subprocess.run(command,text=True,capture_output=True,check=True,env=environment)
        groups={}
        for raw in map(json.loads,native.stdout.splitlines()):
            if raw['kind']=='raw_candidate':
                canonical=subprocess.run([str(args.tensor_worker),str(raw['k']),*map(str,raw['logical_rows'])],
                                         text=True,capture_output=True,check=True)
                tensor=json.loads(canonical.stdout)
                assert tensor['intrinsic_k']==raw['intrinsic_k']
                raw=dict(raw,**tensor)
                raw['kind']='candidate'
                candidates+=1
            groups.setdefault(raw['k'],[]).append(raw)
        for q,records in groups.items():
            reference=args.reference/f"{check['id']}-q{q}.jsonl"
            expected=list(map(json.loads,reference.read_text().splitlines()))
            assert expected==records,(check['id'],q)
            comparisons+=1
    result=dict(passed=True,comparisons=comparisons,candidates=candidates,
                augmentation_threads=args.augmentation_threads,wall_seconds=time.monotonic()-started,
                raw_worker_sha256=digest(args.raw_worker),tensor_worker_sha256=digest(args.tensor_worker),
                test_sha256=digest(Path(__file__)))
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__=='__main__':
    main()
