"""Run the existing staged raw, width and tensor routines for one indexed nonunit task."""
import argparse
import json
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sample', type=Path)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('raw_worker', type=Path)
    parser.add_argument('tensor_worker', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--raw-seconds', type=int, default=1200)
    args = parser.parse_args()
    sys.path.insert(0, str(args.baseline.resolve() / 'staged_production'))
    import pipeline
    from raw_stage import atomic_json, cache_paths, digest, native_prefix
    from candidate import compute, load_level

    packet_file = args.sample / 'task.json'
    proof_file = args.sample / 'proof.json'
    release = json.loads((args.sample / 'publication.json').read_bytes())
    packet = json.loads(packet_file.read_bytes())
    proof = json.loads(proof_file.read_bytes())
    task = packet['task']
    assert __debug__ and release['packet_sha256'] == digest(packet_file)
    assert release['proof_sha256'] == digest(proof_file)
    assert release['index_manifest_sha256'] == packet['index_manifest_sha256']
    assert release['task_index'] == task['index'] and not release['proof_reason']
    assert proof['check_space_id'] == task['check_space_id'] and task['k'] in proof['retained_k']
    assert proof['global_task_start'] + task['k'] - 1 == task['index']
    assert task['supported'] and task['n'] in (32, 33) and task['r'] >= 2
    for binary in (args.raw_worker, args.tensor_worker):
        assert json.loads(binary.with_suffix('.build.json').read_bytes())['binary_sha256'] == digest(binary)
    domain = packet['domain_sha256']
    execution = native_prefix(args.raw_worker, task, task['k'], domain, args.output, args.raw_seconds)
    if execution['state'] not in ('complete', 'cached'):
        raise RuntimeError(execution)
    level, _ = cache_paths(args.output / 'raw-cache' / task['check_space_id'], task['k'])
    receipt, candidates, census = load_level(level)
    for i, raw in enumerate(candidates):
        for op in ('canonical', 'width'):
            dest = pipeline.candidate_path(args.output, task, i, op)
            compute(raw, receipt, op, dest, args.tensor_worker if op == 'canonical' else None)
    assert pipeline.assemble(task, domain, args.raw_worker, args.tensor_worker, args.output)
    final = args.output / f'task-{task["index"]:06}-orbits.json'
    audit = dict(index=task['index'], domain_sha256=domain, packet_sha256=digest(packet_file),
                 proof_sha256=digest(proof_file), runner_sha256=digest(__file__),
                 raw_level_sha256=digest(level), task_receipt_sha256=digest(final),
                 representatives=census['nonzero_representatives'], weighted_nonzero=census['weighted_nonzero'])
    atomic_json(args.output / f'packet-{task["index"]}-audit.json', audit)
    print(json.dumps(audit), flush=True)


if __name__ == '__main__':
    main()
