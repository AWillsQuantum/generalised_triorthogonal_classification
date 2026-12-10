"""Check exclusion proofs against all completed censuses and fresh raw cases."""
from collections import Counter
import hashlib
from itertools import combinations
import json
from pathlib import Path

from independent_filters import analyze, basis, reasons

ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = ROOT.parent


def load(relative):
    return json.loads((ROOT / relative).read_text())


def check_census(info, k, census):
    excluded = reasons(info, k)
    assert census['quotient_dimension'] == info['quotient_dimension']
    if excluded:
        assert census['weighted_nonzero'] == 0
        assert census['nonzero_representatives'] == 0
    if 'empty_isotropic_domain' in excluded:
        assert census['weighted_subspaces'] == 0
    if {'unavoidable_column_collision', 'fibre_capacity'} & set(excluded):
        assert census['weighted_projective'] == 0
    return excluded


def rref_spaces(dimension, k):
    for pivots in combinations(range(dimension), k):
        free = [(i, j) for i, pivot in enumerate(pivots)
                for j in range(pivot + 1, dimension) if j not in pivots]
        for pattern in range(1 << len(free)):
            rows = [1 << p for p in pivots]
            for bit, (i, j) in enumerate(free):
                if (pattern >> bit) & 1:
                    rows[i] |= 1 << j
            yield rows


def combine(rows, coefficients):
    result = 0
    for i, row in enumerate(rows):
        if (coefficients >> i) & 1:
            result ^= row
    return result


def raw_census(source, k):
    n, checks = source['n'], source['check_rows']
    info = analyze(n, checks)
    q_basis = info['quotient_basis']
    result = Counter()
    for coefficient_rows in rref_spaces(len(q_basis), k):
        result['all_subspaces'] += 1
        rows = [combine(q_basis, row) for row in coefficient_rows]
        if any((h & a & b).bit_count() % 2
               for h in checks for a, b in combinations(rows, 2)):
            continue
        result['weighted_subspaces'] += 1
        full = checks + rows
        columns = {sum(((row >> j) & 1) << i for i, row in enumerate(full))
                   for j in range(n)}
        if len(columns) != n:
            continue
        result['weighted_projective'] += 1
        if any(row.bit_count() % 2 for row in rows) or any(
                (a & b).bit_count() % 2 for a, b in combinations(rows, 2)) or any(
                (a & b & c).bit_count() % 2 for a, b, c in combinations(rows, 3)):
            result['weighted_nonzero'] += 1
    return dict(result)


def main():
    evidence = {}
    counts = Counter()
    low_domain = load('baseline/check-spaces-through16.json')
    low_sources = {s['id']: s for s in low_domain['check_spaces']}
    low_info = {key: analyze(s['n'], s['check_rows']) for key, s in low_sources.items()}
    low_censuses = load('baseline/through16-graph/frontier.json')['censuses']
    for census in low_censuses:
        excluded = check_census(low_info[census['check_space_id']], census['k'], census)
        counts['through16_censuses'] += 1
        counts['through16_excluded_tasks'] += bool(excluded)
    domain = load('baseline/tasks18-20.json')
    source_by_id = {s['id']: s for s in domain['check_spaces']}
    source_info = {key: analyze(s['n'], s['check_rows']) for key, s in source_by_id.items()}
    frontier = load('results/frontier-through20.json')
    assert len(domain['tasks']) == len(frontier['receipt_inventory']) == 505
    for position, task in enumerate(domain['tasks']):
        assert position == task['index']
        source = source_by_id[task['check_space_id']]
        assert all(task[key] == source[key] for key in ('n', 'r', 'check_rows'))
        for receipt in frontier['receipt_inventory'][str(position)]:
            path = WORKSPACE / receipt['path']
            assert hashlib.sha256(path.read_bytes()).hexdigest() == receipt['sha256']
            record = json.loads(path.read_text())
            assert record['inputs']['task'] == task
            excluded = check_census(source_info[task['check_space_id']], task['k'], record['census'])
            if excluded:
                assert record['candidates'] == []
            counts['through18_20_receipts'] += 1
        counts['through18_20_tasks'] += 1
        counts['through18_20_excluded_tasks'] += bool(excluded)

    # Fresh exhaustive RREF cases include positive-output controls, a collision
    # exclusion with nonempty isotropic domain, and a zero-output exclusion
    # with 864 projective logical spaces.
    requested = [('n8-r1-1-1-1-1', k) for k in range(1, 5)]
    requested += [('n10-r1-1-1-1-1-1', k) for k in range(1, 5)]
    requested += [('n12-r2-1-1-2-2-3-3', 2),
                  ('n14-r3-1-2-3-4-5-6-7', 2),
                  ('n16-r3-1-1-2-2-4-4-7-7', 2),
                  ('n16-r3-1-1-2-2-4-5-6-7', 2),
                  ('n16-r3-1-1-2-2-4-5-6-7', 3)]
    raw_records = []
    for key, k in requested:
        source = low_sources[key]
        actual = raw_census(source, k)
        expected = next(c for c in low_censuses if c['check_space_id'] == key and c['k'] == k)
        for count in ('weighted_subspaces', 'weighted_projective', 'weighted_nonzero'):
            assert actual.get(count, 0) == expected[count], (key, k, count, actual, expected)
        raw_records.append(dict(check_space_id=key, k=k, **actual))

    cert = load('analysis/logical-pruning21-24.json')
    independent = load('verification/pruning/independent-21-24.json')
    production_by_index = {c['task_index']: c for c in cert['excluded_tasks']}
    name_map = {'unavoidable_collision': 'unavoidable_column_collision',
                'fibre_capacity': 'fibre_capacity',
                'alternating_rank': 'empty_isotropic_domain',
                'even_one_dimensional_tensor': 'zero_output_even_logical_line',
                'alternating_small_tensor': 'zero_output_alternating_dimension_at_most_two'}
    assert set(cert['survivor_task_indices']) == {d['index'] for d in independent['decisions'] if not d['reasons']}
    for decision in independent['decisions']:
        if decision['reasons']:
            assert [name_map[x] for x in production_by_index[decision['index']]['proof_types']] == decision['reasons']
    assert len(cert['survivor_task_indices']) == 760
    for relative in ('baseline/check-spaces-through16.json',
                     'baseline/through16-graph/frontier.json',
                     'baseline/tasks18-20.json', 'results/frontier-through20.json',
                     'analysis/logical-pruning21-24.json',
                     'verification/pruning/independent-21-24.json',
                     'verification/pruning/independent_filters.py',
                     'verification/pruning/regression.py'):
        evidence[relative] = hashlib.sha256((ROOT/relative).read_bytes()).hexdigest()
    record = dict(status='PASS', censuses_checked=dict(counts),
                  production_certificate_tasks_compared=len(independent['decisions']),
                  production_certificate_retained=760,
                  independent_raw_cases=raw_records, evidence_sha256=evidence,
                  no_false_exclusions=True,
                  census_semantics='The n16 r3 k2 zero-output case retains 864 projective spaces; the n8 k2 capacity case retains 315 isotropic spaces. These exclusions must not claim an empty isotropic census.')
    (Path(__file__).parent/'regression.json').write_text(json.dumps(record, indent=2)+'\n')
    print(json.dumps({k: v for k, v in record.items() if k not in ('evidence_sha256', 'independent_raw_cases')}))


if __name__ == '__main__':
    main()
