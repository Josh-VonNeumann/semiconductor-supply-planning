"""A synthetic, single-product foundry recovery decision. Volumes use individual die. The objective uses US cents."""

from __future__ import annotations

import csv
import itertools
import json
from dataclasses import asdict, dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parent
WAFERS_PER_LOT = 25
DIE_PER_WAFER = 1_000
GROSS_LOT = WAFERS_PER_LOT * DIE_PER_WAFER
PLAN_LOTS, STARTED, LATE = 40, 38, 5
PLAN_YIELD, ACTUAL_YIELD = 90, 84  # in percent
GOOD_LOT = GROSS_LOT * PLAN_YIELD // 100
PLAN = PLAN_LOTS * GOOD_LOT
DELIVERED = (STARTED - LATE) * GROSS_LOT * ACTUAL_YIELD // 100
GAP = PLAN - DELIVERED
LOSS = {
    "starts": (PLAN_LOTS - STARTED) * GOOD_LOT,
    "slip": LATE * GOOD_LOT,
    "yield": (STARTED - LATE) * GROSS_LOT * (PLAN_YIELD - ACTUAL_YIELD) // 100,
}
WEEKS = tuple(range(13, 22))
TARGET = 16
# Each pair is (release week, yield % of the five delayed lots).
PATHS = {"Base": (14, 84), "Downside": (15, 80), "Upside": (14, 88)}


@dataclass(frozen=True, order=True)
class Action:
    bank_k: int       # 1,000-die blocks from unallocated tested stock
    pull: int         # scheduled W15 lots brought forward to W13
    start: int        # additional W13 wafer lots finishing W21

    def __post_init__(self):
        if not (0 <= self.bank_k <= 110 and 0 <= self.pull <= 5 and 0 <= self.start <= 5):
            raise ValueError("Action exceeds the one-time capacity limit")
        if any(type(x) is not int for x in (self.bank_k, self.pull, self.start)):
            raise ValueError("Reserve blocks and lots must be whole numbers")

    @property
    def premium_usd(self):
        return 120 * self.bank_k + 800 * self.pull + 1_500 * self.start


def simulate(action: Action, path: str) -> list[dict]:
    """Negative balance is a backorder. Positive balance is usable finished stock."""
    release, delayed_yield = PATHS[path]
    balance = -GAP
    rows = []
    for w in WEEKS:
        shifted = action.pull * GOOD_LOT * ((w == 13) - (w == 15))
        released = LATE * GROSS_LOT * delayed_yield // 100 if w == release else 0
        bank = action.bank_k * 1_000 if w == 14 else 0
        extra = action.start * GOOD_LOT if w == 21 else 0
        receipts = PLAN + shifted + released + bank + extra
        shipped = min(max(balance, 0) + receipts, PLAN + max(-balance, 0))
        balance += receipts - PLAN
        rows.append(dict(week=w, due=PLAN, shifted=shifted, delayed=released,
                         bank=bank, extra=extra, receipts=receipts, shipped=shipped,
                         backlog=max(-balance, 0), stock=max(balance, 0)))
    return rows


def evaluate(action: Action) -> dict:
    scenarios = {p: simulate(action, p) for p in PATHS}
    worst = max(sum(row["backlog"] for row in rows) for rows in scenarios.values())
    last_late = max((row["week"] for rows in scenarios.values()
                     for row in rows if row["backlog"]), default=12)
    return dict(**asdict(action), premium_usd=action.premium_usd, paths=scenarios,
                worst_die_weeks=worst, feasible=last_late < TARGET,
                clear=last_late + 1 if last_late < WEEKS[-1] else None)


def candidates():
    for values in itertools.product(range(111), range(6), range(6)):
        yield evaluate(Action(*values))


def objective_cents(plan: dict, late_cents: int) -> int:
    return plan["premium_usd"] * 100 + late_cents * plan["worst_die_weeks"]


def solve(rates=(0, 1, 2, 3, 4)):
    """Enumerate finite recourse-free decisions once. Break ties by cash, then action."""
    winners = {}
    total = feasible = 0
    for plan in candidates():
        total += 1
        if not plan["feasible"]:
            continue
        feasible += 1
        for rate in rates:
            key = (objective_cents(plan, rate), plan["premium_usd"])
            if rate not in winners or key < winners[rate][0]:
                winners[rate] = (key, plan)
    if not winners:
        raise ValueError("No action meets the sustained service target")
    return total, feasible, {r: v[1] for r, v in winners.items()}


def generate():
    total, feasible, winners = solve()
    plans = {
        "Wait": evaluate(Action(0, 0, 0)),
        "New starts": evaluate(Action(0, 0, 5)),
        "Pull only": evaluate(Action(0, 5, 0)),
        "Base cover": evaluate(Action(102, 0, 0)),
        "Min. spend": winners[0],
        "Selected": winners[2],
        "Full pull": evaluate(Action(107, 5, 0)),
    }
    rates = [{"rate": r, "bank_k": p["bank_k"], "pull": p["pull"], "start": p["start"],
              "premium_usd": p["premium_usd"], "worst_die_weeks": p["worst_die_weeks"],
              "score_usd": objective_cents(p, r) / 100} for r, p in winners.items()]
    data = dict(total=total, feasible=feasible, plans=plans, rates=rates,
                loss=LOSS, gap=GAP, delivered=DELIVERED, plan=PLAN)
    with (ROOT / "weekly.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["policy", "scenario", *plans["Wait"]["paths"]["Base"][0]])
        for name, p in plans.items():
            for path, rows in p["paths"].items():
                writer.writerows([name, path, *row.values()] for row in rows)
    with (ROOT / "sensitivity.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rates[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rates)
    template = (ROOT / "brief.template.html").read_text(encoding="utf-8")
    payload = json.dumps(data, separators=(",", ":"))
    (ROOT / "index.html").write_text(template.replace("__MODEL__", payload),
                                    encoding="utf-8", newline="\n")
    print(f"Generated index.html, weekly.csv and sensitivity.csv. {feasible}/{total} feasible.")
    print(rates[2])


if __name__ == "__main__":
    generate()
