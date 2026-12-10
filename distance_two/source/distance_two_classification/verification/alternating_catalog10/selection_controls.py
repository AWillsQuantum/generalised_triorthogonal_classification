"""Compare all selected parent restrictions at length 26 with the direct child census."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import json
import struct
import subprocess
import time

from check_arrays import HERE, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exhaustive', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args()
    baseline = json.loads((args.exhaustive / 'audit.json').read_bytes())
    assert __debug__ and baseline['n'] == 26 and baseline['status'] == 'PASS' and args.workers > 0
    args.output.mkdir()
    native = HERE / 'hyperplane-build/restrict-selected'
    physical_hash = HERE.parents[1] / 'results/alternating10-physical28/hash-physical'
    parents = args.exhaustive / 'parents-u32be.bin'
    targets = args.exhaustive / 'targets.bin'
    lookup = dict(struct.iter_unpack('<QI', targets.read_bytes()))
    expected = {k for (k,) in struct.iter_unpack('<Q', (args.exhaustive / 'direct-child-hashes.bin').read_bytes())}
    assert lookup.keys() == expected and len(expected) == baseline['exact_output_classes']
    total_parents = baseline['full_parent_count']
    assert parents.stat().st_size == 44 * total_parents
    began = time.monotonic()

    def run(start):
        count = min(12, total_parents - start)
        seen = args.output / f'hashes-{start:04}.bin'
        hits = args.output / f'witnesses-{start:04}.txt'
        result = subprocess.check_output([str(native), '26', str(parents), str(start),
                                          str(count), str(targets), str(hits), str(seen)], text=True)
        numbers = list(map(int, result.split()))
        assert len(numbers) == 6 and numbers[:2] == [count, count * 2047]
        assert numbers[1] >= numbers[2] >= numbers[3] >= numbers[4] >= numbers[5]
        observed = [k for (k,) in struct.iter_unpack('<Q', seen.read_bytes())]
        assert observed == sorted(set(observed)) and set(observed) <= expected
        witnesses = {}
        for line in hits.read_text().splitlines():
            index, key, *rows = map(int, line.split())
            assert lookup[key] == index and len(rows) == 10 and key not in witnesses
            witnesses[key] = rows
        assert witnesses.keys() == set(observed) and len(witnesses) == numbers[5]
        return numbers, witnesses

    totals = [0] * 6
    found = {}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for numbers, witnesses in pool.map(run, range(0, total_parents, 12)):
            totals = [a + b for a, b in zip(totals, numbers, strict=True)]
            found.update(witnesses)
    assert found.keys() == expected
    assert totals[:3] == [total_parents, baseline['hyperplanes'], baseline['projective_hyperplanes']]
    packed = args.output / 'checked-rows.bin'
    packed.write_bytes(b''.join(struct.pack('<10I', *found[k]) for k in sorted(found)))
    rehashed = args.output / 'checked-hashes.bin'
    subprocess.run([str(physical_hash), str(packed), str(rehashed), '0', str(len(found))], check=True)
    assert [k for (k,) in struct.iter_unpack('<Q', rehashed.read_bytes())] == sorted(found)
    audit = dict(status='PASS', n=26, parents=total_parents, normals=totals[1], projective=totals[2],
                 selected=totals[3], selected_intrinsic_ten=totals[4], distinct_classes=len(found),
                 direct_physical_flags=baseline['independent_direct_k10_flags'],
                 seconds=time.monotonic()-began, workers=args.workers,
                 baseline_audit_sha256=sha(args.exhaustive/'audit.json'), checked_rows_sha256=sha(packed),
                 checked_hashes_sha256=sha(rehashed), parents_sha256=sha(parents), targets_sha256=sha(targets),
                 native_sha256=sha(native), original_hash_verifier_sha256=sha(physical_hash),
                 sources={p.name: sha(p) for p in [Path(__file__), HERE/'restrict_selected.cpp',
                          HERE/'restrict_hyperplanes.cpp', HERE/'fourword_selector.hpp', HERE/'cubic.hpp',
                          HERE/'source/invariant.h']})
    (args.output/'audit.json').write_text(json.dumps(audit, indent=2)+'\n')
    print(totals, len(found), flush=True)


if __name__ == '__main__':
    main()
