"""Exhaust labelled quotient subspaces to check the new physical bit positions."""
import argparse
from collections import Counter
import hashlib
from itertools import combinations
import json
from pathlib import Path
import subprocess


def rank_basis(words):
    piv={}
    for w in words:
        for b in sorted(piv,reverse=True):
            if w>>b&1:w^=piv[b]
        if w:
            bit=w.bit_length()-1
            for b in piv:
                if piv[b]>>bit&1:piv[b]^=w
            piv[bit]=w
    return tuple(piv[k] for k in sorted(piv,reverse=True))


def space(rows):
    result=[0]
    for w in rows:result += [x^w for x in result]
    return result


def quotient(n,h):
    constraints=rank_basis([a&b for i,a in enumerate(h) for b in h[i:]])
    pivots={w.bit_length()-1:w for w in constraints};ker=[]
    for bit in range(n):
        if bit in pivots:continue
        w=1<<bit
        for i,row in sorted(pivots.items()):
            if (row&w).bit_count()%2:w|=1<<i
        assert all((w&row).bit_count()%2==0 for row in constraints)
        ker.append(w)
    b=rank_basis(h);ret=[]
    for w in ker:
        t=rank_basis([*b,w])
        if len(t)>len(b):b=t;ret.append(w)
    assert len(b)==n-len(constraints)
    return ret


def label_counts(n,h,maximum):
    q=quotient(n,h);assert len(q)<=10
    reps=space(q);levels={()};counts=[]
    for k in range(1,maximum+1):
        next_level=set()
        for parent in levels:
            for w in range(1,len(reps)):
                child=rank_basis([*parent,w])
                if len(child)==k:next_level.add(child)
        levels={U for U in next_level if all((reps[x]&reps[y]&check).bit_count()%2==0 for i,x in enumerate(U) for y in U[i:] for check in h)}
        c=Counter(weighted_subspaces=len(levels),weighted_projective=0,weighted_nonzero=0)
        for U in levels:
            physical=[reps[x] for x in U]
            synd=[sum((w>>j&1)<<i for i,w in enumerate(h)) for j in range(n)]
            cols=[(v,tuple(x>>j&1 for x in physical)) for j,v in enumerate(synd)]
            if len(set(cols))!=n:continue
            c['weighted_projective']+=1
            nz=any((x&y&z).bit_count()%2 for x in physical for y in physical for z in physical)
            c['weighted_nonzero']+=int(len(set(synd))<n and nz)
        counts.append(dict(c))
    return counts


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('worker',type=Path)
    p.add_argument('previous',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    fixtures={30:[895902413,204681336,50393574,15790080,1044480,2175,2040],
              31:[1431710524,806296047,201334383,53680608,16711680,34800,32640]}
    out=[]
    for length,h in fixtures.items():
        def run(bin,n,c):return subprocess.check_output([str(bin.resolve()),str(n),'3',*map(str,c)],timeout=120)
        assert run(a.worker,length,h)==run(a.previous,length,h)
        n=length+2
        # Add equal syndromes at the two new coordinates; every mixed check parity is unchanged.
        new_syndrome={30:6,31:10}[length]
        h=[w|(((new_syndrome>>i)&1)*(3<<length)) for i,w in enumerate(h)]
        for variant,rows in [('natural',h),('reversed',[int(f'{w:0{n}b}'[::-1],2) for w in h])]:
            table=label_counts(n,rows,3);data=run(a.worker,n,rows);stream=[json.loads(s) for s in data.splitlines()]
            census=[x for x in stream if x['kind']=='census']
            assert len(census)==3 and sum(row['weighted_nonzero'] for row in table)>0
            for i,(counts,record) in enumerate(zip(table,census,strict=True)):
                assert all(record[key]==v for key,v in counts.items()),(counts,record)
                assert record['k']==i+1 and record['n']==n
            out.append(dict(n=n,variant=variant,check_rows=rows,quotient=len(quotient(n,rows)),all_labelled_counts=table,
                            candidates=sum(r['nonzero_representatives'] for r in census),
                            native_sha256=hashlib.sha256(data).hexdigest()))
    a.output.write_text(json.dumps(dict(status='PASS',scope='All labelled subspaces through k=3 in each high-bit test domain and original n=30/31 byte regressions',
        worker_sha256=hashlib.sha256(a.worker.read_bytes()).hexdigest(),tests=out),indent=2)+'\n')
    print([(x['n'],x['variant'],x['candidates']) for x in out])


if __name__=='__main__':main()
