"""Certify complete projective unit-check levels without claiming a full census.

The top level is filtered from an independently mass-certified full self-dual
ledger. Each lower level is certified by exact projective incidence counting.
All projective states are kept, including those with zero trilinear output.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
import hashlib
import json
from math import factorial
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent/'selfdual_descent'))
from unit_level import full_mass, materialize
sys.path.insert(0, str(HERE.parent/'staged_production'))
import process_control


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def packed(value):
    return (json.dumps(value, separators=(',', ':'), sort_keys=True)+'\n').encode()


def publish(path, data):
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError('Existing immutable artifact differs: '+str(path))
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        stream.write(data)
        temporary = Path(stream.name)
    temporary.replace(path)


def source_hashes():
    return {str(path.resolve().relative_to(ROOT)): sha(path) for path in (
        Path(__file__), HERE/'worker.cpp', HERE/'build.py',
        HERE.parent/'selfdual_descent/unit_level.py',
        HERE.parent/'staged_production/process_control.py')}


def admissible(rows, n):
    columns = [sum(((word >> j) & 1) << i for i, word in enumerate(rows)) for j in range(n)]
    if len(set(columns)) != n:
        raise ValueError('Parent is not projective')
    forbidden = {a ^ b for i, a in enumerate(columns) for b in columns[i+1:]}
    if 0 in forbidden:
        raise ValueError('Zero difference in projective parent')
    return (1 << len(rows))-1-len(forbidden)


def read_ledger(path, n, k, *, projective):
    records = []
    previous = None
    order = factorial(n)
    for line in path.open():
        row = json.loads(line)
        key = tuple(row['key'])
        if previous is not None and key <= previous:
            raise ValueError('Ledger keys are not strictly increasing')
        previous = key
        if len(row['logical_rows']) != k or row['automorphism_order'] <= 0 or row['orbit_size'] <= 0:
            raise ValueError('Invalid flag dimensions or group order')
        if row['automorphism_order'] * row['orbit_size'] != order:
            raise ValueError('Incorrect orbit weight')
        is_projective, _ = materialize(row['logical_rows'], n)
        if projective and (not is_projective or row.get('kind') != 'projective_orbit'):
            raise ValueError('Nonprojective record in projective ledger')
        records.append(row)
    return records


def load_source(path, n, k, seed):
    """Check the complete source and every physical representative before work."""
    proof_path = path.with_suffix('.proof.json')
    proof = json.loads(proof_path.read_bytes())
    source_k = k if seed else k+1
    if (proof['n'], proof['k'], proof['check_rows']) != (n, source_k, [(1 << n)-1]):
        raise ValueError('Source domain mismatch')
    if proof['ledger_sha256'] != sha(path):
        raise ValueError('Source ledger digest mismatch')
    rows = read_ledger(path, n, source_k, projective=not seed)
    mass = sum(row['orbit_size'] for row in rows)
    if seed:
        if k != n//2-1 or proof['schema'] != 'd2-unit-descent-complete-v1':
            raise ValueError('Seed must be a complete full maximal unit ledger')
        if len(rows) != proof['orbits'] or mass != proof['mass'] or mass != full_mass(n, k):
            raise ValueError('Seed full isotropic mass disagrees')
    else:
        if proof['schema'] != 'd2-projective-descent-complete-v1':
            raise ValueError('Parent is not a complete projective level')
        if len(rows) != proof['projective_orbits'] or mass != proof['projective_mass']:
            raise ValueError('Parent projective mass disagrees')
        if proof['expected_projective_mass'] != mass:
            raise ValueError('Parent incidence certificate disagrees')
        # Bind and validate the complete producer evidence, not just its final
        # aggregate. The independent verifier replays the ancestor chain.
        verify_parts(path.parent, proof)
    return rows, dict(ledger_sha256=sha(path), proof_sha256=sha(proof_path),
                      parent_file=path.name, source_k=source_k,
                      source_projective_only=not seed)


def verify_parts(directory, proof):
    expected_start = 0
    for item in proof['parts']:
        output = directory/item['output']
        receipt_path = directory/item['receipt']
        if sha(output) != item['output_sha256'] or sha(receipt_path) != item['receipt_sha256']:
            raise ValueError('Changed parent part evidence')
        receipt = json.loads(receipt_path.read_bytes())
        if receipt['output_sha256'] != sha(output) or receipt['inputs']['start'] != expected_start:
            raise ValueError('Parent range coverage is incomplete')
        if receipt['inputs']['domain'] != proof['domain']:
            raise ValueError('Parent part identity mismatch')
        expected_start += receipt['inputs']['count']
    if expected_start != proof['input_orbits']:
        raise ValueError('Parent ranges do not cover every input orbit')


def stop(process):
    for signum in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, signum)
        except ProcessLookupError:
            pass
        if signum == signal.SIGTERM:
            time.sleep(0.2)
    process.wait()


def run(args):
    n, k = args.n, args.k
    if not 4 <= n <= 32 or n % 2 or not 1 <= k < n//2:
        raise ValueError('Unsupported unit-check domain')
    if min(args.chunk, args.workers, args.seconds, args.job_seconds) <= 0:
        raise ValueError('Resource limits must be positive')
    seed = bool(args.seed)
    rows, source = load_source(args.seed or args.parent, n, k, seed)
    directory = args.directory
    directory.mkdir(parents=True, exist_ok=True)
    lock = (directory/f'q{k:02}.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    parts = directory/f'q{k:02}-parts'
    parts.mkdir(exist_ok=True)
    binary_hash = sha(args.worker)
    build_path = args.worker.with_suffix('.build.json')
    build = json.loads(build_path.read_bytes())
    if build['binary_sha256'] != binary_hash or build['schema'] != 'd2-projective-descent-build-v1':
        raise ValueError('Worker build receipt differs')
    for name, expected in build['inputs']['sources'].items():
        if sha(ROOT/name) != expected:
            raise ValueError('Changed worker source '+name)
    mode = 'seed' if seed else 'down'
    domain = dict(n=n, k=k, check_rows=[(1 << n)-1], mode=mode, source=source,
                  worker_sha256=binary_hash, build_sha256=sha(build_path), sources=source_hashes())
    if seed:
        expected_mass = sum(row['orbit_size'] for row in rows if materialize(row['logical_rows'], n)[0])
        incidence = divisor = None
    else:
        divisor = (1 << (n-2-2*k))-1
        if divisor <= 0:
            raise ValueError('Invalid child extension multiplicity')
        incidence = sum(row['orbit_size']*admissible(row['logical_rows'], n) for row in rows)
        if incidence % divisor:
            raise ValueError('Projective incidence is not exactly divisible')
        expected_mass = incidence//divisor
    deadline = time.monotonic()+args.job_seconds

    def execute(start):
        batch = rows[start:start+args.chunk]
        payload = ''.join(' '.join(map(str, row['logical_rows']))+'\n' for row in batch).encode()
        destination = parts/f'{start:09d}-{len(batch):05d}.jsonl'
        receipt_path = destination.with_suffix('.receipt.json')
        inputs = dict(domain=domain, start=start, count=len(batch),
                      payload_sha256=hashlib.sha256(payload).hexdigest())
        if receipt_path.exists():
            receipt = json.loads(receipt_path.read_bytes())
            if receipt['inputs'] != inputs or receipt['output_sha256'] != sha(destination):
                raise ValueError('Changed immutable chunk')
            data = destination.read_bytes()
        else:
            remaining = deadline-time.monotonic()
            if remaining <= 0:
                raise TimeoutError('Finite job budget exhausted; completed chunks retained')
            process = process_control.start(
                [str(args.worker.resolve()), mode, str(n), str(k if seed else k+1), str((1 << n)-1)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, separate_group=True)
            try:
                try:
                    data, error = process.communicate(payload, timeout=min(args.seconds, remaining))
                except subprocess.TimeoutExpired:
                    stop(process)
                    raise TimeoutError('Native chunk deadline exceeded; completed chunks retained')
                if process.returncode:
                    raise RuntimeError(error.decode(errors='replace'))
            finally:
                stop(process)
                process_control.finished(process)
        parsed = [json.loads(line) for line in data.splitlines()]
        footer = parsed.pop()
        good = [row for row in batch if materialize(row['logical_rows'], n)[0]]
        if (footer['kind'] != 'projective_complete' or footer['input_orbits'] != len(batch)
                or footer['input_projective_orbits'] != len(good)
                or footer['input_projective_mass'] != sum(row['orbit_size'] for row in good)
                or footer['support_order'] != factorial(n)
                or footer['distinct_projective_orbits'] != len(parsed)):
            raise ValueError('Native parent or output census disagrees')
        if not seed:
            if footer['admissible_functionals'] != sum(admissible(row['logical_rows'], n) for row in batch):
                raise ValueError('Native admissible-functional count disagrees')
            if footer['weighted_incidence'] != sum(row['orbit_size']*admissible(row['logical_rows'], n) for row in batch):
                raise ValueError('Native weighted incidence disagrees')
        if not receipt_path.exists():
            publish(destination, data)
            publish(receipt_path, packed(dict(inputs=inputs, output_sha256=sha(destination))))
        return destination, receipt_path, parsed, footer

    # executor.map preserves increasing parent-range order, making the chosen
    # representative deterministic despite concurrent native processes.
    distinct, inventory = {}, []
    order = factorial(n)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for destination, receipt, batch, footer in pool.map(execute, range(0, len(rows), args.chunk)):
            inventory.append(dict(output=str(destination.relative_to(directory)),
                                  receipt=str(receipt.relative_to(directory)),
                                  output_sha256=sha(destination), receipt_sha256=sha(receipt)))
            previous = None
            for row in batch:
                key = tuple(row['key'])
                if previous is not None and key <= previous:
                    raise ValueError('Native child keys are not unique and ordered')
                previous = key
                if (row['kind'] != 'projective_orbit' or len(row['logical_rows']) != k
                        or row['automorphism_order'] <= 0 or row['orbit_size'] <= 0
                        or row['automorphism_order']*row['orbit_size'] != order
                        or not materialize(row['logical_rows'], n)[0]):
                    raise ValueError('Invalid native projective child')
                if key in distinct:
                    if distinct[key]['orbit_size'] != row['orbit_size']:
                        raise ValueError('Exact canonical key has conflicting weight')
                else:
                    distinct[key] = row
            print(json.dumps(dict(kind='progress', n=n, k=k, chunks=len(inventory),
                                  unique_projective_orbits=len(distinct))), flush=True)
    orbits = [distinct[key] for key in sorted(distinct)]
    mass = sum(row['orbit_size'] for row in orbits)
    if mass != expected_mass:
        raise ValueError(f'Projective incidence mass mismatch: {mass} != {expected_mass}')
    if seed:
        expected = {tuple(row['key']): row['orbit_size'] for row in rows if materialize(row['logical_rows'], n)[0]}
        if {tuple(row['key']): row['orbit_size'] for row in orbits} != expected:
            raise ValueError('Seed marked flags disagree after independent canonicalization')
    raw = []
    for row in orbits:
        _, intrinsic = materialize(row['logical_rows'], n)
        if intrinsic:
            raw.append(dict(kind='raw_candidate', n=n, k=k, r=1, intrinsic_k=intrinsic,
                            d_Z=2, error_coefficient=n*(n-1)//2, orbit_size=row['orbit_size'],
                            logical_rows=row['logical_rows'], check_rows=[(1 << n)-1]))
    census = dict(kind='projective_census', coverage='all_projective_unit_isotropic_orbits',
                  n=n, k=k, r=1, quotient_dimension=n-2, projective_representatives=len(orbits),
                  weighted_projective=mass, nonzero_representatives=len(raw),
                  weighted_nonzero=sum(row['orbit_size'] for row in raw))
    ledger = directory/f'q{k:02}-ledger.jsonl'
    raw_file = directory/f'q{k:02}-raw.jsonl'
    publish(ledger, b''.join(packed(row) for row in orbits))
    publish(raw_file, b''.join(packed(row) for row in [*raw, census]))
    proof = dict(schema='d2-projective-descent-complete-v1', n=n, k=k, check_rows=[(1 << n)-1],
                 domain=domain, input_orbits=len(rows), projective_orbits=len(orbits), projective_mass=mass,
                 weighted_parent_incidence=incidence, child_upper_extension_count=divisor,
                 expected_projective_mass=expected_mass, census=census, parts=inventory,
                 ledger_sha256=sha(ledger), raw_sha256=sha(raw_file))
    publish(ledger.with_suffix('.proof.json'), packed(proof))
    print(json.dumps(census), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('n', type=int)
    parser.add_argument('k', type=int)
    parser.add_argument('directory', type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--seed', type=Path, help='Full maximal mass-certified isotropic ledger')
    source.add_argument('--parent', type=Path, help='Complete projective parent ledger')
    parser.add_argument('--worker', type=Path, required=True)
    parser.add_argument('--chunk', type=int, default=8)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--seconds', type=int, default=300)
    parser.add_argument('--job-seconds', type=int, default=3600)
    args = parser.parse_args()
    process_control.install_handlers()
    run(args)


if __name__ == '__main__':
    main()
