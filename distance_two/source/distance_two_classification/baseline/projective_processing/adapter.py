"""Run the frozen unit grouping algorithm with explicit projective coverage.

The projective reader, provenance and execution limits are separate. Frozen
group/basis/anchor replay and exact unit-width assembly are imported unchanged.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
D2 = HERE.parents[1]
FROZEN = HERE.parent/'selfdual_descent'
sys.path.insert(0, str(FROZEN))
import grouped_unit
from unit_level import materialize, packed, publish, sha
sys.path.insert(0, str(HERE.parent/'staged_production'))
import process_control


def load_projective(directory, spec, audit_path):
    task = spec['task']
    n, k = task['n'], task['k']
    if task['r'] != 1 or task['check_rows'] != [(1 << n)-1] or not 1 <= k <= 13:
        raise ValueError('Adapter covers unit-check logical dimensions1..13 only')
    ledger = directory/f'q{k:02}-ledger.jsonl'
    proof_path = ledger.with_suffix('.proof.json')
    raw_path = directory/f'q{k:02}-raw.jsonl'
    proof = json.loads(proof_path.read_bytes())
    if (proof['schema'], proof['n'], proof['k'], proof['check_rows']) != (
            'd2-projective-descent-complete-v1', n, k, task['check_rows']):
        raise ValueError('Projective proof does not cover the requested task')
    if proof['ledger_sha256'] != sha(ledger) or proof['raw_sha256'] != sha(raw_path):
        raise ValueError('Projective level evidence changed')
    verifier = D2/'verification/selfdual_descent/audit_projective_chain_v2.py'
    # Follow immutable producer links even during precomputation. Final task
    # publication additionally requires the independent recursive audit.
    ancestor = proof
    for parent_k in range(k+1, n//2):
        source = ancestor['domain']['source']
        parent = directory/f'q{parent_k:02}-ledger.jsonl'
        parent_proof = parent.with_suffix('.proof.json')
        if source['ledger_sha256'] != sha(parent) or source['proof_sha256'] != sha(parent_proof):
            raise ValueError('Changed producer ancestry')
        ancestor = json.loads(parent_proof.read_bytes())
        if ancestor['k'] != parent_k or ancestor['n'] != n:
            raise ValueError('Producer ancestry has a missing level')
    if ancestor['domain']['mode'] != 'seed':
        raise ValueError('Producer ancestry has no maximal seed')
    full_seed_hash = ancestor['domain']['source']['ledger_sha256']
    audit = None
    if audit_path is not None:
        audit = json.loads(audit_path.read_bytes())
        if audit['status'] != 'PASS' or audit['source_sha256'] != sha(verifier):
            raise ValueError('Independent ancestry audit is absent or stale')
        expected_levels = list(range(n//2-1, k-1, -1))
        if [row['k'] for row in audit['levels']] != expected_levels or any(row['n'] != n for row in audit['levels']):
            raise ValueError('Independent audit does not cover the full projective ancestry')
        level = audit['levels'][-1]
        if (level['ledger_sha256'] != sha(ledger) or level['proof_sha256'] != sha(proof_path)
                or audit['full_seed_sha256'] != full_seed_hash):
            raise ValueError('Independent audit belongs to another level')
    parsed = [json.loads(line) for line in raw_path.open()]
    census = parsed.pop()
    required = dict(kind='projective_census', coverage='all_projective_unit_isotropic_orbits',
                    n=n, k=k, r=1, quotient_dimension=n-2,
                    projective_representatives=proof['projective_orbits'],
                    weighted_projective=proof['projective_mass'],
                    nonzero_representatives=len(parsed),
                    weighted_nonzero=sum(row['orbit_size'] for row in parsed))
    if census != required or census != proof['census']:
        raise ValueError('Incorrect projective census; full-isotropic counts are not accepted')
    if audit is not None and (level['projective_orbits'] != census['projective_representatives'] or level['projective_mass'] != census['weighted_projective']):
        raise ValueError('Projective ancestry mass differs')
    for row in parsed:
        if any(row[name] != task[name] for name in ('n', 'r', 'k', 'check_rows')):
            raise ValueError('Candidate belongs to another task')
        if row['kind'] != 'raw_candidate' or materialize(row['logical_rows'], n) != (True, row['intrinsic_k']):
            raise ValueError('Invalid projective physical candidate')
        if row['d_Z'] != 2 or row['error_coefficient'] != n*(n-1)//2 or row['orbit_size'] <= 0:
            raise ValueError('Incorrect distance-two candidate parameters')
    evidence = dict(schema='d2-projective-task-coverage-v1',
                    scope='all_projective_unit_isotropic_orbits',
                    ledger_sha256=sha(ledger), ledger_proof_sha256=sha(proof_path), raw_sha256=sha(raw_path),
                    maximal_full_seed_sha256=full_seed_hash,
                    projective_orbits=proof['projective_orbits'], projective_mass=proof['projective_mass'])
    if audit is not None:
        evidence['independent_ancestry'] = dict(audit_sha256=sha(audit_path), verifier_sha256=sha(verifier))
    # The native worker identity belongs to the true projective producer.
    returned_proof = dict(proof, worker_sha256=proof['domain']['worker_sha256'])
    return parsed, census, returned_proof, sha(proof_path), evidence


def sources():
    paths = [Path(__file__).resolve(), FROZEN/'grouped_unit.py', FROZEN/'unit_tensor.py',
             FROZEN/'unit_level.py', HERE.parent/'staged_production/process_control.py',
             D2/'verification/spanning_tensor/prove_groups.py', HERE.parent/'grouped_levels/common.py',
             HERE.parent/'staged_production/candidate.py', HERE.parent/'staged_production/raw_stage.py',
             HERE.parent/'run.py',
             ROOT/'research/verification/width.py', ROOT/'code/code/protocol_checks.py',
             ROOT/'code/code/space_codec.py']
    # HERE/ROOT are already resolved. Keep repository-relative aliases for
    # pinned code/research symlinks, whose targets sit outside cluster snapshots.
    return {str(path.relative_to(ROOT)): sha(path) for path in paths}


def stop(process):
    for signum in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, signum)
        except ProcessLookupError:
            pass
        if signum == signal.SIGTERM:
            time.sleep(0.2)
    process.wait()


def tracked_run(command, *, input=None, text=False, capture_output=False, timeout=None, check=False):
    if not capture_output:
        raise ValueError('Unexpected frozen native call contract')
    process = process_control.start(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=text, separate_group=True)
    try:
        try:
            stdout, stderr = process.communicate(input, timeout=timeout)
        except subprocess.TimeoutExpired:
            stop(process)
            raise
        if check and process.returncode:
            raise subprocess.CalledProcessError(process.returncode, command, stdout, stderr)
        return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
    finally:
        stop(process)
        process_control.finished(process)


class Budget:
    def __init__(self, gib):
        self.limit = self.available = gib
        self.condition = threading.Condition()

    def acquire(self, amount):
        if amount > self.limit:
            raise ValueError(f'Anchor needs {amount}GiB; only {self.limit}GiB budgeted')
        with self.condition:
            self.condition.wait_for(lambda: self.available >= amount)
            self.available -= amount

    def release(self, amount):
        with self.condition:
            self.available += amount
            self.condition.notify_all()


def reservation(dimension):
    return {13: 24, 12: 12, 11: 6, 10: 2}.get(dimension, 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ancestry-audit', type=Path)
    parser.add_argument('--memory-gib', type=int, required=True)
    parser.add_argument('arguments', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    arguments = args.arguments[1:] if args.arguments[:1] == ['--'] else args.arguments
    if len(arguments) < 4 or arguments[0] not in ('group', 'solve', 'assemble') or args.memory_gib < 3:
        raise ValueError('Pass frozen phase/raw/spec/campaign arguments after -- and at least3GiB')
    phase, raw_dir, spec_path, campaign = arguments[:4]
    if phase == 'assemble' and args.ancestry_audit is None:
        raise ValueError('Final publication requires an independent ancestry audit')
    spec_path = Path(spec_path)
    spec = json.loads(spec_path.read_bytes())
    records, census, proof, proof_hash, evidence = load_projective(Path(raw_dir), spec, args.ancestry_audit)
    evidence.update(spec_sha256=sha(spec_path), task=spec['task'], domain_sha256=spec['domain_sha256'],
                    adapter_sources=sources())
    compute_evidence = {name: value for name, value in evidence.items() if name != 'independent_ancestry'}
    memory = Budget(args.memory_gib-2)  # Reserve2GiB for Python data and ledgers.

    class BudgetExecutor(ThreadPoolExecutor):
        def submit(self, function, *values, **kwargs):
            amount = reservation(records[values[0]]['intrinsic_k']) if phase == 'solve' else 1
            def limited():
                memory.acquire(amount)
                try:
                    return function(*values, **kwargs)
                finally:
                    memory.release(amount)
            return super().submit(limited)

    def reader(directory, requested_spec):
        if directory != Path(raw_dir) or requested_spec != spec:
            raise ValueError('Frozen reader requested another projective task')
        return records, census, proof, proof_hash

    def publication(path, data):
        if path.name == 'inputs.json':
            value = json.loads(data)
            value['projective_claim'] = compute_evidence
            data = packed(value)
        elif path.name == f'task-{spec["task"]["index"]:06d}-orbits.json':
            value = json.loads(data)
            if value['census'] != census:
                raise ValueError('Frozen assembly changed projective census')
            value['inputs']['execution']['kind'] = 'projective-descent-grouped-unit-v1'
            value['projective_evidence'] = evidence
            data = packed(value)
        publish(path, data)

    grouped_unit.load_level = reader
    grouped_unit.publish = publication
    grouped_unit.ThreadPoolExecutor = BudgetExecutor
    grouped_unit.subprocess = SimpleNamespace(run=tracked_run)
    process_control.install_handlers()
    sys.argv = [str(FROZEN/'grouped_unit.py'), *arguments]
    grouped_unit.main()


if __name__ == '__main__':
    main()
