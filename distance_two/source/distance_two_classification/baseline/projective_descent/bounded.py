"""Use a bounded ordered executor around the unchanged frozen level producer.

Only scheduling is changed. Scientific cache identities and proof bytes stay
those of the imported producer; a separate execution receipt binds this layer.
"""
import argparse
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


class BoundedExecutor(ThreadPoolExecutor):
    window = None

    def map(self, function, *iterables, timeout=None, chunksize=1):
        if timeout is not None or chunksize != 1:
            raise ValueError('Only the frozen producer map contract is supported')
        arguments = iter(zip(*iterables))
        pending = deque()
        window = self.window or 2*self._max_workers
        for _ in range(window):
            values = next(arguments, None)
            if values is None:
                break
            pending.append(self.submit(function, *values))
        try:
            while pending:
                yield pending.popleft().result()
                values = next(arguments, None)
                if values is not None:
                    pending.append(self.submit(function, *values))
        finally:
            for future in pending:
                future.cancel()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--producer', type=Path, required=True)
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--window', type=int)
    parser.add_argument('--execution-prefix', type=Path, required=True)
    parser.add_argument('arguments', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.window is not None and args.window <= 0:
        raise ValueError('Positive scheduling window required')
    arguments = args.arguments[1:] if args.arguments[:1] == ['--'] else args.arguments
    if len(arguments) < 3:
        raise ValueError('Pass the original level.py arguments after --')
    producer = args.producer.resolve()
    root = producer.parents[2]
    manifest = producer/'production-source-manifest.json'
    if digest(manifest) != args.manifest_sha256:
        raise ValueError('Wrong frozen scientific producer')
    for name, expected in json.loads(manifest.read_bytes())['sources'].items():
        if digest(root/name) != expected:
            raise ValueError('Changed frozen producer dependency: '+name)
    spec = importlib.util.spec_from_file_location('frozen_projective_level', producer/'level.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    BoundedExecutor.window = args.window
    module.ThreadPoolExecutor = BoundedExecutor
    prefix = args.execution_prefix.resolve()
    prefix.parent.mkdir(parents=True, exist_ok=True)
    started = prefix.with_suffix('.started.json')
    finished = prefix.with_suffix('.complete.json')
    if started.exists() or finished.exists():
        raise ValueError('Use a distinct immutable execution prefix for each attempt')
    identity = dict(schema='d2-projective-bounded-execution-v1',
                    wrapper_sha256=digest(Path(__file__).resolve()),
                    producer_manifest_sha256=args.manifest_sha256,
                    scientific_level_sha256=digest(producer/'level.py'),
                    arguments=arguments, maximum_pending_chunks=args.window,
                    default_window='twice executor workers', slurm_job_id=os.environ.get('SLURM_JOB_ID'))
    started.write_text(json.dumps(identity, indent=2)+'\n')
    begin = time.monotonic()
    sys.argv = [str(producer/'level.py'), *arguments]
    module.main()
    proof = Path(arguments[2])/f'q{int(arguments[1]):02}-ledger.proof.json'
    complete = dict(**identity, state='complete', elapsed_seconds=time.monotonic()-begin,
                    proof_sha256=digest(proof), started_receipt_sha256=digest(started))
    finished.write_text(json.dumps(complete, indent=2)+'\n')
    print(json.dumps(complete), flush=True)


if __name__ == '__main__':
    main()
