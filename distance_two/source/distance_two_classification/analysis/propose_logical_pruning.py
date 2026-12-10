"""Produce exact no-candidate certificates without changing the task manifest."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def basis(rows):
    b = {}
    for v in rows:
        while v:
            p = v.bit_length()-1
            if p in b:
                v ^= b[p]
            else:
                b[p] = v
                break
    for p in sorted(b):
        for q in b:
            if q != p and b[q] >> p & 1:
                b[q] ^= b[p]
    return [b[p] for p in sorted(b, reverse=True)]


def reduce(v, rows):
    for x in rows:
        if v >> (x.bit_length()-1) & 1:
            v ^= x
    return v


def coordinates(v, rows):
    b = {}
    for i, x in enumerate(rows):
        coefficient = 1 << i
        while x:
            p = x.bit_length()-1
            if p in b:
                x ^= b[p][0]
                coefficient ^= b[p][1]
            else:
                b[p] = (x, coefficient)
                break
    result = 0
    while v:
        p = v.bit_length()-1
        if p not in b:
            return None
        v ^= b[p][0]
        result ^= b[p][1]
    return result


def nullspace(rows, n):
    b = basis(rows)
    pivots = {v.bit_length()-1 for v in b}
    return [(1 << j) | sum(1 << (v.bit_length()-1) for v in b if v >> j & 1)
            for j in range(n) if j not in pivots]


def analyse(check):
    H = check['check_rows']
    n, r = check['n'], len(H)
    equations = H + [a & b for i, a in enumerate(H) for b in H[i+1:]]
    V = nullspace(equations, n)
    span = basis(H)
    Q = []
    for v in V:
        v = reduce(v, span)
        if v:
            Q.append(v)
            span = basis(span+[v])
    d = len(Q)
    points = [sum((v >> j & 1) << i for i, v in enumerate(H)) for j in range(n)]
    fibres = defaultdict(list)
    for i, point in enumerate(points):
        fibres[point].append(i)
    largest = max(fibres, key=lambda point: (len(fibres[point]), -point))
    collision = None
    for fibre in fibres.values():
        for i in fibre:
            for j in fibre:
                if j >= i:
                    break
                coefficient = coordinates((1 << i) ^ (1 << j), equations)
                if coefficient is not None:
                    collision = dict(positions=[j, i], equation_coefficients=coefficient)
                    break
            if collision:
                break
        if collision:
            break
    forms = [[sum(((a & b & h).bit_count() & 1) << j for j, b in enumerate(Q))
              for a in Q] for h in H]
    combination = [0]*d
    maximum_rank = 0
    maximum_coefficients = 0
    previous = 0
    for k in range(1, 1 << r):
        gray = k ^ (k >> 1)
        index = (gray ^ previous).bit_length()-1
        previous = gray
        combination = [a ^ b for a, b in zip(combination, forms[index])]
        rank = len(basis(combination))
        if rank > maximum_rank:
            maximum_rank, maximum_coefficients = rank, gray
    return dict(n=n, r=r, quotient_dimension=d, quotient_basis=Q,
                collision=collision, maximum_fibre=dict(syndrome=largest, positions=fibres[largest]),
                maximum_form_rank=maximum_rank, maximum_form_check_coefficients=maximum_coefficients,
                unit_equation_coefficients=coordinates((1 << n)-1, equations),
                unit_check_coefficients=coordinates((1 << n)-1, H))


def reasons(task, data):
    q = task['k']
    result = []
    if data['collision'] is not None:
        result.append('unavoidable_collision')
    if len(data['maximum_fibre']['positions']) > 1 << q:
        result.append('fibre_capacity')
    if q > data['quotient_dimension']-data['maximum_form_rank']//2:
        result.append('alternating_rank')
    if q == 1 and data['unit_equation_coefficients'] is not None:
        result.append('even_one_dimensional_tensor')
    if q <= 2 and data['unit_check_coefficients'] is not None:
        result.append('alternating_small_tensor')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    domain = json.loads(args.manifest.read_text())
    checks = {c['id']: c for c in domain['check_spaces']}
    assert len(checks) == len(domain['check_spaces'])
    by_id = {key: analyse(c) for key, c in checks.items()}
    pruned, survivors = [], []
    counts = defaultdict(Counter)
    for index, task in enumerate(domain['tasks']):
        assert task['index'] == index and task['k'] >= 1
        check = checks[task['check_space_id']]
        assert all(task[key] == check[key] for key in ('n', 'r', 'check_rows'))
        proof_types = reasons(task, by_id[task['check_space_id']])
        count = counts[task['n']]
        count['tasks'] += 1
        if proof_types:
            claim = ('no_isotropic_subspace' if 'alternating_rank' in proof_types else
                     'no_projective_protocol' if any(t in proof_types for t in ('unavoidable_collision', 'fibre_capacity')) else
                     'zero_output_for_all_isotropic_subspaces')
            pruned.append(dict(task_index=task['index'], check_space_id=task['check_space_id'],
                               claim=claim, proof_types=proof_types))
            count['excluded'] += 1
            count.update(proof_types)
        else:
            survivors.append(task['index'])
            count['survivors'] += 1
    record = dict(schema='d2-logical-exclusion-certificates-v1',
                  manifest=dict(path=str(args.manifest), sha256=digest(args.manifest)),
                  generator=dict(path=str(Path(__file__)), sha256=digest(__file__)),
                  minimum_length=domain['minimum_length'], maximum_length=domain['maximum_length'],
                  task_count=len(domain['tasks']), check_analysis=by_id,
                  excluded_tasks=pruned, survivor_task_indices=survivors,
                  counts_by_length=counts,
                  census_semantics='No isotropic or orbit census is asserted. These certificates prove absence of projective nonzero-output candidates.')
    args.output.write_text(json.dumps(record, indent=2)+'\n')
    print(json.dumps(record['counts_by_length'], indent=2))


if __name__ == '__main__':
    main()
