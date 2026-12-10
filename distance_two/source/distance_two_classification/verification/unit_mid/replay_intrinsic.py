"""Recompute intrinsic tensors from physical rows and replay their exact classifier on the laptop."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
from itertools import combinations_with_replacement
import json
from operator import xor
from functools import reduce
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]
sys.path.insert(0, str(D2/'verification/intrinsic_normalization'))
from independent_audit import rank, sha, terms


def words(rows):
    bits = [(rows[a]&rows[b]&rows[c]).bit_count() & 1 for a,b,c in terms(len(rows))]
    return [sum(bit << j for j,bit in enumerate(bits[start:start+64])) for start in range(0,len(bits),64)]


def physical_image(rows, basis):
    assert len(basis)==len(rows) and rank(basis)==len(rows)
    assert all(0 < mask < 1<<len(rows) for mask in basis)
    return words([reduce(xor,(v for j,v in enumerate(rows) if mask>>j & 1),0) for mask in basis])


def run(items, exe):
    payload = ''.join(' '.join(map(str,[k,*coefs]))+'\n' for _,k,coefs in items)
    proc = subprocess.run([str(exe)],input=payload,capture_output=True,text=True,check=True,timeout=300)
    return [(item[0],json.loads(line)) for item,line in zip(items,proc.stdout.splitlines(),strict=True)]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dimension',type=int,choices=(10,11,12))
    parser.add_argument('output',type=Path)
    parser.add_argument('--workers',type=int,default=3)
    args=parser.parse_args()
    assert __debug__ and args.workers>0 and not args.output.exists()
    k=args.dimension
    corpus=D2/'staging/unit-mid-input-2d91eda77bdcf283'
    manifest=json.loads((corpus/'manifest.json').read_bytes())
    level=manifest['levels'][str(k)]
    physical=D2/level['raw_path']
    assert sha(physical)==level['raw_sha256']
    known=corpus/'registry.json'
    assert sha(known)==manifest['registry_sha256']
    src=D2/'verification/intrinsic_normalization'
    exe=src/'normalize'
    review=json.loads((src/'independent-audit.json').read_bytes())
    assert sha(src/'normalize.cpp')==manifest['normalizer_source_sha256']==review['source_sha256']
    assert sha(exe)==review['binary_sha256']
    chunk=[]; batches=[]; total=0; degenerate=[]
    for i,line in enumerate(physical.open()):
        row=json.loads(line)
        if row['kind']=='projective_census':
            assert i==total==row['nonzero_representatives'] and row==level['census']
            break
        assert row['kind']=='raw_candidate' and row['n']==28 and row['k']==k
        rows=row['logical_rows']
        assert rank([*rows,*row['check_rows']])==k+1 and row['check_rows']==[(1<<28)-1]
        pairs=[rows[a]&rows[b] for a,b in combinations_with_replacement(range(k),2)]
        intrinsic=rank(sum(((v&p).bit_count()%2)<<j for j,p in enumerate(pairs)) for v in rows)
        assert intrinsic==row['intrinsic_k']
        if intrinsic==k:
            chunk.append((i,k,words(rows)))
        else:
            degenerate.append(i)
        if len(chunk)==24:
            batches.append(chunk);chunk=[]
        total+=1
    registry=json.loads(known.read_bytes())['classes']
    chunk.extend((oid,k,r['words']) for oid,r in registry.items() if r['q']==k)
    batches.extend(chunk[i:i+24] for i in range(0,len(chunk),24))
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results=[item for block in pool.map(lambda part:run(part,exe),batches) for item in block]
    doc=dict(schema='d2-intrinsic-cross-platform-replay-v1',k=k,physical=total,degenerate_indices=degenerate,
             raw_sha256=sha(physical), registry_sha256=sha(known), worker_sha256=sha(exe),
             normalizer_sha256=sha(src/'normalize.cpp'), verifier_sha256=sha(Path(__file__)), results=results)
    blob=json.dumps(doc,separators=(',',':')).encode()
    args.output.write_bytes(gzip.compress(blob,mtime=0))
    print(k,len(results),len(degenerate),sha(args.output))


if __name__=='__main__':
    main()
