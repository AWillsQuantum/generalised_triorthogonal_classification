"""Explicit n32, intrinsic15 unit-check witness; no tensor graph is built."""
from itertools import combinations,combinations_with_replacement
import hashlib
import json
from pathlib import Path

from audit import rank


def main():
    monomials=[(i,) for i in range(5)]+list(combinations(range(5),2))
    logical=[sum(int(all(point>>i&1 for i in monomial))<<point for point in range(32)) for monomial in monomials]
    unit=(1<<32)-1;rows=logical+[unit]
    assert rank(rows)==16 and all((a&b).bit_count()%2==0 for a,b in combinations_with_replacement(rows,2))
    columns={tuple((row>>j)&1 for row in rows) for j in range(32)};assert len(columns)==32
    pairs=list(combinations_with_replacement(logical,2))
    contractions=[sum(((row&a&b).bit_count()%2)<<i for i,(a,b) in enumerate(pairs)) for row in logical]
    assert rank(contractions)==15
    prefix=0;live=[]
    for j in range(32):prefix|=1<<j;live.append(rank(row&prefix for row in rows))
    assert max(live)==16
    result=dict(schema='d2-explicit-unit-check-witness-v1',n=32,r=1,k=15,intrinsic_k=15,N=16,w=16,d_Z=2,
        error_coefficient=496,logical_rows=logical,check_rows=[unit],monomials=monomials,
        generator_matrix_rows=[''.join(str(row>>j&1) for j in range(32)) for row in rows],
        proof='Evaluation of degree<=2 squarefree monomials on F2^5 is self-orthogonal because every pair product uses<=4 variables. Linear rows distinguish all columns. The cubic contraction rank is15, independently checked. Unit-H width equalsN=16.',
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        canonicalization_status='Not attempted; this fixture proves that intrinsic dimension15 occurs at n32.')
    out=Path(__file__).with_name('n32-rm2-fixture.json');assert not out.exists();out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k] for k in ('n','r','k','intrinsic_k','N','w','d_Z','error_coefficient')}))


if __name__=='__main__':main()
