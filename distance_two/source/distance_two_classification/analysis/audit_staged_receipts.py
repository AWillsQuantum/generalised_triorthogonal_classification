"""Audit a fetched staged campaign's coverage, cache bindings and physical witnesses."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / 'code/code'))
sys.path.insert(0, str(ROOT.parent / 'research/verification'))
from protocol_checks import check_matrix, exact_distance_and_coefficient
from width import schedule


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def value_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('domain', type=Path)
    p.add_argument('selection', type=Path)
    p.add_argument('folder', type=Path)
    p.add_argument('--minimum-length', type=int, required=True)
    p.add_argument('--maximum-length', type=int, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    if a.output.exists():
        raise ValueError('Refusing to replace an existing audit')
    domain = json.loads(a.domain.read_text())
    selected = json.loads(a.selection.read_text())
    domain_hash = digest(a.domain)
    assert selected['manifest_sha256'] == domain_hash
    wanted = {i for i in selected['task_indices']
              if a.minimum_length <= domain['tasks'][i]['n'] <= a.maximum_length}
    found = set()
    candidates_by_q = collections.Counter()
    candidates_by_intrinsic = collections.Counter()
    workers = set()
    tensor_workers = set()
    inventory = {}
    for path in sorted(a.folder.glob('task-*-orbits.json')):
        actual = json.loads(path.read_text())
        assert actual['schema'] == 'd2-logical-task-result-v1'
        inputs = actual['inputs']
        task = inputs['task']
        index = task['index']
        assert index in wanted and index not in found
        assert path.name == f'task-{index:06d}-orbits.json'
        assert task == domain['tasks'][index]
        assert inputs['domain_sha256'] == domain_hash
        found.add(index)
        workers.add(inputs['worker_sha256'])
        tensor_workers.add(inputs['execution']['tensor_worker_sha256'])
        for name, expected_hash in inputs['source_sha256'].items():
            assert digest(ROOT / 'baseline/staged_production' / name) == expected_hash
        census = actual['census']
        assert census['kind'] == 'census' and census['mode'] == 'orbits'
        assert all(census[key] == task[key] for key in ('n', 'r', 'k'))
        assert len(actual['candidates']) == census['nonzero_representatives']
        assert sum(c['orbit_size'] for c in actual['candidates']) == census['weighted_nonzero']
        staged = actual['staged_evidence']
        receipt_path = a.folder / staged['raw_level_receipt']
        assert digest(receipt_path) == staged['raw_level_receipt_sha256']
        receipt = json.loads(receipt_path.read_text())
        assert receipt['schema'] == 'd2-staged-raw-level-receipt-v1'
        assert receipt['inputs']['domain_sha256'] == domain_hash
        assert receipt['inputs']['worker_sha256'] == inputs['worker_sha256']
        assert all(receipt['inputs'][key] == task[key]
                   for key in ('n', 'r', 'k', 'check_space_id', 'check_rows'))
        raw_path = receipt_path.with_name(receipt_path.name.replace('.receipt.json', '.jsonl'))
        assert digest(raw_path) == receipt['stdout_sha256'] == actual['worker_stdout_sha256']
        records = [json.loads(line) for line in raw_path.read_text().splitlines()]
        assert records[-1] == receipt['census'] == census
        cached_candidates = staged['candidate_caches']
        assert len(records) == len(actual['candidates']) + 1
        assert len(cached_candidates) == len(actual['candidates'])
        for position, (candidate, raw, bound) in enumerate(zip(actual['candidates'], records[:-1], cached_candidates)):
            assert bound['candidate_index'] == position
            assert candidate['kind'] == 'candidate' and raw['kind'] == 'raw_candidate'
            assert all(candidate[key] == value for key, value in raw.items() if key != 'kind')
            assert candidate['logical_rows'] + candidate['check_rows'] == [int(row[::-1], 2) for row in candidate['generator_matrix_rows']]
            assert candidate['N'] == candidate['k'] + candidate['r']
            _, columns = check_matrix(candidate['generator_matrix_rows'], candidate['k'])
            distance, coefficient = exact_distance_and_coefficient(columns, candidate['k'])
            assert distance == candidate['d_Z'] == 2
            assert coefficient == candidate['error_coefficient']
            rebuilt_schedule = schedule(candidate['generator_matrix_rows'], candidate['k'], candidate['schedule']['order_1based'])
            assert rebuilt_schedule == candidate['schedule']
            assert rebuilt_schedule['width'] == candidate['w']
            intrinsic = candidate['intrinsic_k']
            scheme = ('lexicographic' if intrinsic <= 6 else
                      'pairing-product-graph-v1' if intrinsic <= 11 else 'line-product-graph-v2')
            assert candidate['canonicalization'] == scheme
            words = candidate['output_words']
            bits = intrinsic + intrinsic * (intrinsic - 1) // 2 + intrinsic * (intrinsic - 1) * (intrinsic - 2) // 6
            assert len(words) == (bits + 63) // 64 and any(words)
            assert all(isinstance(word, int) and 0 <= word < 2**64 for word in words)
            assert words[-1] < 2**(bits % 64 or 64)
            output_id = ('Q' if intrinsic <= 6 else 'GQ') + str(intrinsic) + '_' + ''.join(f'{word:016x}' for word in words)
            assert candidate['output_id'] == output_id
            for operation in ('canonical', 'width'):
                cache_path = a.folder / bound[operation + '_path']
                assert digest(cache_path) == bound[operation + '_sha256']
                cache = json.loads(cache_path.read_text())
                identity = cache['inputs']
                assert cache['result_sha256'] == value_hash(cache['result'])
                assert all(candidate[key] == value for key, value in cache['result'].items())
                assert identity['raw_record_sha256'] == value_hash(raw)
                assert identity['full_matrix_sha256'] == value_hash({key: raw[key] for key in ('n', 'k', 'r', 'logical_rows', 'check_rows')})
                assert identity['raw_level_stdout_sha256'] == receipt['stdout_sha256']
                assert identity['raw_worker_sha256'] == inputs['worker_sha256']
                assert identity['domain_sha256'] == domain_hash
                if operation == 'canonical':
                    assert identity['tensor_worker_sha256'] == inputs['execution']['tensor_worker_sha256']
                else:
                    assert 'tensor_worker_sha256' not in identity
            candidates_by_q[candidate['k']] += 1
            candidates_by_intrinsic[intrinsic] += 1
        inventory[str(index)] = dict(path=str(path), sha256=digest(path))
    assert found == wanted, sorted(wanted - found)
    output = dict(status='PASS', minimum_length=a.minimum_length, maximum_length=a.maximum_length,
                  selected_tasks=len(wanted), received_tasks=len(found), missing_selected_tasks=[],
                  candidates=sum(candidates_by_q.values()), candidates_by_physical_q=dict(sorted(candidates_by_q.items())),
                  candidates_by_intrinsic_q=dict(sorted(candidates_by_intrinsic.items())),
                  complete_cache_chains=True, physical_distance_and_schedules_checked=True,
                  optimal_width_independently_reproved=False,
                  domain_sha256=domain_hash, selection_sha256=digest(a.selection),
                  raw_worker_sha256=sorted(workers), tensor_worker_sha256=sorted(tensor_workers),
                  verifier_sha256=digest(Path(__file__)), receipts=inventory)
    a.output.write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps({key: value for key, value in output.items() if key != 'receipts'}))


if __name__ == '__main__':
    main()
