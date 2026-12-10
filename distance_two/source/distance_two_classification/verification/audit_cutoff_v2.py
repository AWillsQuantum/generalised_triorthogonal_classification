"""Independent bounded-cutoff coverage, physical-scope and Pareto reconstruction."""
import argparse
from collections import Counter, defaultdict
import hashlib
from itertools import combinations_with_replacement
import json
from math import comb
from pathlib import Path
import time

from audit_through25 import rank, pareto, semantic

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_matrix(row):
    n, k, r, intrinsic = (row[field] for field in ('n', 'k', 'r', 'intrinsic_k'))
    assert row['d_Z'] == 2 and row['N'] == k+r <= n//2
    strings = row['generator_matrix_rows']
    assert len(strings) == k+r and all(len(s) == n and set(s) <= {'0', '1'} for s in strings)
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
    contractions = [sum(((value & rows[a] & rows[b]).bit_count() % 2) << j
                        for j, (a, b) in enumerate(combinations_with_replacement(range(k), 2)))
                    for value in rows[:k]]
    assert rank(contractions) == intrinsic > 0
    scheme = ('lexicographic' if intrinsic <= 6 else
              'pairing-product-graph-v1' if intrinsic <= 11 else 'line-product-graph-v2')
    assert row['canonicalization'] == scheme
    bits = intrinsic + comb(intrinsic, 2) + comb(intrinsic, 3)
    words = row['output_words']
    assert len(words) == (bits+63)//64 and any(words)
    assert all(isinstance(value, int) and 0 <= value < 1 << 64 for value in words)
    assert words[-1] >> ((bits-1)%64+1) == 0
    expected_id = ('Q' if intrinsic <= 6 else 'GQ') + str(intrinsic) + '_' + ''.join(f'{word:016x}' for word in words)
    assert row['output_id'] == expected_id
    schedule = row['schedule']; order = schedule['order_1based']
    assert sorted(order) == list(range(1, n+1))
    prefix, suffix = 0, (1 << n)-1
    live = []
    for column in order:
        bit = 1 << (column-1); prefix |= bit
        live.append(rank(value & prefix for value in rows)
                    + rank(value & suffix for value in rows[k:])-r)
        suffix ^= bit
    assert live == schedule['live_rows'] and max(live) == row['w'] == schedule['width']
    execution = [int(s[::-1], 2) for s in schedule['rows_in_execution_order']]
    permuted = [sum(((value>>(column-1))&1) << j for j, column in enumerate(order)) for value in rows]
    assert rank(execution) == k+r and rank(execution+permuted) == k+r
    assert rank(execution[k:]) == r and rank(execution[k:]+permuted[k:]) == r
    literal = [sum((value & -value).bit_length()-1 <= j and
                   (i < k or j < value.bit_length()) for i, value in enumerate(execution)) for j in range(n)]
    assert literal == live
    return k-intrinsic


