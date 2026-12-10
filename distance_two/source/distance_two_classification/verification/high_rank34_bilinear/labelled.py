"""Count every projective isotropic labelled subspace in a rank-eight residual quotient."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
import json
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RESULT = ROOT/"results/high-rank34-bilinear"


def calculate(rec):
    h = rec["check_rows"]
    q = rec["analysis"]["quotient_basis"]
    d = len(q)
    n = 34
    assert d <= 12
    size = 1 << d
    all_vectors = (1 << size) - 1
    # Bit t of character[c] is the binary dot product of t and c.
    single = [sum(1 << t for t in range(size) if t & (1 << b)) for b in range(d)]
    character = [0] * size
    lifts = [0] * size
    for x in range(1,size):
        low = x & -x
        character[x] = character[x^low] ^ single[low.bit_length()-1]
        lifts[x] = lifts[x^low] ^ q[low.bit_length()-1]
    def columns(rows):
        return [sum((v>>j&1)<<i for i,v in enumerate(rows)) for j in range(n)]
    checks, logical = columns(h), columns(q)
    differences = {logical[i]^logical[j] for i,j in combinations(range(n),2) if checks[i]==checks[j]}
    assert 0 not in differences
    separation = [character[z] for z in sorted(differences)]
    orthogonal = []
    for row in lifts:
        allowed = all_vectors
        for check in h:
            c = sum(((v&row&check).bit_count()&1)<<i for i,v in enumerate(q))
            allowed &= ~character[c]
        orthogonal.append(allowed)
    # Extend in increasing leading-coordinate order with the old pivot
    # coordinates zero. These are precisely the reduced bases, each once.
    after = [(all_vectors ^ ((1 << (1 << (b+1))) - 1)) & ~single[b] for b in range(d)]
    counts = Counter()
    visits = 0
    trial = RESULT/"labelled"
    trial.mkdir(exist_ok=True)
    dest = trial/f"h{rec['index']:08d}.bin"
    with dest.with_suffix(".writing").open("wb") as out:
        def visit(allowed, active, rows):
            nonlocal visits
            visits += 1
            if not active:
                assert 1 <= len(rows) <= 9
                counts[len(rows)] += 1
                out.write(struct.pack(">B"+"H"*len(rows),len(rows),*rows))
            if any(not (allowed & separation[i]) for i in active):
                return
            remaining = allowed
            while remaining:
                t = remaining&-remaining
                x = t.bit_length()-1
                remaining ^= t
                pending = tuple(i for i in active if not t & separation[i])
                visit(allowed & orthogonal[x] & after[x.bit_length()-1],pending,(*rows,x))
        visit(all_vectors ^ 1,tuple(range(len(separation))),())
    dest.with_suffix(".writing").replace(dest)
    raw = RESULT/"residual-native"/f"h{rec['index']:08d}.jsonl"
    expected = {row["k"]:row["weighted_projective"] for row in map(json.loads,raw.open())
                if row["kind"]=="projective_census"}
    assert all(counts[k]==expected.get(k,0) for k in range(1,d+1))
    print(rec["index"],visits,sum(counts.values()),flush=True)
    return dict(index=rec["index"],visits=visits,projective_by_dimension=counts,
                physical_coefficients=str(dest.relative_to(ROOT)))


if __name__=="__main__":
    assert __debug__
    groups=[r for r in json.loads((RESULT/"residual-domain.json").read_bytes()) if r["retained"]]
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(calculate,groups))
    (RESULT/"labelled-census.json").write_text(json.dumps(rows,sort_keys=True,indent=2)+"\n")
