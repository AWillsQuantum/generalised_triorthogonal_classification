"""Record explicit bases for every physical member of a certified raw task inventory."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
from bridge import D2, HERE, WORKER, check_basis, key, match_batch, read, sha


def encode(value):return (json.dumps(value,separators=(',',':'),sort_keys=True)+'\n').encode()


def save(path,value):
    blob=encode(value)
    if path.suffix=='.gz':blob=gzip.compress(blob,mtime=0)
    if path.exists():
        assert path.read_bytes()==blob
    else:
        tmp=path.with_name(path.name+f'.tmp-{os.getpid()}');tmp.write_bytes(blob);tmp.replace(path)


def level(task):
    idx,path,raw_sha,count,out,bindings=task
    data=path.read_bytes();assert hashlib.sha256(data).hexdigest()==raw_sha
    raw=[json.loads(line) for line in data.splitlines()]
    census=raw.pop()
    assert census['kind']=='projective_census' and census['nonzero_representatives']==len(raw)==count
    assert sum(row['orbit_size'] for row in raw)==census['weighted_nonzero']
    if not raw:return idx,None
    dest=out/f'task-{idx:08}.json.gz'
    identity=dict(bindings,task_index=idx,raw_file=str(path.relative_to(D2)),raw_sha256=raw_sha,candidates=count)
    if dest.exists():
        doc=json.loads(gzip.decompress(dest.read_bytes()));assert doc['identity']==identity
        assert len(doc['members'])==len(raw)
        for row,(tag,basis) in zip(raw,doc['members'],strict=True):check_basis(row,tag,basis)
        return idx,sha(dest)
    members=[]
    for first in range(0,len(raw),128):
        batch=raw[first:first+128]
        members.extend(match_batch(batch))
    assert len(members)==len(raw)
    save(dest,dict(identity=identity,members=members))
    return idx,sha(dest)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('inventory',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--workers',type=int,default=3)
    args=p.parse_args()
    assert __debug__ and args.workers>0
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    doc=read(args.inventory)
    assert doc['schema']=='d2-wide-indexed-projective-physical-census-v1' and doc['status']=='PASS'
    assert len(doc['tasks'])==doc['nonunit_tasks'] and sum(v[2] for v in doc['tasks'].values())==doc['candidate_orbits']
    bindings=dict(source_sha256=sha(Path(__file__)),bridge_sha256=sha(HERE/'bridge.py'),
                  helper_sha256=sha(D2/'verification/spanning_tensor/prove_groups.py'),worker_sha256=sha(WORKER))
    work=[(int(idx),D2/v[0],v[1],v[2],out,bindings) for idx,v in doc['tasks'].items()]
    # Start large levels early, so a slow task does not monopolize the last worker.
    work.sort(key=lambda item:-item[3])
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        receipts=dict(pool.map(level,work,chunksize=1))
    counts=Counter()
    for idx,digest in receipts.items():
        if digest:
            path=out/f'task-{idx:08}.json.gz';assert sha(path)==digest
            rows=json.loads(gzip.decompress(path.read_bytes()))['members']
            counts.update(tag for tag,basis in rows)
    assert sum(counts.values())==doc['candidate_orbits']
    save(out/'publication.json',dict(schema='d2-cross-task-explicit-tensor-members-v1',n=doc['n'],
        inventory_sha256=sha(args.inventory),bindings=bindings,candidate_orbits=doc['candidate_orbits'],
        unique_keys=len(counts),keys=dict(sorted(counts.items())),receipts=receipts))
    print(len(receipts),doc['candidate_orbits'],len(counts),flush=True)


if __name__=='__main__':
    main()
