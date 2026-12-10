"""One independently resumable tensor or width calculation for a raw witness."""
import argparse
import hashlib
import fcntl
import json
import math
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from raw_stage import atomic_json, digest
import process_control
sys.path.insert(0, str(HERE.parent))
from run import check_matrix, exact_distance_and_coefficient, solve_width


def value_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def load_level(path):
    receipt_path = path.with_suffix('.receipt.json')
    receipt = json.loads(receipt_path.read_text())
    if receipt['schema'] != 'd2-staged-raw-level-receipt-v1' or digest(path) != receipt['stdout_sha256']:
        raise ValueError('Invalid raw level receipt or changed raw bytes')
    records = [json.loads(line) for line in path.read_text().splitlines()]
    if not records or records[-1] != receipt['census']:
        raise ValueError('Raw level census does not match its receipt')
    candidates, census = records[:-1], records[-1]
    if (census['kind'] != 'census' or census['mode'] != 'orbits'
            or any(census[k] != receipt['inputs'][k] for k in ('n', 'r', 'k'))):
        raise ValueError('Raw census belongs to another level')
    if (len(candidates) != census['nonzero_representatives'] or
            sum(c['orbit_size'] for c in candidates) != census['weighted_nonzero']):
        raise ValueError('Raw level candidate census disagrees')
    for c in candidates:
        if c['kind'] != 'raw_candidate' or any(c[k] != receipt['inputs'][k] for k in ('n', 'r', 'k', 'check_rows')):
            raise ValueError('Raw candidate belongs to another level')
    return receipt, candidates, census


def inputs_for(raw, level_receipt, operation, tensor_worker=None):
    matrix = {k: raw[k] for k in ('n', 'k', 'r', 'logical_rows', 'check_rows')}
    identity = dict(schema='d2-staged-candidate-input-v1', operation=operation,
                    raw_record_sha256=value_hash(raw), full_matrix_sha256=value_hash(matrix),
                    raw_level_stdout_sha256=level_receipt['stdout_sha256'],
                    raw_worker_sha256=level_receipt['inputs']['worker_sha256'],
                    domain_sha256=level_receipt['inputs']['domain_sha256'],
                    source_sha256={name: digest(HERE/name) for name in ('candidate.py', 'raw_stage.py', 'process_control.py')})
    if operation == 'canonical':
        if tensor_worker is None:
            raise ValueError('Canonical stage requires tensor worker')
        identity['tensor_worker_sha256'] = digest(tensor_worker)
    else:
        root = HERE.parent.parent.parent
        identity['source_sha256'].update({
            'baseline/run.py': digest(HERE.parent/'run.py'),
            'research/verification/width.py': digest(root/'research/verification/width.py'),
            'code/code/protocol_checks.py': digest(root/'code/code/protocol_checks.py')})
    return identity


def cached(path, expected):
    if not path.exists():
        return None
    record = json.loads(path.read_text())
    if record['inputs'] != expected or record['result_sha256'] != value_hash(record['result']):
        raise ValueError(f'Candidate cache inputs or result hash mismatch: {path}')
    if record['schema'] != f'd2-staged-{expected["operation"]}-result-v1':
        raise ValueError('Wrong candidate cache schema')
    return record


def _compute(raw, receipt, operation, destination, tensor_worker=None):
    expected = inputs_for(raw, receipt, operation, tensor_worker)
    previous = cached(destination, expected)
    if previous is not None:
        return previous
    started = time.monotonic()
    if operation == 'canonical':
        command = [str(tensor_worker.resolve()), str(raw['k']), *map(str, raw['logical_rows'])]
        process = process_control.start(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            stdout, stderr = process.communicate()
            if process.returncode:
                raise RuntimeError(f'Tensor worker failed ({process.returncode}): {stderr}')
        finally:
            process_control.finished(process)
        result = json.loads(stdout)
        if set(result) != {'intrinsic_k', 'canonicalization', 'output_words'}:
            raise ValueError('Unexpected tensor worker output fields')
        if result['intrinsic_k'] != raw['intrinsic_k'] or not 1 <= result['intrinsic_k'] <= raw['k']:
            raise ValueError('Raw and independently recomputed tensor radicals disagree')
        if not result['output_words'] or any(not isinstance(v, int) or v < 0 or v >= 1 << 64 for v in result['output_words']):
            raise ValueError('Invalid canonical tensor words')
        intrinsic = result['intrinsic_k']
        scheme = ('lexicographic' if intrinsic <= 6 else
                  'pairing-product-graph-v1' if intrinsic <= 11 else 'line-product-graph-v2')
        bits = intrinsic+math.comb(intrinsic, 2)+math.comb(intrinsic, 3)
        if (result['canonicalization'] != scheme or len(result['output_words']) != (bits+63)//64
                or not any(result['output_words'])
                or (bits % 64 and result['output_words'][-1] >> (bits % 64))):
            raise ValueError('Tensor scheme, coefficient count or padding is inconsistent')
    elif operation == 'width':
        rows = [format(x, f'0{raw["n"]}b')[::-1] for x in raw['logical_rows']+raw['check_rows']]
        _, columns = check_matrix(rows, raw['k'])
        distance, coefficient = exact_distance_and_coefficient(columns, raw['k'])
        if distance != raw['d_Z'] or distance != 2 or coefficient != raw['error_coefficient']:
            raise ValueError('Raw witness failed independent distance or coefficient check')
        width, schedule = solve_width(rows, raw['k'])
        result = dict(N=len(rows), w=width, generator_matrix_rows=rows, schedule=schedule)
    else:
        raise ValueError('Unknown independent operation')
    record = dict(schema=f'd2-staged-{operation}-result-v1', inputs=expected, result=result,
                  result_sha256=value_hash(result), elapsed_seconds=time.monotonic()-started)
    destination.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(destination, record)
    return record


def compute(raw, receipt, operation, destination, tensor_worker=None):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _compute(raw, receipt, operation, destination, tensor_worker)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('operation', choices=['canonical', 'width'])
    p.add_argument('raw_level', type=Path)
    p.add_argument('candidate_index', type=int)
    p.add_argument('output', type=Path)
    p.add_argument('--tensor-worker', type=Path)
    args = p.parse_args()
    process_control.install_handlers()
    receipt, candidates, _ = load_level(args.raw_level)
    if not 0 <= args.candidate_index < len(candidates):
        raise ValueError('Candidate index outside complete raw level')
    compute(candidates[args.candidate_index], receipt, args.operation, args.output, args.tensor_worker)


if __name__ == '__main__':
    main()
