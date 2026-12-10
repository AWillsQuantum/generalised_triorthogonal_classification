"""Compute exact width envelopes by output class for a pinned collection of physical candidates."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import time


def read(p):return json.loads(p.read_bytes())


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('inputs','executable','output'):p.add_argument(n,type=Path)
    p.add_argument('--step',type=int,default=1);p.add_argument('--lane',type=int,default=0)
    p.add_argument('--workers',type=int,default=1);p.add_argument('--one',type=int)
    a=p.parse_args();assert __debug__ and a.workers>0 and 0<=a.lane<a.step
    inp=a.inputs/'manifest.json';meta=read(inp);assert meta['status']=='PASS' and meta['n']==32
    a.output.mkdir(exist_ok=True,parents=True)
    identity=dict(input_sha256=sha(inp),native_sha256=sha(a.executable),driver_sha256=sha(Path(__file__)))
    def bucket(j):
        path=a.inputs/f'width-{j:03}.txt.gz';expected=meta['files'][path.name]
        dest=a.output/f'bucket-{j:03}.json.gz'
        if dest.exists():
            d=json.loads(gzip.decompress(dest.read_bytes()))
            assert d['identity']==identity and d['input_sha256']==expected and d['bucket']==j
            return j,sha(dest)
        assert sha(path)==expected
        by=defaultdict(list)
        with gzip.open(path,'rb') as rows:
            for line in rows:
                sid,raw=line.split(b' ',1);index=int(sid);assert index%meta['number_of_buckets']==j
                idx,ord_,n,k,r,*_=map(int,raw.split());assert n==32 and r>=3
                by[index].append((k+r,k,idx,ord_,raw))
        result={};count=0
        for index,entries in sorted(by.items()):
            entries.sort()
            assert len(entries)==meta['counts'][str(index)]
            payload=b''.join(v[-1] for v in entries)
            answer=subprocess.run([str(a.executable.resolve())],input=payload,capture_output=True,check=True,timeout=900)
            events=[json.loads(line) for line in answer.stdout.splitlines()]
            assert events.pop()==['complete',len(entries)]
            best=None;cursor=0;wins=[]
            for N,k,idx,ord_,raw in entries:
                if best is not None and k+1>=best:continue
                e=events[cursor];cursor+=1
                assert e[1:3]==[idx,ord_]
                if e[0]=='no':
                    assert best is not None and e[3]==best-1
                else:
                    assert e[0]=='yes' and k+1<=e[3]<=N and (best is None or e[3]<best)
                    assert sorted(e[4])==list(range(1,33))
                    best=e[3]
                    if wins and N==wins[-1][2]:wins.pop()
                    wins.append([idx,ord_,N,best,e[4]])
            assert wins and cursor==len(events)
            count+=len(entries)
            result[index]=dict(orbits=len(entries),corpus_sha256=hashlib.sha256(payload).hexdigest(),events=events,winners=wins)
        document=dict(status='PASS',identity=identity,input_sha256=expected,bucket=j,physical=count,groups=result)
        tmp=dest.with_suffix('.writing')
        tmp.write_bytes(gzip.compress(json.dumps(document,separators=(',',':')).encode(),mtime=0));tmp.replace(dest)
        return j,sha(dest)
    work=[a.one] if a.one is not None else range(a.lane,meta['number_of_buckets'],a.step)
    start=time.monotonic()
    with ThreadPoolExecutor(max_workers=a.workers) as pool:pieces=dict(pool.map(bucket,work))
    summary=dict(status='PASS',identity=identity,buckets=pieces,seconds=time.monotonic()-start,workers=a.workers)
    tag=f'one-{a.one}' if a.one is not None else f'lane-{a.lane}-of-{a.step}'
    (a.output/f'{tag}.json').write_text(json.dumps(summary,separators=(',',':'))+'\n')
    print(tag,len(pieces),summary['seconds'],flush=True)


if __name__=='__main__':main()
