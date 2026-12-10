"""Independent exact symplectic census expectations and receipt comparisons.

No production module is imported and no enumeration is performed. Optional
positional paths are completed task or raw/prefix level receipts to check.
"""
import argparse
import hashlib
import json
from fractions import Fraction
from math import prod
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REPO = ROOT.parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ordered_basis_count(m, k):
    if not 0 <= k <= m:
        return 0
    numerator = prod((1 << (2*m-i)) - (1 << i) for i in range(k))
    denominator = prod((1 << k) - (1 << i) for i in range(k))
    quotient, remainder = divmod(numerator, denominator)
    assert remainder == 0
    return quotient


def gaussian_recurrence_count(m, k):
    if not 0 <= k <= m:
        return 0
    # [a b]_2 = [a-1 b-1]_2 + 2**b [a-1 b]_2.
    row = [1]
    for a in range(1, m+1):
        previous = row
        row = [(previous[b-1] if b else 0)
               + (1 << b) * (previous[b] if b < len(previous) else 0)
               for b in range(a+1)]
    return row[k] * prod((1 << t) + 1 for t in range(m-k+1, m+1))


def cancelled_product_count(m, k):
    if not 0 <= k <= m:
        return 0
    value = Fraction(prod((1 << (2*t)) - 1 for t in range(m-k+1, m+1)),
                     prod((1 << j) - 1 for j in range(1, k+1)))
    assert value.denominator == 1
    return value.numerator


def census_row(census, path, expected, check_rows=None):
    n, r, k = (census[field] for field in ('n', 'r', 'k'))
    assert r == 1 and n % 2 == 0
    if check_rows is not None:
        assert check_rows == [(1 << n)-1], (path, check_rows)
    assert census['quotient_dimension'] == n-2
    assert census['weighted_subspaces'] == expected[n, k], (path, n, k)
    return dict(path=str(path.relative_to(REPO)), sha256=digest(path), n=n, k=k,
                weighted_subspaces=census['weighted_subspaces'])


def check_receipt(path, expected):
    data = json.loads(path.read_text())
    inputs = data['inputs']
    task = inputs.get('task', inputs)
    census = data['census']
    assert all(task[field] == census[field] for field in ('n', 'r', 'k'))
    if 'stdout_sha256' in data:
        stdout_path = path.with_name(path.name.replace('.receipt.json', '.jsonl'))
        assert digest(stdout_path) == data['stdout_sha256']
        lines = [json.loads(line) for line in stdout_path.read_text().splitlines()]
        assert lines[-1] == census
        assert len(lines)-1 == census['nonzero_representatives']
        assert sum(row['orbit_size'] for row in lines[:-1]) == census['weighted_nonzero']
    return census_row(census, path, expected, task['check_rows'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receipts', type=Path, nargs='*')
    parser.add_argument('--output', type=Path, default=HERE/'audit-through28.json')
    args = parser.parse_args()
    rows = []
    expected = {}
    for n in range(2, 29, 2):
        m = n//2-1
        counts = []
        for k in range(2*m+1):
            count = ordered_basis_count(m, k)
            assert count == gaussian_recurrence_count(m, k)
            assert count == cancelled_product_count(m, k)
            expected[n, k] = count
            counts.append(dict(k=k, weighted_subspaces=count, bits=count.bit_length(),
                               classification_dimension=1 <= k <= m))
        assert expected[n, m] == prod((1 << j)+1 for j in range(1, m+1))
        rows.append(dict(n=n, check_rows=[(1 << n)-1], quotient_dimension=2*m,
                         maximum_isotropic_dimension=m, counts=counts))
    checks = []
    low = ROOT/'baseline/through16-graph/frontier.json'
    data = json.loads(low.read_text())
    for census in data['censuses']:
        if census['r'] == 1:
            checks.append(census_row(census, low, expected))
    for manifest_name, frontier_name in [
        ('baseline/tasks18-20.json', 'results/frontier-through20.json'),
        ('baseline/tasks21-24.json', 'results/frontier-through24.json'),
        ('data/tasks25-26.json', 'results/progress25-26-first.json'),
    ]:
        manifest_path, frontier_path = (ROOT/name for name in (manifest_name, frontier_name))
        manifest = json.loads(manifest_path.read_text())
        frontier = json.loads(frontier_path.read_text())
        assert frontier['domain_sha256'] == digest(manifest_path)
        for task in manifest['tasks']:
            if task['r'] != 1:
                continue
            for record in frontier['receipt_inventory'].get(str(task['index']), []):
                path = REPO/record['path']
                assert digest(path) == record['sha256']
                checks.append(check_receipt(path, expected))
    for path in args.receipts:
        checks.append(check_receipt(path.resolve(), expected))
    checked = {(row['n'], row['k']) for row in checks}
    pending = [dict(n=n, k=k, weighted_subspaces=count)
               for (n, k), count in expected.items()
               if n >= 26 and 1 <= k <= n//2-1 and (n, k) not in checked]
    result = dict(schema='d2-independent-unit-symplectic-census-v1', status='PASS',
                  source_sha256=digest(Path(__file__)), maximum_input_length=28,
                  independent_formulae=3, expected=rows, receipt_checks=checks,
                  distinct_verified_censuses=len(checked),
                  pending_future_cluster_comparison=pending,
                  counted_quantity='All isotropic subspaces, including nonprojective and zero-output subspaces')
    args.output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(dict(status='PASS', receipt_checks=len(checks),
                          distinct_verified_censuses=len(checked),
                          pending=len(pending),
                          maximum_count=max(expected.values()),
                          maximum_bits=max(expected.values()).bit_length())))


if __name__ == '__main__':
    main()
