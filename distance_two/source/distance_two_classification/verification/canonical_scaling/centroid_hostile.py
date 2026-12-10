"""Hostile centroid checks: extension fields, repeated blocks and radicals."""
import hashlib
from itertools import combinations
import json
from pathlib import Path
import random
import time
from centroid_linear import (basis, kernel, reduce, combine, columns, multiply,
                             centroid_algebra, decompose, tensor, small_key)


def field_multiply(a,b,degree,polynomial):
    value=0
    while b:
        if b&1:value^=a
        b>>=1;a<<=1
        if a>>degree:a^=polynomial
    return value


def field_form(degree):
    polynomials={2:0b111,3:0b1011,4:0b10011,5:0b100101}
    polynomial=polynomials[degree]
    def mul(a,b):return field_multiply(a,b,degree,polynomial)
    # Verify the purported field rather than assume polynomial irreducibility.
    for a in range(1,1<<degree):
        assert len({mul(a,b) for b in range(1<<degree)})==1<<degree
    def trace(a):
        value=0
        for _ in range(degree):value^=a;a=mul(a,a)
        assert value in (0,1)
        return value
    q=3*degree;support=set()
    for i in range(degree):
        for j in range(degree):
            for k in range(degree):
                if not trace(mul(mul(1<<i,1<<j),1<<k)):continue
                mask=(1<<i)|(1<<(degree+j))|(1<<(2*degree+k))
                v=mask
                while v:
                    if v in support:support.remove(v)
                    else:support.add(v)
                    v=(v-1)&mask
    labels=[sum(((v>>i)&1)<<j for j,v in enumerate(sorted(support))) for i in range(q)]
    actual=tensor(labels)
    for i in range(q):
        for j in range(q):
            for k in range(q):
                expected=trace(mul(mul(1<<(i%degree),1<<(j%degree)),1<<(k%degree))) if len({i//degree,j//degree,k//degree})==3 else 0
                assert actual[i][j][k]==expected
    return labels


def direct_sum(blocks):
    rows=[];offset=0
    for block in blocks:
        rows.extend(row<<offset for row in block)
        offset+=max(map(int.bit_length,block))
    return rows


def canonical_spans(blocks):
    return sorted(tuple(basis(block)) for block in blocks)


def mixed(rows,rng):
    rows=rows[:]
    for _ in range(80*len(rows)):
        i,j=rng.sample(range(len(rows)),2);rows[i]^=rows[j]
    return rows


def split_planted(rows,dimensions):
    blocks=[];start=0
    for dim in dimensions:blocks.append(rows[start:start+dim]);start+=dim
    assert start==len(rows)
    return blocks


def intrinsic(rows):
    q=len(rows);t=tensor(rows)
    radical=kernel([sum(t[i][j][k]<<i for i in range(q)) for j in range(q) for k in range(q)],q)
    span=basis(radical);complement=[]
    for i in range(q):
        if reduce(1<<i,span):
            complement.append(1<<i);span=basis(span+[1<<i])
    assert len(span)==q
    return [combine(rows,c) for c in complement],[combine(rows,c) for c in radical]


def main():
    start=time.perf_counter();rng=random.Random(20261301);field_records=[]
    fields={degree:field_form(degree) for degree in range(2,6)}
    for degree,rows in fields.items():
        for trial in range(4):
            changed=mixed(rows,rng)
            centre,idempotents,record=centroid_algebra(changed)
            assert len(centre)==degree and len(idempotents)==1
            q=len(rows)
            for coefficients in range(1,1<<degree):
                element=combine(centre,coefficients)
                assert len(basis(columns(element,q)))==q
            leaves,proof=decompose(changed)
            assert len(leaves)==1
            field_records.append(dict(field_degree=degree,trial=trial,**record))
    # Controlled-S is the nonalternating two-dimensional trace-product field
    # example. Its centroid is F4, not the split algebra F2 x F2.
    cs=[0b101,0b110];centre,idempotents,record=centroid_algebra(cs)
    assert len(centre)==2 and len(idempotents)==1
    assert all(len(basis(columns(combine(centre,c),2)))==2 for c in (1,2,3))
    repeated=[]
    cc=[0b1010101,0b1100110,0b1111000]
    families=[([cc,cc,cc,cc],[3,3,3,3]),
              ([fields[2],fields[2]],[6,6]),
              ([fields[2],fields[3]],[6,9]),
              ([fields[3],fields[3]],[9,9]),
              ([cs,cs,cc,cc],[2,2,3,3])]
    for blocks,dimensions in families:
        original=direct_sum(blocks)
        expected=canonical_spans(split_planted(original,dimensions))
        for trial in range(4):
            changed=mixed(original,rng);leaves,proof=decompose(changed)
            assert canonical_spans(leaves)==expected
            repeated.append(dict(dimensions=dimensions,trial=trial,
                                 recovered_dimensions=sorted(map(len,leaves)),
                                 centroid_dimension=proof[0]['centroid_dimension'],
                                 idempotent_space_dimension=proof[0]['idempotent_space_dimension']))
    radicals=[]
    for blocks,dimensions in families:
        core=direct_sum(blocks);offset=max(map(int.bit_length,core))
        enlarged=core+[3<<offset,3<<(offset+2),3<<(offset+4)]
        assert len(basis(enlarged))==len(enlarged)
        for trial in range(4):
            changed=mixed(enlarged,rng);quotient,radical=intrinsic(changed)
            assert len(radical)==3 and len(quotient)==len(core)
            leaves,proof=decompose(quotient)
            r_basis=basis(radical)
            recovered=canonical_spans([[reduce(row,r_basis) for row in leaf] for leaf in leaves])
            expected=canonical_spans([[reduce(row,r_basis) for row in block] for block in split_planted(core,dimensions)])
            assert recovered==expected
            radicals.append(dict(core_dimensions=dimensions,radical_dimension=3,trial=trial))
    # Small component canonical ordering is tested independently of span order.
    block_order=[]
    small_blocks=[cs,cc,cs,[1],cc]
    expected=None
    for trial in range(8):
        rng.shuffle(small_blocks);changed=mixed(direct_sum(small_blocks),rng)
        leaves,_=decompose(changed);key=sorted(small_key(leaf) for leaf in leaves)
        if expected is None:expected=key
        assert key==expected
        block_order.append(key)
    local=Path(__file__).parent
    result=dict(status='PASS',extension_field_tests=field_records,
                nonalternating_F4_test=record,repeated_and_mixed_block_tests=repeated,
                radical_quotient_tests=radicals,canonical_block_order_tests=len(block_order),
                elapsed_seconds=time.perf_counter()-start,
                source_sha256={name:hashlib.sha256((local/name).read_bytes()).hexdigest() for name in ('centroid_linear.py','centroid_hostile.py')})
    (local/'centroid-hostile.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(status='PASS',field_tests=len(field_records),mixed_block_tests=len(repeated),radical_tests=len(radicals),canonical_order_tests=len(block_order),seconds=result['elapsed_seconds'])))


if __name__=='__main__':main()
