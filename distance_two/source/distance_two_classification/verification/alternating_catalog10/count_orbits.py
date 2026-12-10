"""Count binary alternating trilinear form orbits by the conjugacy classes of GL(n,2)."""
import argparse
from collections import Counter
from functools import cache
from itertools import combinations, product
import json
from math import prod
from pathlib import Path
import hashlib


def polynomial_product(f,g):
    result=0
    while g:
        low=g&-g;result^=f<<(low.bit_length()-1);g^=low
    return result


def remainder(f,g):
    while f.bit_length()>=g.bit_length():
        f^=g<<(f.bit_length()-g.bit_length())
    return f


def irreducibles(n):
    found=[]
    for d in range(1,n+1):
        for f in range((1<<d)+1,1<<(d+1),2):
            if all(remainder(f,g) for g in found if 2*(g.bit_length()-1)<=d):found.append(f)
    return found


def partitions(n, maximum=None):
    if n==0:
        yield ()
        return
    for m in range(min(n,n if maximum is None else maximum),0,-1):
        for rest in partitions(n-m,m):yield (m,)+rest


def class_types(n,polys):
    def build(start,remaining,parts):
        if not remaining:
            yield tuple(parts);return
        for i in range(start,len(polys)):
            f=polys[i];d=f.bit_length()-1
            if d>remaining:break
            for size in range(1,remaining//d+1):
                for part in partitions(size):
                    parts.append((f,part))
                    yield from build(i+1,remaining-d*size,parts)
                    parts.pop()
    yield from build(0,n,[])


def centralizer(parts):
    result=1
    for f,part in parts:
        d=f.bit_length()-1
        exponent=d*sum(sum(v>=i for v in part)**2 for i in range(1,max(part)+1))
        for count in Counter(part).values():
            for j in range(1,count+1):
                result*=(1<<(d*j))-1
                exponent-=d*j
        assert exponent>=0;result<<=exponent
    return result


@cache
def companion_columns(f,size):
    g=1
    for _ in range(size):g=polynomial_product(g,f)
    d=g.bit_length()-1
    return tuple(1<<(i+1) for i in range(d-1))+(g^(1<<d),)


def columns(parts):
    out=[]
    for f,part in parts:
        for size in part:
            offset=len(out);out.extend(c<<offset for c in companion_columns(f,size))
    return out


def rank(rows):
    pivots={}
    for x in rows:
        while x:
            bit=x.bit_length()
            if bit not in pivots:pivots[bit]=x;break
            x^=pivots[bit]
    return len(pivots)


@cache
def triples(n):
    return tuple(combinations(range(n),3))


@cache
def wedge_labels(n):
    return {tuple(sorted(t)):1<<i for i,t in enumerate(triples(n))}


def fixed_dimension(a):
    n=len(a);trip=triples(n);lookup=wedge_labels(n)
    supports=[[i for i in range(n) if v>>i&1] for v in a]
    rows=[]
    for i,(x,y,z) in enumerate(trip):
        v=1<<i
        for pos in product(supports[x],supports[y],supports[z]):
            if len(set(pos))==3:v^=lookup[tuple(sorted(pos))]
        rows.append(v)
    return len(trip)-rank(rows)


def count(n):
    g=prod((1<<n)-(1<<i) for i in range(n))
    total=0;weighted=0;types=0;distribution=Counter()
    for parts in class_types(n,irreducibles(n)):
        c=centralizer(parts);assert g%c==0
        matrix=columns(parts);assert len(matrix)==rank(matrix)==n
        fixed=fixed_dimension(matrix);size=g//c
        distribution[fixed]+=size;weighted+=size<<fixed;total+=size;types+=1
    assert total==g and weighted%g==0
    return dict(dimension=n,group_order=g,conjugacy_classes=types,matrix_count=total,
                fixed_dimension_distribution=distribution,orbits=weighted//g)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('output',type=Path)
    args=parser.parse_args();assert __debug__ and not args.output.exists()
    values=[count(n) for n in range(1,11)]
    assert values[8]['orbits']==349 and values[9]['orbits']==3691561
    result=dict(status='PASS',method='rational canonical forms, exterior-cube fixed points and Burnside averaging',
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),levels=values)
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print([(r['dimension'],r['conjugacy_classes'],r['orbits']) for r in values])


if __name__=='__main__':main()
