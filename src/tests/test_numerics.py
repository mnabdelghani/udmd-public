"""Small analytic tests; full printed-value regression is make numerics."""
from pathlib import Path
import sys
import json
import unittest
import numpy as np
from scipy.special import gammaln, logsumexp

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'src'))
from udmd.numerics import summary, finite_components, state_filter, ensemble_hedge


class TestNumerics(unittest.TestCase):
    def test_summary(self):
        s = summary([1., 2., 3.])
        self.assertEqual(s['mean'], 2.)
        self.assertEqual(s['sd'], 1.)
        self.assertAlmostEqual(s['se'], 1/np.sqrt(3))

    def test_invalid_summary(self):
        for x in ([], [1.], [1., np.nan]):
            with self.assertRaises(ValueError):
                summary(x)

    def test_event_identities(self):
        sig = [[1, -1], [-1, 1]]
        eps = np.array([[.2, -.1], [-.2, .1]])
        c = finite_components(sig, eps, .6, .15)
        np.testing.assert_allclose(c['lift'], c['N']+c['A'])
        np.testing.assert_allclose(c['lift'], c['R']+c['Aobs'])
        np.testing.assert_allclose(c['lift']-c['decision'], -eps)
        self.assertTrue(np.all(np.diff(np.column_stack([np.zeros(2), c['lift']]), axis=1)>0))

    def test_signal_survives_zero_right_innovation(self):
        c = finite_components([[1, -1], [-1, 1]], np.zeros((2, 2)), .6, .15)
        np.testing.assert_array_equal(c['R'], 0)
        self.assertGreater(np.abs(c['N']).max(), 0)

    def test_both_noise_components_zero(self):
        c = finite_components([[1, -1], [-1, 1]], np.zeros((2, 2)), .6, 0.)
        np.testing.assert_array_equal(c['N'], 0)
        np.testing.assert_allclose(c['lift'], c['A'])

    def test_nonpositive_lift_rejected(self):
        with self.assertRaises(ValueError):
            finite_components([[1]], [[1.]], .6, .15)

    def test_initial_filter(self):
        np.testing.assert_array_equal(state_filter([0., 0.], 0., 0.), [100., 100.])

    def test_no_observed_count(self):
        ell = np.array([-.8, 0., 1.2])
        np.testing.assert_allclose(state_filter(ell, .4, 0.), 100*np.exp(.5*ell-.5*.25*.4))

    def test_zero_intensity(self):
        ell = np.array([-.8, 0., 1.2])
        np.testing.assert_allclose(state_filter(ell, .4, .4, lam=0), state_filter(ell, .4, 0))

    def test_zero_correlation(self):
        np.testing.assert_allclose(state_filter([-3., 0., 4.], .7, .5, rho=0), 100.)

    def test_large_truncation(self):
        ell = np.linspace(-3, 6, 47); t, u, rho, lam, gamma = .7, .6, .5, 5., .25
        k = np.arange(150); w = ell[:, None]-gamma*k
        den = -lam*u+k*np.log(lam*u)-gammaln(k+1)-w*w/(2*t)
        expected = 100*np.exp(-.5*rho*rho*t + logsumexp(den+rho*w, axis=1)-logsumexp(den, axis=1))
        np.testing.assert_allclose(state_filter(ell, t, u), expected, rtol=1e-12)

    def test_invalid_filter_arguments(self):
        for t, u in [(-1, 0), (.2, .3), (.2, -.1)]:
            with self.assertRaises(ValueError):
                state_filter([0.], t, u)
        with self.assertRaises(ValueError):
            state_filter([np.nan], 1, 1)

    def test_filter_does_not_mutate_input(self):
        x = np.array([-.5, .5]); old = x.copy()
        state_filter(x, 1, .5)
        np.testing.assert_array_equal(x, old)

    def test_regression_coefficient(self):
        x = np.array([[1., 2., 4.], [2., 6., 9.], [3., 4., 5.]])
        np.testing.assert_allclose(ensemble_hedge(2.5*x+7, x), 2.5)

    def test_degenerate_regression(self):
        with self.assertRaises(ValueError):
            ensemble_hedge(np.ones((3, 3)), np.ones((3, 3)))

    def test_reference_fixture_has_71_cells(self):
        tables = json.loads((ROOT/'data/reference/manuscript_tables.json').read_text())['tables']
        self.assertEqual(sum(map(len, tables.values())), 71)


if __name__ == '__main__':
    unittest.main()
