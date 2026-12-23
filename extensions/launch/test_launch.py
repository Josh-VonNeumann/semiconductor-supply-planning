"""Offline checks using synthetic orders and the published summary tables."""
import csv
from copy import deepcopy
import unittest
from unittest.mock import patch

import numpy as np

import demand as d
import replay
from replay import plan
from validate import ceiling


def sample_panel():
    """Staggered introductions, one left-censored donor, one unmatched SKU."""
    rng = np.random.default_rng(19)
    first = {"a2": 0, "a3": 21, "a4": 73, "b4": 78, "a5": 157}
    seen, orders = {}, {}
    for sku, t in first.items():
        y = rng.integers(1, 120, size=(187, 5))
        y[:t] = 0
        seen[sku], orders[sku] = y > 0, y
    return d.Panel(list("ABCDE"), sorted(first), {k: k[0] for k in first},
                   {k: int(k[-1]) for k in first}, first, seen, orders)


def rows(name):
    with (d.HERE / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def same(a, b):
    for left, right in zip(a, b, strict=True):
        np.testing.assert_array_equal(left, right)


class ForecastTests(unittest.TestCase):
    def setUp(self):
        self.p = sample_panel()
        self.t = self.p.first["a4"] + d.HISTORY

    def test_zero_and_short_histories(self):
        self.assertIsNone(d.learn_ratios(np.ones(14)))
        self.assertIsNone(d.learn_ratios(np.zeros(40)))
        ratios = d.learn_ratios(np.ones(15))
        for h in (3, 4):
            np.testing.assert_array_equal(ratios[h], np.ones(4))
        for v, _, _ in d.distribution(np.zeros((8, 5)), ratios).values():
            np.testing.assert_array_equal(v, 0)

    def test_weighted_quantile_uses_each_centers_order_and_weights(self):
        # The first CDF reaches exactly 90% at 5. The second ranks the rows differently.
        v = np.array([[50, 1], [1, 50], [5, 5]])
        mean, q, f4 = d.summarize((v, np.array([.1, .8, .1]), np.array([4, 3, 4])))
        np.testing.assert_allclose(mean, [6.3, 40.6])
        np.testing.assert_array_equal(q, [5, 50])
        np.testing.assert_allclose(f4, [27.5, 3.])

    def test_scenario_mass_and_coherence(self):
        x = np.array([[i, 16 - 2 * i, 0] for i in range(8)])
        ratios = {3: np.array([.5, 1., 1.5, 2.]), 4: np.array([1., 1.5, 2., 3.])}
        for name, (v, w, spans) in d.distribution(x, ratios).items():
            np.testing.assert_array_equal(v[:, 2], 0.)
            for h, mass in ((3, .8), (4, .2)):
                blocks = np.array([x[i:i + h].sum() for i in range(9 - h)])
                self.assertAlmostEqual(w[spans == h].sum(), mass)
                np.testing.assert_allclose(v[spans == h][:len(blocks)].sum(1), blocks)
                if name == "Transfer":
                    self.assertAlmostEqual(w[spans == h][:len(blocks)].sum(), mass / 2)
                    imported = v[spans == h][len(blocks):].sum(1)
                    np.testing.assert_allclose(imported, ratios[h] * x.sum() / 8 * h)
            if name != "Local":
                np.testing.assert_allclose(v, v.sum(1, keepdims=True) * (x.sum(0) / x.sum()))

    def test_current_and_future_orders_cannot_change_forecasts(self):
        for align in (False, True):
            reference, donor = d.forecast(self.p, "a4", self.t, align)
            self.assertEqual(donor, "a3")
            for changed in ("a4", donor):
                p = deepcopy(self.p)
                p.orders[changed][self.t:] += 10**7
                p.seen[changed][self.t:] = False
                actual, src = d.forecast(p, "a4", self.t, align)
                self.assertEqual(src, donor)
                for model in d.MODELS:
                    same(actual[model], reference[model])
            # Changing earlier donor information must affect Transfer only.
            p = deepcopy(self.p)
            p.orders[donor][p.first[donor]:self.t] = 10
            actual, _ = d.forecast(p, "a4", self.t, align)
            for model in ("Local", "Network"):
                same(actual[model], reference[model])
            self.assertFalse(np.array_equal(actual["Transfer"][0], reference["Transfer"][0]))

    def test_age_aligned_and_recent_windows(self):
        y = self.p.orders["a3"][self.p.first["a3"]:self.t].sum(1)
        x = self.p.orders["a4"][self.t - 8:self.t]
        for align, start in ((True, 8), (False, len(y) - 15)):
            ratios = {h: np.array([y[k:k+h].mean() / y[k-8:k].mean()
                                   for k in range(start, start + 12)]) for h in (3, 4)}
            dist, source = d.forecast(self.p, "a4", self.t, align)
            self.assertEqual(source, "a3")
            for a, b in zip(dist["Transfer"], d.distribution(x, ratios)["Transfer"], strict=True):
                np.testing.assert_allclose(a, b)

    def test_unmatched_or_expired_donor_falls_back(self):
        for key, age in (("b4", 8), ("a4", 22)):
            dist, source = d.forecast(self.p, key, self.p.first[key] + age, align=True)
            self.assertIsNone(source)
            same(dist["Network"], dist["Transfer"])
        self.assertEqual(d.forecast(self.p, "a4", self.t + 13)[1], "a3")
        self.p.first["a3"] = self.t - 14
        self.assertIsNone(d.forecast(self.p, "a4", self.t, align=True)[1])

    def test_separate_scoring_and_left_censored_calibration(self):
        train, test = d.cohort(self.p, 3), d.cohort(self.p, 4)
        self.assertEqual(train, ["a3"])
        self.assertEqual(test, ["a4", "b4"])
        self.assertEqual(d.cohort(self.p, 5), [])
        self.assertEqual(d.cohort(self.p, 5, 13), ["a5"])
        starts, orders, est, sources = d.prepare(self.p, train)
        self.assertLessEqual(max(starts) + d.HORIZON, min(self.p.first[s] + 8 for s in test))
        self.assertEqual(sources, ["a2"])
        # First seen in W1. Source age is unknown so both methods use recent origins.
        aligned = d.prepare(self.p, train, align=True)
        same((starts, orders, est), aligned[:3])


class ReplayTests(unittest.TestCase):
    def test_calendar_shock_is_shared_by_launches_at_different_ages(self):
        starts, orders, est, _ = d.prepare(sample_panel(), ["a4", "b4"], weeks=13)
        paths = np.zeros((1, 187), dtype=bool)
        paths[0, starts[1]] = True
        trace = []
        replay.simulate(orders, starts, np.rint(est[0, 1]).astype(np.int64), paths, trace)
        expected = np.arange(13)[:, None] + starts == starts[1]
        np.testing.assert_array_equal(np.stack([row["late"] for row in trace]), expected)
        self.assertEqual(expected.sum(), 2)

    def test_agreement_with_original_simulator(self):
        p = sample_panel()
        starts, orders, est, _ = d.prepare(p, ["a4"], align=True)
        start = int(starts[0])
        target = np.rint(est[2, 1] * 1.57).astype(np.int64)
        paths = replay.shocks(73)[:9]
        trace = []
        result = replay.simulate(orders, starts, target, paths, trace)
        series = p.orders["a4"][:start + d.HORIZON, None, :]
        observed = p.seen["a4"][:start + d.HORIZON, None, :]
        sample = plan.Cohort(["a4"], p.sites, np.ones((1, 5), bool), series, observed, start)

        def use_precomputed(hist, risk, rule):
            return target[len(hist) - start]

        with patch.object(plan, "target", side_effect=use_precomputed):
            stats, details = plan.simulate(sample, paths[:, start:start + d.HORIZON],
                                           d.P_LATE, "adaptive", True, trace=True)
        for field, original in (("fill", "fill"), ("stock", "wos"), ("missed", "short"),
                                ("cross", "transfer"), ("end_position", "end_wos")):
            self.assertAlmostEqual(result[field], stats[original].mean(), msg=field)
        self.assertEqual(result["hits"], int((stats["fill"] >= .95).sum()))
        self.assertGreater(result["cross"], 0)
        self.assertEqual(len(details), 5 * d.HORIZON)
        for rec in details:
            w, j = rec["week"] - 1 - start, p.sites.index(rec["dc"])
            for a, b in (("opening", "opening"), ("pipeline", "on_order"), ("ordered", "buy"),
                         ("orders", "orders"), ("sent", "sent"), ("received", "received"),
                         ("lost", "unmet"), ("ending", "closing")):
                self.assertEqual(trace[w][a][0, j], rec[b], (w, j, a))

    def test_oracle_attains_first_receipt_bound(self):
        starts, orders, _, _ = d.prepare(sample_panel(), ["a4", "b4"], weeks=13)
        paths = replay.shocks(43)
        bound = ceiling(orders, starts, paths)
        schedule = np.zeros_like(orders[8:])
        schedule[0] = orders.sum() + 1
        exact = replay.simulate(orders, starts, schedule, paths)
        self.assertAlmostEqual(exact["fill"], bound["fill13_max"])
        self.assertEqual(exact["hits"], bound["hits13_max"])

    def test_frozen_choices_minimize_feasible_training_stock(self):
        grid, frozen = rows("calibration.csv"), rows("frozen.csv")
        self.assertEqual(len(grid), len(replay.SCALES) * len(d.MODELS))
        for choice in frozen:
            feasible = [r for r in grid if r["model"] == choice["model"] and int(r["hits"]) >= 180]
            self.assertEqual(choice["scale"], min(feasible, key=lambda r: float(r["stock"]))["scale"])
        self.assertEqual([r["model"] for r in frozen if r["recommended"] == "1"], ["Local"])

    def test_published_service_bound_and_matching_tolerance(self):
        bounds = {(r["gen"], r["gap"]): float(r["fill13_max"]) for r in rows("service_bound.csv")}
        for r in rows("outcomes.csv"):
            self.assertLessEqual(float(r["fill13"]), bounds[r["gen"], r["gap"]] + 1e-12)
        for row in rows("equal_stock.csv"):
            self.assertLess(abs(float(row["age_stock"]) - float(row["local_stock"])), .001)


if __name__ == "__main__":
    unittest.main()
