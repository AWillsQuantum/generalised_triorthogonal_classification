"""Collect explicit new minimum-weight matrices from a finite self-orthogonal sampling run."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time


def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package',type=Path);parser.add_argument('output',type=Path)
    args=parser.parse_args();assert __debug__
    root=args.package;out=args.output
    meta=json.loads((root/'manifest.json').read_bytes())
    for name,h in meta['files'].items():assert sha(root/name)==h
    out.mkdir(exist_ok=True,parents=True);exe=out/'sample'
    compiler='/opt/cray/pe/gcc-native/14/bin/g++' if meta['site']=='perlmutter' else 'c++'
    cmd=[compiler,'-std=c++20','-O3','-I'+str(root),str(root/'sample_self_orthogonal.cpp'),'-o',str(exe)]
    if meta['site']=='perlmutter':cmd.extend(['-static-libstdc++','-static-libgcc'])
    subprocess.run(cmd,check=True)
    size=meta['draws_per_part'];seed=meta['seed'];count=meta['parts'];workers=meta['workers']
    assert len(os.sched_getaffinity(0))>=workers
    def one(j):
        dest=out/f'part-{j:05}.txt';receipt=dest.with_suffix('.json')
        if receipt.exists():
            d=json.loads(receipt.read_bytes());assert sha(dest)==d['sha256'] and d['seed']==seed+j and d['counts'][0]==size
            return d
        tmp=dest.with_suffix('.writing')
        data=list(map(int,subprocess.check_output([str(exe),str(root/'targets.bin'),str(tmp),str(seed+j),str(size)],text=True).split()))
        assert len(data)==4 and data[0]==size and 0<=data[3]<=data[2]<=data[1]<=data[0]
        tmp.replace(dest)
        record=dict(part=j,seed=seed+j,counts=data,sha256=sha(dest))
        tmp=receipt.with_suffix('.tmp');tmp.write_text(json.dumps(record)+'\n');tmp.replace(receipt)
        return record
    start=time.monotonic();seen=set();counts=[0]*4;receipts={}
    with ThreadPoolExecutor(max_workers=workers) as pool,(out/'hits.txt').open('wb') as merged:
        for r in pool.map(one,range(count)):
            j=r['part'];part=out/f'part-{j:05}.txt';receipts[j]=sha(part.with_suffix('.json'))
            unique=set()
            for line in part.open('rb'):
                idx,*rest=map(int,line.split());assert len(rest)==11 and idx not in unique;unique.add(idx)
                if idx not in seen:merged.write(line);seen.add(idx)
            assert len(unique)==r['counts'][3]
            counts=[x+y for x,y in zip(counts,r['counts'],strict=True)]
    report=dict(status='PASS',sample=counts[0],projective=counts[1],radical_free=counts[2],per_part_hits=counts[3],
                resolved=len(seen),bounds_sha256=meta['bounds_sha256'],hits_sha256=sha(out/'hits.txt'),
                native_sha256=sha(exe),source_sha256=sha(root/'sample_self_orthogonal.cpp'),catalog_basis=False,
                package_sha256=sha(root/'manifest.json'),parts=receipts,seconds=time.monotonic()-start)
    (out/'search.json').write_text(json.dumps(report,separators=(',',':'))+'\n')
    print(counts,len(seen),report['seconds'],flush=True)


if __name__=='__main__':main()
