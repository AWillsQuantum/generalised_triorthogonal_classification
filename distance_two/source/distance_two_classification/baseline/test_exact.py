"""Regression of the exact-count fork against the baseline and independent counts."""
import argparse
import json
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent


def run(worker, n, q, rows):
    result = subprocess.run([str(worker), str(n), str(q), 'orbits', *map(str, rows)],
                            text=True, capture_output=True, check=True)
    return [json.loads(line) for line in result.stdout.splitlines()]


def symplectic_count(n, q):
    m = n//2-1
    numerator = denominator = 1
    for i in range(q):
        numerator *= 2**(2*m-i)-2**i
        denominator *= 2**q-2**i
    return numerator//denominator


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--worker', type=Path, default=HERE/'worker-exact')
    p.add_argument('--legacy-worker', type=Path, default=HERE/'worker-empty')
    p.add_argument('--output', type=Path, default=HERE/'exact-regression.json')
    args = p.parse_args()
    start = time.monotonic()
    checks = json.loads((HERE/'check-spaces-through16.json').read_text())['check_spaces']
    regression = []
    for check in checks:
        n, r = check['n'], check['r']
        for q in range(1, n//2-r+2):
            args_native = (n, q, check['check_rows'])
            old = run(args.legacy_worker, *args_native)
            new = run(args.worker, *args_native)
            assert old == new, (check['id'], q)
            regression.append(dict(check_space=check['id'], k=q))
    independent = []
    for n, q in [(20, 9), (22, 1), (22, 5), (24, 1), (26, 1)]:
        census = run(args.worker, n, q, [(1 << n)-1])[-1]
        expected = symplectic_count(n, q)
        assert census['weighted_subspaces'] == expected, (n, q, census, expected)
        independent.append(dict(n=n, k=q, census=census, expected=expected))
    result = dict(complete=True, legacy_comparisons=regression, independent_counts=independent,
                  wall_seconds=time.monotonic()-start)
    args.output.write_text(json.dumps(result, indent=2)+'\n')
    print(f'{len(regression)} legacy comparisons and {len(independent)} independent counts passed')


if __name__ == '__main__':
    main()
