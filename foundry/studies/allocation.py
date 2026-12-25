"""A. Allocate one W13 release across three products at two shared tool families.

One plan is chosen at W12 close. The two hour budgets charge an entire route
to the launch cohort. They do not schedule individual tool visits inside W13.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import csv
import math

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

ROOT = Path(__file__).resolve().parent
WEEKS = tuple(range(13, 22))
TOOLS = ("litho", "etch")
N = 3


def load_rows(name):
    with (ROOT / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@dataclass(frozen=True)
class Product:
    name: str
    gross_per_wafer: int
    yield_pct: int
    max_lots: int
    bank_limit: int  # thousand-die blocks specific to this product
    shift_limit: int  # W15 lots qualified for W13
    lot_usd: int
    bank_usd: int
    shift_usd: int
    late_mills: int  # thousandths of a dollar per late die-week
    orders: tuple[tuple[int, int], ...]  # additional call-offs
    gate: int

    @property
    def gross(self):
        return self.gross_per_wafer * int(ROUTES[self.name]["wafers"])

    @property
    def good(self):
        return self.gross * self.yield_pct // 100

    @property
    def arrival(self):
        return 12 + math.ceil(float(FIT[self.name]["mean_days"]) / 7)

    @property
    def late(self):
        return self.late_mills / 1000


ROUTES = {r["part"]: r for r in load_rows("route_load.csv")}
FIT = {r["part"]: r for r in load_rows("cycle_stats.csv") if r["split"] == "fit"}
PRODUCTS = (
    Product("P1", 1000, 90, 5, 110, 5, 1500, 120, 800, 20, ((18, 44000), (19, 44000)), 20),
    Product("P4", 800, 92, 7, 45, 3, 1050, 130, 650, 35, ((17, 105000),), 18),
    Product("P9", 1200, 88, 6, 45, 2, 1800, 145, 900, 18, ((17, 60000), (18, 64000)), 19),
)
HOURS = np.array([[float(ROUTES[p.name][t + "_minutes"]) / 60 for p in PRODUCTS]
                  for t in TOOLS])
OPENING = np.array([207000, 0, 0])
DUE = np.zeros((N, len(WEEKS)), dtype=int)
FIXED = np.zeros_like(DUE)
DUE[0, :] = FIXED[0, :] = 900000
FIXED[0, WEEKS.index(15)] += 100000  # five held lots, conditional on the W15 quote
for i, p in enumerate(PRODUCTS):
    if i:
        # Early P4/P9 orders are already covered by W15 production.
        DUE[i, 0] = FIXED[i, WEEKS.index(15)] = p.shift_limit * p.good
    for week, quantity in p.orders:
        DUE[i, WEEKS.index(week)] += quantity
FIXED_NET = np.cumsum(FIXED - DUE, axis=1) - OPENING[:, None]
GATES = np.array([[w == 16 or w >= p.gate for w in WEEKS] for p in PRODUCTS])


@dataclass(frozen=True)
class Limits:
    hours: tuple[float, float] = (120, 66)
    overtime: tuple[int, int] = (4, 3)
    shift: int = 5
    bank: int = 150
    block_hours: int = 8
    block_usd: tuple[int, int] = (950, 1100)


@dataclass(frozen=True)
class Case:
    key: str
    title: str
    limits: Limits = Limits()
    cushion_pct: int = 0
    price_delay: bool = True


BASE = Case("shared", "Shared capacity")
CASH = Case("cash", "Minimum premium", price_delay=False)
SILO = Case("silo", "Separate requests", Limits((500, 500), (0, 0), 10, 200))
NO_OT = Case("no_ot", "No overtime", Limits(overtime=(0, 0)))
LIGHT = Case("light", "5% extra cover", cushion_pct=5)
STEP = Case("step", "6% extra cover", cushion_pct=6)
BUFFER = Case("buffer", "10% extra cover", cushion_pct=10)
EXTRA_BANK = Case("expanded", "Extra reserve, no overtime", Limits(overtime=(0, 0), bank=158))
CASES = (SILO, CASH, BASE, NO_OT, EXTRA_BANK, LIGHT, STEP, BUFFER)
STANDARD = (CASH, BASE, LIGHT, STEP, BUFFER)
COVER = (BASE, LIGHT, STEP, BUFFER)


@dataclass(frozen=True)
class Plan:
    lots: tuple[int, ...]
    bank: tuple[int, ...]
    shift: tuple[int, ...]
    blocks: tuple[int, ...]

    @property
    def load(self):
        return HOURS @ self.lots

    @property
    def cash(self):
        return sum(p.lot_usd * self.lots[i] + p.bank_usd * self.bank[i] +
                   p.shift_usd * self.shift[i] for i, p in enumerate(PRODUCTS))

    def premium(self, limits):
        return self.cash + sum(b * cost for b, cost in zip(self.blocks, limits.block_usd))


def cushion(p, case):
    return math.ceil(sum(q for _, q in p.orders) * case.cushion_pct / 100)


def flow(plan):
    """Replay physical flows independently of the MILP epigraph variables."""
    receipts = FIXED.copy()
    for i, p in enumerate(PRODUCTS):
        receipts[i, WEEKS.index(13)] += plan.shift[i] * p.good
        receipts[i, WEEKS.index(15)] -= plan.shift[i] * p.good
        receipts[i, WEEKS.index(14)] += plan.bank[i] * 1000
        receipts[i, WEEKS.index(p.arrival)] += plan.lots[i] * p.good
    net = np.cumsum(receipts - DUE, axis=1) - OPENING[:, None]
    stock = np.maximum(net, 0)
    backlog = np.maximum(-net, 0)
    shipped = DUE + np.column_stack((OPENING, backlog[:, :-1])) - backlog
    return receipts, shipped, stock, backlog


def score(plan, case):
    late = flow(plan)[-1].sum(axis=1)
    penalty = sum(p.late * int(late[i]) for i, p in enumerate(PRODUCTS))
    return plan.premium(case.limits) + (penalty if case.price_delay else 0)


def headroom(plan, limits):
    return np.array(limits.hours) + limits.block_hours * np.array(plan.blocks) - plan.load


def check_plan(plan, case):
    limits = case.limits
    for actions, caps in [(plan.lots, [p.max_lots for p in PRODUCTS]),
                          (plan.bank, [p.bank_limit for p in PRODUCTS]),
                          (plan.shift, [p.shift_limit for p in PRODUCTS]),
                          (plan.blocks, limits.overtime)]:
        if len(actions) != len(caps) or any(type(a) is not int or not 0 <= a <= c
                                             for a, c in zip(actions, caps)):
            raise ValueError("Invalid discrete action")
    if (sum(plan.bank) > limits.bank or sum(plan.shift) > limits.shift
            or np.any(headroom(plan, limits) < -1e-7)):
        raise ValueError("Shared capacity exceeded")
    receipts, shipped, stock, late = flow(plan)
    if np.any(receipts < 0) or np.any(shipped < 0) or np.any(late[GATES]):
        raise ValueError("Failed weekly service or physical constraint")
    for i, p in enumerate(PRODUCTS):
        if stock[i, WEEKS.index(p.gate)] < cushion(p, case):
            raise ValueError("Insufficient coverage")


def solve(case=BASE):
    """Return None only for proven infeasibility. All costs in USD, balances in k die."""
    # Columns: starts[3], bank[3], pull[3], overtime[2], backlog[3 x 9].
    limits = case.limits
    first_continuous = 3 * N + len(TOOLS)
    n = first_continuous + N * len(WEEKS)
    c = np.zeros(n)
    hi = np.full(n, np.inf)
    integer = np.arange(n) < first_continuous
    matrix, rhs = [], []

    def leq(coefficients, bound):
        row = np.zeros(n)
        for pos, val in coefficients.items():
            row[pos] = val
        matrix.append(row)
        rhs.append(bound)

    leq({N + i: 1 for i in range(N)}, limits.bank)
    leq({2 * N + i: 1 for i in range(N)}, limits.shift)
    for j in range(len(TOOLS)):
        pos = 3 * N + j
        hi[pos], c[pos] = limits.overtime[j], limits.block_usd[j]
        leq({**dict(enumerate(HOURS[j])), pos: -limits.block_hours}, limits.hours[j])

    for i, p in enumerate(PRODUCTS):
        hi[[i, N + i, 2 * N + i]] = p.max_lots, p.bank_limit, p.shift_limit
        c[[i, N + i, 2 * N + i]] = p.lot_usd, p.bank_usd, p.shift_usd
        for j, w in enumerate(WEEKS):
            b = first_continuous + i * len(WEEKS) + j
            c[b] = p.late_mills if case.price_delay else 0
            # -increment - backlog <= fixed_net, in thousands of die.
            coeff = {i: -p.good / 1000 * (w >= p.arrival), N + i: -int(w >= 14),
                     2 * N + i: -p.good / 1000 * (w < 15), b: -1}
            required = cushion(p, case) if w == p.gate else 0
            leq(coeff, (FIXED_NET[i, j] - required) / 1000)
            if GATES[i, j]:
                hi[b] = 0

    result = milp(c, integrality=integer, bounds=Bounds(0, hi),
                  constraints=LinearConstraint(matrix, -np.inf, rhs),
                  options={"mip_rel_gap": 0.0})
    if result.status == 2:
        return None
    if not result.success:
        raise RuntimeError(result.message)
    x = tuple(round(v) for v in result.x[:first_continuous])
    plan = Plan(x[:N], x[N:2*N], x[2*N:3*N], x[3*N:])
    check_plan(plan, case)
    if not math.isclose(score(plan, case), result.fun, abs_tol=1e-5):
        raise RuntimeError("Physical replay does not match the solver objective")
    return plan


if __name__ == "__main__":
    for item in CASES:
        solution = solve(item)
        print(item.title, solution, score(solution, item) if solution else "infeasible")
