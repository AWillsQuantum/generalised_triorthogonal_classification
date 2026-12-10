"""Independent small-core checks for exact-distance-two protocol domains."""
from collections import Counter
from itertools import combinations, combinations_with_replacement
import json
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / 'code/code'))
from protocol_checks import LogicalTensor, check_matrix, exact_distance_and_coefficient


def row_basis(rows):
    pivots = {}
    for row in rows:
        for p in sorted(pivots, reverse=True):
            if row >> p & 1:
                row ^= pivots[p]
        if row:
            p = row.bit_length() - 1
            for q in pivots:
                if pivots[q] >> p & 1:
                    pivots[q] ^= row
            pivots[p] = row
    return tuple(pivots[p] for p in sorted(pivots, reverse=True))


def annihilator(equations, n):
    reduced = row_basis(equations)
    pivot_columns = {row.bit_length() - 1 for row in reduced}
    return tuple((1 << j) | sum(((row >> j) & 1) << (row.bit_length() - 1)
                               for row in reduced)
                 for j in range(n) if j not in pivot_columns)


def words(rows):
    result = [0]
    for row in rows:
        result += [a ^ row for a in result]
    return result


def all_subspaces(q):
    levels = [{()}]
    for k in range(1, q + 1):
        next_level = set()
        for basis in levels[-1]:
            used = set(words(basis))
            for vector in range(1, 1 << q):
                if vector not in used:
                    next_level.add(row_basis(basis + (vector,)))
        levels.append(next_level)
    return levels


def check_core(points, r, label):
    n = len(points)
    checks = tuple(sum((x >> i & 1) << j for j, x in enumerate(points)) for i in range(r))
    assert len(row_basis(checks)) == r and all(points)
    assert min(x.bit_count() for x in words(checks)[1:]) >= 8
    assert all(not (a & b & c).bit_count() % 2 for a in checks for b in checks for c in checks)
    equations = tuple(a & b for a in checks for b in checks)
    kernel = annihilator(equations, n)
    total = row_basis(checks)
    quotient = []
    for vector in kernel:
        extended = row_basis(total + (vector,))
        if len(extended) > len(total):
            total = extended
            quotient.append(vector)
    image = words(quotient)
    records = []
    counts = Counter()
    for level in all_subspaces(len(quotient))[1:]:
        for basis in sorted(level):
            logical = tuple(image[a] for a in basis)
            k = len(logical)
            counts[f'k{k}_all'] += 1
            if any((h & a & b).bit_count() % 2 for h in checks for a in logical for b in logical):
                continue
            counts[f'k{k}_isotropic'] += 1
            columns = [sum((a >> j & 1) << i for i, a in enumerate(logical + checks)) for j in range(n)]
            if len(set(columns)) != n:
                continue
            counts[f'k{k}_projective'] += 1
            if not any((a & b & c).bit_count() % 2 for a in logical for b in logical for c in logical):
                continue
            counts[f'k{k}_nonzero'] += 1
            rows = [format(x, f'0{n}b')[::-1] for x in logical + checks]
            _, verified_columns = check_matrix(rows, k)
            distance, coefficient = exact_distance_and_coefficient(verified_columns, k)
            assert distance == 2
            records.append(dict(k=k, N=k+r, generator_matrix_rows=rows,
                                d_Z=distance, error_coefficient=coefficient,
                                tensor_words=LogicalTensor(logical).key_words()))
    return dict(id=label, n=n, r=r, points=points, check_rows=list(checks),
                quotient_dimension=len(quotient), counts=dict(sorted(counts.items())), witnesses=records)


def small_lengths():
    counts = {}
    for n, k in [(8, 3), (10, 4)]:
        constraints = [sum((x >> i & 1) << x for x in range(1 << k)) for i in range(k)]
        constraints += [sum(((x >> i & 1) & (x >> j & 1)) << x for x in range(1 << k))
                        for i, j in combinations(range(k), 2)]
        counts[str(n)] = sum(all(not (support & eq).bit_count() % 2 for eq in constraints)
                            for points in combinations(range(1 << k), n)
                            for support in [sum(1 << p for p in points)])
    assert counts == {'8': 1, '10': 0}
    return counts


def placement_orbits(affine, pairs):
    universe = range(1, 32 if affine else 16)
    permutations = []
    for i in range(3):
        permutations.append({x: x ^ (((x >> i ^ x >> (i+1)) & 1) << i) ^
                             (((x >> i ^ x >> (i+1)) & 1) << (i+1)) for x in universe})
    permutations.append({x: x ^ ((x & 1) << 1) for x in universe})
    if affine:
        permutations.extend({x: x ^ ((1 << i) if x & 16 else 0) for x in universe} for i in range(4))
    remaining = set(combinations_with_replacement(universe, pairs))
    result = []
    while remaining:
        rep = min(remaining)
        remaining.remove(rep)
        result.append(rep)
        pending = [rep]
        while pending:
            item = pending.pop()
            for perm in permutations:
                image = tuple(sorted(perm[x] for x in item))
                if image in remaining:
                    remaining.remove(image)
                    pending.append(image)
    return result


def main():
    cases = []
    orbit_counts = {}
    for pairs in range(1, 4):
        for affine in (False, True):
            points = list(range(16, 32) if affine else range(1, 16))
            representatives = placement_orbits(affine, pairs)
            orbit_counts[f'{len(points)+2*pairs}'] = len(representatives)
            for placement in representatives:
                case = check_core(points + [p for x in placement for p in (x,x)],
                                  5 if affine else 4,
                                  f'n{len(points)+2*pairs}-core-pairs-'+'-'.join(map(str,placement)))
                cases.append(case)
                print(case['id'], case['quotient_dimension'], len(case['witnesses']), flush=True)
    result = dict(schema='d2-first-parity-core-audit-v1', small_support_counts=small_lengths(),
                  placement_orbit_counts=orbit_counts, cases=cases)
    dest = Path(__file__).with_suffix('.json')
    dest.write_text(json.dumps(result,indent=2)+'\n')
    print('Wrote',dest)


if __name__ == '__main__':
    main()
