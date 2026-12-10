"""Compare the length-28 pruned census to every available ordinary overlapping level."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

from capture import encoded, sha
from compare import D2, signature
from candidate import load_level

ORBIT_FIELDS = ('n', 'r', 'k', 'quotient_dimension', 'weighted_projective',
                'weighted_nonzero', 'projective_representatives', 'nonzero_representatives')
FLAG = D2 / 'baseline/marked_layers/production-build-reviewed/marked-flag-key'


def compare_level(item):
    projective, task, proof, ordinary = item
    assert sha(projective) == proof['levels'][projective.name]
    new = [json.loads(line) for line in projective.read_bytes().splitlines()]
    census = new.pop()
    assert census['kind'] == 'projective_census' and census['mode'] == 'orbits'
    assert all(census[f] == task[f] for f in ('r', 'k', 'n'))
    assert len(new) == census['nonzero_representatives']
    assert sum(row['orbit_size'] for row in new) == census['weighted_nonzero']
    for row in new:
        assert row['kind'] == 'raw_candidate' and all(row[f] == task[f] for f in ('n', 'k', 'r', 'check_rows'))
    new_set = Counter(map(encoded, new))
    assert all(n == 1 for n in new_set.values())
    verified_bytes = set()
    proofs = []
    for old in ordinary:
        receipt, rows, full = load_level(old)
        assert all(receipt['inputs'][f] == task[f] for f in task)
        assert receipt['inputs']['domain_sha256'] == proof['inputs']['domain_sha256']
        assert all(census[f] == full[f] for f in ORBIT_FIELDS)
        assert full['representatives'] >= census['visited_representatives']
        assert full['weighted_subspaces'] >= census['weighted_visited_subspaces']
        digest = receipt['stdout_sha256']
        proofs.append([str(old.relative_to(D2)), digest, sha(old.with_suffix('.receipt.json'))])
        if digest in verified_bytes:
            continue
        old_set = Counter(map(encoded, rows))
        assert all(n == 1 for n in old_set.values())
        unmatched_old = [json.loads(b) for b in (old_set - new_set).elements()]
        unmatched_new = [json.loads(b) for b in (new_set - old_set).elements()]
        if unmatched_old or unmatched_new:
            assert signature(unmatched_old, FLAG) == signature(unmatched_new, FLAG)
        verified_bytes.add(digest)
    return dict(task=task, ordinary=proofs, projective_sha256=sha(projective),
                nonzero=len(new), projective=census['projective_representatives'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('lane', 'raw', 'output'):
        p.add_argument(name, type=Path)
    p.add_argument('--workers', type=int, default=3)
    args = p.parse_args()
    assert __debug__ and args.workers > 0 and not args.output.exists()
    lane = json.loads(args.lane.read_bytes())
    assert lane['domain_sha256'] == sha(D2 / 'baseline/tasks27-28.json')
    captures = sorted({d for site in ('engaging', 'perlmutter') for d in (D2 / 'results' / site).glob('*28*')}
                      | set((D2 / 'results').glob('local*28*')))
    work = []
    for group in lane['groups']:
        h = group['check_space_id']
        folder = args.raw / h
        proof = json.loads((folder / 'complete.json').read_bytes())
        inputs = proof['inputs']
        assert inputs['required_tasks'] == group['tasks']
        assert inputs['lane_sha256'] == sha(args.lane) and inputs['domain_sha256'] == lane['domain_sha256']
        t = group['tasks'][0]
        assert all(t[f] == inputs[f] for f in ('n', 'check_rows', 'check_space_id'))
        for k in range(1, inputs['target_k'] + 1):
            task = {f: t[f] for f in ('n', 'r', 'check_space_id', 'check_rows')}
            task['k'] = k
            paths = [d / 'raw-cache' / h / f'q{k:02}.jsonl' for d in captures]
            ordinary = [old for old in paths if old.with_suffix('.receipt.json').exists()]
            if ordinary:
                work.append((folder / f'q{k:02}.jsonl', task, proof, ordinary))
    assert work
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        evidence = list(pool.map(compare_level, work))
    doc = dict(schema='d2-projective-nonunit-ordinary-overlap-v1', status='PASS',
               distinct_levels=len(evidence), distinct_checks=len({r['task']['check_space_id'] for r in evidence}),
               ordinary_receipts=sum(len(r['ordinary']) for r in evidence), nonzero_orbits=sum(r['nonzero'] for r in evidence),
               source_sha256=sha(Path(__file__)), flag_worker_sha256=sha(FLAG), lane_sha256=sha(args.lane), evidence=evidence)
    args.output.write_bytes(encoded(doc))
    print({k: v for k, v in doc.items() if k not in ('evidence', 'schema')})


if __name__ == '__main__':
    main()
