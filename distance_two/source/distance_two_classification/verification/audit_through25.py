"""Independent receipt, matrix, dimension, and Pareto audit of cutoff 25.

Reads immutable certificates. Does not import production merge/width code and
does not rerun tensor graphs or exhaustive width optimization.
"""
from collections import Counter, defaultdict
import hashlib
import importlib.util
from itertools import combinations, combinations_with_replacement
import json
from math import comb
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPO = ROOT.parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def rank(vectors):
    pivots = {}
    for vector in vectors:
        while vector:
            pivot = (vector & -vector).bit_length()-1
            if pivot not in pivots:
                pivots[pivot] = vector
                break
            vector ^= pivots[pivot]
    return len(pivots)


def semantic(row):
    return row['output_id'], row['n'], row['N'], row['w']


def pareto(rows):
    grouped = defaultdict(set)
    for row in rows:
        key, *costs = semantic(row)
        grouped[key].add(tuple(costs))
    return {(key, *cost) for key, choices in grouped.items() for cost in choices
            if not any(other != cost and all(a <= b for a, b in zip(other, cost))
                       for other in choices)}


def verify_matrix(row):
    n, k, r, intrinsic = (row[field] for field in ('n', 'k', 'r', 'intrinsic_k'))
    assert row['d_Z'] == 2 and row['N'] == k+r <= n//2
    strings = row['generator_matrix_rows']
    assert len(strings) == k+r and all(len(s) == n and set(s) <= {'0','1'} for s in strings)
    rows = [int(s[::-1], 2) for s in strings]
    assert rank(rows) == k+r
    columns = [sum(((value >> j)&1) << i for i, value in enumerate(rows)) for j in range(n)]
    assert len(set(columns)) == n
    syndromes = Counter(column >> k for column in columns)
    assert 0 not in syndromes
    coefficient = sum(comb(multiplicity, 2) for multiplicity in syndromes.values())
    assert coefficient > 0 and row['error_coefficient'] == coefficient
    for a, b, c in combinations_with_replacement(range(k+r), 3):
        if c >= k:
            assert (rows[a] & rows[b] & rows[c]).bit_count() % 2 == 0
    contractions = [sum(((row & rows[a] & rows[b]).bit_count() % 2) << j
                        for j, (a,b) in enumerate(combinations_with_replacement(range(k), 2)))
                    for row in rows[:k]]
    assert rank(contractions) == intrinsic > 0
    scheme = 'lexicographic' if intrinsic <= 6 else 'pairing-product-graph-v1'
    assert row['canonicalization'] == scheme
    bits = intrinsic + comb(intrinsic, 2) + comb(intrinsic, 3)
    words = row['output_words']
    assert len(words) == (bits+63)//64 and any(words)
    assert all(isinstance(value, int) and 0 <= value < 1 << 64 for value in words)
    assert words[-1] >> ((bits-1)%64+1) == 0
    expected_id = ('Q' if intrinsic <= 6 else 'GQ') + str(intrinsic) + '_' + ''.join(f'{word:016x}' for word in words)
    assert row['output_id'] == expected_id
    schedule = row['schedule']
    order = schedule['order_1based']
    assert sorted(order) == list(range(1,n+1))
    prefix, suffix = 0, (1 << n)-1
    live = []
    for column in order:
        bit = 1 << (column-1)
        prefix |= bit
        live.append(rank(value & prefix for value in rows)
                    + rank(value & suffix for value in rows[k:])-r)
        suffix ^= bit
    assert live == schedule['live_rows'] and max(live) == row['w'] == schedule['width']
    execution = [int(s[::-1],2) for s in schedule['rows_in_execution_order']]
    permuted = [sum(((value>>(column-1))&1) << j for j,column in enumerate(order)) for value in rows]
    assert rank(execution) == k+r and rank(execution+permuted) == k+r
    assert rank(execution[k:]) == r and rank(execution[k:]+permuted[k:]) == r
    literal_live = [sum((value & -value).bit_length()-1 <= j and
                        (i < k or j < value.bit_length()) for i,value in enumerate(execution)) for j in range(n)]
    assert literal_live == live
    return k-intrinsic


