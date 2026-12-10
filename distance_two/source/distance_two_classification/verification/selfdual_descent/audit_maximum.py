"""Direct small-space audit of the general maximum-N decomposition theorem."""
from collections import Counter
from itertools import combinations_with_replacement
import hashlib
import json
from pathlib import Path
import time

from audit import rank, rref_subspaces

HERE = Path(__file__).resolve().parent


def apply(vector, basis):
    answer = 0
    for i, row in enumerate(basis):
        if vector >> i & 1:
            answer ^= row
    return answer


def check(n, rows, checks):
    k, r = len(rows)-len(checks), len(checks)
    blocks = {}
    for j in range(n):
        syndrome = sum(((h >> j)&1) << i for i, h in enumerate(checks))
        assert syndrome
        blocks[syndrome] = blocks.get(syndrome, 0) | 1 << j
    assert all(mask.bit_count() % 2 == 0 for mask in blocks.values())
    for mask in blocks.values():
        projected = [row & mask for row in rows]
        assert rank(rows+projected) == len(rows)
        assert rank(projected) == mask.bit_count()//2
        assert all((a & b).bit_count() % 2 == 0 for a,b in combinations_with_replacement(projected, 2))
    order = [j for mask in blocks.values() for j in range(n) if mask >> j & 1]
    prefix, suffix = 0, (1 << n)-1
    widths = []
    for j in order:
        prefix |= 1 << j
        widths.append(rank(row & prefix for row in rows)+rank(h & suffix for h in checks)-r)
        suffix ^= 1 << j
    assert max(widths) == k+1


def main():
    started = time.monotonic()
    tested, valid = Counter(), Counter()
    dependent = 0
    for n in (2, 4, 6):
        N = n//2
        for rows in rref_subspaces(n, N):
            for r in range(1, N+1):
                for coefficients in rref_subspaces(N, r):
                    checks = [apply(v, rows) for v in coefficients]
                    tested[n] += 1
                    support = 0
                    for h in checks:
                        support |= h
                    if support != (1 << n)-1:
                        continue
                    if any((h & a & b).bit_count() % 2 for h in checks for a,b in combinations_with_replacement(rows, 2)):
                        continue
                    check(n, rows, checks)
                    valid[n] += 1
                    dependent += len({sum(((h >> j)&1) << i for i,h in enumerate(checks)) for j in range(n)}) > r
    logical = [0x333, 0x555]
    checks = [0xf0f, 0xff0]
    rows = logical+checks
    assert rank(rows) == 4
    assert all((h & a & b).bit_count() % 2 == 0 for h in checks for a,b in combinations_with_replacement(rows, 2))
    columns = [sum(((row >> j)&1) << i for i,row in enumerate(rows)) for j in range(12)]
    assert len(set(columns)) == 12 and all(v >> 2 for v in columns)
    assert all((logical[0] & logical[1] & mask).bit_count() % 2 == 1 for mask in (0xf, 0xf0, 0xf00))
    result = dict(status='PASS', source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  helper_sha256=hashlib.sha256((HERE/'audit.py').read_bytes()).hexdigest(),
                  all_nested_flags_tested=dict(tested), valid_maximum_flags=dict(valid),
                  valid_dependent_syndrome_flags=dependent,
                  lower_dimension_nonextendible_projective_example=dict(n=12, logical_rows=logical, check_rows=checks,
                                                                       N=4, k=2, common_form_rank=2, d_Z=2),
                  elapsed_seconds=time.monotonic()-started)
    output = HERE/'audit-maximum.json'
    if output.exists():
        raise ValueError('Do not overwrite existing evidence')
    output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
