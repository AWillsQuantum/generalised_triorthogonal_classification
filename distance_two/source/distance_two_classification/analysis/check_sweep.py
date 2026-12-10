"""Exhaust check codes at one length using disjoint rank-parent shards."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
import hashlib
import json
from pathlib import Path
import subprocess
import time


def digest(path):
    with path.open('rb') as stream:
        h=hashlib.sha256()
        for block in iter(lambda:stream.read(4*1024*1024),b''):h.update(block)
    return h.hexdigest()


def save(path,value):
    temp=path.with_suffix(path.suffix+'.partial')
    temp.write_text(json.dumps(value,indent=2)+'\n')
    temp.replace(path)


def perform(args):
    native,input_path,input_hash,native_hash,start,count,directory,timeout=args
    target=directory/f'{start:09}-{count:06}.jsonl'
    receipt=target.with_suffix('.receipt.json')
    identity=dict(input_sha256=input_hash,native_sha256=native_hash,start=start,count=count)
    if receipt.exists():
        previous=json.loads(receipt.read_text())
        assert all(previous[k]==v for k,v in identity.items())
        assert target.exists() and previous['output_sha256']==digest(target)
        return target,previous
    temporary=target.with_suffix('.partial')
    started=time.monotonic()
    with temporary.open('w') as output,target.with_suffix('.log').open('w') as errors:
        subprocess.run([str(native),str(input_path),str(start),str(count)],stdout=output,stderr=errors,check=True,timeout=timeout)
    with temporary.open() as stream:
        children=0
        for line in stream:
            record=json.loads(line)
            if record['kind']=='child':children+=1
            else:
                assert record['kind']=='range_complete'
                summary=record
        assert summary['children']==children
    assert summary['start']==start and summary['count']==count
    temporary.replace(target)
    result=dict(identity,output_sha256=digest(target),elapsed_seconds=time.monotonic()-started,summary=summary)
    save(receipt,result)
    return target,result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native',type=Path,required=True)
    parser.add_argument('--length',type=int,required=True)
    parser.add_argument('--workers',type=int,required=True)
    parser.add_argument('--chunk',type=int,default=8)
    parser.add_argument('--task-seconds',type=int,default=3600)
    parser.add_argument('--maximum-rank',type=int)
    parser.add_argument('directory',type=Path)
    args=parser.parse_args()
    n=args.length
    if not 8<=n<=54 or args.workers<1 or args.chunk<1:raise ValueError('Invalid finite domain')
    rank_ceiling=0
    for r in range(1,n//2+1):
        if sum((8+(1<<i)-1)//(1<<i) for i in range(r))>n:break
        rank_ceiling=r
    maximum=args.maximum_rank or rank_ceiling
    if maximum<1 or maximum>rank_ceiling:raise ValueError('Rank bound exceeds the mathematical ceiling')
    args.directory.mkdir(parents=True,exist_ok=True)
    lock=(args.directory/'lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    native=args.native.resolve()
    native_hash=digest(native)
    metadata=dict(schema='d2-check-sweep-v1',n=n,minimum_check_weight=8,triorthogonal=True,native_sha256=native_hash,rank_ceiling=rank_ceiling,chunk=args.chunk)
    meta=args.directory/'run.json'
    if meta.exists():assert json.loads(meta.read_text())==metadata
    else:save(meta,metadata)
    parents=[()]
    total_cpu=0.0
    domain=[]
    censuses=[]
    complete=False
    for rank in range(1,maximum+1):
        if rank>16:raise ValueError('Live check domain reached implementation limit rank16')
        level=args.directory/f'rank-{rank:02}'
        level.mkdir(exist_ok=True)
        input_path=level/'parents.txt'
        content=f'D2CHECK1 {n} 8 1 {rank-1} {len(parents)}\n'+''.join(' '.join(map(str,row))+'\n' for row in parents)
        if input_path.exists():assert input_path.read_text()==content
        else:input_path.write_text(content)
        input_hash=digest(input_path)
        jobs=[(native,input_path.resolve(),input_hash,native_hash,start,min(args.chunk,len(parents)-start),level,args.task_seconds) for start in range(0,len(parents),args.chunk)]
        codes=set()
        tested=feasible=0
        intervals=[]
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            for result,receipt in pool.map(perform,jobs):
                summary=receipt['summary']
                assert summary['n']==n and summary['parent_rank']==rank-1 and summary['parent_total']==len(parents)
                tested+=summary['tested'];feasible+=summary['feasible'];total_cpu+=summary['cpu_seconds']
                intervals.append((summary['start'],summary['count']))
                with result.open() as stream:
                    for line in stream:
                        record=json.loads(line)
                        if record['kind']=='child':
                            rows=tuple(record['check_rows'])
                            assert len(rows)==rank
                            codes.add(rows)
        position=0
        for start,count in sorted(intervals):
            assert start==position
            position+=count
        assert position==len(parents)
        codes=sorted(codes)
        full=eligible=0
        for rows in codes:
            columns=[sum(((row>>j)&1)<<i for i,row in enumerate(rows)) for j in range(n)]
            if 0 in columns:continue
            full+=1
            if len(set(columns))==n:continue
            eligible+=1
            key=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()[:16]
            domain.append(dict(id=f'n{n}-r{rank}-{key}',n=n,r=rank,check_rows=rows))
        census=dict(n=n,r=rank,parents=len(parents),tested=tested,feasible=feasible,classes=len(codes),full_support=full,distance_two_eligible=eligible,parent_sha256=input_hash,ranges=len(intervals))
        censuses.append(census)
        save(level/'census.json',census)
        complete=not codes or rank==rank_ceiling
        save(args.directory/'status.json',dict(n=n,completed_rank=rank,complete=complete,cumulative_cpu_seconds=total_cpu,eligible_classes=len(domain)))
        print(json.dumps(dict(census,cumulative_cpu_seconds=total_cpu)),flush=True)
        parents=codes
        if complete:break
    final=dict(schema='d2-check-domain-sweep-v1',minimum_length=n,maximum_length=n,complete=complete,rank_ceiling=rank_ceiling,native_sha256=native_hash,cumulative_cpu_seconds=total_cpu,census=censuses,check_spaces=domain)
    save(args.directory/('domain.json' if complete else 'partial-domain.json'),final)
    return 0


if __name__=='__main__':raise SystemExit(main())
