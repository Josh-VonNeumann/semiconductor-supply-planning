"""Unit, adversarial and small-instance optimality checks for the two studies."""

import unittest
from dataclasses import replace
import numpy as np

import allocation as a
import risk as r
import verify
from build import compare_cycles


class Inputs(unittest.TestCase):
    def test_route_units(self):
        self.assertEqual([p.gross for p in a.PRODUCTS], [25000, 20000, 30000])
        np.testing.assert_allclose(a.HOURS[0]*60, [29.388*25, 24.054*25, 14.304*25])
        np.testing.assert_allclose(a.HOURS[1]*60, [324.456, 72.492, 586.698])
        self.assertEqual([p.arrival for p in a.PRODUCTS], [19, 17, 18])

    def test_cohorts_and_split(self):
        for name, n in (("fit", 4073), ("check", 1521)):
            counts = r.distributions(name)
            np.testing.assert_array_equal(counts.sum((1, 2)), np.full(3, n))
            self.assertTrue(np.all(counts[:, :, :2] == 0))
            self.assertEqual(counts.shape[1], 105 if name == "fit" else 39)
        self.assertEqual(compare_cycles()[1]["fit_pct"], 91.284)
        self.assertEqual(compare_cycles()[1]["later_pct"], 90.664)


class Allocation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plans = {case: a.solve(case) for case in a.CASES}

    def test_milp_vs_enumeration(self):
        for c, x in self.plans.items():
            expected = verify.best_cost(c)
            with self.subTest(plan=c.key):
                if x is None:
                    self.assertIsNone(expected)
                else:
                    self.assertAlmostEqual(a.score(x, c), expected)
                    a.check_plan(x, c)

    def test_bank_threshold_and_overtime(self):
        self.assertIsNone(self.plans[a.NO_OT])
        self.assertEqual(verify.minimum_bank(), 158)
        self.assertEqual(verify.minimum_blocks(), 2)
        limits = replace(a.NO_OT.limits, bank=157)
        self.assertIsNone(a.solve(replace(a.NO_OT, limits=limits)))
        self.assertIsNotNone(self.plans[a.EXTRA_BANK])
        for blocks in ((1, 0), (0, 1)):
            self.assertIsNone(a.solve(replace(a.BASE, limits=replace(a.Limits(), overtime=blocks))))

    def test_shared_and_overbooked(self):
        x = self.plans[a.BASE]
        self.assertEqual(x, a.Plan((4, 5, 4), (107, 13, 19), (2, 3, 0), (1, 1)))
        self.assertEqual(x.premium(a.Limits()), 41335)
        self.assertAlmostEqual(a.score(x, a.BASE), 48851.8)
        self.assertAlmostEqual(a.score(self.plans[a.CASH], a.BASE) - a.score(x, a.BASE), 1659)
        self.assertEqual(sum(self.plans[a.SILO].shift), 9)
        with self.assertRaises(ValueError):
            a.check_plan(self.plans[a.SILO], a.BASE)
        for bad in (replace(x, bank=(106, 13, 19)), replace(x, lots=(4.3, 5, 4)),
                    replace(x, blocks=(0, 1)), replace(x, shift=(1, -1, 3))):
            with self.assertRaises(ValueError):
                a.check_plan(bad, a.BASE)

    def test_inventory_and_backlog_conservation(self):
        for x in filter(None, self.plans.values()):
            rec, shipped, stock, late = a.flow(x)
            self.assertTrue(np.all((stock == 0) | (late == 0)))
            self.assertFalse(late[a.GATES].any())
            np.testing.assert_array_equal(np.cumsum(rec - shipped, axis=1), stock)
            np.testing.assert_array_equal(a.OPENING[:, None] + np.cumsum(a.DUE-shipped, axis=1), late)
            no_shift = replace(x, shift=(0, 0, 0))
            np.testing.assert_array_equal(a.flow(no_shift)[0].sum(1), rec.sum(1))
            np.testing.assert_array_equal(a.flow(no_shift)[-1][:, 2:], late[:, 2:])
            self.assertTrue((rec >= 0).all())

    def test_p1_breakpoint(self):
        self.assertEqual(self.plans[a.LIGHT].lots[0], 4)
        self.assertEqual(self.plans[a.STEP].lots[0], 5)
        self.assertLess(4*22500 + 3000, 88000 * 1.06)
        self.assertGreaterEqual(4*22500 + 3000, 88000 * 1.05)


