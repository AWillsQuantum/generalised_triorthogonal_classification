"""Run independent raw enumeration, memory-budgeted tensors, widths and assembly."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from raw_stage import atomic_json, cache_paths, digest, identity, native_prefix, read_cache
from candidate import cached, inputs_for, load_level
import process_control


def memory_reservation(intrinsic):
    if not 1 <= intrinsic <= 13:
        raise ValueError('Tensor memory schedule currently supports intrinsic dimensions 1..13')
    return {13: 24, 12: 12, 11: 6, 10: 2}.get(intrinsic, 1)


class MemoryBudget:
    def __init__(self, total):
        self.total = self.available = total
        self.condition = threading.Condition()

    def acquire(self, amount):
        if amount > self.total:
            return False
        with self.condition:
            self.condition.wait_for(lambda: self.available >= amount)
            self.available -= amount
        return True

    def release(self, amount):
        with self.condition:
            self.available += amount
            self.condition.notify_all()


def candidate_path(output, task, index, operation):
    return output/'candidate-cache'/task['check_space_id']/f'q{task["k"]:02}'/f'candidate-{index:08d}-{operation}.json'


def subprocess_candidate(operation, level, index, destination, tensor_worker, seconds, memory, reservation):
    if not memory.acquire(reservation):
        return dict(state='deferred_memory', operation=operation, candidate_index=index,
                    required_gib=reservation, available_budget_gib=memory.total)
    started = time.monotonic()
    destination.parent.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, '-B', str(HERE/'candidate.py'), operation, str(level), str(index), str(destination)]
    if operation == 'canonical':
        command += ['--tensor-worker', str(tensor_worker)]
    state = 'complete'
    process = None
    try:
        with destination.with_suffix('.log').open('w') as log:
            process = process_control.start(command, stdout=log, stderr=subprocess.STDOUT, separate_group=True)
            try:
                code = process.wait(timeout=seconds)
                if code:
                    state = 'failed'
            except subprocess.TimeoutExpired:
                state = 'timeout'
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                code = process.returncode
        return dict(state=state, operation=operation, candidate_index=index, exit_code=code,
                    reserved_gib=reservation, elapsed_seconds=time.monotonic()-started)
    finally:
        if process is not None:
            process_control.finished(process)
        memory.release(reservation)


def assemble(task, domain_hash, raw_worker, tensor_worker, output):
    directory = output/'raw-cache'/task['check_space_id']
    level, receipt_path = cache_paths(directory, task['k'])
    expected = identity(task, domain_hash, digest(raw_worker))
    level_receipt = read_cache(directory, expected)
    if level_receipt is None:
        return False
    receipt, records, census = load_level(level)
    candidates, cache_inventory = [], []
    for index, raw in enumerate(records):
        canonical_path = candidate_path(output, task, index, 'canonical')
        width_path = candidate_path(output, task, index, 'width')
        canonical = cached(canonical_path, inputs_for(raw, receipt, 'canonical', tensor_worker))
        width = cached(width_path, inputs_for(raw, receipt, 'width'))
        if canonical is None or width is None:
            return False
        candidate = dict(raw, kind='candidate', **width['result'])
        candidate.update(canonical['result'])
        candidate['output_id'] = ('Q' if candidate['canonicalization'] == 'lexicographic' else 'GQ')+str(candidate['intrinsic_k'])+'_'+''.join(f'{word:016x}' for word in candidate['output_words'])
        candidates.append(candidate)
        cache_inventory.append(dict(candidate_index=index,
                                    canonical_path=str(canonical_path.relative_to(output)), canonical_sha256=digest(canonical_path),
                                    width_path=str(width_path.relative_to(output)), width_sha256=digest(width_path)))
    if len(candidates) != census['nonzero_representatives'] or sum(c['orbit_size'] for c in candidates) != census['weighted_nonzero']:
        raise ValueError('Assembled candidate count or exact orbit sum disagrees')
    inputs = dict(task=task, mode='orbits', domain_sha256=domain_hash, worker_sha256=digest(raw_worker),
                  source_sha256={name: digest(HERE/name) for name in ('pipeline.py', 'candidate.py', 'raw_stage.py', 'process_control.py')},
                  execution=dict(kind='independent-raw-tensor-width-stages', tensor_worker_sha256=digest(tensor_worker),
                                 raw_level_stdout_sha256=receipt['stdout_sha256']))
    result = dict(schema='d2-logical-task-result-v1', inputs=inputs, census=census, candidates=candidates,
                  worker_stdout_sha256=receipt['stdout_sha256'],
                  staged_evidence=dict(raw_level_receipt=str(receipt_path.relative_to(output)),
                                       raw_level_receipt_sha256=digest(receipt_path), candidate_caches=cache_inventory))
    path = output/f'task-{task["index"]:06d}-orbits.json'
    if path.exists():
        if json.loads(path.read_text()) != result:
            raise ValueError('Existing assembled receipt differs from verified stage caches')
    else:
        atomic_json(path, result)
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('domain', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--selection', type=Path, required=True)
    p.add_argument('--raw-worker', type=Path, required=True)
    p.add_argument('--tensor-worker', type=Path, required=True)
    p.add_argument('--phase', choices=['raw', 'canonical', 'width', 'process', 'assemble', 'all'], default='all')
    p.add_argument('--raw-workers', type=int, default=4)
    p.add_argument('--augmentation-threads', type=int, default=1)
    p.add_argument('--canonical-workers', type=int, default=8)
    p.add_argument('--width-workers', type=int, default=4)
    p.add_argument('--memory-gib', type=int, default=64)
    p.add_argument('--raw-seconds', type=int, default=7200)
    p.add_argument('--candidate-seconds', type=int, default=3600)
    p.add_argument('--minimum-length', type=int, default=0)
    p.add_argument('--maximum-length', type=int, default=1000)
    p.add_argument('--minimum-quotient-dimension', type=int, default=0)
    p.add_argument('--maximum-quotient-dimension', type=int, default=63)
    p.add_argument('--pruning-certificates', type=Path)
    args = p.parse_args()
    process_control.install_handlers()
    if min(args.raw_workers, args.augmentation_threads, args.canonical_workers, args.width_workers,
           args.memory_gib, args.raw_seconds, args.candidate_seconds) < 1:
        raise ValueError('Workers, threads, memory and time limits must be positive')
    if args.augmentation_threads > 256 or not 0 <= args.minimum_quotient_dimension <= args.maximum_quotient_dimension <= 63:
        raise ValueError('Invalid augmentation threads or quotient-dimension interval')
    domain_hash = digest(args.domain)
    domain = json.loads(args.domain.read_text())
    selection = json.loads(args.selection.read_text())
    ids = selection['task_indices']
    if (selection['manifest_sha256'] != domain_hash or selection['selected_count'] != len(ids)
            or len(set(ids)) != len(ids) or any(not isinstance(i, int) or not 0 <= i < len(domain['tasks']) for i in ids)):
        raise ValueError('Invalid or mismatched task selection')
    analysis = None
    if args.pruning_certificates:
        certificate = json.loads(args.pruning_certificates.read_text())
        if (selection['exclusion_certificate_sha256'] != digest(args.pruning_certificates)
                or certificate['manifest']['sha256'] != domain_hash):
            raise ValueError('Pruning/selection identities disagree')
        analysis = certificate['check_analysis']
    elif args.minimum_quotient_dimension > 0 or args.maximum_quotient_dimension < 63:
        raise ValueError('Quotient scheduling filters require bound pruning certificate')
    tasks = []
    checks = {c['id']: c for c in domain['check_spaces']}
    for index in ids:
        task = domain['tasks'][index]
        check = checks[task['check_space_id']]
        if task['index'] != index or any(task[key] != check[key] for key in ('n', 'r', 'check_rows')) or not task['supported']:
            raise ValueError('Task does not match its check space or support declaration')
        if not args.minimum_length <= task['n'] <= args.maximum_length:
            continue
        if analysis and not args.minimum_quotient_dimension <= analysis[check['id']]['quotient_dimension'] <= args.maximum_quotient_dimension:
            continue
        tasks.append(task)
    if not tasks:
        raise ValueError('No tasks selected')
    args.output.mkdir(parents=True, exist_ok=True)
    execution_id = f'{time.time_ns()}-{os.getpid()}'
    logdir = args.output/'pipeline-runs'/execution_id
    logdir.mkdir(parents=True)
    metadata = dict(schema='d2-staged-pipeline-run-v1', domain_sha256=domain_hash,
                    selection_sha256=digest(args.selection), raw_worker_sha256=digest(args.raw_worker),
                    tensor_worker_sha256=digest(args.tensor_worker), phase=args.phase,
                    task_indices=[t['index'] for t in tasks], options={k: str(v) if isinstance(v, Path) else v for k, v in vars(args).items()})
    atomic_json(logdir/'inputs.json', metadata)
    outcomes = []
    groups = {}
    for task in tasks:
        groups.setdefault(task['check_space_id'], []).append(task)
    if args.phase in ('raw', 'all'):
        def raw_group(group):
            directory = args.output/'raw-cache'/group[0]['check_space_id']
            directory.mkdir(parents=True, exist_ok=True)
            with (directory/'lock').open('a') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                result = native_prefix(args.raw_worker, group[0], max(t['k'] for t in group), domain_hash,
                                       args.output, args.raw_seconds, args.augmentation_threads)
            return dict(stage='raw', check_space_id=group[0]['check_space_id'], state=result['state'])
        with ThreadPoolExecutor(max_workers=args.raw_workers) as pool:
            for future in as_completed([pool.submit(raw_group, group) for group in groups.values()]):
                result = future.result(); outcomes.append(result); print(json.dumps(result), flush=True)
    operations = []
    if args.phase in ('canonical', 'process', 'all'):
        operations.append('canonical')
    if args.phase in ('width', 'process', 'all'):
        operations.append('width')
    jobs = {operation: [] for operation in operations}
    for task in tasks:
        directory = args.output/'raw-cache'/task['check_space_id']
        if read_cache(directory, identity(task, domain_hash, digest(args.raw_worker))) is None:
            continue
        level, _ = cache_paths(directory, task['k'])
        receipt, records, _ = load_level(level)
        for index, raw in enumerate(records):
            for operation in operations:
                destination = candidate_path(args.output, task, index, operation)
                if cached(destination, inputs_for(raw, receipt, operation, args.tensor_worker)) is None:
                    jobs[operation].append((task['index'], level, index, destination, memory_reservation(raw['intrinsic_k']) if operation == 'canonical' else 1))
    memory = MemoryBudget(args.memory_gib)
    # Widths have independent CPU workers; memory-gib reserves tensor workers
    # only. The node allocation must separately leave room for width processes.
    def phase_jobs(operation):
        count = args.canonical_workers if operation == 'canonical' else args.width_workers
        budget = memory if operation == 'canonical' else MemoryBudget(args.width_workers)
        result = []
        with ThreadPoolExecutor(max_workers=count) as pool:
            futures = {pool.submit(subprocess_candidate, operation, level, index, destination, args.tensor_worker,
                                   args.candidate_seconds, budget, reserve): task_index
                       for task_index, level, index, destination, reserve in jobs[operation]}
            for future in as_completed(futures):
                record = dict(future.result(), task_index=futures[future])
                result.append(record)
                print(json.dumps(record), flush=True)
        return result
    with ThreadPoolExecutor(max_workers=max(1, len(operations))) as pool:
        for future in as_completed([pool.submit(phase_jobs, operation) for operation in operations]):
            outcomes += future.result()
    completed = []
    if args.phase in ('assemble', 'process', 'all'):
        completed = [t['index'] for t in tasks if assemble(t, domain_hash, args.raw_worker, args.tensor_worker, args.output)]
    report = dict(inputs=metadata, outcomes=outcomes, assembled_task_indices=completed)
    atomic_json(logdir/'result.json', report)
    if args.phase in ('assemble', 'process', 'all'):
        return 0 if len(completed) == len(tasks) else 1
    if any(r['state'] not in ('complete', 'cached') for r in outcomes):
        return 1
    # A processing phase with missing raw levels is explicitly incomplete.
    return 0 if all(read_cache(args.output/'raw-cache'/t['check_space_id'], identity(t, domain_hash, digest(args.raw_worker))) for t in tasks) else 1


if __name__ == '__main__':
    raise SystemExit(main())
