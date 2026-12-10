"""Independent small permutation/image controls and full supplied-catalogue replay."""
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[2]
sys.path.insert(0,str(HERE.parent))
from algebra import symplectic_quotient


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def span(rows):
    values=[0]
    for row in rows: values += [value^row for value in values]
    return values


def combine(rows,bits):
    value=0
    for i,row in enumerate(rows):
        if bits>>i&1:value^=row
    return value


def coordinates(rows):
    pivots={}
    for index,row in enumerate(rows):
        value=row;coeff=1<<index
        while value:
            bit=value.bit_length()-1
            if bit not in pivots:pivots[bit]=(value,coeff);break
            a,b=pivots[bit];value^=a;coeff^=b
        assert value,'Dependent supplied basis'
    def solve(value):
        coeff=0
        while value:
            bit=value.bit_length()-1
            assert bit in pivots,'Vector outside span'
            a,b=pivots[bit];value^=a;coeff^=b
        return coeff
    return solve


def closure(generators,width):
    identity=tuple(1<<i for i in range(width))
    found={identity};queue=[identity]
    maps=[span(g)for g in generators]
    for g in queue:
        for table in maps:
            h=tuple(table[x]for x in g)
            if h not in found: found.add(h);queue.append(h)
    return found


def execute(worker,cases):
    payload=''.join(' '.join(map(str,[n,len(D),len(Q)//2,*D,*Q]))+'\n'for n,D,Q in cases)
    run=subprocess.run([str(worker)],input=payload,text=True,capture_output=True,check=True,timeout=120)
    result=[json.loads(line)for line in run.stdout.splitlines()]
    assert len(result)==len(cases)
    return result


def check(record):
    n=record['n'];D=record['rows'];Q=record['quotient_basis'];d=len(D);q=len(Q)
    table={v:i for i,v in enumerate(span(D+Q))}
    ambient=record['ambient_basis'];unit=(1<<n)-1
    ambient_table=coordinates([unit]+ambient)
    out=set()
    for generator in record['ambient_generators']:
        coordinates(generator)
        def physical(row):return combine(ambient,combine(generator,ambient_table(row)>>1))
        for row in D: assert physical(row) in set(span(D))
        induced=tuple(table[physical(row)]>>d for row in Q)
        if induced!=tuple(1<<i for i in range(q)):out.add(induced)
    assert out==set(map(tuple,record['quotient_generators']))
    for generator in out:
        values=span(generator);assert len(set(values))==1<<q
        lifts=[span(Q)[v]for v in generator]
        assert all((a&b).bit_count()%2==int(i//2==j//2 and i!=j)for i,a in enumerate(lifts)for j,b in enumerate(lifts))
    assert record['automorphism_order']==record['quotient_image_order']*record['quotient_kernel_order']
    if q<=4: assert len(closure(record['quotient_generators'],q))==record['quotient_image_order']


def brute(record):
    n=record['n'];D=record['rows'];Q=record['quotient_basis'];words=set(span(D))
    table={v:i for i,v in enumerate(span(D+Q))};images=set();count=kernel=0
    identity=tuple(1<<i for i in range(len(Q)))
    for p in itertools.permutations(range(n)):
        def image(word):return sum(((word>>i)&1)<<p[i]for i in range(n))
        if not all(image(row)in words for row in D):continue
        count+=1;action=tuple(table[image(row)]>>len(D)for row in Q);images.add(action);kernel+=action==identity
    assert count==record['automorphism_order']
    assert kernel==record['quotient_kernel_order']
    assert len(images)==record['quotient_image_order']
    assert set(map(tuple,record['quotient_generators']))<=images
    assert closure(record['quotient_generators'],len(Q))==images
    return dict(n=n,rows=D,coordinate_permutations=math.factorial(n),automorphisms=count,image_order=len(images),kernel_order=kernel)


def main():
    started=time.monotonic();worker=HERE/'build-final/quotient';sources={};cases=[];expected=[];seen=set()
    for folder in ['rank2-blocks-t1','rank2-blocks-t2']:
        for path in sorted((BASE/'data'/folder).glob('*.json')):
            data=json.loads(path.read_bytes())
            if 'codes'not in data:continue
            sources[str(path.relative_to(BASE))]=sha(path)
            for record in data['codes']:
                key=(data['n'],tuple(sorted(span(record['rows']))))
                if key in seen:continue
                seen.add(key);cases.append((data['n'],record['rows'],record['quotient_basis']));expected.append(record['automorphism_order'])
    controls=[(n,D,symplectic_quotient(D,n))for n,D in [(4,[15]),(6,[63]),(8,[255]),(8,[255,15]),(10,[1023])]]
    records=execute(worker,cases+controls)
    assert records==execute(HERE/'build/quotient',cases+controls)
    for record in records:check(record)
    for record,order in zip(records,expected):assert record['automorphism_order']==order
    brute_controls=[brute(record)for record in records[len(cases):]if record['n']<=8]
    assert records[-1]['automorphism_order']==records[-1]['quotient_image_order']==math.factorial(10)
    # A symplectic transvection, D additions and D basis changes preserve the
    # exact groups, while exercising the caller-supplied basis convention.
    changed=[]
    for n,D,Q in cases+controls:
        D=D.copy();Q=Q.copy()
        if len(D)>1:D[0]^=D[-1]
        if Q:
            v=Q[0]^Q[-1]
            Q=[x^(v if(x&v).bit_count()%2 else 0)^D[i%len(D)]for i,x in enumerate(Q)]
        changed.append((n,D,Q))
    variants=execute(worker,changed)
    for a,b in zip(records,variants):
        check(b)
        for key in ['automorphism_order','quotient_image_order','quotient_kernel_order','marked_key']:assert a[key]==b[key]
    bad=['4 1 1 15 3 3','4 1 1 7 3 5','4 1 1 15 1 2','4 1 1 31 3 5','4 1 1 15 3 5 99','3 1 0 7']
    for line in bad:
        failed=subprocess.run([str(worker)],input=line+'\n',text=True,capture_output=True,timeout=10)
        assert failed.returncode and not failed.stdout
    receipt=dict(schema='d2-block-quotient-regression-v1',status='PASS',catalogue_cases=len(cases),native_cases=len(records)+len(variants),brute_controls=brute_controls,
                 invalid_inputs=len(bad),original_worker_field_equality=True,sources=sources,worker_sha256=sha(worker),build_sha256=sha(worker.with_suffix('.build.json')),
                 verifier_sha256=sha(Path(__file__).resolve()),algebra_input_preparer_sha256=sha(HERE.parent/'algebra.py'),seconds=time.monotonic()-started)
    output=HERE/'regression-final.json'
    with output.open('x')as f:f.write(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({k:v for k,v in receipt.items()if k!='sources'}),flush=True)


if __name__=='__main__':main()
