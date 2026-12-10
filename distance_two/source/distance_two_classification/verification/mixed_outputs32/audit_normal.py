"""Replay every normalized tensor basis and count the physical orbits represented by each result."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import gzip
import json
from pathlib import Path
import sys

from group_raw import read, sha

D2 = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(D2 / 'verification/intrinsic_normalization'))
from independent_audit import image, terms


def check_block(spec):
    path, digest, expected = spec
    assert sha(path) == digest
    rows = [json.loads(line) for line in gzip.decompress(path.read_bytes()).splitlines()]
    assert [tag for tag, record in rows] == expected
    checked = []
    for tag, record in rows:
        qs, packed = tag.split('_')
        q = int(qs)
        words = [int(packed[i:i+16], 16) for i in range(0, len(packed), 16)]
        assert record['q'] == q
        alternating = all(len(set(t)) == 3 or not (words[i//64] >> (i%64) & 1)
                          for i, t in enumerate(terms(q)))
        if record['bounded']:
            assert record['primal_points'] <= 1024
            assert image(q, words, record['basis']) == record['words']
            key = qs + '_' + ''.join(f'{v:016x}' for v in record['words'])
        else:
            assert q > 10 and record['primal_points'] > 1024 and 'basis' not in record and 'words' not in record
            key = None
        checked.append((tag, key, alternating))
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('members', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('runs', nargs='+', type=Path)
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args()
    assert __debug__ and args.workers > 0 and not args.output.exists()
    membership = read(args.members/'publication.json')
    assert membership['status'] == 'PASS' and membership['n'] == 32
    physical = membership['keys']
    covered, desc, origins = set(), [], {}
    for run in args.runs:
        stage = D2/'staging'/run.name
        audit = read(run/'normalization.json')
        keyfile = stage/'keys.txt.gz'
        meta = read(stage/'keys.json')
        assert audit['status'] == 'PASS' and sha(keyfile) == meta['keys_sha256'] == audit['input_sha256']
        assert sha(stage/'keys.json') == audit['input_description_sha256']
        assert sha(stage/'normalize_keys.py') == audit['source_sha256']
        assert sha(D2/'verification/intrinsic_normalization/normalize.cpp') == meta['normalizer_source_sha256']
        assert meta['binary_sha256'] == audit['native_sha256'] and meta['build_sha256'] == audit['build_sha256']
        keys = gzip.decompress(keyfile.read_bytes()).decode().splitlines()
        assert len(set(keys)) == len(keys) == audit['keys'] == meta['keys'] and covered.isdisjoint(keys)
        covered.update(keys)
        starts = set(range(0, len(keys), 128))
        assert {int(k) for k in audit['blocks']} == starts
        for start in sorted(starts):
            desc.append((run/f'block-{start:08}.jsonl.gz', audit['blocks'][str(start)], keys[start:start+128]))
        origins[str(run.resolve().relative_to(D2))] = sha(run/'normalization.json')
    assert covered == physical.keys() and len(covered) == membership['unique_keys']
    groups, alt, unbounded = Counter(), {}, {}
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for block in pool.map(check_block, desc, chunksize=4):
            for tag, key, is_alternating in block:
                if key is None:
                    unbounded[tag] = dict(alternating=is_alternating, physical=physical[tag])
                else:
                    groups[key] += physical[tag]
                    assert alt.setdefault(key, is_alternating) == is_alternating
    assert sum(groups.values()) + sum(v['physical'] for v in unbounded.values()) == membership['candidate_orbits']
    result = dict(status='PASS', n=32, complete_physical_length=membership['complete_physical_length'],
                  membership_sha256=sha(args.members/'publication.json'), raw_inventory_sha256=membership['inventory_sha256'],
                  input_runs=origins, verified_weak_keys=len(covered), physical_candidates=membership['candidate_orbits'],
                  bounded_outputs=len(groups), nonalternating_bounded_outputs=sum(not x for x in alt.values()),
                  bounded={k:[v, alt[k]] for k, v in sorted(groups.items())}, unbounded=unbounded,
                  auditor_sha256=sha(Path(__file__)), algebra_sha256=sha(D2/'verification/intrinsic_normalization/independent_audit.py'))
    args.output.write_bytes(gzip.compress(json.dumps(result, separators=(',', ':')).encode(), mtime=0))
    print(len(covered), len(groups), len(unbounded), membership['candidate_orbits'], flush=True)


if __name__ == '__main__':
    main()
