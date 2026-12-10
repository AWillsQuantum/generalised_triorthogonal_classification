"""Independent exact census checks for unit-H shard experiments; no solver imports."""
import argparse
from itertools import combinations
import hashlib
import json
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def isotropic_count(m, q):
    # Choose ordered independent vectors in successive orthogonal spaces,
    # then divide by the number of ordered bases of a q-dimensional space.
    if q > m:
        return 0
    numerator = denominator = 1
    for i in range(q):
        numerator *= (1 << (2*m-i)) - (1 << i)
        denominator *= (1 << q) - (1 << i)
    assert numerator % denominator == 0
    return numerator // denominator


def direct_rref_count(m, q):
    d = 2*m
    def pairing(a, b):
        return sum(((a >> (2*i)) & 1)*((b >> (2*i+1)) & 1)
                   + ((a >> (2*i+1)) & 1)*((b >> (2*i)) & 1)
                   for i in range(m)) % 2
    count = 0
    for pivots in combinations(range(d), q):
        free = [(i, j) for i, pivot in enumerate(pivots)
                for j in range(pivot+1, d) if j not in pivots]
        for assignment in range(1 << len(free)):
            rows = [1 << pivot for pivot in pivots]
            for bit, (i, j) in enumerate(free):
                rows[i] |= ((assignment >> bit) & 1) << j
            if all(pairing(rows[i], rows[j]) == 0
                   for i in range(q) for j in range(i)):
                count += 1
    return count


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('reports', type=Path, nargs='+')
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    if a.output.exists():
        raise ValueError('Refusing to overwrite evidence')
    direct = []
    for m in range(1, 4):
        for q in range(0, 2*m+1):
            actual = direct_rref_count(m, q)
            expected = isotropic_count(m, q)
            assert actual == expected
            direct.append(dict(m=m, q=q, count=actual))
    records = []
    for path in a.reports:
        report = json.loads(path.read_text())
        assert report['status'] == 'PASS'
        for case in report['cases']:
            n, q = case['n'], case['q']
            assert n % 2 == 0
            expected = isotropic_count((n-2)//2, q)
            for name in ('reference.jsonl', 'on-merged.jsonl', 'off-merged.jsonl'):
                ledger = path.parent / f'n{n}-q{q}' / name
                with ledger.open() as f:
                    header = json.loads(next(f))
                    assert header['checks'] == [(1 << n)-1]
                    assert header['n'] == n and header['q'] == q
                    total = sum(json.loads(line)['orbit_size'] for line in f)
                assert total == expected
            assert case['census']['weighted_subspaces'] == expected
            records.append(dict(report=str(path), n=n, q=q,
                                expected_weighted_subspaces=expected))
    result = dict(status='PASS', independent_of_production_imports=True,
                  formula='product_i (2^(2m-i)-2^i)/(2^q-2^i), with m=(n-2)/2',
                  direct_rref_cases=direct, ledger_cases=records,
                  reports={str(path): digest(path) for path in a.reports},
                  verifier_sha256=digest(Path(__file__)))
    a.output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(dict(status='PASS', direct_rref_cases=len(direct), ledger_cases=len(records))))


if __name__ == '__main__':
    main()
