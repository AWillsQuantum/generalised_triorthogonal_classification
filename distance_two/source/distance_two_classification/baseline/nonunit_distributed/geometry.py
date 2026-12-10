"""Independent finite geometry for the n28/r3 distributed pilot."""
from collections import Counter
from functools import lru_cache
from itertools import combinations_with_replacement,product
from math import factorial,prod


def rank(rows):
    pivots={}
    for row in rows:
        while row:
            bit=row.bit_length()-1
            if bit in pivots:row^=pivots[bit]
            else:pivots[bit]=row;break
    return len(pivots)


@lru_cache(maxsize=128)
def properties(n,checks):
    assert n==28 and len(checks)==3 and rank(checks)==3
    assert all(isinstance(h,int) and 0<h<1<<n for h in checks)
    for a,b,c in combinations_with_replacement(checks,3):
        assert (a&b&c).bit_count()%2==0
    words=[0]
    for h in checks:words += [v^h for v in words]
    assert min(v.bit_count() for v in words[1:])>=8
    multiplicities=Counter(sum(((h>>j)&1)<<i for i,h in enumerate(checks)) for j in range(n))
    assert 0 not in multiplicities
    linear=0
    for images in product(range(1,8),repeat=3):
        if rank(images)!=3:continue
        def image(s):
            result=0
            for i,v in enumerate(images):
                if s>>i&1:result^=v
            return result
        linear += all(multiplicities[s]==multiplicities[image(s)] for s in range(1,8))
    order=linear*prod(factorial(m) for m in multiplicities.values())
    equations=list(checks)+[a&b for a,b in combinations_with_replacement(checks,2)]
    return dict(n=n,r=3,checks=list(checks),support_order=order,
                quotient_dimension=n-rank(equations)-3,
                error_coefficient=sum(m*(m-1)//2 for m in multiplicities.values()),
                syndrome_multiplicities=dict(sorted(multiplicities.items())),
                syndrome_linear_automorphisms=linear)


def validate_header(header):
    data=properties(header['n'],tuple(header['checks']))
    assert all(header[key]==data[key] for key in ('n','r','checks','support_order','quotient_dimension'))
    assert 0<=header['q']<=header['quotient_dimension']
    return data
