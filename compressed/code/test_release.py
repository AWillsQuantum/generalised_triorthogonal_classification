"""Scientific corruption controls for the compressed catalogue."""
import copy
import json
from pathlib import Path
import unittest
import verify

ROOT = Path(__file__).resolve().parents[2]


class CatalogueControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book = json.loads((ROOT / 'compressed/data/frontier-through54.json').read_bytes())
        cls.old = json.loads((ROOT / 'data/protocols/pareto_frontier.json').read_bytes())

    def test_corruptions_rejected(self):
        for case in ('matrix', 'width', 'slot', 'order', 'distance', 'basis', 'projection', 'scope'):
            x = copy.deepcopy(self.book)
            row = x['protocols'][0]
            if case == 'matrix': row['generator_matrix_rows'][0] = '0' * 15
            if case == 'width': row['w'] += 1
            if case == 'slot': row['execution_row_slots'][0]['slot'] = 2
            if case == 'order': row['rotation_order_1based'][0] = row['rotation_order_1based'][1]
            if case == 'distance': row['d_Z'] = 5
            if case == 'basis': row['reference_basis_in_execution_output_coordinates'] = [0]
            if case == 'projection': x['old_projection_pairs'] = 75
            if case == 'scope': x['minimised_costs'] = ['n', 'w']
            with self.subTest(case=case), self.assertRaises((ValueError, AssertionError)):
                verify.verify(x, self.old)


if __name__ == '__main__':
    unittest.main()
