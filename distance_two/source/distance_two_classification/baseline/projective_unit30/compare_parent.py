"""Compare the regenerated projective parent with the existing full flag ledger."""
import argparse
import hashlib
import json
from math import factorial
from pathlib import Path


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('full', type=Path)
    parser.add_argument('projective', type=Path)
    parser.add_argument('--expected-full-proof', required=True)
    parser.add_argument('--expected-projective-proof', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Use a fresh comparison receipt')
    a, b = args.full.with_suffix('.proof.json'), args.projective.with_suffix('.proof.json')
    if sha(a) != args.expected_full_proof or sha(b) != args.expected_projective_proof:
        raise ValueError('Wrong caller-pinned proof')
    full, projective = json.loads(a.read_bytes()), json.loads(b.read_bytes())
    if (full['schema'], projective['schema'], full['n'], full['k'], projective['n'], projective['k']) != (
            'd2-unit-descent-complete-v1', 'd2-projective-descent-complete-v1', 30, 13, 30, 13):
        raise ValueError('Wrong parent domain')
    if sha(args.full) != full['ledger_sha256'] or sha(args.projective) != projective['ledger_sha256']:
        raise ValueError('Changed parent ledger')
    order = factorial(30)

    def load(path, require_projective):
        selected = {}
        all_count = all_mass = 0
        previous = None
        with path.open() as stream:
            for line in stream:
                row = json.loads(line)
                key = tuple(row['key'])
                if previous is not None and key <= previous:
                    raise ValueError('Unordered or duplicate native marked key')
                previous = key
                rows = row['logical_rows']
                if len(rows) != 13 or any(not 0 < word < (1 << 30) for word in rows):
                    raise ValueError('Invalid physical row domain')
                if row['automorphism_order'] <= 0 or row['automorphism_order'] * row['orbit_size'] != order:
                    raise ValueError('Invalid full symmetric-group orbit weight')
                columns = {sum(((word >> column) & 1) << i for i, word in enumerate(rows)) for column in range(30)}
                valid = len(columns) == 30
                if require_projective and not valid:
                    raise ValueError('Nonprojective row in filtered parent')
                if valid:
                    selected[key] = row
                all_count += 1
                all_mass += row['orbit_size']
        return selected, all_count, all_mass

    old, old_count, old_mass = load(args.full, False)
    new, new_count, new_mass = load(args.projective, True)
    if old_count != full['orbits'] or old_mass != full['mass']:
        raise ValueError('Full ledger census changed')
    if new_count != projective['projective_orbits'] or new_mass != projective['projective_mass']:
        raise ValueError('Projective ledger census changed')
    if set(old) != set(new) or any((old[key]['automorphism_order'], old[key]['orbit_size']) !=
                                  (new[key]['automorphism_order'], new[key]['orbit_size']) for key in old):
        raise ValueError('Full marked-flag sets or exact orbit weights differ')
    if len(new) != full['census']['projective_representatives'] or new_mass != full['census']['weighted_projective']:
        raise ValueError('Filtered full census differs')
    report = dict(schema='d2-unit30-projective-parent-comparison-v1', status='PASS',
                  full_proof_sha256=sha(a), projective_proof_sha256=sha(b),
                  full_ledger_sha256=sha(args.full), projective_ledger_sha256=sha(args.projective),
                  source_sha256=sha(Path(__file__).resolve()), full_orbits=old_count,
                  projective_orbits=new_count, projective_mass=new_mass,
                  identical_physical_representatives=sum(old[key]['logical_rows'] == new[key]['logical_rows'] for key in old),
                  scope='Exact native marked-flag keys and weights; independent physical projectivity filtering. No new full-word graph canonicalization.')
    with args.output.open('x') as stream:
        stream.write(json.dumps(report, indent=2, sort_keys=True)+'\n')
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
