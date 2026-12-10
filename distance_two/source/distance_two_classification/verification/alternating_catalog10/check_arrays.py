"""Validate the binary cubic catalog's physical supports in fixed, disjoint array ranges."""
import argparse
from array import array
import ast
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import time

SIZE=3691560
LAYOUT={'forms':('<u8',(SIZE,2)),'dims':('|u1',(SIZE,)),'corrections_rm6':('<u8',(SIZE,14)),
        'hashes':('<u8',(SIZE,)),'stabilizers':('<u8',(SIZE,))}
HERE=Path(__file__).resolve().parent


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def header(path,expected):
    with path.open('rb') as f:
        assert f.read(8)==b'\x93NUMPY\x01\x00'
        n=int.from_bytes(f.read(2),'little');h=ast.literal_eval(f.read(n).decode('ascii'))
        assert h['fortran_order'] is False and (h['descr'],h['shape'])==expected
        offset=f.tell()
    assert path.stat().st_size==offset+int(h['descr'][-1])*math.prod(h['shape'])
    return offset


def file_row(path,offset,width,index):
    with path.open('rb') as f:
        f.seek(offset+width*index);return int.from_bytes(f.read(width),'little')


def direct_support(forms,corrections):
    triples=list(combinations(range(10),3))
    quad=[v for d in range(7) for v in combinations(range(10),d)]
    masks=[1023^sum(1<<x for x in t) for i,t in enumerate(triples) if forms>>i&1]
    masks.extend(sum(1<<x for x in t) for i,t in enumerate(quad) if corrections>>i&1)
    return [v for v in range(1024) if sum((v&m)==m for m in masks)%2]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--workers',type=int,required=True);p.add_argument('--hashes',action='store_true')
    p.add_argument('--limit',type=int,default=SIZE)
    args=p.parse_args();assert __debug__ and 0<args.limit<=SIZE and args.workers>0 and sys.byteorder=='little'
    out=args.out.resolve();out.mkdir(exist_ok=True,parents=True)
    data=args.source.resolve();meta=json.loads((data/'source.json').read_bytes())
    assert meta['doi']=='10.5281/zenodo.20773273'
    paths={name:data/'source'/(name+'.npy') for name in LAYOUT}
    for name in (*paths.keys(),'invariant.h'):
        filename=name+'.npy' if name in paths else name
        assert sha(data/'source'/filename)==meta['files'][filename]['sha256']
    offsets={name:header(p,LAYOUT[name]) for name,p in paths.items()}
    burn=json.loads((HERE/'burnside.json').read_bytes())
    assert burn['status']=='PASS' and burn['levels'][-1]['orbits']==SIZE+1
    exe=out/'verify-support'
    command=['c++','-std=c++20','-O3','-I'+str(data/'source'),str(HERE/'verify_support.cpp'),'-o',str(exe)]
    subprocess.run(command,check=True)
    compiler=subprocess.check_output(['c++','--version'],text=True).splitlines()[0]
    args_list=[str(exe)]
    for name in ('forms','corrections_rm6','dims','hashes'):args_list.extend((str(paths[name]),str(offsets[name])))
    mode=int(args.hashes);begin=time.monotonic()
    def run(start):
        count=min(8192,args.limit-start);dest=out/f'weights-{start:08}.bin'
        subprocess.run([*args_list,str(start),str(count),str(dest),str(mode)],check=True,timeout=900)
        assert dest.stat().st_size==count
        return dest.read_bytes()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        weights=b''.join(pool.map(run,range(0,args.limit,8192)))
    assert len(weights)==args.limit
    (out/'support-weights.bin').write_bytes(weights)
    with paths['dims'].open('rb') as f:f.seek(offsets['dims']);dims=f.read(args.limit)
    with paths['hashes'].open('rb') as f:
        f.seek(offsets['hashes']);digest_values=array('Q');digest_values.fromfile(f,args.limit)
    assert len(set(digest_values))==args.limit
    known_hist=Counter(weights);by_dimension={str(q):dict(Counter(w for k,w in zip(dims,weights) if k==q)) for q in set(dims)}
    checks=set(range(min(args.limit,8)))
    checks.update(j*(args.limit-1)//31 for j in range(32))
    for idx in sorted(checks):
        form=file_row(paths['forms'],offsets['forms'],16,idx);correction=file_row(paths['corrections_rm6'],offsets['corrections_rm6'],112,idx)
        points=direct_support(form,correction)
        assert len(points)==weights[idx]
        moments=[sum(all(x&(1<<i) for i in term) for x in points)%2 for term in combinations(range(10),3)]
        assert sum(b<<i for i,b in enumerate(moments))==form
        assert all(sum(all(x&(1<<i) for i in t) for x in points)%2==0 for j in range(3) for t in combinations(range(10),j))
    doc=dict(status='PASS',checked=args.limit,complete_catalog=(args.limit==SIZE),hashes_recomputed=args.hashes,
             distinct_recorded_hashes=args.limit,weights=known_hist,by_intrinsic_dimension=by_dimension,physical_constraints_checked=True,
             independent_literal_support_checks=len(checks),source_sha256=sha(HERE/'verify_support.cpp'),common_source_sha256=sha(HERE/'cubic.hpp'),
             driver_sha256=sha(Path(__file__)),source_manifest_sha256=sha(data/'source.json'),burnside_sha256=sha(HERE/'burnside.json'),
             weight_file_sha256=sha(out/'support-weights.bin'),binary_sha256=sha(exe),compiler=compiler,seconds=time.monotonic()-begin)
    (out/'verification.json').write_text(json.dumps(doc,indent=2)+'\n')
    print(args.limit,dict(sorted(known_hist.items())),doc['seconds'],flush=True)


if __name__=='__main__':main()
