"""Weekly order-up-to decisions and cross-shipping on the Intel order panel."""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np


@dataclass
class Cohort:
    skus: list[str]
    sites: list[str]
    active: np.ndarray
    orders: np.ndarray
    observed: np.ndarray
    cutoff: int


def cohort(panel, cutoff=135, weeks=52, impute="zero"):
    """Freeze membership using 8 complete past weeks at 2+ sites per SKU."""
    if impute not in {"zero", "carry"}:
        raise ValueError("Unknown gap assumption")
    eligible = [(s, d) for (s, d), x in panel.items()
                if all(w in x for w in range(cutoff - 7, cutoff + 1))]
    skus = sorted({s for s, _ in eligible if sum(k == s for k, _ in eligible) > 1})
    sites = sorted({d for _, d in panel})
    mask = np.zeros((len(skus), len(sites)), dtype=bool)
    data = np.zeros((cutoff + weeks, *mask.shape), dtype=np.int64)
    observed = np.zeros_like(data, dtype=bool)
    for s, d in eligible:
        if s not in skus:
            continue
        i, j = skus.index(s), sites.index(d)
        mask[i, j] = True
        x = panel[s, d]
        for t in range(len(data)):
            observed[t, i, j] = t + 1 in x
            fallback = data[t - 1, i, j] if t > 0 and impute == "carry" else 0
            data[t, i, j] = x.get(t + 1, fallback)
    return Cohort(skus, sites, mask, data, observed, cutoff)


def target(history, delay_probability, rule):
    """Target at the start of this week. No current or future orders are visible."""
    mean = history[-8:].mean(axis=0)
    fixed_weeks = {"fixed": 4, "fixed475": 4.75, "fixed5": 5}
    if rule in fixed_weeks:
        return np.rint(fixed_weeks[rule] * mean).astype(np.int64)
    if rule != "adaptive":
        raise ValueError("Unknown buy rule")
    # Use contiguous blocks, keeping within-block serial dependence. Share mass
    # equally among blocks of a given length, then mix by assumed supplier risk.
    blocks, weights = [], []
    for width, mass in [(3, 1 - delay_probability), (4, delay_probability)]:
        sums = np.lib.stride_tricks.sliding_window_view(history[-12:], width, axis=0).sum(-1)
        blocks.append(sums)
        weights.extend([mass / len(sums)] * len(sums))
    demand = np.concatenate(blocks)
    order = np.argsort(demand, axis=0)
    cdf = np.cumsum(np.asarray(weights)[order], axis=0)
    position = np.argmax(cdf >= 0.90 - 1e-12, axis=0)
    sorted_demand = np.take_along_axis(demand, order, axis=0)
    return np.take_along_axis(sorted_demand, position[None], axis=0)[0]


def allocate(quantity, capacity):
    """Allocate by largest capacity first. All moves stay within one SKU."""
    rank = np.argsort(-capacity, axis=-1, kind="stable")
    ordered = np.take_along_axis(capacity, rank, axis=-1)
    remaining = quantity[..., None] - (np.cumsum(ordered, axis=-1) - ordered)
    use = np.minimum(ordered, np.maximum(remaining, 0))
    result = np.empty_like(capacity)
    np.put_along_axis(result, rank, use, axis=-1)
    return result


def cross_ship(opening, demand, reserve):
    """After local commitments, donors keep a reserve and supply before cutoff."""
    spare = np.maximum(opening - demand - reserve, 0)
    offer = np.minimum(spare, opening // 10)
    gap = np.maximum(demand - opening, 0)
    moved = np.minimum(offer.sum(-1), gap.sum(-1))
    return allocate(moved, offer), allocate(moved, gap)


def simulate(c, delayed, probability, rule, transfer, trace=False):
    """Paths share supplier delays. Each path conserves physical inventory."""
    start = c.cutoff
    horizon = len(c.orders) - start
    if delayed.ndim != 2 or delayed.shape[1] != horizon:
        raise ValueError("Provide a delay indicator for every path and week")
    if not 0 <= probability <= 1 or c.orders[start:].sum() == 0 or not len(delayed):
        raise ValueError("Need a valid probability, positive evaluation volume and delay paths")
    delayed = np.asarray(delayed, dtype=bool)
    n = len(delayed)
    shape = (n, *c.active.shape)
    # Neutral initial state. One shipment already due next week, then endogenous POs.
    base = c.orders[start-8:start].mean(axis=0)
    hand = np.broadcast_to(np.rint(2 * base).astype(np.int64), shape).copy()
    due = np.zeros((horizon + 3, *shape), dtype=np.int64)
    due[1] = np.rint(base).astype(np.int64)
    initial = (hand + due[1]).sum(-1)
    raised = np.zeros_like(initial)
    shipped = np.zeros_like(initial)
    metrics = np.zeros((horizon, n, 4), dtype=np.int64)
    detail = []
    for w in range(horizon):
        t = start + w
        hist = c.orders[:t]
        demand = c.orders[t]
        reserve = np.rint(hist[-8:].mean(axis=0)).astype(np.int64)
        opening = hand + due[w]
        # POs already confirmed, even if delayed, are part of inventory position.
        inbound = due[w + 1] + due[w + 2]
        buy = np.maximum(target(hist, probability, rule) - opening - inbound, 0)
        late = delayed[:, w, None, None]
        due[w + 2] += buy * ~late
        due[w + 3] += buy * late
        raised += buy.sum(-1)
        local = np.minimum(demand, opening)
        if transfer:
            sent, received = cross_ship(opening, demand, reserve)
        else:
            sent = received = np.zeros_like(opening)
        hand = opening - local - sent
        filled = local + received
        if (hand < 0).any() or (filled > demand).any() or not np.array_equal(sent.sum(-1), received.sum(-1)):
            raise AssertionError("Infeasible cross-shipment")
        shipped += filled.sum(-1)
        for k, x in enumerate((filled, hand, sent, buy)):
            metrics[w, :, k] = x.sum(axis=(1, 2))
        if trace:
            for i, j in zip(*np.where(c.active)):
                detail.append(dict(week=t + 1, sku=c.skus[i], dc=c.sites[j],
                    observed=bool(c.observed[t, i, j]), orders=int(demand[i, j]),
                    opening=int(opening[0, i, j]), on_order=int(inbound[0, i, j]),
                    buy=int(buy[0, i, j]), due_week=t + 3 + int(delayed[0, w]),
                    reserve=int(reserve[i, j]), sent=int(sent[0, i, j]),
                    received=int(received[0, i, j]), unmet=int(demand[i, j] - filled[0, i, j]),
                    closing=int(hand[0, i, j])))
    end_position = hand + due[horizon:].sum(axis=0)
    if not np.array_equal(initial + raised, shipped + end_position.sum(-1)):
        raise AssertionError("Inventory failed to reconcile by SKU and path")
    volume = c.orders[start:].sum()
    return {
        "fill": metrics[:, :, 0].sum(0) / volume,
        "wos": metrics[:, :, 1].sum(0) / volume,
        "transfer": metrics[:, :, 2].sum(0) / volume,
        "end_wos": end_position.sum(axis=(1, 2)) * horizon / volume,
        "short": volume - metrics[:, :, 0].sum(0),
    }, detail
