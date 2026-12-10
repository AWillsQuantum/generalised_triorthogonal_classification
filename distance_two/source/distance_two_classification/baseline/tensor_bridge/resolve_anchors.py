"""Evaluate legacy canonical keys once per explicitly matched tensor representative."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess


def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def run(item):
    tag,record,exe,out,common=item
    digest=hashlib.sha256(tag.encode()).hexdigest()
    path=out/(digest+'.json')
    identity=dict(common,tag=tag,logical_rows=record['logical_rows'],q=record['q'])
    if path.exists():
        value=json.loads(path.read_bytes());assert value['identity']==identity
    else:
        cmd=[str(exe),str(len(record['logical_rows'])),*map(str,record['logical_rows'])]
        proc=subprocess.run(cmd,capture_output=True,text=True,check=True,timeout=900)
        result=json.loads(proc.stdout)
        assert result['intrinsic_k']==record['q']
        value=dict(identity=identity,result=result)
        temp=path.with_suffix(f'.tmp-{os.getpid()}')
        temp.write_text(json.dumps(value,separators=(',',':'),sort_keys=True)+'\n');temp.replace(path)
    return tag,sha(path)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',type=Path)
    p.add_argument('worker',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--workers',type=int,required=True);p.add_argument('--shards',type=int,default=1)
    p.add_argument('--shard',type=int,default=0);p.add_argument('--min-q',type=int,default=1)
    p.add_argument('--max-q',type=int,default=11);args=p.parse_args()
    assert __debug__ and args.workers>0 and 0<=args.shard<args.shards
    exe=args.worker.resolve();out=args.output;out.mkdir(exist_ok=True,parents=True)
    build=exe.with_suffix('.build.json');bin_sha=sha(exe);assert bin_sha==json.loads(build.read_bytes())['binary_sha256']
    data=json.loads(args.input.read_bytes());common=dict(input_sha256=sha(args.input),worker_sha256=bin_sha,
        worker_build_sha256=sha(build),driver_sha256=sha(Path(__file__)))
    work=[(tag,r,exe,out,common) for i,(tag,r) in enumerate(sorted(data.items()))
          if i%args.shards==args.shard and args.min_q<=r['q']<=args.max_q]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:results=dict(pool.map(run,work))
    manifest=dict(schema='d2-cross-task-direct-legacy-anchor-shard-v1',common=common,shard=args.shard,shards=args.shards,
                  min_q=args.min_q,max_q=args.max_q,receipts=results)
    dest=out/f'complete-{args.shard}-{args.shards}-q{args.min_q}-{args.max_q}.json'
    blob=(json.dumps(manifest,sort_keys=True,separators=(',',':'))+'\n').encode()
    if dest.exists():assert dest.read_bytes()==blob
    else:dest.write_bytes(blob)
    print(len(results),flush=True)


if __name__=='__main__':
    main()
