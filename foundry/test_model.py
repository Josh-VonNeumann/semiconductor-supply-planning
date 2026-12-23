"""Run from this directory with python -m unittest discover."""

import csv
import importlib.util
import sys
import unittest
from pathlib import Path


# Support both direct discovery in this folder and repository-wide runners.
here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("foundry_model", here / "model.py")
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


class RecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.total, cls.feasible, cls.winners = m.solve()

    def test_non_overlapping_loss_attribution(self):
        self.assertEqual(m.LOSS, {"starts": 45000, "slip": 112500, "yield": 49500})
        self.assertEqual(sum(m.LOSS.values()) + m.DELIVERED, m.PLAN)

    def test_mass_balance_for_every_action_and_path(self):
        for plan in m.candidates():
            for path, rows in plan["paths"].items():
                stock, backlog = 0, m.GAP
                for r in rows:
                    self.assertEqual(stock + r["receipts"], r["shipped"] + r["stock"])
                    self.assertEqual(backlog + r["due"], r["shipped"] + r["backlog"])
                    self.assertEqual(r["stock"] * r["backlog"], 0)
                    stock, backlog = r["stock"], r["backlog"]
                self.assertEqual(sum(r["shifted"] for r in rows), 0)
                self.assertEqual(sum(r["delayed"] for r in rows),
                                 m.PATHS[path][1] * 1250)

    def test_early_lots_do_not_permanently_close_gap(self):
        rows = m.simulate(m.Action(0, 5, 0), "Base")
        self.assertEqual([r["backlog"] for r in rows[:3]], [94500, 0, 102000])
        self.assertFalse(m.evaluate(m.Action(0, 5, 0))["feasible"])

    def test_extra_starts_miss_cutoff(self):
        new = m.evaluate(m.Action(0, 0, 5))
        self.assertEqual(new["clear"], 21)
        self.assertFalse(new["feasible"])
        self.assertEqual([r["extra"] for r in new["paths"]["Base"]], [0] * 8 + [112500])

    def test_selected_plan_and_sensitivity(self):
        self.assertEqual((self.total, self.feasible), (3996, 144))
        p = self.winners[2]
        self.assertEqual((p["bank_k"], p["pull"], p["start"]), (107, 4, 0))
        self.assertEqual([self.winners[r]["pull"] for r in range(5)], [0, 0, 4, 5, 5])
        self.assertEqual(m.objective_cents(p, 2), 1_858_000)
        self.assertEqual(m.objective_cents(self.winners[0], 2) - m.objective_cents(p, 2), 40_000)
        self.assertEqual(p["worst_die_weeks"], 127_000)
        self.assertEqual(p["clear"], 15)

    def test_limits(self):
        for values in ((111, 0, 0), (0, -1, 0), (0, 0, 6), (0, 1.5, 0)):
            with self.assertRaises(ValueError):
                m.Action(*values)

    def test_checked_in_results(self):
        with (here / "weekly.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 7 * len(m.PATHS) * len(m.WEEKS))
        for path in m.PATHS:
            actual = [{k: int(v) for k, v in r.items() if k not in ("scenario", "policy")}
                      for r in rows if r["policy"] == "Selected" and r["scenario"] == path]
            self.assertEqual(actual, self.winners[2]["paths"][path])


if __name__ == "__main__":
    unittest.main()
