"""Tests for the native kernel. Requires only a C++17 compiler and Python 3."""
import itertools
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
WITNESS_15 = [
    '111111100000000',
    '101010101010101',
    '011001100110011',
    '000111100001111',
    '000000011111111',
]


def linear_span(rows):
    span = {0}
    for row in rows:
        span |= {x ^ row for x in span}
    return span


def allowed_bases(rows, k):
    """Exhaust all check bases and all independent complements on tiny instances."""
    words = [sum((c == '1') << j for j, c in enumerate(row)) for row in rows]
    full = linear_span(words)
    checks = linear_span(words[k:])
    for h in itertools.combinations(sorted(checks - {0}), len(rows) - k):
        if len(linear_span(h)) != len(checks):
            continue
        for o in itertools.combinations(sorted(full - checks), k):
            if len(linear_span(h + o)) == len(full):
                yield o + h


def interval_width(basis, k, order):
    active = [0] * len(order)
    for i, row in enumerate(basis):
        touches = [t for t, j in enumerate(order) if (row >> j) & 1]
        end = len(order) - 1 if i < k else touches[-1]
        for t in range(touches[0], end + 1):
            active[t] += 1
    return max(active)


class NativeWidthTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.binary = Path(cls.tmp.name) / 'gt-width'
        subprocess.run([
            os.environ.get('CXX', 'c++'), '-std=c++17', '-O2',
            str(HERE / 'width.cpp'), '-o', str(cls.binary),
        ], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def invoke(self, rows, k, threshold, *flags):
        return subprocess.run(
            [str(self.binary), '--outputs', str(k), '--threshold', str(threshold), *flags],
            input='\n'.join(rows) + '\n', text=True, capture_output=True,
        )

    def decide(self, rows, k, threshold, *flags):
        result = self.invoke(rows, k, threshold, *flags)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_all_orders_and_bases(self):
        # The oracle computes lifetimes directly. It uses neither prefix ranks
        # nor flat contraction, and checks the specific returned schedule too.
        rng = random.Random(187)
        cases = [(['1'], 0), (['1'], 1), (['01001', '10100'], 1)]
        for _ in range(24):
            n = rng.randint(3, 5)
            rank = rng.randint(1, 3)
            while True:
                words = [rng.randrange(1, 1 << n) for _ in range(rank)]
                if len(linear_span(words)) == 1 << rank:
                    break
            rows = [f'{word:0{n}b}' for word in words]
            cases.append((rows, rng.randint(0, rank)))
        for rows, k in cases:
            with self.subTest(rows=rows, k=k):
                bases = list(allowed_bases(rows, k))
                n = len(rows[0])
                widths = {order: min(interval_width(basis, k, order) for basis in bases)
                          for order in itertools.permutations(range(n))}
                optimum = min(widths.values())
                for threshold in range(len(rows) + 1):
                    result = self.decide(rows, k, threshold)
                    if threshold < optimum:
                        self.assertEqual(result['status'], 'NO')
                        self.assertNotIn('order_1based', result)
                    else:
                        self.assertEqual(result['status'], 'YES')
                        order = tuple(j - 1 for j in result['order_1based'])
                        self.assertEqual(widths[order], result['width_of_order'])
                        self.assertLessEqual(widths[order], threshold)

    def test_bounded_exhaustion_and_real_matrix(self):
        inconclusive = self.decide(WITNESS_15, 1, 3, '--max-states', '1')
        self.assertEqual(inconclusive['status'], 'UNKNOWN')
        self.assertEqual(inconclusive['limit'], 'state_limit')
        self.assertEqual(inconclusive['visited_states'], 1)
        self.assertNotIn('order_1based', inconclusive)
        self.assertEqual(self.decide(WITNESS_15, 1, 3)['status'], 'NO')
        for rows in (WITNESS_15, ['0' + row + '0' for row in WITNESS_15]):
            result = self.decide(rows, 1, 4)
            self.assertEqual((result['status'], result['width_of_order']), ('YES', 4))
            self.assertEqual(sorted(result['order_1based']), list(range(1, len(rows[0]) + 1)))

    def test_54_column_and_row_limit(self):
        identity = ['0' * i + '1' + '0' * (53-i) for i in range(54)]
        self.assertEqual(self.decide(identity, 0, 1)['width_of_order'], 1)
        self.assertEqual(self.decide(identity, 54, 53)['status'], 'NO')
        self.assertEqual(self.decide(identity, 54, 54)['width_of_order'], 54)

    def test_validation(self):
        bad = [
            (['110', '110'], 1, 2, []), (['10', '011'], 1, 2, []),
            (['012'], 1, 1, []), ([], 0, 0, []), (['11'], 2, 2, []),
            (['1'*55], 1, 1, []), (['1'], 1, -1, []),
            (['1'], 0, 1, ['--seconds', 'nan']), (['1'], 0, 1, ['--max-states', '0']),
        ]
        for rows, k, width, flags in bad:
            with self.subTest(rows=rows, k=k, width=width, flags=flags):
                result = self.invoke(rows, k, width, *flags)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, '')


if __name__ == '__main__':
    unittest.main()
