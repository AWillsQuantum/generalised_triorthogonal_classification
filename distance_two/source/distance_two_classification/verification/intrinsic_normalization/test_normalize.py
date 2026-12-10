"""Exercise the abstract coefficient reader and invariant keys against physical row changes."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import subprocess
import sys

HERE=Path(__file__).resolve().parent
D2=HERE.parents[1]
sys.path.insert(0,str(D2/'verification/spanning_tensor'))
from prove_groups import combine, extend, projected_slices


def pack(rows):
    bits=[]
    for c,x in enumerate(rows):
        bits.append(x.bit_count()&1)
        bits.extend((x&y).bit_count()&1 for y in rows[:c])
        bits.extend((x&rows[a]&rows[b]).bit_count()&1 for a in range(c) for b in range(a+1,c))
    return [sum(v<<j for j,v in enumerate(bits[start:start+64])) for start in range(0,len(bits),64)]


def intrinsic(raw):
    seen={};rows=raw['logical_rows']
    chosen=[r for r,x in zip(rows,projected_slices(rows),strict=True) if extend(seen,x)]
    assert len(chosen)==raw['intrinsic_k']
    return chosen


def worker(cases,only=False):
    data=''.join(' '.join(map(str,[len(rows),*pack(rows)]))+'\n' for rows in cases)
    cmd=[str(HERE/'normalize')]+(['--select-only'] if only else [])
    out=subprocess.run(cmd,input=data,capture_output=True,check=True,text=True,timeout=180)
    results=[json.loads(x) for x in out.stdout.splitlines()]
    assert len(cases)==len(results)
    return results


def main():
    p=argparse.ArgumentParser();p.add_argument('--only',action='store_true');p.add_argument('--seed',type=int,default=4149)
    p.add_argument('--output',required=True,type=Path);p.add_argument('--samples',type=int,default=8)
    p.add_argument('files',nargs='+',type=Path);a=p.parse_args();rng=random.Random(a.seed)
    records=[]
    for file in a.files:
        if file.suffix=='.jsonl':
            raw=[json.loads(line) for line in file.open()];raw=[r for r in raw if r.get('kind')=='raw_candidate']
            chosen=sorted(rng.sample(range(len(raw)),min(len(raw),a.samples)))
            records.extend((str(file),i,intrinsic(raw[i])) for i in chosen)
        else:
            r=json.loads(file.read_bytes());records.append((str(file),0,intrinsic(r)))
    cases=[]
    for _,_,orig in records:
        changed=orig.copy();q=len(orig)
        for _ in range(5*q):
            if q<2:break
            i,j=rng.sample(range(q),2);changed[i]^=changed[j]
        rng.shuffle(changed);cases.extend([orig,changed])
    results=worker(cases,a.only);logs=[]
    for i,(file,index,rows) in enumerate(records):
        u,v=results[2*i:2*i+2]
        assert {k:x for k,x in u.items() if k not in ('basis','checked_bliss_peak_words')}=={k:x for k,x in v.items() if k not in ('basis','checked_bliss_peak_words')}
        if 'basis' in u:
            for item,physical in [(u,cases[2*i]),(v,cases[2*i+1])]:
                basis=item['basis'];pivots={}
                assert len(basis)==len(physical) and all(0<w<1<<len(physical) and extend(pivots,w) for w in basis)
                assert item['words']==pack([combine(physical,w) for w in basis])
        logs.append(dict(source=file,index=index,q=len(rows),canonical=u,transformed=v))
    a.output.write_text(json.dumps(dict(status='PASS',mode='invariant selection only' if a.only else 'canonical graph when bounded',
        binary_sha256=hashlib.sha256((HERE/'normalize').read_bytes()).hexdigest(),seed=a.seed,records=logs),indent=2)+'\n')
    print([(r['q'],r['canonical']['initial_points'],r['canonical']['primal_points']) for r in logs])
if __name__=='__main__':main()
