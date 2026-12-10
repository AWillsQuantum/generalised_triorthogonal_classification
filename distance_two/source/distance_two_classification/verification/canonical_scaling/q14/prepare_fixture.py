"""Prepare and verify a real length-30 intrinsic-14 witness, without a graph."""
import hashlib
from itertools import combinations, combinations_with_replacement
import json
from math import comb
from pathlib import Path
import random
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from centroid_linear import centroid_algebra


def rank(rows):
    pivots={}
    for value in rows:
        while value:
            p=value.bit_length()-1
            if p not in pivots:
                pivots[p]=value
                break
            value^=pivots[p]
    return len(pivots)


def contractions(rows):
    return [sum(((a&b&c).bit_count()%2)<<i for i,c in enumerate(rows))
            for a,b in combinations_with_replacement(rows,2)]


def main():
    q=14;half=15;n=30;unit=(1<<n)-1
    rng=random.Random(20261214)
    for attempt in range(1,1001):
        a=[1<<i for i in range(half)]
        for _ in range(40*half):
            v=rng.getrandbits(half)
            if v.bit_count()%2:v^=1
            a=[row^v if (row&v).bit_count()%2 else row for row in a]
        assert all((x&y).bit_count()%2==(i==j) for i,x in enumerate(a) for j,y in enumerate(a))
        labels=[(1<<i)|(a[i]<<half) for i in range(q)]
        full=labels+[unit]
        columns=[sum(((row>>j)&1)<<i for i,row in enumerate(full)) for j in range(n)]
        if len(set(columns))==n and rank(contractions(labels))==q:break
    else:raise AssertionError('No suitable deterministic sample')
    assert rank(full)==half and rank(labels)==q
    assert all((x&y).bit_count()%2==0 for x in full for y in full)
    assert all((column>>q)==1 for column in columns)
    coefficient=comb(n,2)
    changed=labels[:];basis=[1<<i for i in range(q)]
    changes=[]
    for _ in range(40*q):
        i,j=rng.sample(range(q),2)
        changed[i]^=changed[j];basis[i]^=basis[j];changes.append([i,j])
    assert rank(basis)==q and rank(contractions(changed))==q
    permutation=list(range(n));rng.shuffle(permutation)
    changed=[sum(((row>>column)&1)<<j for j,column in enumerate(permutation)) for row in changed]
    _,_,centroid=centroid_algebra(labels)
    assert centroid['idempotent_space_dimension']==1
    s=1<<q;lines=(s-1)*(s-2)//6
    graph=dict(vertices=3*(s-1)+1+lines,edges=(s-1)*s//2+2*(s-1)+4*lines,
               line_vertices=lines,diagonal_vertices=s-1,primal_vertices=s-1,dual_vertices=s)
    graph['adjacency_entries']=2*graph['edges']
    graph['maximum_degree_upper_bound']=lines+s-1+s//2
    assert graph['vertices']<1<<31 and graph['adjacency_entries']<1<<31
    bits=q+comb(q,2)+comb(q,3)
    result=dict(schema='d2-real-unit-q14-fixture-v1',status='PASS',
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                seed=20261214,sample_attempts=attempt,n=n,k=q,r=1,intrinsic_k=q,N=half,w=half,
                d_Z=2,error_coefficient=coefficient,logical_rows=labels,check_rows=[unit],
                generator_matrix_rows=[format(row,f'0{n}b')[::-1] for row in full],
                basis_changed_and_permuted_rows=changed,basis_changes=changes,
                new_basis_in_old_coordinates=basis,column_permutation_0based=permutation,
                centroid=centroid,graph=graph,tensor_coefficient_bits=bits,key_words=(bits+63)//64,
                final_word_bits=(bits-1)%64+1,canonical_key_status='NOT COMPUTED: cluster benchmark pending',
                exact_width_proof='At the last input, full-prefix rank=N and remaining unit-check rank=r=1, so w>=N; every order has w<=N.')
    (HERE/'fixture30.json').write_text(json.dumps(result,indent=2)+'\n')
    source='#pragma once\n#include <cstdint>\n#include <vector>\n'
    for name,values in [('fixture_labels',labels),('fixture_changed',changed)]:
        source+='inline const std::vector<std::uint64_t> '+name+'={'+','.join(map(str,values))+'};\n'
    (HERE/'fixture30.hpp').write_text(source)
    print(json.dumps({k:result[k] for k in ('status','sample_attempts','n','k','d_Z','error_coefficient','N','w','centroid','graph')}))


if __name__=='__main__':main()