def verify_interval_domain(path):
    domain = read(path)
    assert len(domain['sources']) == 1
    source_name, source_hash = next(iter(domain['sources'].items()))
    source_path = REPO/source_name
    assert digest(source_path) == source_hash
    source = read(source_path)
    lower, upper = domain['minimum_length'], domain['maximum_length']
    expected_checks = [c for c in source['check_spaces'] if lower <= c['n'] <= upper]
    assert domain['check_spaces'] == expected_checks
    assert len({c['id'] for c in expected_checks}) == len(expected_checks)
    expected_tasks = []
    for check in expected_checks:
        for k in range(1, check['n']//2-check['r']+1):
            expected_tasks.append(dict(index=len(expected_tasks), check_space_id=check['id'],
                n=check['n'], r=check['r'], k=k, check_rows=check['check_rows'],
                supported=k <= domain['supported_logical_dimension']))
    assert expected_tasks == domain['tasks']
    for census in source['census']:
        if census['n'] <= 25:
            assert digest(ROOT/census['receipt']) == census['receipt_sha256']
    return domain


def main():
    started = time.monotonic()
    evidence = []
    for cutoff in (20,24,25):
        path = ROOT/f'results/through{cutoff}-certification.json'
        certificate = read(path)
        assert certificate['maximum_input_length'] == cutoff and certificate['exact_distance'] == 2
        for name, expected_hash in certificate['evidence'].items():
            assert digest(ROOT/name) == expected_hash, name
        evidence.append(dict(path=str(path.relative_to(ROOT)), sha256=digest(path),
                             verified_hash_links=len(certificate['evidence'])))
    domains = [read(ROOT/'baseline/tasks18-20.json'),
               verify_interval_domain(ROOT/'baseline/tasks21-24.json'),
               verify_interval_domain(ROOT/'data/tasks25-26.json')]
    frontier_paths = [ROOT/'results/frontier-through20.json', ROOT/'results/frontier-through24.json',
                      ROOT/'results/progress25-26-first.json']
    domain_paths = [ROOT/'baseline/tasks18-20.json', ROOT/'baseline/tasks21-24.json', ROOT/'data/tasks25-26.json']
    all_rows = list(read(ROOT/'baseline/through16-graph/frontier.json')['protocols'])
    receipt_count = 0
    task_counts = Counter()
    source_candidate_count = 0
    pareto_checks = []
    for domain, domain_path, frontier_path in zip(domains, domain_paths, frontier_paths):
        frontier = read(frontier_path)
        assert frontier['domain_sha256'] == digest(domain_path)
        tasks = {task['index']: task for task in domain['tasks']}
        seen = {}
        for index_string, inventory in frontier['receipt_inventory'].items():
            index = int(index_string)
            task = tasks[index]
            if task['n'] > 25:
                continue
            for entry in inventory:
                path = REPO/entry['path']
                assert digest(path) == entry['sha256']
                result = read(path)
                assert result['schema'] == 'd2-logical-task-result-v1'
                assert result['inputs']['task'] == task
                assert result['inputs']['domain_sha256'] == digest(domain_path)
                census = result['census']
                assert all(census[field] == task[field] for field in ('n','r','k'))
                assert census['kind'] == 'census' and census['mode'] == 'orbits'
                candidates = result['candidates']
                assert len(candidates) == census['nonzero_representatives']
                assert sum(c['orbit_size'] for c in candidates) == census['weighted_nonzero']
                scientific = dict(census=census, candidates=candidates)
                if index in seen:
                    assert seen[index] == scientific
                seen[index] = scientific
                receipt_count += 1
        for index,result in seen.items():
            task_counts[tasks[index]['n']] += 1
            all_rows.extend(result['candidates'])
            source_candidate_count += len(result['candidates'])
        if domain_path.name == 'tasks25-26.json':
            proof = read(ROOT/'analysis/logical-pruning25-26.json')
            excluded = {p['task_index']:p for p in proof['excluded_tasks'] if tasks[p['task_index']]['n'] == 25}
            assert len(excluded) == 192
            spec = importlib.util.spec_from_file_location('independent_filters', HERE/'pruning/independent_filters.py')
            filters = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(filters)
            info = {c['id']: filters.analyze(c['n'],c['check_rows']) for c in domain['check_spaces'] if c['n'] == 25}
            for index,task in tasks.items():
                if task['n'] == 25:
                    why = filters.reasons(info[task['check_space_id']],task['k'])
                    assert bool(why) == (index in excluded)
                    assert index in seen or index in excluded
            assert sum(t['n'] == 25 for t in tasks.values()) == 292
            published = read(ROOT/'results/frontier-through25.json')
            assert published['maximum_length'] == 25 and published['complete_within_scope']
            assert published['source'] == dict(path=str(frontier_path.relative_to(REPO)),sha256=digest(frontier_path))
            assert {semantic(row) for row in published['protocols']} == {semantic(row) for row in frontier['protocols'] if row['n'] <= 25}
            assert len(seen) == 100
            cutoff = 25
        else:
            assert len(seen) == len(tasks)
            published = frontier
            cutoff = max(task['n'] for task in tasks.values())
        actual = {semantic(row) for row in published['protocols']}
        assert actual == pareto(all_rows)
        assert len(actual) == len(published['protocols'])
        pareto_checks.append(dict(cutoff=cutoff, rows=len(actual), all_input_candidates=len(all_rows)))
    frontier_path = ROOT/'results/frontier-through25.json'
    final = read(frontier_path)
    radical_rows = 0
    for row in final['protocols']:
        radical_rows += verify_matrix(row) > 0
    width_audit = read(ROOT/'results/through25-witness-audit.json')
    assert width_audit['frontier_sha256'] == digest(frontier_path)
    assert width_audit['protocols_verified'] == len(final['protocols'])
    decisions = {(d['output_id'],d['n'],d['N'],d['threshold']):d for d in width_audit['decisions']}
    assert len(decisions) == 2*len(final['protocols'])
    for row in final['protocols']:
        decision = decisions[row['output_id'],row['n'],row['N'],row['w']-1]
        assert decision['status'] == 'NO' and decision['threshold'] == row['w']-1
        decision = decisions[row['output_id'],row['n'],row['N'],row['w']]
        assert decision['status'] == 'YES' and decision['width_of_order'] == row['w']
    report = dict(schema='d2-independent-cutoff25-chain-audit-v1',status='PASS',
                  source_sha256=digest(Path(__file__)), evidence=evidence,
                  complete_counted_tasks_by_length=dict(sorted(task_counts.items())),
                  checked_receipts=receipt_count, source_candidates=source_candidate_count,
                  n25_independent_exclusions=192, reconstructed_pareto_sets=pareto_checks,
                  frontier_matrices_checked=len(final['protocols']),
                  frontier_physical_radical_witnesses=radical_rows,
                  width_lower_bound_certificates_matched=len(decisions)//2,
                  tensor_scope='Nonzero intrinsic coordinate-cube tensor modulo GL and S; physical radical rows retained in N and w',
                  exact_distance=2,costs=['n','N','w'],maximum_input_length=25,
                  actual_issues=[],elapsed_seconds=time.monotonic()-started)
    (HERE/'through25-chain-audit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
