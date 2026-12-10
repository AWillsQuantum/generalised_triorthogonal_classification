"""Translate a physical tensor to a previously verified legacy ID by an explicit common basis."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
sys.path.insert(0,str(D2/'verification/spanning_tensor'))
from prove_groups import replay

WORKER=D2/'baseline/grouped_levels/build-final/group-worker'
FRONTIERS=('frontier-through27.json','frontier-through28-projective-partial.json',
           'interval29-layers-n29-8606f6bfae19abac.json','frontier-interval31.json')


def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def read(p):return json.loads(p.read_bytes())


def key(q,words):return str(q)+'_'+''.join(f'{w:016x}' for w in words)


def match_batch(rows):
    if not rows:return []
    payload=''.join(' '.join(map(str,r['logical_rows']))+'\n' for r in rows)
    run=subprocess.run([str(WORKER),'64'],input=payload,capture_output=True,text=True,check=True,timeout=300)
    answers=[json.loads(line) for line in run.stdout.splitlines()]
    out=[]
    for row,answer in zip(rows,answers,strict=True):
        q,words,basis=replay(row,answer)
        out.append((key(q,words),basis))
    return out


def physical(row):
    return dict(logical_rows=[int(s[::-1],2) for s in row['generator_matrix_rows'][:row['k']]],
                intrinsic_k=row['intrinsic_k'])


def check_basis(row,tag,basis):
    # The proposition used for reuse is just equality of the two evaluated tensors.
    q,words=tag.split('_')
    words=[int(words[j:j+16],16) for j in range(0,len(words),16)]
    result=replay(row,dict(grouped=True,q=int(q),basis_in_logical_rows=basis,key=words))
    assert key(result[0],result[1])==tag


def build(output,lower,upper):
    assert __debug__ and not output.exists()
    assert 1<=lower<=upper<=11
    assert sha(WORKER)==read(WORKER.with_suffix('.build.json'))['binary_sha256']
    anchors={};costs={};sources={};witnesses=[]
    for name in FRONTIERS:
        path=D2/'results'/name;sources[name]=sha(path)
        for i,row in enumerate(read(path)['protocols']):
            q=row['intrinsic_k']
            if not lower<=q<=upper:continue
            words=row['output_words'];scheme=row['canonicalization']
            expected=('Q' if q<=6 else 'GQ')+key(q,words)
            assert row['output_id']==expected and scheme==('lexicographic' if q<=6 else 'pairing-product-graph-v1')
            cost=[row['n'],row['N'],row['w']]
            choices=costs.setdefault(expected,{})
            choices.setdefault(tuple(cost),[name,i])
            if expected not in anchors:
                anchors[expected]=True
                witnesses.append((name,i,row))
    groups={}
    for start in range(0,len(witnesses),128):
        batch=witnesses[start:start+128];raw=[physical(r) for _,_,r in batch]
        for (name,i,row),source,(tag,basis) in zip(batch,raw,match_batch(raw),strict=True):
            check_basis(source,tag,basis)
            entry=dict(output_id=row['output_id'],output_words=row['output_words'],canonicalization=row['canonicalization'],
                       intrinsic_k=row['intrinsic_k'],source=name,index=i,basis=basis)
            if tag in groups:assert groups[tag]['output_id']==row['output_id']
            else:groups[tag]=entry
    assert len(groups)==len(witnesses)==len(costs)
    best={}
    for output_id,choices in costs.items():
        best[output_id]=[[*cost,*ref] for cost,ref in sorted(choices.items())
            if not any(other!=cost and all(a<=b for a,b in zip(other,cost)) for other in choices)]
    result=dict(schema='d2-cross-task-explicit-tensor-bridge-v1',minimum_q=lower,maximum_q=upper,
                source_sha256=sha(Path(__file__)),basis_replayer_sha256=sha(D2/'verification/spanning_tensor/prove_groups.py'),
                worker_sha256=sha(WORKER),worker_build_sha256=sha(WORKER.with_suffix('.build.json')),
                frontier_sources=sources,groups=groups,known_costs=best)
    output.write_text(json.dumps(result,separators=(',',':'))+'\n')
    print(len(groups),dict(Counter(v['intrinsic_k'] for v in groups.values())),flush=True)


def verified_registry(path):
    registry=read(path)
    assert registry['schema']=='d2-cross-task-explicit-tensor-bridge-v1'
    assert registry['worker_sha256']==sha(WORKER) and registry['worker_build_sha256']==sha(WORKER.with_suffix('.build.json'))
    assert registry['basis_replayer_sha256']==sha(D2/'verification/spanning_tensor/prove_groups.py')
    docs={}
    for name,digest in registry['frontier_sources'].items():
        assert name in FRONTIERS and sha(D2/'results'/name)==digest
        docs[name]=read(D2/'results'/name)['protocols']
    assert set(docs)==set(FRONTIERS)
    for tag,anchor in registry['groups'].items():
        row=docs[anchor['source']][anchor['index']]
        assert all(row[f]==anchor[f] for f in ('intrinsic_k','output_id','output_words','canonicalization'))
        check_basis(physical(row),tag,anchor['basis'])
    for oid,costs in registry['known_costs'].items():
        for n,N,w,src,i in costs:
            row=docs[src][i]
            assert [row['output_id'],row['n'],row['N'],row['w']]==[oid,n,N,w]
    return registry


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('registry',type=Path)
    p.add_argument('--min-q',type=int,default=1)
    p.add_argument('--max-q',type=int,default=6)
    p.add_argument('--verify-only',action='store_true')
    args=p.parse_args()
    if args.verify_only:print('Verified',len(verified_registry(args.registry)['groups']),flush=True)
    else:build(args.registry,args.min_q,args.max_q)
