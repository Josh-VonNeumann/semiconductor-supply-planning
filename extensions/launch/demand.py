"""Eight weeks of SKU history, followed by weekly demand scenarios by center."""

import csv
from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from pooling_bound import read_orders

MODELS = ("Local", "Network", "Transfer")
HORIZON = 52
P_LATE = .20
HISTORY = 8
TAU = .90
WEEKS = 187


@dataclass
class Panel:
    sites: list
    keys: list
    family: dict
    gen: dict
    first: dict
    seen: dict
    orders: dict


def read(path, gap="zero"):
    """Load the fingerprint-checked order file and preserve its reporting mask."""
    if gap not in ("zero", "carry"):
        raise ValueError(gap)
    raw = read_orders(path)
    with Path(path).open(encoding="utf-8-sig") as stream:
        meta = {(r["SKU"], r["Product Offering"], int(r["Generation"]))
                for r in csv.DictReader(stream)}
    family = {k: a for k, a, _ in meta}
    gen = {k: g for k, _, g in meta}
    if len(meta) != len(family):
        raise ValueError("Inconsistent SKU metadata")
    keys, sites = sorted(family), sorted({d for _, d in raw})
    first, seen, orders = {}, {}, {}
    for k in keys:
        x = np.zeros((WEEKS, len(sites)), dtype=np.int64)
        valid = np.zeros_like(x, dtype=bool)
        for j, dc in enumerate(sites):
            for t, y in raw.get((k, dc), {}).items():
                x[t - 1, j], valid[t - 1, j] = y, True
        first[k] = int(np.flatnonzero(valid.any(axis=1))[0])
        if gap == "carry":
            for t in range(1, len(x)):
                x[t] = np.where(valid[t], x[t], x[t - 1])
        seen[k], orders[k] = valid, x
    return Panel(sites, keys, family, gen, first, seen, orders)


def cohort(panel, generation, weeks=HORIZON):
    """Screen on calendar availability and reporting in the first eight weeks."""
    end = {3: 81, 4: WEEKS, 5: WEEKS}[generation]
    return [s for s in panel.keys if panel.gen[s] == generation
            and 0 < panel.first[s] <= end - HISTORY - weeks
            and panel.seen[s][panel.first[s]:panel.first[s] + HISTORY].any(0).sum() >= 2]


def donor_id(panel, s, t):
    """Most recent older generation in the same product offering, visible before t."""
    candidates = [k for k in panel.keys if panel.first[k] < t
                  and panel.family[k] == panel.family[s] and panel.gen[k] < panel.gen[s]]
    return max(candidates, key=panel.gen.get, default=None)


def learn_ratios(y, age=None):
    """Require both horizon outcomes to have matured for every donor origin."""
    k = np.arange(HISTORY, len(y) - 3)
    if age is not None:
        k = k[np.argsort(abs(k - age), kind="stable")[:12]]
    else:
        k = k[-12:]
    cumulative = np.r_[0, np.cumsum(y, dtype=np.float64)]
    base = (cumulative[k] - cumulative[k - HISTORY]) / HISTORY
    k, base = k[base > 0], base[base > 0]
    if len(k) < 4:
        return None
    return {h: (cumulative[k + h] - cumulative[k]) / (h * base) for h in (3, 4)}


def distribution(x, ratios=None):
    """Build joint center-level scenarios and assign probability by horizon."""
    assert x.shape[0] == HISTORY and x.ndim == 2 and np.min(x) >= 0
    share = x.sum(0) / max(float(x.sum()), 1.)
    level = x.sum() / HISTORY
    values = {m: [] for m in MODELS}
    weights = {m: [] for m in MODELS}
    spans = {m: [] for m in MODELS}

    def add(model, blocks, mass, horizon):
        values[model].append(blocks)
        weights[model].extend([mass / len(blocks)] * len(blocks))
        spans[model].extend([horizon] * len(blocks))

    partial = np.vstack([np.zeros(x.shape[1]), x.cumsum(0)])
    for h, mass in ((3, 1 - P_LATE), (4, P_LATE)):
        local = partial[h:] - partial[:-h]
        top = local.sum(1, keepdims=True) * share
        add("Local", local, mass, h)
        add("Network", top, mass, h)
        weight = .5 if ratios is not None else 0.
        add("Transfer", top, mass * (1 - weight), h)
        if weight:
            imported = (h * level * ratios[h][:, None]) * share
            add("Transfer", imported, mass * weight, h)
    return {m: (np.vstack(values[m]), np.array(weights[m]), np.array(spans[m]))
            for m in MODELS}


def summarize(scenarios):
    """Mean and weighted marginal P90 over both horizons, then four-week mean."""
    v, w, h = scenarios
    order = v.argsort(axis=0, kind="stable")
    rank = (w[order].cumsum(0) >= TAU - 1e-12).argmax(0)
    sorted_values = np.take_along_axis(v, order, 0)
    q = np.take_along_axis(sorted_values, rank[None], 0)[0]
    return w @ v, q, w[h == 4] @ v[h == 4] / P_LATE


def forecast(panel, key, t, align=False):
    """Here t is the zero-based index of the week about to start."""
    source = donor_id(panel, key, t)
    ratios = None
    if source is not None and t - panel.first[key] < 22:
        # A first appearance in week 1 is left-censored, so age is unknown.
        age = t - panel.first[key] if align and panel.first[source] > 0 else None
        ratios = learn_ratios(panel.orders[source][panel.first[source]:t].sum(1), age)
    x = panel.orders[key][t - HISTORY:t]
    return distribution(x, ratios), source if ratios is not None else None


def prepare(panel, keys, align=False, weeks=HORIZON):
    starts = np.array([panel.first[s] + HISTORY for s in keys])
    orders = np.stack([panel.orders[s][t - HISTORY:t + weeks] for s, t in zip(keys, starts)], 1)
    estimates = np.zeros((len(MODELS), 3, weeks, len(keys), len(panel.sites)))
    sources = []
    for i, (s, start) in enumerate(zip(keys, starts)):
        for j in range(weeks):
            dist, donor = forecast(panel, s, start + j, align)
            if j == 0:
                sources.append(donor)
            for m, name in enumerate(MODELS):
                estimates[m, :, j, i] = summarize(dist[name])
    return starts, orders, estimates, sources
