"""Verify exclusion certificates with independent low-pivot GF(2) elimination."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rank(rows):
    rows = [v for v in rows if v]
    found = 0
    for column in range(max(rows, default=0).bit_length()):
        pivot = next((j for j in range(found, len(rows)) if rows[j] >> column & 1), None)
        if pivot is None:
            continue
        rows[found], rows[pivot] = rows[pivot], rows[found]
        for j in range(len(rows)):
            if j != found and rows[j] >> column & 1:
                rows[j] ^= rows[found]
        found += 1
    return found


def combine(rows, coefficient):
    assert 0 <= coefficient < 1 << len(rows)
    result = 0
    for i, row in enumerate(rows):
        if coefficient >> i & 1:
            result ^= row
    return result


def verify_analysis(check, data):
    H = check['check_rows']
    n, r = check['n'], check['r']
    assert data['n'] == n and data['r'] == r == rank(H)
    E = H+[a & b for i, a in enumerate(H) for b in H[i+1:]]
    Q = data['quotient_basis']
    d = data['quotient_dimension']
    assert d == len(Q) == n-rank(E)-r
    assert rank(H+Q) == r+d
    assert all((v & e).bit_count() % 2 == 0 for v in H+Q for e in E)
    assert all(0 <= v < 1 << n for v in H+Q)
    points = [sum((h >> j & 1) << i for i, h in enumerate(H)) for j in range(n)]
    assert all(points)
    fibre = data['maximum_fibre']
    assert fibre['positions'] == [j for j in range(n) if points[j] == fibre['syndrome']]
    assert len(fibre['positions']) == max(Counter(points).values())
    collision = data['collision']
    if collision is not None:
        i, j = collision['positions']
        assert 0 <= i < j < n and points[i] == points[j]
        assert combine(E, collision['equation_coefficients']) == (1 << i) ^ (1 << j)
    # Independently check that the generator did not omit a stronger collision.
    exists = any(points[i] == points[j] and rank(E+[(1 << i) ^ (1 << j)]) == rank(E)
                 for i in range(n) for j in range(i))
    assert exists == (collision is not None)
    for name, rows in [('unit_equation_coefficients', E), ('unit_check_coefficients', H)]:
        coefficient = data[name]
        member = rank(rows+[(1 << n)-1]) == rank(rows)
        assert (coefficient is not None) == member
        if member:
            assert combine(rows, coefficient) == (1 << n)-1
    h = combine(H, data['maximum_form_check_coefficients'])
    form = [sum(((a & b & h).bit_count() % 2) << j for j, b in enumerate(Q)) for a in Q]
    assert all(form[i] >> i & 1 == 0 for i in range(d))
    assert rank(form) == data['maximum_form_rank']
    assert rank(form) % 2 == 0
    # The witness rank alone proves any exclusion. Maximality is also checked
    # independently, so the published task distribution is reproducible.
    for coefficient in range(1 << r):
        checkword = combine(H, coefficient)
        rows = [sum(((a & b & checkword).bit_count() % 2) << j for j, b in enumerate(Q)) for a in Q]
        assert rank(rows) <= data['maximum_form_rank']


def independently_applicable(task, data):
    q = task['k']
    return [name for name, yes in [
        ('unavoidable_collision', data['collision'] is not None),
        ('fibre_capacity', len(data['maximum_fibre']['positions']) > 2**q),
        ('alternating_rank', 2*q > 2*data['quotient_dimension']-data['maximum_form_rank']),
        ('even_one_dimensional_tensor', q == 1 and data['unit_equation_coefficients'] is not None),
        ('alternating_small_tensor', q <= 2 and data['unit_check_coefficients'] is not None)] if yes]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('certificates', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    cert = json.loads(args.certificates.read_text())
    assert cert['schema'] == 'd2-logical-exclusion-certificates-v1'
    source = Path(cert['manifest']['path'])
    assert digest(source) == cert['manifest']['sha256']
    manifest = json.loads(source.read_text())
    checks = {c['id']: c for c in manifest['check_spaces']}
    assert len(checks) == len(manifest['check_spaces'])
    assert set(checks) == set(cert['check_analysis'])
    for key, data in cert['check_analysis'].items():
        verify_analysis(checks[key], data)
    excluded = {e['task_index']: e for e in cert['excluded_tasks']}
    survivors = cert['survivor_task_indices']
    assert len(excluded) == len(cert['excluded_tasks'])
    assert len(set(survivors)) == len(survivors)
    assert not set(excluded) & set(survivors)
    assert set(excluded) | set(survivors) == set(range(len(manifest['tasks'])))
    assert cert['task_count'] == len(manifest['tasks'])
    counts = Counter()
    for index, task in enumerate(manifest['tasks']):
        assert task['index'] == index and task['k'] >= 1
        check = checks[task['check_space_id']]
        assert all(task[key] == check[key] for key in ('n', 'r', 'check_rows'))
        actual = independently_applicable(task, cert['check_analysis'][task['check_space_id']])
        if not actual:
            assert task['index'] in survivors
            continue
        record = excluded[task['index']]
        assert record['check_space_id'] == task['check_space_id']
        assert record['proof_types'] == actual
        claim = ('no_isotropic_subspace' if 'alternating_rank' in actual else
                 'no_projective_protocol' if any(t in actual for t in ('unavoidable_collision', 'fibre_capacity')) else
                 'zero_output_for_all_isotropic_subspaces')
        assert record['claim'] == claim
        counts.update(actual)
    result = dict(schema='d2-logical-exclusion-verification-v1', passed=True,
                  certificate_sha256=digest(args.certificates), manifest_sha256=digest(source),
                  verifier_sha256=digest(__file__), check_spaces_verified=len(checks),
                  tasks_verified=len(manifest['tasks']), excluded=len(excluded),
                  survivors=len(survivors), applicable_proof_counts=counts)
    args.output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
