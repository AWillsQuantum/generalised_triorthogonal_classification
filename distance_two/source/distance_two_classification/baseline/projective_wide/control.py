"""Compare the expanded worker to full marked-orbit and labelled subspace enumerations."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
D2 = HERE.parents[1]
sys.path.insert(0, str(D2 / 'baseline/projective_nonunit'))
from compare import compare, split
sys.path.insert(0, str(D2 / 'baseline/length32_33'))
from check_profile import label_counts


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    args = p.parse_args()
    assert __debug__ and not args.output.exists()
    wide = HERE / 'build-local/raw-projective-wide'
    plain = D2 / 'baseline/length32_33/build-local/raw-worker-length33'
    flag = D2 / 'baseline/marked_layers/production-build-reviewed/marked-flag-key'
    cases = []
    domains = [D2 / 'baseline' / s for s in ('check-spaces-through16.json', 'tasks18-20.json')]
    for domain in domains:
        for check in json.loads(domain.read_bytes())['check_spaces']:
            rows = check['check_rows']
            n = check['n']
            if 2 <= len(rows) < n // 2:
                cases.append((n, n // 2 - len(rows), rows, False))
    fixtures = {30: [895902413, 204681336, 50393574, 15790080, 1044480, 2175, 2040],
                31: [1431710524, 806296047, 201334383, 53680608, 16711680, 34800, 32640]}
    for n, rows in fixtures.items():
        cases.append((n, 3, rows, True))
        syndrome = {30: 6, 31: 10}[n]
        extended = [w | ((syndrome >> i & 1) * (3 << n)) for i, w in enumerate(rows)]
        cases.append((n + 2, 3, extended, True))
        cases.append((n + 2, 3, [int(f'{w:0{n+2}b}'[::-1], 2) for w in extended], True))
    comparisons = []
    for n, k, rows, independent in cases:
        arguments = [str(n), str(k), *map(str, rows)]
        before, after = [subprocess.check_output([str(exe), *arguments], timeout=180) for exe in (plain, wide)]
        if n <= 28:
            evidence = compare(before, after, flag)
        else:
            old_rows, old_counts = split(before, 'census')
            new_rows, new_counts = split(after, 'projective_census')
            levels = {}
            for level, old in old_counts.items():
                new = new_counts[level]
                fields = ('weighted_projective', 'projective_representatives', 'nonzero_representatives',
                          'weighted_nonzero', 'r', 'k', 'n', 'quotient_dimension')
                assert all(old[key] == new[key] for key in fields)
                assert sorted(json.dumps(r, sort_keys=True) for r in old_rows[level]) == sorted(
                    json.dumps(r, sort_keys=True) for r in new_rows[level])
                levels[level] = dict(nonzero=len(new_rows[level]), projective=new['projective_representatives'])
            evidence = dict(levels=levels, original_sha256=hashlib.sha256(before).hexdigest(),
                            pruned_sha256=hashlib.sha256(after).hexdigest(), physical_comparison='identical matrices and orbit weights')
        if independent:
            expected = label_counts(n, rows, k)
            census = [r for line in after.splitlines() if (r := json.loads(line))['kind'] == 'projective_census']
            for ref, observed in zip(expected, census, strict=True):
                assert all(ref[f] == observed[f] for f in ('weighted_projective', 'weighted_nonzero'))
            assert any(r['weighted_nonzero'] for r in expected)
            evidence['independent_labelled_levels'] = expected
        comparisons.append(dict(n=n, r=len(rows), check_rows=rows, **evidence))
    summary = dict(schema='d2-all-nonunit-ranks-projective-regression-v1', status='PASS',
                   check_spaces=len(comparisons), levels=sum(len(r['levels']) for r in comparisons),
                   positive_orbits=sum(v['nonzero'] for r in comparisons for v in r['levels'].values()),
                   workers={p.name: digest(p) for p in (plain, wide, flag)},
                   sources={str(p.relative_to(D2)): digest(p) for p in
                            (Path(__file__), HERE/'build.py', HERE/'high_rank.inc',
                             D2/'baseline/projective_nonunit/compare.py', D2/'baseline/length32_33/check_profile.py')},
                   comparisons=comparisons)
    args.output.write_text(json.dumps(summary, separators=(',', ':')) + '\n')
    print(summary['check_spaces'], summary['levels'], summary['positive_orbits'], flush=True)


if __name__ == '__main__':
    main()
