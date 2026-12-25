"""B. Paired simulation of fixed W13 orders, with no look-ahead or recourse."""

from __future__ import annotations

from collections import defaultdict, Counter
from dataclasses import dataclass
from math import comb

import numpy as np

from allocation import (DUE, FIXED, GATES, N, OPENING, PRODUCTS, WEEKS, Plan,
                        Case, load_rows)

PATHS = 10_000
SEED = 73193
KAPPA = 140
LOSS = .04
L = max(p.max_lots for p in PRODUCTS)


@dataclass(frozen=True)
class Environment:
    key: str
    title: str
    probability: float
    shared: bool = True
    shift: bool = True
    loss: bool = True
    split: str = "fit"


REFERENCE = Environment("reference", "No added shock", 0)
JOINT = Environment("joint", "Shared shock · 10%", .10)
SEVERE = Environment("severe", "Shared shock · 25%", .25)
INDEPENDENT = Environment("independent", "Separate shocks · 10%", .10, shared=False)
DELAY = Environment("cycle", "Cycle shock only · 10%", .10, loss=False)
YIELD = Environment("yield", "Yield shock only · 10%", .10, shift=False)
LATER = Environment("later", "Later cohorts · 10%", .10, split="check")
ENVIRONMENTS = (REFERENCE, JOINT, SEVERE, INDEPENDENT, DELAY, YIELD, LATER)


def distributions(split):
    """Per-product ECDF by launch week, including a weighted last partial week."""
    frequencies = defaultdict(Counter)
    for r in load_rows("cycle_counts.csv"):
        if r["split"] == split:
            frequencies[r["part"], int(r["cohort"])][int(r["weeks"])] += int(r["lots"])
    weeks = sorted({k[1] for k in frequencies})
    if not weeks or weeks != list(range(len(weeks))):
        raise ValueError("Incomplete cohort index")
    counts = np.zeros((N, len(weeks), max(WEEKS) - 12), dtype=int)
    for i, p in enumerate(PRODUCTS):
        for w in weeks:
            for lag, count in frequencies[p.name, w].items():
                counts[i, w, lag - 1] = count
    totals = counts.sum(axis=2)
    if not np.all(totals == totals[0]) or np.min(totals) <= 0:
        raise ValueError("Unmatched cohorts across products")
    return counts


def draw_lags(split, cohort_u, lot_u):
    counts = distributions(split)
    weights = counts[0].sum(1)
    week = np.searchsorted(np.cumsum(weights) / weights.sum(), cohort_u, side="right")
    cdf = counts.cumsum(2) / counts.sum(2, keepdims=True)
    lags = np.empty(lot_u.shape, dtype=int)
    for i in range(N):
        lags[:, i] = 1 + (lot_u[:, i, :, None] >= cdf[i, week, None, :]).sum(2)
    return lags


class Samples:
    """A potential outcome for each (path, part, lot slot) before orders are chosen."""

    def __init__(self, size=PATHS, seed=SEED, kappa=KAPPA):
        rng = np.random.default_rng(seed)
        shape = (size, N, L)
        cohort_u, lot_u = rng.random(size), rng.random(shape)
        self.lags = {split: draw_lags(split, cohort_u, lot_u) for split in ("fit", "check")}
        self.shared_u = rng.random((size, 1, 1))
        self.separate_u = rng.random(shape)
        # Splitting independent gamma masses couples two beta-binomial samples.
        # A / T has mean mu - LOSS. (A + B) / T has mean mu. T = A + B + C.
        mu = np.array([p.yield_pct for p in PRODUCTS])[None, :, None] / 100
        gross = np.array([p.gross for p in PRODUCTS])[None, :, None]
        a = rng.gamma((mu - LOSS) * kappa, size=shape)
        b = rng.gamma(LOSS * kappa, size=shape)
        c = rng.gamma((1 - mu) * kappa, size=shape)
        self.normal = rng.binomial(gross, (a + b) / (a + b + c))
        self.adverse = rng.binomial(self.normal, a / (a + b))

    def outcomes(self, env):
        shock = (self.shared_u if env.shared else self.separate_u) < env.probability
        lag = self.lags[env.split] + (shock & env.shift)
        good = np.where(shock & env.loss, self.adverse, self.normal)
        return lag, good


def tail_mean(values):
    """Empirical CVaR95. Average exactly the worst 5% probability mass, including ties."""
    x = np.sort(np.asarray(values), axis=0)[::-1]
    whole, remainder = divmod(len(x), 20)
    if len(x) == 0:
        raise ValueError("Empty simulation")
    return (x[:whole].sum(axis=0) + (remainder / 20) * x[whole]) / (len(x) / 20)


