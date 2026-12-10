"""Construct and replay explicit equivalences for the output tensors of a raw level."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
from itertools import combinations_with_replacement
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/'baseline/staged_production'))
from candidate import load_level


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def projected_slices(rows):
    products = [a & b for a,b in combinations_with_replacement(rows,2)]
    return [sum(((a & pair).bit_count() % 2) << j for j,pair in enumerate(products)) for a in rows]


def extend(pivots, word):
    while word:
        p = word.bit_length()-1
        if p not in pivots:
            pivots[p] = word
            return True
        word ^= pivots[p]
    return False


def combine(rows, bits):
    value = 0
    for i, row in enumerate(rows):
        if (bits >> i) & 1:
            value ^= row
    return value


def replay(candidate, result):
    rows = candidate['logical_rows']
    slices = projected_slices(rows)
    span = {}
    complement = [1 << i for i,word in enumerate(slices) if extend(span,word)]
    q = len(complement)
    if candidate['intrinsic_k'] != q or result['q'] != q:
        raise ValueError('Independent contraction rank differs')
    basis = result['basis_in_logical_rows'] if result['grouped'] else complement
    if len(basis) != q or any(v <= 0 or v >= 1 << len(rows) for v in basis):
        raise ValueError('Invalid change of basis')
    projected = {}
    if not all(extend(projected, combine(slices,v)) for v in basis):
        raise ValueError('Basis fails to span the radical quotient')
    physical = [combine(rows,v) for v in basis]
    bits = []
    for k, c in enumerate(physical):
        bits.append(c.bit_count()%2)
        bits.extend((a & c).bit_count()%2 for a in physical[:k])
        for i in range(k):
            bits.extend((physical[i] & physical[j] & c).bit_count()%2 for j in range(i+1,k))
    words = [sum(b << j for j,b in enumerate(bits[start:start+64])) for start in range(0,len(bits),64)]
    if result['grouped'] and words != result['key']:
        raise ValueError('Tensor key disagrees with physical matrix and stated basis')
    return q, tuple(words), basis


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('level', type=Path);p.add_argument('output',type=Path)
    p.add_argument('--worker',type=Path,default=HERE/'group');p.add_argument('--cap',type=int,default=256)
    p.add_argument('--workers',type=int,default=2);args=p.parse_args()
    if args.output.exists() or args.workers<1:raise ValueError('Use a fresh output and positive worker count')
    receipt, records, _ = load_level(args.level)
    def run(group):
        data=''.join(' '.join(map(str,c['logical_rows']))+'\n' for c in group)
        proc=subprocess.run([str(args.worker.resolve()),str(args.cap)],input=data,text=True,capture_output=True,check=True)
        results = [json.loads(line) for line in proc.stdout.splitlines()]
        return [(replay(c,r),r['grouped']) for c,r in zip(group,results,strict=True)]
    anchors={};witnesses=[];covered=0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for chunk in pool.map(run,(records[i:i+96] for i in range(0,len(records),96))):
            for (q,words,basis),grouped in chunk:
                index=len(witnesses);anchor=anchors.setdefault((q,words),index)
                witnesses.append([anchor,basis]); covered+=grouped
    result=dict(schema='d2-explicit-tensor-grouping-v1',level_sha256=sha(args.level),receipt_sha256=sha(args.level.with_suffix('.receipt.json')),
                inputs=receipt['inputs'],worker_sha256=sha(args.worker),replayer_sha256=sha(Path(__file__)),
                cap=args.cap,records=len(records),graph_grouped=covered,anchors=[dict(index=i,intrinsic_k=k,words=w) for (k,w),i in anchors.items()],
                anchor_and_basis_in_physical_logicals=witnesses)
    temp=args.output.with_suffix('.tmp');temp.write_text(json.dumps(result,separators=(',',':'))+'\n');temp.replace(args.output)
    print(f'{len(records)} candidates, {len(anchors)} anchors, {covered} small graphs')


if __name__=='__main__':main()
