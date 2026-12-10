"""Independent GF(2) audit of necessary conditions for a magic candidate.

No production pruning code is imported. Logical-space and tensor census counts
are never invented for tasks excluded only by projectivity or zero output.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
from itertools import combinations
import json
from pathlib import Path


def basis(rows):
    pivots = {}
    for value in rows:
        while value:
            p = value.bit_length() - 1
            if p not in pivots:
                pivots[p] = value
                break
            value ^= pivots[p]
    for p in sorted(pivots):
        for larger in sorted(pivots):
            if larger > p and (pivots[larger] >> p) & 1:
                pivots[larger] ^= pivots[p]
    return [pivots[p] for p in sorted(pivots, reverse=True)]


def reduce(value, rows):
    for row in rows:
        if value >> (row.bit_length() - 1) & 1:
            value ^= row
    return value


def kernel(rows, n):
    rows = basis(rows)
    pivots = {row.bit_length() - 1 for row in rows}
    result = []
    for free in range(n):
        if free in pivots:
            continue
        value = 1 << free
        for row in rows:
            if row >> free & 1:
                value |= 1 << (row.bit_length() - 1)
        assert all((value & row).bit_count() % 2 == 0 for row in rows)
        result.append(value)
    return result


def analyze(n, checks):
    h_basis = basis(checks)
    assert len(h_basis) == len(checks)
    equations = basis(checks + [a & b for a, b in combinations(checks, 2)])
    v_basis = kernel(equations, n)
    assert all(reduce(h, basis(v_basis)) == 0 for h in checks)
    quotient = []
    augmented = h_basis
    for row in v_basis:
        if reduce(row, augmented):
            quotient.append(row)
            augmented = basis(augmented + [row])
    dimension = len(quotient)
    assert dimension == n - len(equations) - len(checks)
    fibres = defaultdict(list)
    for j in range(n):
        syndrome = sum(((h >> j) & 1) << i for i, h in enumerate(checks))
        assert syndrome
        fibres[syndrome].append(j)
    collisions = [(i, j) for positions in fibres.values()
                  for i, j in combinations(positions, 2)
                  if reduce((1 << i) | (1 << j), equations) == 0]
    maximum_rank = 0
    maximum_rank_word = 0
    # Use physical check words, independently of any quotient-form cache.
    check_words = [0]
    for h in checks:
        check_words += [h ^ old for old in check_words]
    for h in check_words:
        matrix = [sum(((h & x & y).bit_count() % 2) << j
                      for j, y in enumerate(quotient)) for x in quotient]
        assert all((row >> i) & 1 == 0 for i, row in enumerate(matrix))
        rank = len(basis(matrix))
        assert rank % 2 == 0
        if rank > maximum_rank:
            maximum_rank, maximum_rank_word = rank, h
    return dict(quotient_dimension=dimension,
                equation_basis=equations,
                quotient_basis=quotient,
                collision=collisions[0] if collisions else None,
                largest_fibre=max(map(len, fibres.values())),
                maximum_form_rank=maximum_rank,
                maximum_rank_check=maximum_rank_word,
                isotropic_dimension_bound=dimension - maximum_rank // 2,
                unit_in_equations=reduce((1 << n) - 1, equations) == 0,
                unit_in_checks=reduce((1 << n) - 1, h_basis) == 0)


def reasons(info, k):
    result = []
    if info['collision'] is not None:
        result.append('unavoidable_column_collision')
    if info['largest_fibre'] > 2**k:
        result.append('fibre_capacity')
    if k > info['isotropic_dimension_bound']:
        result.append('empty_isotropic_domain')
    if k == 1 and info['unit_in_equations']:
        result.append('zero_output_even_logical_line')
    if k <= 2 and info['unit_in_checks']:
        result.append('zero_output_alternating_dimension_at_most_two')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    sources = {s['id']: analyze(s['n'], s['check_rows'])
               for s in manifest['check_spaces']}
    decisions = []
    counts = Counter()
    exclusive = Counter()
    for task in manifest['tasks']:
        excluded = reasons(sources[task['check_space_id']], task['k'])
        counts.update(excluded)
        exclusive.update([excluded[0] if excluded else 'retained'])
        decisions.append(dict(index=task['index'], reasons=excluded))
    record = dict(status='PASS',
                  manifest=str(args.manifest),
                  manifest_sha256=hashlib.sha256(args.manifest.read_bytes()).hexdigest(),
                  verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  tasks=len(decisions),
                  retained=exclusive['retained'],
                  overlapping_reason_counts=dict(counts),
                  first_reason_counts=dict(exclusive),
                  sources=sources,
                  decisions=decisions,
                  census_semantics='Only empty_isotropic_domain proves zero weighted isotropic census; other reasons prove zero qualifying candidates.')
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(record, indent=2)+'\n')
    print(json.dumps({k: record[k] for k in ('status', 'tasks', 'retained', 'overlapping_reason_counts', 'first_reason_counts')}))


if __name__ == '__main__':
    main()