class Risk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = r.Samples()
        cls.x = a.solve(a.STEP)

    def test_deterministic_replay_matches_optimizer(self):
        lag = np.broadcast_to(np.array([p.arrival-12 for p in a.PRODUCTS])[None, :, None], (2, 3, 7))
        good = np.broadcast_to(np.array([p.good for p in a.PRODUCTS])[None, :, None], lag.shape)
        net, transit = r.replay(self.x, lag, good)
        _, _, stock, late = a.flow(self.x)
        np.testing.assert_array_equal(net[0], stock - late)
        self.assertFalse(transit.any())

    def test_late_lots_stay_in_transit(self):
        lags = np.full((3, 3, 7), 10)
        good = np.full_like(lags, 123)
        net, pending = r.replay(self.x, lags, good)
        self.assertTrue((pending == np.array(self.x.lots)*123).all())
        np.testing.assert_array_equal(net[0, :, -1], a.FIXED_NET[:, -1]+np.array(self.x.bank)*1000)

    def test_tail_ties_and_fractional_mass(self):
        self.assertEqual(r.tail_mean([2]*99 + [12]), 4)
        self.assertAlmostEqual(r.tail_mean([0]*20 + [21]), 20)
        self.assertEqual(r.tail_mean([5]), 5)
        with self.assertRaises(ValueError):
            r.tail_mean([])

    def test_yield_marginals_and_coupling(self):
        self.assertTrue(np.all(self.s.adverse <= self.s.normal))
        for i, p in enumerate(a.PRODUCTS):
            y = self.s.normal[:, i].ravel() / p.gross
            mu = p.yield_pct / 100
            var = mu * (1-mu) * (r.KAPPA + p.gross) / (p.gross * (r.KAPPA+1))
            self.assertLess(abs(y.mean()-mu), .0005)
            self.assertLess(abs(y.var()/var-1), .025)
            self.assertLess(abs(self.s.adverse[:, i].mean()/p.gross - mu + r.LOSS), .0005)

    def test_shock_does_not_improve_service(self):
        previous = None
        for e in (r.REFERENCE, r.JOINT, r.SEVERE):
            o = r.evaluate(a.STEP, self.x, e, self.s.outcomes(e))
            if previous is not None:
                self.assertTrue(np.all(o.short >= previous.short))
                self.assertTrue(np.all(o.penalty >= previous.penalty - 1e-8))
            previous = o

    def test_common_draws_and_gates(self):
        draws = self.s.outcomes(r.JOINT)
        cash = r.evaluate(a.CASH, a.solve(a.CASH), r.JOINT, draws)
        shared = r.evaluate(a.BASE, a.solve(a.BASE), r.JOINT, draws)
        step = r.evaluate(a.STEP, self.x, r.JOINT, draws)
        np.testing.assert_array_equal(cash.short, shared.short)
        np.testing.assert_allclose(cash.total - shared.total, 1659)
        self.assertEqual(int(shared.hit.sum()), 2020)
        self.assertEqual(int(step.hit.sum()), 8115)
        self.assertAlmostEqual(r.tail_mean(step.short), 97435.96, places=2)
        self.assertTrue((step.late[:, :, 3] == 0).all())

    def test_necessary_condition(self):
        self.assertAlmostEqual(r.service_ceiling(r.JOINT), .8479486121193374)
        self.assertLess(r.service_ceiling(r.JOINT), .90)
        self.assertLess(r.service_ceiling(r.SEVERE), r.service_ceiling(r.JOINT))
        self.assertGreater(r.service_ceiling(r.INDEPENDENT), r.service_ceiling(r.JOINT))
        self.assertEqual(r.service_ceiling(r.YIELD), r.service_ceiling(r.REFERENCE))
        for env in r.ENVIRONMENTS:
            arrivals = self.s.outcomes(env)[0][:, 0, :5]
            estimate = ((arrivals <= 8).sum(axis=1) >= 4).mean()
            self.assertLess(abs(estimate - r.service_ceiling(env)), .015)


if __name__ == "__main__":
    unittest.main()