def certificate_links(path, visited=None):
    visited = {} if visited is None else visited
    if str(path) in visited:
        return visited
    certificate = read(path)
    assert certificate['exact_distance'] == 2
    visited[str(path)] = sha(path)
    for name, expected in certificate['evidence'].items():
        evidence = ROOT/name
        assert sha(evidence) == expected, name
        # Algorithm/build certificates share the filename suffix, but only
        # bounded classification certificates extend this cutoff chain.
        if evidence.name.endswith('-certification.json'):
            nested = read(evidence)
            if nested.get('exact_distance') == 2 and 'maximum_input_length' in nested:
                certificate_links(evidence, visited)
    return visited


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('domain', 'merged', 'frontier', 'baseline', 'baseline-certification',
                 'exclusions', 'independent-pruning', 'width-audit', 'output'):
        p.add_argument('--'+name, type=Path, required=True)
    p.add_argument('--maximum-length', type=int, required=True)
    p.add_argument('--supplementary-proof', type=Path, action='append', default=[])
    a = p.parse_args(); started = time.monotonic()
    if a.output.exists() or not __debug__:
        raise ValueError('Fresh audit output and enabled assertions required')
    domain, merged, frontier, baseline = map(read, (a.domain, a.merged, a.frontier, a.baseline))
    domain_hash = sha(a.domain)
    assert len(domain['sources']) == 1
    source_name, source_hash = next(iter(domain['sources'].items()))
    source_path = REPO/source_name; assert sha(source_path) == source_hash
    source = read(source_path)
    lower, upper = domain['minimum_length'], domain['maximum_length']
    assert lower <= a.maximum_length <= upper
    assert source['schema'] == 'd2-complete-check-domain-v1'
    assert source['minimum_length'] <= lower <= upper <= source['maximum_length']
    checks = [c for c in source['check_spaces'] if lower <= c['n'] <= upper]
    assert checks == domain['check_spaces'] and len({c['id'] for c in checks}) == len(checks)
    tasks = []
    for c in checks:
        for k in range(1, c['n']//2-c['r']+1):
            tasks.append(dict(index=len(tasks), check_space_id=c['id'], n=c['n'], r=c['r'],
                              k=k, check_rows=c['check_rows'], supported=k <= domain['supported_logical_dimension']))
    assert tasks == domain['tasks'] and all(t['supported'] for t in tasks)
    assert merged['domain_sha256'] == domain_hash
    chain = certificate_links(a.baseline_certification)
    prior_certificate = read(a.baseline_certification)
    assert prior_certificate['maximum_input_length'] == lower-1
    assert prior_certificate['protocols'] == len(baseline['protocols'])
    assert any((ROOT/name).resolve() == a.baseline.resolve() and digest == sha(a.baseline)
               for name, digest in prior_certificate['evidence'].items())
    assert merged['baseline']['sha256'] == sha(a.baseline)
    assert merged['baseline']['certification']['sha256'] == sha(a.baseline_certification)
    proof, independent = read(a.exclusions), read(a.independent_pruning)
    assert proof['manifest']['sha256'] == independent['manifest_sha256'] == domain_hash
    assert independent['status'] == 'PASS'
    assert independent['verifier_sha256'] == sha(ROOT/'verification/pruning/independent_filters.py')
    excluded = {entry['task_index'] for entry in proof['excluded_tasks']}
    independently_excluded = {entry['index'] for entry in independent['decisions'] if entry['reasons']}
    assert excluded == independently_excluded
    counted, per_length, candidates_count = set(), Counter(), Counter()
    all_costs = [dict(output_id=row['output_id'], n=row['n'], N=row['N'], w=row['w']) for row in baseline['protocols']]
    scientific = {}; receipt_count = 0; unit_counts = []
    for index_text, inventory in merged['receipt_inventory'].items():
        index = int(index_text); task = tasks[index]
        if task['n'] > a.maximum_length:
            continue
        assert inventory
        for item in inventory:
            path = REPO/item['path']; assert sha(path) == item['sha256']
            result = read(path); assert result['schema'] == 'd2-logical-task-result-v1'
            assert result['inputs']['task'] == task and result['inputs']['domain_sha256'] == domain_hash
            census, candidates = result['census'], result['candidates']
            assert census['kind'] == 'census' and census['mode'] == 'orbits'
            assert all(census[key] == task[key] for key in ('n', 'r', 'k'))
            assert len(candidates) == census['nonzero_representatives']
            assert sum(row['orbit_size'] for row in candidates) == census['weighted_nonzero']
            semantic_hash = hashlib.sha256(json.dumps(dict(census=census, candidates=candidates), sort_keys=True).encode()).hexdigest()
            if index in scientific:
                assert scientific[index] == semantic_hash
            scientific[index] = semantic_hash; receipt_count += 1
        if index in excluded:
            assert not candidates and not census['weighted_nonzero']
        if task['r'] == 1 and task['check_rows'] == [(1 << task['n'])-1]:
            m = (task['n']-2)//2; q = task['k']; numerator = denominator = 1
            for i in range(q):
                numerator *= (1 << (2*m-i)) - (1 << i)
                denominator *= (1 << q) - (1 << i)
            assert numerator % denominator == 0 and numerator//denominator == census['weighted_subspaces']
            unit_counts.append(dict(task=index, q=q, weighted_subspaces=numerator//denominator))
        for row in candidates:
            assert all(row[key] == task[key] for key in ('n', 'r', 'k', 'check_rows'))
            assert row['N'] == task['k']+task['r'] and row['d_Z'] == 2
            all_costs.append(dict(output_id=row['output_id'], n=row['n'], N=row['N'], w=row['w']))
        counted.add(index); per_length[task['n']] += 1; candidates_count[task['n']] += len(candidates)
    coverage = {}
    for n in range(lower, a.maximum_length+1):
        expected = {t['index'] for t in tasks if t['n'] == n}
        assert expected <= counted | excluded
        coverage[str(n)] = dict(expected_tasks=len(expected), counted_tasks=len(expected & counted),
                               proved_excluded_tasks=len(expected & excluded), complete=True)
        reported = merged['coverage'][str(n)]
        assert reported['complete'] and not reported['missing_tasks']
        assert reported['expected_tasks'] == reported['complete_tasks'] == len(expected)
        assert reported['counted_tasks'] == len(expected & counted)
        assert reported['proved_excluded_tasks'] == len(expected & excluded)
    expected_pareto = pareto(all_costs)
    actual_pareto = {semantic(row) for row in frontier['protocols']}
    assert actual_pareto == expected_pareto and len(actual_pareto) == len(frontier['protocols'])
    assert all(row['n'] <= a.maximum_length for row in frontier['protocols'])
    if frontier['schema'] == 'd2-certified-frontier-view-v1':
        assert frontier['maximum_length'] == a.maximum_length and frontier['complete_within_scope']
        assert frontier['source']['sha256'] == sha(a.merged)
    else:
        assert frontier['complete'] and frontier['continuous_maximum_length'] == a.maximum_length
    radical = sum(verify_matrix(row) > 0 for row in frontier['protocols'])
    width = read(a.width_audit); assert width['frontier_sha256'] == sha(a.frontier)
    assert width['protocols_verified'] == len(actual_pareto)
    decisions = {(d['output_id'], d['n'], d['N'], d['threshold']): d for d in width['decisions']}
    assert len(decisions) == 2*len(actual_pareto)
    for row in frontier['protocols']:
        key = (row['output_id'], row['n'], row['N'])
        assert decisions[*key, row['w']-1]['status'] == 'NO'
        assert decisions[*key, row['w']]['status'] == 'YES'
        assert decisions[*key, row['w']]['width_of_order'] == row['w']
    supplementary = {}
    for path in a.supplementary_proof:
        record = read(path); assert record.get('passed', record.get('status') == 'PASS')
        for name, expected in record['evidence'].items():
            assert sha(REPO/name) == expected, name
        supplementary[str(path)] = sha(path)
    inputs = [a.domain, a.merged, a.frontier, a.baseline, a.baseline_certification,
              a.exclusions, a.independent_pruning, a.width_audit, source_path,
              Path(__file__), Path(__file__).with_name('audit_through25.py')]
    result = dict(schema='d2-independent-cutoff-chain-audit-v1', status='PASS',
                  maximum_input_length=a.maximum_length, exact_distance=2, pareto_costs=['n', 'N', 'w'],
                  output_equivalence='Nonzero intrinsic tensor up to CNOT and S; physical radical rows retained in N and w',
                  coverage=coverage, checked_receipts=receipt_count, candidates_by_length=dict(candidates_count),
                  protocols=len(actual_pareto), intrinsic_output_classes=len({row['output_id'] for row in frontier['protocols']}),
                  physical_radical_witnesses=radical, unit_check_symplectic_counts=unit_counts,
                  previous_certification_chain=chain, supplementary_proofs=supplementary,
                  evidence={str(path): sha(path) for path in inputs},
                  elapsed_seconds=time.monotonic()-started)
    a.output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({key: result[key] for key in ('status', 'maximum_input_length', 'coverage', 'checked_receipts', 'candidates_by_length', 'protocols', 'intrinsic_output_classes')}))


if __name__ == '__main__':
    main()
