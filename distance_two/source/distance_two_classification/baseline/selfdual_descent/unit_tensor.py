"""Resolve and independently replay canonical tensor witnesses for a unit-check level."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import reduce
import hashlib
import json
from operator import xor
from pathlib import Path
import subprocess
import sys

from unit_level import full_mass, insert, materialize, packed, publish, sha

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'research/verification'))
from width import schedule


def replay(raw, output):
    rows=raw['logical_rows'];k=len(rows);d=raw['intrinsic_k']
    assert output['intrinsic_k']==d
    scheme=('lexicographic' if d<=6 else 'pairing-product-graph-v1' if d<=11 else
            'line-product-graph-v2' if d<=13 else 'invariant-spanning-or-line-graph-v1')
    assert output['canonicalization']==scheme and output['witness']['replay_verified']
    basis=output['witness']['basis_in_logical_rows']
    assert len(basis)==d and all(0<v<1<<k for v in basis)
    transformed=[reduce(xor,(w for j,w in enumerate(rows) if (v>>j)&1),0) for v in basis]
    pairs=[a&b for i,a in enumerate(rows) for b in rows[i:]]
    pivots={}
    for w in transformed:
        assert insert(pivots,sum((((w&ab).bit_count()&1)<<j) for j,ab in enumerate(pairs)))
    bits=[]
    for j,c in enumerate(transformed):
        bits.append(c.bit_count()&1)
        bits.extend((c&a).bit_count()&1 for a in transformed[:j])
        bits.extend((transformed[a]&transformed[b]&c).bit_count()&1 for a in range(j) for b in range(a+1,j))
    words=[sum(x<<j for j,x in enumerate(bits[i:i+64])) for i in range(0,len(bits),64)]
    assert words==output['output_words']
    return {name:output[name] for name in ('intrinsic_k','canonicalization','output_words')}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=Path)
    p.add_argument('k',type=int);p.add_argument('spec',type=Path);p.add_argument('--tensor',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--start',type=int,default=0)
    p.add_argument('--stop',type=int);p.add_argument('--workers',type=int,default=1)
    p.add_argument('--seconds',type=int,default=3600);p.add_argument('--assemble',action='store_true')
    a=p.parse_args();spec=json.loads(a.spec.read_bytes());task=spec['task'];n=task['n'];k=a.k
    assert __debug__ and 1<=k<=14 and k==task['k'] and task['r']==1 and task['check_rows']==[(1<<n)-1]
    raw_file=a.directory/f'q{k:02}-raw.jsonl';ledger=a.directory/f'q{k:02}-ledger.jsonl';proof_path=ledger.with_suffix('.proof.json')
    proof=json.loads(proof_path.read_bytes());assert (proof['n'],proof['k'],proof['mass'])==(n,k,full_mass(n,k))
    assert sha(raw_file)==proof['raw_sha256'] and sha(ledger)==proof['ledger_sha256']
    raw=[json.loads(line) for line in raw_file.open()];census=raw.pop();assert census==proof['census']
    assert len(raw)==census['nonzero_representatives'] and sum(x['orbit_size'] for x in raw)==census['weighted_nonzero']
    build=a.tensor.with_suffix('.build.json');bi=json.loads(build.read_bytes());binary=sha(a.tensor)
    assert bi['binary_sha256']==binary
    directory=a.output/f'direct-q{k:02}';directory.mkdir(parents=True,exist_ok=True)
    identity=dict(task=task,domain_sha256=spec['domain_sha256'],raw_sha256=sha(raw_file),ledger_proof_sha256=sha(proof_path),
                  tensor_sha256=binary,build_sha256=sha(build),adapter_sha256=sha(Path(__file__)),width_sha256=sha(ROOT/'research/verification/width.py'))
    publish(directory/'inputs.json',packed(identity))
    def get(index):
        single=directory/f'{index:08}.json'
        if single.exists():
            out=json.loads(single.read_bytes())
        else:
            if a.assemble:raise ValueError('Missing canonical proof for candidate '+str(index))
            candidate=raw[index]
            out=json.loads(subprocess.run([str(a.tensor.resolve()),'--witness',str(k),*map(str,candidate['logical_rows'])],
                               capture_output=True,text=True,check=True,timeout=a.seconds).stdout)
            replay(candidate,out);publish(single,packed(out))
        replay(raw[index],out)
        return out
    if not a.assemble:
        stop=len(raw) if a.stop is None else min(a.stop,len(raw))
        if a.start<0 or a.workers<1 or a.seconds<1 or a.start>len(raw):raise ValueError('Invalid work range')
        with ThreadPoolExecutor(max_workers=a.workers) as pool:
            for _ in pool.map(get,range(a.start,stop)):pass
        print(f'Verified canonical witnesses [{a.start},{stop}) of {len(raw)}',flush=True);return
    candidates=[];inventory={}
    for i,record in enumerate(raw):
        assert record['check_rows']==task['check_rows'] and materialize(record['logical_rows'],n)==(True,record['intrinsic_k'])
        assert record['d_Z']==2 and record['error_coefficient']==n*(n-1)//2
        out=get(i);canonical=replay(record,out);words=canonical['output_words']
        key=('Q' if canonical['canonicalization']=='lexicographic' else 'GQ')+str(record['intrinsic_k'])+'_'+''.join(f'{w:016x}' for w in words)
        generator=[format(w,f'0{n}b')[::-1] for w in [*record['logical_rows'],*record['check_rows']]]
        witnessed=schedule(generator,k,list(range(1,n+1)))
        assert witnessed['width']==k+1
        candidates.append(dict(record,kind='candidate',**{a:b for a,b in canonical.items() if a!='intrinsic_k'},output_id=key,
                               generator_matrix_rows=generator,N=k+1,w=k+1,schedule=witnessed))
        inventory[str(i)]=sha(directory/f'{i:08}.json')
    evidence=dict(proof=identity,canonical_file_sha256=inventory,
                  width_proof='At the last active input rank(G_prefix)=N and rank(H_suffix)=r=1; the listed schedule attains N.')
    out=dict(schema='d2-logical-task-result-v1',inputs=dict(task=task,domain_sha256=spec['domain_sha256'],mode='orbits',
               worker_sha256=proof['worker_sha256'],execution=dict(kind='selfdual-descent-direct-witness-v1',tensor_worker_sha256=binary)),
             census=census,candidates=candidates,worker_stdout_sha256=sha(raw_file),descent_evidence=evidence)
    publish(a.output/f'task-{task["index"]:06d}-orbits.json',packed(out));print(len(candidates),'records independently replayed')


if __name__=='__main__':
    main()
