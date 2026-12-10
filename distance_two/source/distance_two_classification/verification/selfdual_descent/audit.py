"""Independent counts for check spaces with linearly independent syndrome blocks.

No production module is imported. Two Mobius inversions and direct binary RREF
enumeration are compared; large lengths use the exact formulas only.
"""
from collections import Counter
from functools import cache
from itertools import combinations, product
import hashlib
import json
from math import prod
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent


@cache
def gaussian(n, k):
    if not 0 <= k <= n:
        return 0
    if k == 0 or k == n:
        return 1
    return gaussian(n-1, k-1)+(1 << k)*gaussian(n-1, k)


def mobius(d):
    return (-1)**d * (1 << (d*(d-1)//2))


def surjections(n, d):
    if d > n:
        return 0
    return prod((1 << n)-(1 << j) for j in range(d))


@cache
def isotropic(m, k):
    if not 0 <= k <= m:
        return 0
    return gaussian(m, k)*prod((1 << j)+1 for j in range(m-k+1, m+1))


@cache
def projection_count_domain(q, dimensions):
    numerator = sum(gaussian(q, s)*mobius(s)*prod(surjections(q-s, d) for d in dimensions)
                    for s in range(q+1))
    value, remainder = divmod(numerator, surjections(q, q))
    assert remainder == 0 and value >= 0
    return value


@cache
def projection_count_codomain(q, dimensions):
    return sum(prod(gaussian(d, e)*mobius(d-e) for d, e in zip(dimensions, chosen))
               * gaussian(sum(chosen), q)
               for chosen in product(*(range(d+1) for d in dimensions)))


def full_counts(block_m):
    values = []
    for q in range(sum(block_m)+1):
        total = 0
        for dimensions in product(*(range(min(m, q)+1) for m in block_m)):
            a = projection_count_domain(q, dimensions)
            assert a == projection_count_codomain(q, dimensions)
            total += a*prod(isotropic(m, d) for m, d in zip(block_m, dimensions))
        values.append(total)
    assert values[-1] == prod(isotropic(m, m) for m in block_m)
    return values


def rref_subspaces(dimension, q):
    for pivots in combinations(range(dimension), q):
        nonpivots = set(range(dimension))-set(pivots)
        free = [(i, j) for i, p in enumerate(pivots) for j in sorted(nonpivots) if j > p]
        for bits in range(1 << len(free)):
            rows = [1 << p for p in pivots]
            for bit, (i, j) in enumerate(free):
                if bits >> bit & 1:
                    rows[i] |= 1 << j
            yield rows


def rank(rows):
    pivots = {}
    for v in rows:
        while v:
            p = (v & -v).bit_length()-1
            if p not in pivots:
                pivots[p] = v
                break
            v ^= pivots[p]
    return len(pivots)


def direct(block_m):
    dimension = 2*sum(block_m)
    blocks = []
    offset = 0
    for m in block_m:
        blocks.append((offset, m, (1 << (2*m))-1))
        offset += 2*m
    counts = [0]*(sum(block_m)+1)
    projection_counts = Counter()
    subspaces = 0
    for q in range(dimension+1):
        number = 0
        for rows in rref_subspaces(dimension, q):
            number += 1
            valid = True
            for offset, m, mask in blocks:
                local = [(row >> offset) & mask for row in rows]
                for a, b in combinations(local, 2):
                    parity = 0
                    for j in range(m):
                        parity ^= ((a >> (2*j)) & 1) & ((b >> (2*j+1)) & 1)
                        parity ^= ((a >> (2*j+1)) & 1) & ((b >> (2*j)) & 1)
                    if parity:
                        valid = False
                        break
                if not valid:
                    break
            if valid:
                assert q < len(counts)
                counts[q] += 1
                ds = tuple(rank((row >> offset) & mask for row in rows) for offset, _, mask in blocks)
                projection_counts[q, ds] += 1
        assert number == gaussian(dimension, q)
        subspaces += number
    assert counts == full_counts(block_m)
    for q in range(sum(block_m)+1):
        for ds in product(*(range(min(m, q)+1) for m in block_m)):
            expected = projection_count_domain(q, ds)*prod(isotropic(m, d) for m, d in zip(block_m, ds))
            assert projection_counts[q, ds] == expected
    return dict(block_half_quotient_dimensions=block_m, quotient_dimension=dimension,
                all_binary_subspaces_examined=subspaces, all_isotropic_counts=counts,
                projection_dimension_refinements_checked=len(projection_counts))


def partitions(total, minimum=8):
    if total == 0:
        yield ()
    for part in range(minimum, total+1, 2):
        for tail in partitions(total-part, part):
            yield (part, *tail)


def main():
    started = time.monotonic()
    cases = [(), (0,), (1,), (2,), (1, 1), (0, 1, 1), (1, 2), (1, 1, 1), (2, 2)]
    small = [direct(case) for case in cases]
    large = []
    for n in (26, 28, 30):
        for lengths in partitions(n):
            ms = tuple(s//2-1 for s in lengths)
            counts = full_counts(ms)
            large.append(dict(n=n, block_lengths=lengths, check_rank=len(lengths),
                              maximum_logical_dimension=sum(ms), maximum_physical_dimension=n//2,
                              all_isotropic_counts=counts,
                              maximum_count_bits=max(counts).bit_length()))
    result = dict(schema='d2-independent-block-symplectic-census-v1', status='PASS',
                  source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  counted_quantity='All multi-isotropic subspaces, including nonprojective and zero-output subspaces',
                  direct_rref_checks=small, exact_expectations=large,
                  elapsed_seconds=time.monotonic()-started)
    target = HERE/'audit.json'
    if target.exists():
        raise ValueError('Do not overwrite existing audit evidence')
    target.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(dict(status='PASS', direct_cases=len(small),
                          subspaces_examined=sum(x['all_binary_subspaces_examined'] for x in small),
                          formula_domains=len(large), elapsed_seconds=result['elapsed_seconds'])))


if __name__ == '__main__':
    main()
