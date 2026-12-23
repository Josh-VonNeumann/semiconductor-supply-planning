"""Small, hand-checkable examples. Run with python -m unittest -v test_plan."""

import unittest

import numpy as np

from plan import cohort, cross_ship, simulate, target
from pooling_bound import eligible_series, evaluate


def orders(*future):
    """Twelve weeks of ten units per DC, then pairs of weekly orders for A and B."""
    return {("chip", dc): dict(enumerate([10] * 12 + list(values), 1))
            for dc, values in zip("AB", zip(*future))}


class OrderPanelTests(unittest.TestCase):
    def test_membership_and_gap_assumptions_use_only_the_past(self):
        panel = orders((7, 10), (0, 10), (0, 10), (91, 10))
        del panel["chip", "A"][14], panel["chip", "A"][15]
        panel["chip", "C"] = {w: 1 for w in range(6, 17)}  # only 7 prior weeks
        panel["single", "A"] = dict(panel["chip", "B"])
        panel["single", "B"] = {w: 10 for w in range(13, 17)}
        for impute, expected in [("zero", [7, 0, 0, 91]), ("carry", [7, 7, 7, 91])]:
            c = cohort(panel, cutoff=12, weeks=4, impute=impute)
            self.assertEqual(c.skus, ["chip"])
            self.assertEqual([dc for dc, active in zip(c.sites, c.active[0]) if active], ["A", "B"])
            np.testing.assert_array_equal(c.orders[12:, 0, 0], expected)
            np.testing.assert_array_equal(c.observed[12:, 0, 0], [True, False, False, True])

    def test_one_week_bound_skips_unknown_outcomes_unless_explicitly_imputed(self):
        panel = orders((0, 25))
        panel["chip", "C"] = {w: 10 for w in range(9, 13)}
        panel["chip", "D"] = {w: 10 for w in range(10, 14)}
        groups = eligible_series(panel, start=13, stop=13)
        self.assertEqual(set(groups[13, "chip"]), {"A", "B", "C"})
        self.assertEqual(evaluate(groups), {"unscored": 1})
        result = evaluate(groups, wos=1, missing_as_zero=True)
        self.assertEqual((result["short"], result["limited"], result["ceiling"]), (15, 2, 15))


class BuyingTests(unittest.TestCase):
    def test_fixed_rules_only_use_last_eight_weeks(self):
        hist = np.full((12, 1, 1), 20)
        hist[:4] = 500
        for rule, expected in [("fixed", 80), ("fixed475", 95), ("fixed5", 100)]:
            self.assertEqual(target(hist, .2, rule).item(), expected)

    def test_invalid_paths_risk_and_zero_volume_are_rejected(self):
        c = cohort(orders((10, 10)), 12, 1)
        empty = cohort(orders((0, 0)), 12, 1)
        for sample, paths, risk in [(c, [[0, 1]], .2), (c, [[0]], 1.1), (empty, [[1]], .2)]:
            with self.assertRaises(ValueError):
                simulate(sample, np.array(paths), risk, "fixed", False)

    def test_adaptive_quantile_uses_weighted_contiguous_blocks(self):
        hist = np.full((12, 1, 1), 10)
        # At exactly 90% weight on three weeks, the lower quantile is 30.
        for risk, expected in [(0.10, 30), (0.11, 40)]:
            self.assertEqual(target(hist, risk, "adaptive").item(), expected)
        ramp = np.arange(1, 13).reshape(12, 1, 1)
        self.assertEqual(target(ramp, 0, "adaptive").item(), 9 + 10 + 11)
        self.assertEqual(target(ramp, 1, "adaptive").item(), 9 + 10 + 11 + 12)

    def test_current_demand_and_delay_cannot_change_the_purchase(self):
        base = cohort(orders((10, 10), (10, 10), (10, 10)), 12, 3)
        shock = cohort(orders((10, 10), (1000, 0), (1, 1000)), 12, 3)
        for rule in ("fixed", "adaptive"):
            with self.subTest(rule=rule):
                _, before = simulate(base, np.array([[False, False, False]]), .2, rule, True, True)
                _, after = simulate(shock, np.array([[False, True, True]]), .2, rule, True, True)
                self.assertEqual(before[:2], after[:2])  # week 13, both sites
                for a, b in zip(before[2:4], after[2:4]):  # week 14, before demand
                    for field in ("opening", "on_order", "reserve", "buy"):
                        self.assertEqual(a[field], b[field])

    def test_two_or_three_week_delivery_and_terminal_pipeline(self):
        c = cohort(orders((10, 10), (10, 10), (15, 15)), 12, 3)
        delays = np.array([[True, False, False], [False, False, False]])
        result, trace = simulate(c, delays, .2, "fixed", False, trace=True)
        # The first path has a late week-13 PO. Week 14 gets the initial receipt.
        rows = [r for r in trace if r["dc"] == "A"]
        self.assertEqual([r["week"] for r in rows], [13, 14, 15])
        self.assertEqual([r["due_week"] for r in rows], [16, 16, 17])
        self.assertEqual([r["opening"] for r in rows], [20, 20, 10])
        self.assertEqual([r["on_order"] for r in rows], [10, 10, 20])
        self.assertEqual([r["buy"] for r in rows], [10, 10, 10])
        np.testing.assert_array_equal(result["short"], [10, 0])
        np.testing.assert_allclose(result["fill"], [30 / 35, 1])
        np.testing.assert_allclose(result["wos"], [20 / 35, 25 / 35])
        # Per DC, 30 starting units including pipeline + 30 purchased − fills.
        np.testing.assert_allclose(result["end_wos"], [30 * 3 / 35, 25 * 3 / 35])

    def test_delayed_and_regular_shipments_arriving_together_are_added(self):
        c = cohort(orders(*[(10, 10)] * 4), 12, 4)
        _, trace = simulate(c, np.array([[1, 0, 0, 0]]), .2, "fixed", False, trace=True)
        self.assertEqual([r["opening"] for r in trace if r["week"] == 16], [20, 20])


class TransferTests(unittest.TestCase):
    def test_reserve_cap_largest_gap_and_sku_isolation(self):
        opening = np.array([[[100, 30, 1, 0], [50, 0, 0, 0], [0, 0, 0, 0]]])
        demand = np.array([[20, 27, 8, 9], [10, 0, 0, 0], [8, 0, 0, 0]])
        reserve = np.array([[10, 2, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]])
        sent, received = cross_ship(opening, demand, reserve)
        # First donor hits its 10% cap, second can spare only one after reserve.
        np.testing.assert_array_equal(sent[0, 0], [10, 1, 0, 0])
        np.testing.assert_array_equal(received[0, 0], [0, 0, 2, 9])
        self.assertEqual(sent[0, 1:].sum() + received[0, 1:].sum(), 0)

    def test_cross_shipment_is_consumed_once_and_depletes_donor(self):
        c = cohort(orders((0, 30), (10, 10)), 12, 2)
        delays = np.zeros((1, 2), dtype=bool)
        local, _ = simulate(c, delays, .2, "fixed", False)
        shared, trace = simulate(c, delays, .2, "fixed", True, trace=True)
        self.assertEqual((local["short"].item(), shared["short"].item()), (10, 8))
        self.assertAlmostEqual(shared["transfer"].item(), 2 / 50)
        self.assertEqual([r["closing"] for r in trace[:2]], [18, 0])
        self.assertEqual([r["opening"] for r in trace[2:]], [28, 10])


if __name__ == "__main__":
    unittest.main()
