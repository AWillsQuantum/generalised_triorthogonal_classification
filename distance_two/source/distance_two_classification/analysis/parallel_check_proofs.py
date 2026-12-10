"""Prepare independently verified check-space proofs in disjoint restartable chunks."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from propose_logical_pruning import analyse, reasons
from verify_logical_pruning import independently_applicable, verify_analysis

HERE = Path(__file__).resolve().parent


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def atomic_json(path, data):
    with NamedTemporaryFile(mode='w', dir=path.parent, prefix=path.name+'.', delete=False) as stream:
        json.dump(data, stream, separators=(',', ':'))
        stream.write('\n')
    Path(stream.name).replace(path)


def prepare(chunk):
    directory, identity, checks = chunk
    start = identity['first_check_index']
    path = directory / f'checks-{start:06d}.json'
    receipt_path = path.with_suffix('.receipt.json')
    if receipt_path.is_file():
        receipt = json.loads(receipt_path.read_text())
        if receipt['inputs'] != identity or digest(path) != receipt['sha256']:
            raise ValueError(f'Previously published proof chunk changed: {path}')
        return receipt
    records = []
    task_count = retained = 0
    for check in checks:
        data = analyse(check)
        verify_analysis(check, data)
        retained_k = []
        for k in range(1, check['n']//2 - check['r'] + 1):
            task_count += 1
            task = {'k': k}
            proof_types = reasons(task, data)
            if proof_types != independently_applicable(task, data):
                raise ValueError(f'Inconsistent exclusion at {check["id"]}, k={k}')
            if not proof_types:
                retained_k.append(k)
        retained += len(retained_k)
        records.append({'check_space_id': check['id'], 'analysis': data, 'retained_k': retained_k})
    atomic_json(path, records)
    receipt = {'inputs': identity, 'sha256': digest(path), 'task_count': task_count, 'retained': retained}
    atomic_json(receipt_path, receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--length', type=int, required=True)
    parser.add_argument('--workers', type=int, required=True)
    parser.add_argument('--chunk-size', type=int, default=128)
    parser.add_argument('--first-chunk', type=int, default=0)
    parser.add_argument('--stop-chunk', type=int)
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError('Independent verification requires enabled assertions')
    domain = json.loads(args.source.read_text())
    if domain['schema'] != 'd2-complete-check-domain-v1' or not domain['minimum_length'] <= args.length <= domain['maximum_length']:
        raise ValueError('Length outside complete check-space domain')
    checks = [check for check in domain['check_spaces'] if check['n'] == args.length]
    if len(set(c['id'] for c in checks)) != len(checks) or min(args.workers, args.chunk_size) < 1:
        raise ValueError('Invalid check list or job configuration')
    count = (len(checks) + args.chunk_size - 1) // args.chunk_size
    stop = count if args.stop_chunk is None else args.stop_chunk
    if not 0 <= args.first_chunk < stop <= count:
        raise ValueError('Requested chunk interval outside domain')
    args.output.mkdir(parents=True, exist_ok=True)
    common = dict(schema='d2-verified-check-proofs-v1', source_sha256=digest(args.source), length=args.length,
                  check_count=len(checks), chunk_size=args.chunk_size, verifier_sha256=digest(HERE/'verify_logical_pruning.py'),
                  generator_sha256=digest(HERE/'propose_logical_pruning.py'), driver_sha256=digest(Path(__file__)))
    def chunks():
        for index in range(args.first_chunk, stop):
            start = index*args.chunk_size
            group = checks[start:start+args.chunk_size]
            yield args.output, dict(common, first_check_index=start, group_size=len(group)), group
    tasks = retained = 0
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for number, receipt in enumerate(pool.map(prepare, chunks()), 1):
            tasks += receipt['task_count']
            retained += receipt['retained']
            if number % 25 == 0:
                print(number, 'chunks verified', flush=True)
    print(f'Verified chunks [{args.first_chunk}, {stop}) of {count}, covering {tasks} tasks with {retained} retained')


if __name__ == '__main__':
    main()
