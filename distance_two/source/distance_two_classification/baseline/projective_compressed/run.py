"""Disjoint finite native lanes with lossless compressed range checkpoints."""
import argparse
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import fcntl
import hashlib
import json
from pathlib import Path
import time
from common import load_producer,native_identity,sha,source_hashes
from storage import produce


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('index',type=Path);p.add_argument('parent',type=Path);p.add_argument('directory',type=Path)
    p.add_argument('--expected-index-sha256',required=True);p.add_argument('--producer',type=Path,required=True)
    p.add_argument('--producer-manifest-sha256',required=True);p.add_argument('--worker',type=Path,required=True)
    p.add_argument('--workers',type=int,default=1);p.add_argument('--shards',type=int,default=1);p.add_argument('--shard',type=int,default=0)
    p.add_argument('--seconds',type=int,default=3600);p.add_argument('--range-ids',type=int,nargs='*')
    a=p.parse_args()
    if not 1<=a.workers<=128 or a.shards<1 or not 0<=a.shard<a.shards or a.seconds<1:raise ValueError('Invalid finite lane resources')
    if sha(a.index)!=a.expected_index_sha256:raise ValueError('Wrong complete parent index')
    index=json.loads(a.index.read_bytes())
    if(index['schema']!='d2-projective-parent-range-index-v1' or index['sources']!=source_hashes()
       or index['producer_manifest_sha256']!=a.producer_manifest_sha256
       or sha(a.parent.with_suffix('.proof.json'))!=index['source']['proof_sha256']
       or a.parent.stat().st_size!=index['ledger_bytes']):raise ValueError('Wrong index/source/parent binding')
    old=load_producer(a.producer,a.producer_manifest_sha256);old.process_control.install_handlers()
    n,k=index['n'],index['k'];domain=native_identity(old,a.worker,n,k,index['source'])
    previous=offset=0
    for entry in index['ranges']:
        if entry['start']!=previous or entry['offset']!=offset or not 1<=entry['count']<=index['chunk']:raise ValueError('Parent range gap/overlap')
        previous+=entry['count'];offset+=entry['bytes']
    if previous!=index['parent_count']or offset!=index['ledger_bytes']:raise ValueError('Incomplete parent index')
    ids=[i for i in range(len(index['ranges']))if i%a.shards==a.shard]
    if a.range_ids is not None:
        if len(set(a.range_ids))!=len(a.range_ids)or not set(a.range_ids)<=set(ids):raise ValueError('Selected range outside assigned lane')
        ids=sorted(a.range_ids)
    a.directory.mkdir(parents=True,exist_ok=True);parts=a.directory/f'q{k:02}-parts-zstd';parts.mkdir(exist_ok=True)
    config=dict(schema='d2-projective-compressed-campaign-v1',index_sha256=sha(a.index),domain=domain,sources=source_hashes(),shards=a.shards)
    with(a.directory/'campaign.lock').open('a')as lock:
        fcntl.flock(lock,fcntl.LOCK_EX);old.publish(a.directory/'campaign.json',old.packed(config))
    lock=(a.directory/f'lane-{a.shard:04}-of-{a.shards:04}.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    deadline=time.monotonic()+a.seconds;started=time.monotonic()
    def execute(number):
        entry=index['ranges'][number]
        with a.parent.open('rb')as stream:stream.seek(entry['offset']);body=stream.read(entry['bytes'])
        if hashlib.sha256(body).hexdigest()!=entry['sha256']:raise ValueError('Changed indexed parent bytes')
        rows=[json.loads(line)for line in body.splitlines()]
        payload=''.join(' '.join(map(str,row['logical_rows']))+'\n'for row in rows).encode()
        if len(rows)!=entry['count']or hashlib.sha256(payload).hexdigest()!=entry['payload_sha256']:raise ValueError('Changed indexed payload')
        inputs=dict(domain=domain,start=entry['start'],count=entry['count'],payload_sha256=entry['payload_sha256'])
        target=parts/f"{entry['start']:09d}-{entry['count']:05d}.jsonl.zst"
        receipt,reused=produce(old,a.worker,payload,inputs,entry,n,k,target,deadline)
        result=dict(range_id=number,start=entry['start'],count=entry['count'],reused=reused,
                    receipt_sha256=sha(target.with_suffix('.receipt.json')),storage=receipt['storage'],footer=receipt['footer'])
        print(json.dumps(dict(kind='compressed_range_complete',range_id=number,count=entry['count'],reused=reused,
                             raw_bytes=receipt['storage']['raw_bytes'],compressed_bytes=receipt['storage']['compressed_bytes'])),flush=True)
        return result
    results=[]
    with ThreadPoolExecutor(max_workers=a.workers)as pool:
        pending=deque();iterator=iter(ids)
        for _ in range(2*a.workers):
            number=next(iterator,None)
            if number is None:break
            pending.append(pool.submit(execute,number))
        while pending:
            results.append(pending.popleft().result());number=next(iterator,None)
            if number is not None:pending.append(pool.submit(execute,number))
    if time.monotonic()>=deadline:raise TimeoutError('Shared lane deadline exhausted before report publication')
    report=dict(schema='d2-projective-compressed-range-report-v1',coverage='selected_native_ranges_only',campaign_sha256=sha(a.directory/'campaign.json'),
                index_sha256=sha(a.index),shard=a.shard,shards=a.shards,selected_range_ids=ids,ranges=results,
                workers=a.workers,wall_seconds=time.monotonic()-started)
    target=a.directory/f'q{k:02}-lane-{a.shard:04}-{time.time_ns()}.json';old.publish(target,old.packed(report));print(json.dumps(dict(report=str(target))),flush=True)


if __name__=='__main__':main()
