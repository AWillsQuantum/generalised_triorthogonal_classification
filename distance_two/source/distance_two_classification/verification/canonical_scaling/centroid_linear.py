"""Exact polynomial-size idempotent reduction for nondegenerate trilinear forms.

The centroid is commutative for a nondegenerate symmetric trilinear form.
Its Frobenius map X->X^2 is therefore F2-linear: idempotents are the kernel
of Frobenius minus identity. No enumeration of centroid elements is needed.
"""
import hashlib
from itertools import combinations, permutations
import json
from pathlib import Path
import random
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'pruning'))
from independent_filters import basis, kernel, reduce


def combine(rows, coefficient):
    result=0
    for i,row in enumerate(rows):
        if coefficient>>i&1:result^=row
    return result


def columns(matrix,q):
    return [sum(((matrix>>(i*q+j))&1)<<i for i in range(q)) for j in range(q)]


def from_columns(cols,q):
    return sum(((cols[j]>>i)&1)<<(i*q+j) for i in range(q) for j in range(q))


def multiply(a,b,q):
    ac=columns(a,q)
    return from_columns([combine(ac,col) for col in columns(b,q)],q)


def tensor(labels):
    return [[[(a&b&c).bit_count()%2 for c in labels] for b in labels] for a in labels]


def centroid_algebra(labels):
    q=len(labels);t=tensor(labels)
    radical_constraints=[sum(t[i][j][k]<<i for i in range(q)) for j in range(q) for k in range(q)]
    assert not kernel(radical_constraints,q), 'Take the intrinsic quotient before centroid reduction'
    equations=[]
    for i in range(q):
        for j in range(q):
            for k in range(q):
                equation=0
                for out in range(q):
                    if t[out][j][k]:equation^=1<<(out*q+i)
                    if t[i][out][k]:equation^=1<<(out*q+j)
                equations.append(equation)
    centre=kernel(equations,q*q)
    identity=sum(1<<(i*q+i) for i in range(q))
    assert reduce(identity,basis(centre))==0
    # An independent numerical check of the algebraic lemma used below.
    for a,b in combinations(centre,2):
        assert multiply(a,b,q)==multiply(b,a,q)
    images=[multiply(a,a,q)^a for a in centre]
    frobenius_equations=[sum(((image>>j)&1)<<i for i,image in enumerate(images)) for j in range(q*q)]
    idem_coefficients=kernel(frobenius_equations,len(centre))
    idempotents=[combine(centre,c) for c in idem_coefficients]
    assert reduce(identity,basis(idempotents))==0
    assert all(multiply(e,e,q)==e for e in idempotents)
    record=dict(dimension=q,centroid_dimension=len(centre),idempotent_space_dimension=len(idempotents))
    return centre,idempotents,record


def split(labels):
    q=len(labels)
    _,idempotents,record=centroid_algebra(labels)
    identity=sum(1<<(i*q+i) for i in range(q))
    nontrivial=next((e for e in idempotents if e not in (0,identity)),None)
    if nontrivial is None:
        assert len(idempotents)==1
        return None,record
    image=basis(columns(nontrivial,q))
    matrix_rows=[(nontrivial>>(i*q))&((1<<q)-1) for i in range(q)]
    null=kernel(matrix_rows,q)
    assert len(image)+len(null)==q and len(basis(image+null))==q
    left=[combine(labels,c) for c in image]
    right=[combine(labels,c) for c in null]
    assert all((a&b&c).bit_count()%2==0 for a in left for b in right for c in labels)
    record['split_dimensions']=[len(left),len(right)]
    return (left,right),record


def decompose(labels):
    children,record=split(labels)
    if children is None:return [labels],[record]
    leaves=[];records=[record]
    for child in children:
        leaf,proof=decompose(child);leaves+=leaf;records+=proof
    return leaves,records


def small_key(labels):
    q=len(labels)
    assert q<=3
    best=None
    for coeff in permutations(range(1,1<<q),q):
        if len(basis(coeff))!=q:continue
        rows=[combine(labels,c) for c in coeff]
        bits=[]
        for k in range(q):
            bits.append(rows[k].bit_count()%2)
            bits += [(rows[i]&rows[k]).bit_count()%2 for i in range(k)]
            bits += [(rows[i]&rows[j]&rows[k]).bit_count()%2 for i,j in combinations(range(k),2)]
        key=tuple(bits)
        if best is None or key<best:best=key
    return q,best


def block_tensor(q):
    labels=[0]*q;column=0
    def gate(indices):
        nonlocal column
        for mask in range(1,1<<len(indices)):
            for bit,i in enumerate(indices):
                if mask>>bit&1:labels[i]|=1<<column
            column+=1
    for i in range(q//3):gate([3*i,3*i+1,3*i+2])
    if q%3==1:gate([q-1])
    if q%3==2:gate([q-2,q-1])
    return labels


def main():
    start=time.perf_counter();rng=random.Random(12345);records=[]
    for q in range(12,17):
        original=block_tensor(q);expected=None
        for trial in range(5):
            rows=original[:]
            for _ in range(40*q):
                i,j=rng.sample(range(q),2);rows[i]^=rows[j]
            leaves,proof=decompose(rows)
            key=sorted(small_key(leaf) for leaf in leaves)
            if expected is None:expected=key
            assert key==expected
            records.append(dict(q=q,trial=trial,component_dimensions=sorted(map(len,leaves)),proof=proof))
    local=Path(__file__).parent
    sample=json.loads((local/'benchmark-q13-selfdual.json').read_text())
    leaves,proof=decompose(sample['logical_rows'])
    result=dict(status='PASS',basis_changed_decompositions=len(records),
                elapsed_seconds=time.perf_counter()-start,
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                block_tests=records,selfdual_q13=dict(component_dimensions=sorted(map(len,leaves)),proof=proof),
                interpretation='Complete exact idempotent reduction; indecomposable leaves still require a complete tensor canonicalizer.')
    (local/'centroid-linear.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='block_tests'}))


if __name__=='__main__':main()
