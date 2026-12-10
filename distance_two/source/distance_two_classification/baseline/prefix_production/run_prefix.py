"""Cache complete shared-prefix levels and compute selected exact-width receipts."""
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

HERE = Path(__file__).resolve().parent
BASELINE = HERE.parent
sys.path.insert(0, str(BASELINE))
from run import check_matrix, exact_distance_and_coefficient, solve_width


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
    return dict(schema='d2-prefix-level-input-v1', domain_sha256=domain_hash,
                worker_sha256=worker_hash, check_space_id=task['check_space_id'],
                n=task['n'], r=task['r'], k=task['k'], check_rows=task['check_rows'])


def cache_paths(directory, q):
    return directory/f'q{q:02}.jsonl', directory/f'q{q:02}.receipt.json'


def read_cache(directory, expected):
    output, receipt_path = cache_paths(directory, expected['k'])
    if not receipt_path.exists():
        return None
    receipt = json.loads(receipt_path.read_text())
    if receipt['inputs'] != expected or digest(output) != receipt['stdout_sha256']:
        raise ValueError(f'Prefix cache identity or digest mismatch: {receipt_path}')
    return receipt


def native_prefix(worker, task, maximum, domain_hash, output, native_seconds, augmentation_threads=1):
    """Publish a level only after its final census, retaining complete levels on failure."""
    directory = output/'prefix-cache'/task['check_space_id']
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
    execution = dict(schema='d2-prefix-execution-v1', command=command,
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
        if record['kind'] == 'candidate':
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
            receipt = dict(schema='d2-prefix-level-receipt-v1', inputs=expected[q],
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
            process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=stderr, env=environment)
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
            if stream is not None:
                stream.close()
            execution.update(elapsed_seconds=time.monotonic()-started, exit_code=returncode,
                             error=error, completed_dimensions=completed)
            atomic_json(execution_path, execution)
    return execution


def width_task(task, domain_hash, worker_hash, output):
    directory = output/'prefix-cache'/task['check_space_id']
    expected = identity(task, domain_hash, worker_hash)
    receipt = read_cache(directory, expected)
    if receipt is None:
        return False
    native_path, native_receipt = cache_paths(directory, task['k'])
    manifest = dict(task=task, mode='orbits', domain_sha256=domain_hash, worker_sha256=worker_hash,
                    source_sha256={'prefix_production/run_prefix.py': digest(__file__), 'run.py': digest(BASELINE/'run.py')},
                    execution=dict(kind='shared-prefix-cached-level', level_inputs=expected,
                                   native_stdout_sha256=receipt['stdout_sha256']))
    stem = f'task-{task["index"]:06d}-orbits'
    identity_path = output/(stem+'.inputs.json')
    if identity_path.exists():
        if json.loads(identity_path.read_text()) != manifest:
            raise ValueError(f'Width receipt inputs changed: {identity_path}')
    else:
        atomic_json(identity_path, manifest)
    result_path = output/(stem+'.json')
    if result_path.exists():
        result = json.loads(result_path.read_text())
        if result['inputs'] != manifest or result['worker_stdout_sha256'] != receipt['stdout_sha256']:
            raise ValueError('Completed width result has inconsistent provenance')
        return True
    started = time.monotonic()
    records = [json.loads(line) for line in native_path.read_text().splitlines()]
    census = records[-1]
    if census != receipt['census']:
        raise ValueError('Cached census differs from its receipt')
    progress_path = output/(stem+'.progress.json')
    candidates = []
    if progress_path.exists():
        previous = json.loads(progress_path.read_text())
        if previous['inputs'] != manifest or previous['worker_stdout_sha256'] != receipt['stdout_sha256']:
            raise ValueError('Width progress belongs to different inputs')
        candidates = previous['candidates']
        for completed, raw in zip(candidates, records[:-1]):
            if any(completed[key] != value for key, value in raw.items()):
                raise ValueError('Width progress changed a native candidate')
    if len(candidates) > len(records)-1:
        raise ValueError('Width progress has extra candidates')
    for record in records[len(candidates):-1]:
        if record['kind'] != 'candidate':
            raise ValueError('Noncandidate before final prefix census')
        rows = [format(x, f'0{task["n"]}b')[::-1] for x in record['logical_rows']+record['check_rows']]
        _, columns = check_matrix(rows, task['k'])
        distance, coefficient = exact_distance_and_coefficient(columns, task['k'])
        if distance != 2 or coefficient != record['error_coefficient']:
            raise ValueError('Native candidate failed independent matrix/distance checks')
        width, schedule = solve_width(rows, task['k'])
        candidate = dict(record, N=len(rows), w=width, generator_matrix_rows=rows, schedule=schedule)
        candidate['output_id'] = ('Q' if record['canonicalization'] == 'lexicographic' else 'GQ')+str(record['intrinsic_k'])+'_'+''.join(f'{word:016x}' for word in record['output_words'])
        candidates.append(candidate)
        atomic_json(progress_path, dict(inputs=manifest, worker_stdout_sha256=receipt['stdout_sha256'], candidates=candidates))
    if len(candidates) != census['nonzero_representatives'] or sum(row['orbit_size'] for row in candidates) != census['weighted_nonzero']:
        raise ValueError('Completed width candidate census mismatch')
    result = dict(schema='d2-logical-task-result-v1', inputs=manifest, census=census, candidates=candidates,
                  elapsed_seconds=time.monotonic()-started, elapsed_seconds_scope='width phase of this invocation',
                  worker_stdout_sha256=receipt['stdout_sha256'],
                  prefix_native_receipt=dict(path=str(native_receipt.relative_to(output)), sha256=digest(native_receipt)))
    atomic_json(result_path, result)
    print(json.dumps(dict(event='width_task_complete', index=task['index'], candidates=len(candidates))), flush=True)
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('domain', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--worker', type=Path, required=True)
    p.add_argument('--selection', type=Path, required=True)
    p.add_argument('--check-space-id', required=True)
    p.add_argument('--native-seconds', type=int, default=7200)
    p.add_argument('--augmentation-threads', type=int, default=1)
    p.add_argument('--phase', choices=['all', 'native', 'width'], default='all')
    args = p.parse_args()
    if min(args.native_seconds, args.augmentation_threads) < 1:
        raise ValueError('Time limit and augmentation thread count must be positive')
    if args.augmentation_threads > 256:
        raise ValueError('The native prefix worker supports at most 256 augmentation threads')
    domain_hash = digest(args.domain)
    domain = json.loads(args.domain.read_text())
    selection = json.loads(args.selection.read_text())
    if selection['manifest_sha256'] != domain_hash:
        raise ValueError('Selection is bound to another task manifest')
    indices = selection['task_indices']
    if (len(set(indices)) != len(indices) or selection['selected_count'] != len(indices)
            or any(not isinstance(i, int) or not 0 <= i < len(domain['tasks']) for i in indices)):
        raise ValueError('Invalid task selection')
    tasks = [domain['tasks'][i] for i in indices if domain['tasks'][i]['check_space_id'] == args.check_space_id]
    if not tasks or any(not t['supported'] for t in tasks):
        raise ValueError('Empty or unsupported prefix task group')
    if any(t['index'] != i for i, t in enumerate(domain['tasks'])):
        raise ValueError('Task indices are not manifest positions')
    tasks.sort(key=lambda t: t['k'])
    for t in tasks:
        if any(t[k] != tasks[0][k] for k in ['n', 'r', 'check_rows']):
            raise ValueError('Inconsistent check group')
    args.output.mkdir(parents=True, exist_ok=True)
    cache = args.output/'prefix-cache'/args.check_space_id
    cache.mkdir(parents=True, exist_ok=True)
    lock = (cache/'lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    native = dict(state='not_requested')
    if args.phase in ['all', 'native']:
        native = native_prefix(args.worker, tasks[0], max(t['k'] for t in tasks), domain_hash,
                               args.output, args.native_seconds, args.augmentation_threads)
    completed = []
    if args.phase in ['all', 'width']:
        for task in tasks:
            if width_task(task, domain_hash, digest(args.worker), args.output):
                completed.append(task['index'])
    summary = dict(check_space_id=args.check_space_id, phase=args.phase, native_state=native['state'],
                   selected_task_indices=[t['index'] for t in tasks], completed_task_indices=completed)
    atomic_json(cache/f'group-{args.phase}.json', summary)
    if args.phase == 'native':
        return 0 if native['state'] in ['complete', 'cached'] else 1
    return 0 if len(completed) == len(tasks) else 1


if __name__ == '__main__':
    raise SystemExit(main())
