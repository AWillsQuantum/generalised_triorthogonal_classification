"""Certify strict dominance for even-length nonunit check spaces containing the all-ones row."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


D2 = Path(__file__).resolve().parents[2]


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def unit_coefficients(n, rows):
    pivots = {}
    for index, row in enumerate(rows):
        bits, coefficients = row, 1 << index
        while bits.bit_length() in pivots:
            pivot, change = pivots[bits.bit_length()]
            bits ^= pivot
            coefficients ^= change
        assert bits
        pivots[bits.bit_length()] = bits, coefficients
    target, coefficients = (1 << n) - 1, 0
    while target:
        if target.bit_length() not in pivots:
            return None
        pivot, change = pivots[target.bit_length()]
        target ^= pivot
        coefficients ^= change
    actual = 0
    for j, row in enumerate(rows):
        if coefficients >> j & 1:
            actual ^= row
    assert actual == (1 << n) - 1
    return coefficients


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('n', type=int)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    n = args.n
    assert __debug__ and n % 2 == 0 and not args.output.exists()
    base = D2/f'data/selected{n}-complete'
    selection = read(base/'publication.json')
    proof = D2/'verification/indexed_domain/selected32-33-audit.json'
    audit = read(proof)
    seal = next(d for d in audit['lengths'] if d['n'] == n)
    assert audit['status'] == 'PASS' and seal['passed'] and selection['passed']
    assert sha(base/'groups.jsonl') == selection['groups_sha256'] == seal['selection_groups_sha256']
    groups, seen, by_rank = [], set(), Counter()
    for line in (base/'groups.jsonl').open():
        entry = json.loads(line)
        check = entry['check_space']
        assert check['n'] == n and check['r'] == len(check['check_rows'])
        indices = []
        for packet in entry['task_packets']:
            t = packet['task']
            assert t['n'] == n and t['r'] == check['r'] and t['check_space_id'] == check['id']
            assert t['check_rows'] == check['check_rows'] and t['index'] not in seen
            assert packet['domain_sha256'] == selection['scientific_domain_sha256']
            seen.add(t['index'])
            indices.append(t['index'])
        if check['r'] < 2:
            continue
        coeff = unit_coefficients(n, check['check_rows'])
        if coeff is None:
            continue
        assert any(0 < row < (1 << n)-1 for row in check['check_rows'])
        groups.append(dict(check=check, unit_coefficients=coeff, retained_task_indices=indices))
        by_rank[check['r']] += len(indices)
    assert len(seen) == selection['retained_tasks'] == seal['retained_tasks']
    sources = [proof, base/'publication.json', base/'groups.jsonl', Path(__file__),
               *(Path(__file__).with_name(name) for name in ['PROOF.md','STRICT_EVEN.md','forced-pair-controls.json'])]
    assert read(sources[-1])['status'] == 'PASS'
    result = dict(status='PASS', n=n, exact_distance=2, check_spaces=len(groups), dominated_tasks=sum(by_rank.values()),
                  retained_tasks_by_check_rank=by_rank, groups=groups, complete_for_matching_retained_tasks=True,
                  argument='The mixed check moments vanish. The all-ones check therefore makes the output alternating. A nonconstant check permits the strict even-length reduction to at most n-2 inputs. Its full and compressed footprints both equal q+1 for intrinsic dimension q, at most the original footprints.',
                  evidence={str(p.resolve().relative_to(D2)):sha(p) for p in sources})
    args.output.write_text(json.dumps(result, separators=(',',':'))+'\n')
    print(len(groups),sum(by_rank.values()),sorted(by_rank.items()),flush=True)


if __name__ == '__main__':
    main()
