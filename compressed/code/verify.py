"""Check all 120 protocols, exact widths, schedules and the original 74-point projection.

The finite-domain completeness audit is separate: see compressed/REPRODUCE.md.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'code'))
from protocol_checks import LogicalTensor, check_matrix, exact_distance_and_coefficient, verify_basis
from width import reverse_decision, schedule


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(catalogue, original, native=None):
    require(catalogue['schema'] == 'compressed-generalised-triorthogonal-frontier-v1'
            and catalogue['maximum_protocol_length'] == 54
            and catalogue['minimum_exact_distance'] == 3
            and catalogue['partition'] == ['intrinsic_CNOT_plus_S_output', 'exact_d_Z']
            and catalogue['minimised_costs'] == ['n', 'N', 'w'], 'Incorrect classification scope')
    require(len(catalogue['outputs']) == 62 and {r['output_id']: r for r in catalogue['outputs']} == {r['output_id']: r for r in original['outputs']}, 'Output namespace differs from original release')
    original_by_index = {p['index']: p for p in original['protocols']}
    points, projection, records = set(), set(), []
    for p in catalogue['protocols']:
        key = tuple(p[x] for x in ('output_id', 'd_Z', 'n', 'N', 'w'))
        require(key not in points, 'Duplicate point')
        points.add(key)
        label, distance, n, N, w = key
        k = p['k']
        require(1 <= n <= 54 and distance >= 3 and p['r'] + k == N, 'Invalid resource tuple')
        rows = p['generator_matrix_rows']
        masks, columns = check_matrix(rows, k)
        require(len(masks) == N and len(columns) == n, 'Incorrect matrix dimensions')
        require(exact_distance_and_coefficient(columns, k) == (distance, p['error_coefficient']), 'Incorrect distance or coefficient')
        actual = schedule(rows, k, p['rotation_order_1based'])
        require(actual['rows_in_execution_order'] == p['execution_rows']
                and actual['live_rows'] == p['live_rows'] and actual['width'] == w, 'Incorrect executable schedule')
        exec_masks, exec_columns = check_matrix(p['execution_rows'], k)
        require(exact_distance_and_coefficient(exec_columns, k) == (distance, p['error_coefficient']), 'Execution changed distance')
        source = LogicalTensor(exec_masks[:k])
        ref = original_by_index[p['reference_protocol_index']]
        require(ref['output_id'] == label and ref['k'] == k and source.intrinsic(), 'Incorrect reference output')
        target = LogicalTensor(tuple(int(s, 2) for s in ref['generator_matrix_rows'][:k]))
        verify_basis(source, target, p['reference_basis_in_execution_output_coordinates'])
        slots = p['execution_row_slots']
        require(len(slots) == N, 'Wrong slot count')
        for i, (row, slot) in enumerate(zip(p['execution_rows'], slots)):
            require(slot['first_rotation'] == row.index('1') + 1
                    and slot['last_rotation'] == (n if i < k else row.rindex('1') + 1)
                    and 1 <= slot['slot'] <= w, 'Invalid row lifetime or slot')
        for j in range(1, n + 1):
            live = [s['slot'] for s in slots if s['first_rotation'] <= j <= s['last_rotation']]
            require(len(live) == len(set(live)) == p['live_rows'][j - 1], 'Occupied slot overlap')
        lower = reverse_decision(rows, k, w - 1)
        require(lower['status'] == 'NO', 'Claimed width is not minimal')
        if native:
            for threshold, expected in ((w - 1, 'NO'), (w, 'YES')):
                decision = json.loads(subprocess.check_output(
                    [str(native), '--outputs', str(k), '--threshold', str(threshold), '--max-states', '10000000'],
                    input=('\n'.join(rows) + '\n').encode()))
                require(decision['status'] == expected, 'Native width decision failed at ' + str(key) + ': ' + str(decision))
                if expected == 'YES':
                    require(schedule(rows, k, decision['order_1based'])['width'] <= threshold, 'Invalid native positive order')
        projection.add(key[:4])
        records.append(dict(point=list(key), negative_states=lower['visited']))
    require(len(points) == catalogue['total_triples'] == 120, 'Wrong frontier count')
    require({str(d): count for d, count in Counter(p[1] for p in points).items()} == catalogue['exact_distance_histogram'], 'Wrong distance histogram')
    require(not any(a != b and a[:2] == b[:2] and all(x <= y for x,y in zip(a[2:], b[2:]))
                    for a in points for b in points), 'Dominated triple')
    minimal = {p for p in projection if not any(q != p and q[:2] == p[:2]
               and q[2] <= p[2] and q[3] <= p[3] for q in projection)}
    expected = {tuple(p[x] for x in ('output_id', 'd_Z', 'n', 'N')) for p in original['protocols']}
    require(minimal == expected and len(minimal) == catalogue['old_projection_pairs'] == 74, 'Original projection regression failed')
    return dict(schema='compressed-frontier-witness-audit-v1', status='PASS', protocols=len(points),
                outputs=len(catalogue['outputs']), projected_v1_points=len(minimal),
                exact_distance_histogram=catalogue['exact_distance_histogram'],
                native_width_replay=bool(native), domain_completeness_replayed=False,
                witnesses=records)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--catalogue', type=Path, default=ROOT / 'compressed/data/frontier-through54.json')
    ap.add_argument('--native', type=Path)
    ap.add_argument('--output', type=Path)
    a = ap.parse_args()
    old_path = ROOT / 'data/protocols/pareto_frontier.json'
    raw, old_raw = a.catalogue.read_bytes(), old_path.read_bytes()
    book = json.loads(raw)
    require(hashlib.sha256(old_raw).hexdigest() == book['released_catalogue_sha256'], 'Wrong original catalogue')
    witnesses = ROOT / 'compressed/proofs/through54_witnesses.json'
    inventory = json.loads((ROOT / 'compressed/proofs/through54_audit.json').read_bytes())
    require(hashlib.sha256(witnesses.read_bytes()).hexdigest() == book['witness_sha256']
            and inventory['ledger_sha256'] == book['proof_sha256']
            and inventory['complete'] and inventory['remaining_parents'] == 0,
            'Catalogue is not bound to the retained proof')
    result = verify(book, json.loads(old_raw), a.native.resolve() if a.native else None)
    result.update(catalogue_sha256=hashlib.sha256(raw).hexdigest(), original_sha256=hashlib.sha256(old_raw).hexdigest())
    if a.output:
        with a.output.open('x') as f:
            json.dump(result, f, indent=2); f.write('\n')
    print(json.dumps({k:v for k,v in result.items() if k != 'witnesses'}, indent=2))


if __name__ == '__main__':
    main()
