"""Independent exact tests of the small supplementary information models."""
from fractions import Fraction as F
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from udmd.exact_examples import conditional, check_process, enumerate_examples


class TestExactExamples(unittest.TestCase):
    def test_conditional_expectation_atoms(self):
        self.assertEqual(conditional([0, 2, 5], [F(1,4), F(1,4), F(1,2)], [0,0,1]),
                         [F(1), F(1), F(5)])

    def test_nonnegative_total_jump_does_not_imply_submartingale(self):
        # Deterministic path has total jump zero, yet drops across its right jump.
        result = check_process([[0, 1, 0]], [F(1)], [[0], [0], [0]])
        self.assertFalse(result['submartingale'])
        self.assertFalse(result['increasing'])

    def test_selected_costs_and_distinct_failures(self):
        cases = enumerate_examples()['cases']
        self.assertEqual(cases[0]['jumps'][0], {'left': F(1), 'right': F(-1), 'lifted': F(0)})
        self.assertEqual(cases[1]['jumps'][1], {'left': F(-1), 'right': F(2), 'lifted': F(1)})
        self.assertTrue(all(c['checks']['cost']['submartingale'] for c in cases))
        self.assertEqual([c['checks']['cost']['increasing'] for c in cases], [False, False, True, True, True])

    def test_q_dependent_projection_cancels(self):
        cases = enumerate_examples()['cases'][2:]
        self.assertEqual([c['projected_cost'][1][1] for c in cases], [F(5,4), F(3,2), F(7,4)])
        self.assertTrue(all(c['cost'] == [[0,0,2], [0,0,1], [0,0,2]] for c in cases))
        self.assertFalse(enumerate_examples()['reference_law_gain']['martingale'])

    def test_filtering_compensation(self):
        checks = enumerate_examples()['delayed_filtering']['checks']
        self.assertTrue(checks['projected_cost']['submartingale'])
        self.assertFalse(checks['projected_cost']['increasing'])
        self.assertTrue(checks['compensator']['increasing'])
        self.assertTrue(checks['martingale']['martingale'])


if __name__ == '__main__':
    unittest.main()
