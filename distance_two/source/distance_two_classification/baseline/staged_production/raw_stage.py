"""Cache complete raw shared-prefix levels without tensor canonicalization."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
import time
import process_control

HERE = Path(__file__).resolve().parent
BASELINE = HERE.parent
sys.path.insert(0, str(BASELINE))


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4*1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def atomic_json(path, record):
    temporary = path.with_name(path.name+f'.tmp-{os.getpid()}')
    temporary.write_text(json.dumps(record, indent=2)+'\n')
    temporary.replace(path)


def identity(task, domain_hash, worker_hash):
    return dict(schema='d2-staged-raw-level-input-v1', domain_sha256=domain_hash,
                worker_sha256=worker_hash, check_space_id=task['check_space_id'],
                n=task['n'], r=task['r'], k=task['k'], check_rows=task['check_rows'])


def cache_paths(directory, q):
    return directory/f'q{q:02}.jsonl', directory/f'q{q:02}.receipt.json'


def read_cache(directory, expected):
    output, receipt_path = cache_paths(directory, expected['k'])
    if not receipt_path.exists():
        return None
    receipt = json.loads(receipt_path.read_text())
    if (receipt['schema'] != 'd2-staged-raw-level-receipt-v1'
            or receipt['inputs'] != expected or digest(output) != receipt['stdout_sha256']):
        raise ValueError(f'Prefix cache identity or digest mismatch: {receipt_path}')
    return receipt


def native_prefix(worker, task, maximum, domain_hash, output, native_seconds, augmentation_threads=1):
    """Publish a level only after its final census, retaining complete levels on failure."""
    directory = output/'raw-cache'/task['check_space_id']
    directory.mkdir(parents=True, exist_ok=True)
    worker_hash = digest(worker)
    expected = {q: identity(dict(task, k=q), domain_hash, worker_hash) for q in range(1, maximum+1)}
    prior = {q: read_cache(directory, expected[q]) for q in expected}
    if all(prior.values()):
        return dict(state='cached', completed_dimensions=list(expected))
    started = time.monotonic()
    execution_id = f'{time.time_ns()}-{os.getpid()}'
    execution_path = directory/f'execution-{execution_id}.json'
    command = [str(worker.resolve()), str(task['n']), str(maximum), *map(str, task['check_rows'])]
    execution = dict(schema='d2-staged-raw-execution-v1', command=command,
                     maximum_logical_dimension=maximum, domain_sha256=domain_hash,
                     worker_sha256=worker_hash, check_space_id=task['check_space_id'],
                     adapter_sha256=digest(__file__), time_limit_seconds=native_seconds,
                     augmentation_threads=augmentation_threads,
                     completed_dimensions=[], state='running')
    atomic_json(execution_path, execution)
    q = 1
    temporary = None
    stream = None
    candidate_count = weighted_nonzero = 0
    completed = []

    def accept(line):
        nonlocal q, temporary, stream, candidate_count, weighted_nonzero
        if q > maximum:
            raise ValueError('Native prefix emitted extra levels')
        record = json.loads(line)
        if any(record[key] != value for key, value in [('n', task['n']), ('r', task['r']), ('k', q)]):
            raise ValueError('Native prefix record belongs to another level')
        if stream is None:
            temporary = directory/f'q{q:02}.partial-{os.getpid()}'
            stream = temporary.open('wb')
        stream.write(line+b'\n')
        if record['kind'] == 'raw_candidate':
            if record['check_rows'] != task['check_rows'] or len(record['logical_rows']) != q:
                raise ValueError('Native prefix candidate has mismatched rows')
            if not isinstance(record['orbit_size'], int) or record['orbit_size'] < 1:
                raise ValueError('Invalid exact orbit size')
            candidate_count += 1
            weighted_nonzero += record['orbit_size']
            return
        if record['kind'] != 'census' or record['mode'] != 'orbits':
            raise ValueError('Expected an exact orbit census terminating the level')
        if candidate_count != record['nonzero_representatives'] or weighted_nonzero != record['weighted_nonzero']:
            raise ValueError('Prefix candidate counts disagree with census')
        if not (0 <= record['weighted_nonzero'] <= record['weighted_projective'] <= record['weighted_subspaces']):
            raise ValueError('Invalid weighted census ordering')
        if not (0 <= record['nonzero_representatives'] <= record['projective_representatives'] <= record['representatives']):
            raise ValueError('Invalid representative census ordering')
        stream.close()
        stream = None
        actual_hash = digest(temporary)
        target, receipt_path = cache_paths(directory, q)
        if prior[q] is not None:
            if actual_hash != prior[q]['stdout_sha256']:
                raise ValueError('Replayed native prefix differs from a completed cached level')
            temporary.unlink()
        else:
            temporary.replace(target)
            receipt = dict(schema='d2-staged-raw-level-receipt-v1', inputs=expected[q],
                           stdout_sha256=actual_hash, census=record,
                           completed_execution=execution_path.name,
                           adapter_sha256=digest(__file__))
            atomic_json(receipt_path, receipt)
        completed.append(q)
        execution['completed_dimensions'] = list(completed)
        atomic_json(execution_path, execution)
        print(json.dumps(dict(event='prefix_level_complete', check_space_id=task['check_space_id'],
                              k=q, candidates=candidate_count)), flush=True)
        q += 1
        candidate_count = weighted_nonzero = 0
        temporary = None

    process = None
    error = None
    returncode = None
    with (directory/f'execution-{execution_id}.log').open('wb') as stderr:
        try:
            # Inherit the runner's process group so a batch timeout also kills
            # the native child. Native timeout can terminate this child alone.
            environment = dict(os.environ, D2_PREFIX_THREADS=str(augmentation_threads))
            process = process_control.start(command, stdout=subprocess.PIPE, stderr=stderr, env=environment)
            selector = selectors.DefaultSelector()
            selector.register(process.stdout, selectors.EVENT_READ)
            pending = b''
            while True:
                remaining = native_seconds-(time.monotonic()-started)
                if remaining <= 0:
                    raise TimeoutError('Native shared-prefix time limit exceeded')
                ready = selector.select(min(remaining, 1.0))
                if not ready:
                    continue
                data = os.read(process.stdout.fileno(), 65536)
                if not data:
                    break
                pending += data
                while b'\n' in pending:
                    line, pending = pending.split(b'\n', 1)
                    if line:
                        accept(line)
            selector.close()
            if pending:
                raise ValueError('Native prefix ended with an incomplete JSONL record')
            returncode = process.wait(timeout=max(1, native_seconds-(time.monotonic()-started)))
            if returncode != 0 or q != maximum+1:
                raise RuntimeError(f'Native prefix incomplete: exit={returncode}, next_q={q}')
            execution['state'] = 'complete'
        except Exception as exception:
            error = f'{type(exception).__name__}: {exception}'
            execution['state'] = 'timeout' if isinstance(exception, (TimeoutError, subprocess.TimeoutExpired)) else 'failed'
            if process is not None and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            if process is not None:
                returncode = process.returncode
        finally:
            if process is not None:
                process_control.finished(process)
            if stream is not None:
                stream.close()
            execution.update(elapsed_seconds=time.monotonic()-started, exit_code=returncode,
                             error=error, completed_dimensions=completed)
            atomic_json(execution_path, execution)
    return execution

