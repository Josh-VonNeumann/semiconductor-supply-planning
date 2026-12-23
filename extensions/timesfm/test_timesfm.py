"""Offline checks for the benchmark. Only NumPy and the checked-in summaries are needed."""
import csv
from pathlib import Path
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from extensions.statistical import forecast as fc
from extensions.timesfm import evaluate as ev, inference as fm


class ForecastTests(unittest.TestCase):
    def test_complete_cases_and_fixed_age(self):
        data = {("A", "east"): {w: w for w in range(2, 22)},
                ("A", "west"): {w: w for w in range(2, 21)},  # Incomplete outcome.
                ("B", "east"): {w: w for w in range(1, 22)},  # Left censored.
                ("C", "east"): {w: w for w in range(2, 22) if w != 3}}
        for length in fm.FIXED_LENGTHS:
            keys, inputs, y, eligible = fm.short_sample(data, length, fixed_age=16)
            self.assertEqual(eligible, 2)
            self.assertEqual(keys, [("A", "east")])
            np.testing.assert_array_equal(inputs[0], np.arange(18 - length, 18))
            np.testing.assert_array_equal(y[0], [18, 19, 20, 21])

    def test_deduplication_keeps_different_lengths_separate(self):
        groups = [("a", np.array([[1, 2], [1, 2], [2, 1]])),
                  ("b", np.array([[[1, 2], [2, 1]]])),
                  ("c", np.array([[0, 1, 2]]))]
        rows, indices = fm.unique_contexts(groups)
        self.assertEqual(len(rows), 3)
        np.testing.assert_array_equal(indices["a"], [0, 0, 1])
        np.testing.assert_array_equal(indices["b"], [[0, 1]])
        np.testing.assert_array_equal(indices["c"], [2])

    def test_invalid_model_and_cache(self):
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            fm.verify_weights(Path(__file__))
        x = np.array([[1, 2, 3, 4]])
        valid = dict(checkpoint=fm.DIGEST, version=fm.VERSION, a_hash=fm.fingerprint(x),
                     a=np.ones((1, 4, 2)))
        self.assertIn("a", fm.checked_forecasts(valid, [("a", x)]))
        for invalid in (dict(checkpoint="other"), dict(version="other"), dict(a_hash="other"),
                        dict(a=np.ones((1, 4, 1))), dict(a=np.full((1, 4, 2), np.nan)),
                        dict(a=-np.ones((1, 4, 2)))):
            with self.assertRaises(ValueError):
                fm.checked_forecasts({**valid, **invalid}, [("a", x)])

    def test_short_ar_matches_rolling_fit(self):
        x = np.random.default_rng(12).integers(0, 100, size=(7, fc.WINDOW))
        x[0] = 123
        np.testing.assert_allclose(ev.short_ar(x), fc.fit_forecast(x.T, False).T)

    def test_current_order_cannot_change_its_own_target(self):
        cutoff, change = 83, 103
        x = np.arange((cutoff + 52) * 2).reshape(-1, 2)
        mutated = x.copy()
        mutated[change:] = 1234567
        first = cutoff - fc.CALIB - 3

        def targets(orders):
            inputs = fm.rolling_contexts(orders, cutoff)
            # Substitute a deterministic point forecast to test the entire time alignment.
            pred = {first + k: np.tile(context[:, -1], (4, 1))
                    for k, context in enumerate(inputs)}
            return inputs, fc.policy_values(orders, pred, cutoff)

        old, original = targets(x)
        new, revised = targets(mutated)
        np.testing.assert_array_equal(old[0], x[first - fc.WINDOW:first].T)
        np.testing.assert_array_equal(old[:change - first + 1], new[:change - first + 1])
        np.testing.assert_array_equal(original[:change - cutoff + 1], revised[:change - cutoff + 1])
        self.assertFalse(np.array_equal(original, revised))


class DecisionTests(unittest.TestCase):
    def test_service_constraint_and_no_feasible_solution(self):
        a = dict(fill=.96, hits=179, wos=1.8)
        b = dict(fill=.95, hits=180, wos=2.1)
        c = dict(fill=.96, hits=181, wos=2.1)
        self.assertIs(ev.select([a, b, c], None), a)
        self.assertIs(ev.select([a, b, c], 180), c)
        self.assertIsNone(ev.select([a, b, c], 194))

    def test_later_grid_cannot_change_earlier_selection(self):
        grid = [dict(start=start, model=name, target_pct=100, fill=.97, hits=196,
                     wos=wos if start == 84 else 5 - wos)
                for start in (84, 136) for name, wos in (("A", 2), ("B", 3))]
        rows = ev.frozen_policy(grid)
        self.assertTrue(all(r["model"] == "A" for r in rows))
        self.assertEqual([r["wos"] for r in rows], [2, 3] * 3)

    def test_published_grid_and_unscaled_policies_agree(self):
        def read(filename):
            with (HERE / filename).open(encoding="utf-8-sig") as stream:
                return list(csv.DictReader(stream))

        grid = read("grid.csv")
        actual = {(int(r["start"]), r["model"], int(r["target_pct"])) for r in grid}
        expected = {(t + 1, m, s) for t in fm.CUTOFFS for m in ev.GRID_MODELS for s in ev.SCALES}
        self.assertEqual(actual, expected)
        self.assertEqual(len(grid), len(expected))
        policies = {(r["start"], r["model"]): r for r in read("inventory.csv") if r["gap"] == "zero"}
        for r in grid:
            if int(r["target_pct"]) == 100:
                base = policies[r["start"], r["model"]]
                for col in ("fill", "wos", "end_wos"):
                    self.assertAlmostEqual(float(r[col]), float(base[col]))
                self.assertAlmostEqual(int(r["hits"]) / int(r["paths"]), float(base["hit95"]))


if __name__ == "__main__":
    unittest.main()
