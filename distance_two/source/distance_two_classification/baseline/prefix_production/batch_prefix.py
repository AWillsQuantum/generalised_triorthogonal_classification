"""Run independent check-space prefix groups with bounded process-group lifetimes."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('domain', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--worker', type=Path, required=True)
    p.add_argument('--selection', type=Path, required=True)
    p.add_argument('--workers', type=int, required=True)
    p.add_argument('--native-seconds', type=int, default=7200)
    p.add_argument('--augmentation-threads', type=int, default=1)
    p.add_argument('--group-seconds', type=int, default=14400)
    p.add_argument('--minimum-length', type=int, default=0)
    p.add_argument('--maximum-length', type=int, default=1000)
    p.add_argument('--minimum-quotient-dimension', type=int, default=0)
    p.add_argument('--maximum-quotient-dimension', type=int, default=63)
    p.add_argument('--pruning-certificates', type=Path)
    p.add_argument('--phase', choices=['all', 'native', 'width'], default='all')
    a = p.parse_args()
    if min(a.workers, a.native_seconds, a.group_seconds, a.augmentation_threads) < 1:
        raise ValueError('Workers and time limits must be positive')
    if not 0 <= a.minimum_quotient_dimension <= a.maximum_quotient_dimension <= 63:
        raise ValueError('Invalid quotient-dimension scheduling interval')
    if a.augmentation_threads > 256:
        raise ValueError('The native prefix worker supports at most 256 augmentation threads')
    domain = json.loads(a.domain.read_text())
    selection = json.loads(a.selection.read_text())
    if selection['manifest_sha256'] != digest(a.domain):
        raise ValueError('Task selection belongs to a different manifest')
    indices = selection['task_indices']
    if (len(set(indices)) != len(indices) or selection['selected_count'] != len(indices)
            or any(not isinstance(i, int) or not 0 <= i < len(domain['tasks']) for i in indices)):
        raise ValueError('Invalid task selection')
    analysis = None
    if a.pruning_certificates:
        if selection['exclusion_certificate_sha256'] != digest(a.pruning_certificates):
            raise ValueError('Selection and pruning certificates disagree')
        certificate = json.loads(a.pruning_certificates.read_text())
        if certificate['manifest']['sha256'] != digest(a.domain):
            raise ValueError('Pruning certificates belong to another manifest')
        analysis = certificate['check_analysis']
    elif a.minimum_quotient_dimension > 0 or a.maximum_quotient_dimension < 63:
        raise ValueError('Quotient-dimension scheduling filter requires the bound certificate')
    groups = {}
    for index in selection['task_indices']:
        task = domain['tasks'][index]
        if not a.minimum_length <= task['n'] <= a.maximum_length:
            continue
        if analysis is not None and not a.minimum_quotient_dimension <= analysis[task['check_space_id']]['quotient_dimension'] <= a.maximum_quotient_dimension:
            continue
        groups.setdefault(task['check_space_id'], []).append(index)
    if not groups:
        raise ValueError('No check-space groups selected')
    a.output.mkdir(parents=True, exist_ok=True)
    batch_id = f'{time.time_ns()}-{os.getpid()}'
    logdir = a.output/'batch-logs'/batch_id
    logdir.mkdir(parents=True)
    record = dict(schema='d2-prefix-batch-selection-v1', domain_sha256=digest(a.domain),
                  selection_sha256=digest(a.selection), worker_sha256=digest(a.worker),
                  phase=a.phase, groups=groups, workers=a.workers, native_seconds=a.native_seconds,
                  augmentation_threads=a.augmentation_threads,
                  minimum_quotient_dimension=a.minimum_quotient_dimension,
                  group_seconds=a.group_seconds, maximum_quotient_dimension=a.maximum_quotient_dimension)
    (logdir/'selection.json').write_text(json.dumps(record, indent=2)+'\n')
    driver = Path(__file__).with_name('run_prefix.py')

    def run(check_id):
        started = time.monotonic()
        command = [sys.executable, '-B', str(driver), str(a.domain), str(a.output),
                   '--worker', str(a.worker), '--selection', str(a.selection),
                   '--check-space-id', check_id, '--native-seconds', str(a.native_seconds),
                   '--augmentation-threads', str(a.augmentation_threads), '--phase', a.phase]
        state = 'complete'
        with (logdir/(check_id+'.log')).open('w') as log:
            process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                code = process.wait(timeout=a.group_seconds)
                if code:
                    state = 'incomplete'
            except subprocess.TimeoutExpired:
                state = 'timeout'
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                code = process.returncode
        return dict(check_space_id=check_id, task_indices=groups[check_id], state=state,
                    exit_code=code, elapsed_seconds=time.monotonic()-started)

    results = []
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for future in as_completed([pool.submit(run, key) for key in groups]):
            item = future.result()
            results.append(item)
            print(json.dumps(item), flush=True)
            temporary = logdir/'progress.tmp'
            temporary.write_text(json.dumps(dict(selected_groups=len(groups), results=results), indent=2)+'\n')
            temporary.replace(logdir/'progress.json')
    return 0 if all(r['state'] == 'complete' for r in results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