def replay(plan, lag, good):
    """Use prefixes of the same physical lots for each plan. Keep late WIP in transit."""
    n = len(lag)
    receipts = np.broadcast_to(FIXED, (n, *DUE.shape)).copy()
    for i, p in enumerate(PRODUCTS):
        receipts[:, i, 0] += plan.shift[i] * p.good
        receipts[:, i, WEEKS.index(15)] -= plan.shift[i] * p.good
        receipts[:, i, WEEKS.index(14)] += plan.bank[i] * 1000
    ordered = np.arange(lag.shape[2]) < np.asarray(plan.lots)[None, :, None]
    taken = good * ordered
    for j in range(len(WEEKS)):
        receipts[:, :, j] += np.where(lag == j + 1, taken, 0).sum(2)
    transit = np.where(lag > len(WEEKS), taken, 0).sum(2)
    net = (receipts - DUE).cumsum(2) - OPENING[None, :, None]
    return net, transit


@dataclass
class Outcome:
    plan: Plan
    case: Case
    env: Environment
    net: np.ndarray
    transit: np.ndarray

    def __post_init__(self):
        self.late = np.maximum(-self.net, 0)
        self.by_part = np.stack([self.late[:, i, WEEKS.index(p.gate)]
                                 for i, p in enumerate(PRODUCTS)], axis=1)
        self.short = self.by_part.sum(1)
        self.hit = (self.late[:, GATES] == 0).all(1)
        if not np.array_equal(self.hit, self.short == 0):
            raise ValueError("The three deadline deficits no longer capture all service failures")
        self.penalty = self.late.sum(2) @ np.array([p.late for p in PRODUCTS])
        self.price = self.plan.premium(self.case.limits)
        self.total = self.price + self.penalty

    def summary(self, baseline):
        delta = self.hit.astype(int) - baseline.hit.astype(int)
        se = delta.std(ddof=1) / np.sqrt(len(delta))
        loss = self.total - baseline.total
        return dict(environment=self.env.key, plan=self.case.key, paths=len(self.hit),
                    premium_usd=self.price, successes=int(self.hit.sum()),
                    all_clear_pct=round(100 * self.hit.mean(), 4),
                    mean_short_die=round(self.short.mean(), 2),
                    cvar95_short_die=round(tail_mean(self.short), 2),
                    mean_late_die_weeks=round(self.late.sum((1, 2)).mean(), 2),
                    mean_score_usd=round(self.total.mean(), 2),
                    cvar95_score_usd=round(tail_mean(self.total), 2),
                    mean_end_stock=round(np.maximum(self.net[:, :, -1], 0).sum(1).mean(), 2),
                    mean_transit=round(self.transit.sum(1).mean(), 2),
                    paired_hit_gain_pp=round(100 * delta.mean(), 3),
                    paired_hit_mc95_half_pp=round(196 * se, 3),
                    paired_score_delta_usd=round(loss.mean(), 2),
                    paired_score_mc95_half_usd=round(1.96 * loss.std(ddof=1) / np.sqrt(len(loss)), 2))

    def part_summary(self):
        for i, p in enumerate(PRODUCTS):
            s = self.by_part[:, i]
            yield dict(environment=self.env.key, plan=self.case.key, part=p.name,
                       gate=p.gate, clear_pct=round(100 * (s == 0).mean(), 3),
                       mean_short_die=round(s.mean(), 2), cvar95_short_die=round(tail_mean(s), 2),
                       only_failed_product=int(((s > 0) & (s == self.short)).sum()))

    def profile(self):
        late = self.late.sum(1)
        for j, w in enumerate(WEEKS):
            yield dict(environment=self.env.key, plan=self.case.key, week=w,
                       mean_backlog=round(late[:, j].mean(), 2),
                       p90_backlog=int(np.quantile(late[:, j], .9, method="inverted_cdf")),
                       p95_backlog=int(np.quantile(late[:, j], .95, method="inverted_cdf")))


def service_ceiling(env):
    """Best possible joint success under a necessary P1 arrival condition.

    Even 3 perfect lots + 3k unused qualified bank cannot cover 88k. At least
    4 of the maximum 5 lots have to finish by W20. Ignore every yield loss,
    P4 and P9. Condition on cohort BEFORE mixing the shock and binomial tails.
    """
    p = PRODUCTS[0]
    surplus = p.bank_limit * 1000 + FIXED[0, :4].sum() - DUE[0, :4].sum() - OPENING[0]
    required = sum(q for _, q in p.orders) - int(surplus)
    need = (required + p.gross - 1) // p.gross
    counts = distributions(env.split)[0]
    n = counts.sum(1)
    deadline = p.gate - 12
    on_time = counts[:, :deadline].sum(1) / n
    slipped = counts[:, :deadline - 1].sum(1) / n
    prob = env.probability if env.shift else 0

    def prob_enough(q):
        return sum(comb(p.max_lots, i) * q**i * (1 - q)**(p.max_lots - i)
                   for i in range(need, p.max_lots + 1))

    if env.shared:
        conditional = (1-prob) * prob_enough(on_time) + prob * prob_enough(slipped)
    else:
        conditional = prob_enough((1-prob) * on_time + prob * slipped)
    return float(n @ conditional / n.sum())


def evaluate(case, plan, env, outcomes):
    return Outcome(plan, case, env, *replay(plan, *outcomes))
