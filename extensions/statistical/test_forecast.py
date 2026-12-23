"""Small deterministic checks. No network or historical data needed."""

import unittest

import numpy as np

import forecast as fc


class ForecastTests(unittest.TestCase):
    def test_ar_recursion_and_column_independence(self):
        x = np.array([[2.0**(31 - k), 10.0] for k in range(32)])
        expected = [[0.5, 10], [0.25, 10], [0.125, 10], [0.0625, 10]]
        np.testing.assert_allclose(fc.fit_forecast(x, False), expected, atol=1e-6)
        np.testing.assert_allclose(fc.fit_forecast(np.ones_like(x), True), 1)

    def test_multiplicative_lag_and_cross_term(self):
        y = list(np.random.default_rng(7).uniform(5, 20, 14))
        for _ in range(22):
            y.append(3 + .5*y[-1] + .6*y[-13] - .5*.6*y[-14])
        x = np.asarray(y)[:, None]
        np.testing.assert_allclose(fc.fit_forecast(x[:32], True), x[32:], atol=1e-8)

    def test_invalid_history_rejected(self):
        with self.assertRaises(ValueError):
            fc.forecasts(np.ones((75, 2)), 46, True)

    def test_orders_from_origin_onward_cannot_drive_its_buy(self):
        x = np.random.default_rng(1).integers(0, 500, (70, 3))
        changed = x.copy()
        changed[59:] = 100_000
        for seasonal in (False, True):
            def actions(y):
                return fc.policy_values(y, fc.forecasts(y, 47, seasonal), 47)
            before, after = actions(x), actions(changed)
            np.testing.assert_array_equal(before[:13], after[:13])
            self.assertFalse(np.array_equal(before[13:], after[13:]))


class CalibrationTests(unittest.TestCase):
    def test_cumulative_error_mixture_and_maturity(self):
        x = np.full((16, 1), 10)
        # At t=15, the last usable four-week forecast starts at index 11.
        preds = {k: np.zeros((4, 1)) for k in range(12)}
        preds[15] = np.full((4, 1), 2)
        # Old cumulative errors are 30 and 40. New forecasts total 6 and 8.
        # Their mixture has its lower 80th percentile at 36 and P90 at 48.
        self.assertEqual(fc.policy_values(x, preds, 15, .8).tolist(), [[[6], [36]]])
        self.assertEqual(fc.policy_values(x, preds, 15, .9).tolist(), [[[6], [48]]])

    def test_wape_on_totals_and_only_complete_horizons(self):
        x = np.ones((7, 1))
        preds = {2: np.array([[2], [0], [2], [0]]), 3: np.zeros((4, 1))}
        # First cumulative forecast is exact despite individual weekly errors.
        self.assertEqual(fc.wape4(x, preds, 2), .5)
        with self.assertRaises(ValueError):
            fc.wape4(x * 0, preds, 2)

    def test_coverage_and_pinball_loss(self):
        # Target of 30 covers only the 3-week mass. The 4-week error is 10.
        x = np.full((5, 1), 10)
        loss, cover = fc.score_quantile(x, np.full_like(x, 30))
        self.assertAlmostEqual(cover, .8)
        self.assertAlmostEqual(loss, .2 * .9 * 10)
        loss, cover = fc.score_quantile(x, np.full_like(x, 40))
        self.assertAlmostEqual(cover, 1.0)
        self.assertAlmostEqual(loss, .8 * .1 * 10)

    def test_replay_matches_native_rule_and_restores_target(self):
        panel = {("chip", d): {k: 10 for k in range(1, 21)} for d in ("A", "B")}
        cohort = fc.plan.cohort(panel, cutoff=12, weeks=8)
        delays = np.array([[True, False]*4, [False, True]*4])
        original = fc.plan.target
        native, _ = fc.plan.simulate(cohort, delays, fc.P, "adaptive", True)
        replayed = fc.replay(cohort, delays, np.full((8, 2), 40))
        self.assertIs(fc.plan.target, original)
        for key in native:
            np.testing.assert_array_equal(replayed[key], native[key])
        with self.assertRaises(ValueError):
            fc.replay(cohort, delays, np.full((8, 3), 40))


if __name__ == "__main__":
    unittest.main()
