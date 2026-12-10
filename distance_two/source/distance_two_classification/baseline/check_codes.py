"""Exhaust all check-space equivalence classes for projective protocols through length 16."""
import argparse
import itertools
import json
from pathlib import Path


def rank(rows):
    pivots = {}
    for row in rows:
        while row:
            bit = row.bit_length() - 1
            if bit not in pivots:
                pivots[bit] = row
                break
            row ^= pivots[bit]
    return len(pivots)


def span(rows):
    words = [0]
    for row in rows:
        words += [word ^ row for word in words]
    return words


def rref_subspaces(length, dimension):
    for pivots in itertools.combinations(range(length), dimension):
        free = [(i, j) for i, pivot in enumerate(pivots)
                for j in range(pivot + 1, length) if j not in pivots]
        for choice in range(1 << len(free)):
            rows = [1 << pivot for pivot in pivots]
            for bit, (i, j) in enumerate(free):
                rows[i] |= ((choice >> bit) & 1) << j
            yield rows


def canonical_columns(rows, length):
    dimension = len(rows)
    best = None
    for basis in itertools.permutations(span(rows)[1:], dimension):
        if rank(basis) != dimension:
            continue
        columns = tuple(sorted(sum(((row >> j) & 1) << i for i, row in enumerate(basis))
                               for j in range(length)))
        if best is None or columns < best:
            best = columns
    return best


def enumerate_codes(maximum_length):
    if maximum_length > 16 or maximum_length < 1:
        raise ValueError('The parity-support proof used here applies only through length 16')
    counters = []
    codes = []
    for n in range(2, maximum_length + 1, 2):
        half = n // 2
        for dimension in range(1, half + 1):
            # Griesmer lower bound for a binary code with minimum weight four.
            if sum((4 + (1 << i) - 1) // (1 << i) for i in range(dimension)) > half:
                continue
            classes = {}
            all_subspaces = 0
            admissible = 0
            for rows in rref_subspaces(half, dimension):
                all_subspaces += 1
                words = span(rows)
                if min(map(int.bit_count, words[1:])) < 4:
                    continue
                if any(all(not (row >> j) & 1 for row in rows) for j in range(half)):
                    continue
                admissible += 1
                columns = canonical_columns(rows, half)
                classes[columns] = classes.get(columns, 0) + 1
            counters.append(dict(n=n, r=dimension, rref_subspaces=all_subspaces,
                                 admissible_codes=admissible, equivalence_classes=len(classes)))
            for columns, count in sorted(classes.items()):
                duplicated = [point for point in columns for _ in range(2)]
                checks = [sum(((point >> i) & 1) << j for j, point in enumerate(duplicated))
                          for i in range(dimension)]
                codes.append(dict(id=f'n{n}-r{dimension}-' + '-'.join(map(str, columns)),
                                  n=n, r=dimension, paired_syndromes=columns,
                                  check_rows=checks, rref_representatives=count))
    return dict(schema='d2-small-check-domain-v1', maximum_length=maximum_length,
                proof='Nonzero check-syndrome multiplicities are even for n<15; at lengths 15 and 16 a nonempty parity core leaves no repeated syndrome and has distance at least three. Every nonzero check row in a projective matrix has weight at least eight. Enumerate all full-support RREF codes of length n/2 and minimum weight four, modulo GL row basis and coordinate permutations.',
                census=counters, check_spaces=codes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--maximum-length', type=int, default=16)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = enumerate_codes(args.maximum_length)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(len(result['check_spaces']), 'check-space classes')
