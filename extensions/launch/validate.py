"""Evaluate frozen rules with independent supply paths and rolling forecasts."""

import numpy as np

from calibrate import write
from demand import HISTORY, MODELS, P_LATE, TAU, cohort, forecast, prepare
from replay import plan, shocks, simulate


def scores(est, actual):
    """Score the first forecast and the first ten origins within 13 weeks."""
    _, q, f4 = est
    rows = {}
    for count in [1, 10]:
        y4 = np.array([actual[j:j + 4].sum(0) for j in range(count)])
        loss, cover = 0., 0.
        for h, mass in [(3, 1 - P_LATE), (4, P_LATE)]:
            y = np.array([actual[j:j + h].sum(0) for j in range(count)])
            e = y - q[:count]
            loss += mass * np.maximum(TAU * e, (TAU - 1) * e).mean()
            cover += mass * (e <= 0).mean()
        rows.update({f"wape_{count}": np.abs(f4[:count] - y4).sum() / y4.sum(),
                     f"bias_{count}": (f4[:count] - y4).sum() / y4.sum(),
                     f"pinball_{count}": loss, f"coverage_{count}": cover})
    return rows


def ceiling(orders, starts, paths):
    """Assume perfect service from the first possible replenishment onward."""
    avg = orders[:HISTORY].mean(0)
    hand = np.rint(2 * avg).astype(np.int64)
    lost = []
    for j, y in enumerate(orders[HISTORY:HISTORY + 3]):
        opening = hand + (np.rint(avg).astype(np.int64) if j == 1 else 0)
        reserve = np.rint(orders[j:j + HISTORY].mean(0)).astype(np.int64)
        sent, received = plan.cross_ship(opening, y, reserve)
        local = np.minimum(opening, y)
        lost.append((y - local - received).sum(1))
        hand = opening - local - sent
    # If the first PO is late, the second PO cannot arrive before week 4 either.
    unavoidable = (lost[0] + lost[1] + paths[:, starts] * lost[2]).sum(1)
    total = orders[HISTORY:HISTORY + 13].sum()
    cap = 1 - unavoidable / total
    return dict(volume13=total, missed_before_receipts=unavoidable.mean(), fill13_max=cap.mean(),
                hits13_max=int((cap >= .95).sum()), fill13_best_path=cap.max())


def examples(panel, keys, starts, model, stats, scale, trace, decisions, scenarios):
    """Export opening decisions and one worked forecast, excluding source orders."""
    mu, q, _ = stats
    a = trace[0]
    for i, sku in enumerate(keys):
        donor = None
        if model in ("Transfer", "AgeMatch"):
            _, donor = forecast(panel, sku, starts[i], align=model == "AgeMatch")
        for j, dc in enumerate(panel.sites):
            decisions.append(dict(
                sku=sku, dc=dc, model=model, week=starts[i] + 1, donor=donor or "",
                expected=mu[0, i, j], p90=q[0, i, j], ss90=q[0, i, j] - mu[0, i, j],
                scale=scale, policy_buffer=a["target"][i, j] - mu[0, i, j],
                **{f: int(a[f][i, j]) for f in ("target", "opening", "pipeline", "ordered",
                                                 "sent", "received", "lost")},
                delayed=int(a["late"][i])))
    sku = "SKU-C-4"
    t = starts[keys.index(sku)]
    dist, source = forecast(panel, sku, t, align=model == "AgeMatch")
    values, probs, horizons = dist[model if model != "AgeMatch" else "Transfer"]
    for h in (3, 4):
        for j, (v, p) in enumerate(zip(values[horizons == h], probs[horizons == h])):
            scenarios.append(dict(sku=sku, model=model, week=t + 1, horizon=h,
                                  source=source if j >= HISTORY + 1 - h else sku,
                                  weight=p, total=v.sum(), **dict(zip(panel.sites, v))))


def evaluate_generation(panel, gen, weeks, gap, scales, records, audit, decisions, scenarios):
    keys = cohort(panel, gen, weeks)
    starts, orders, estimates, donors = prepare(panel, keys, weeks=weeks)
    assert min(starts) >= (81 if gen == 4 else 143)
    aligned = prepare(panel, keys, align=True, weeks=weeks)[2][2]
    paths = shocks(39 + gen)
    bound = ceiling(orders, starts, paths)
    y = orders[HISTORY:]
    if gap == "zero":
        for i, (s, t) in enumerate(zip(keys, starts)):
            prev = panel.seen[s][t - HISTORY:t]
            obs = panel.seen[s][t:t + weeks]
            audit.append(dict(sku=s, donor=donors[i] or "none", first_week=t - HISTORY + 1,
                              decision_week=t + 1, last_week=t + weeks, n_dc=prev.any(0).sum(),
                              observed_history=prev.sum(), history_cells=prev.size,
                              observed_evaluation=obs.sum(), evaluation_cells=obs.size,
                              later_sites_orders=y[:, i, ~prev.any(0)].sum(), orders=y[:, i].sum()))
    # Two controls reuse the Transfer scale. Neither goes through a new grid search.
    variants = [(MODELS[0], estimates[0]), (MODELS[1], estimates[1]),
                ("NetworkSameScale", estimates[1]), (MODELS[2], estimates[2]),
                ("AgeMatch", aligned)]
    for model, stats in variants:
        scale = scales.get(model, scales["Transfer"])
        mu, q, _ = stats
        target = np.rint(q * (scale / 100)).astype(np.int64)
        traced = gen == 4 and gap == "zero" and model != "NetworkSameScale"
        trace = [] if traced else None
        out = simulate(orders, starts, target, paths, trace)
        assert out["fill13"] <= bound["fill13_max"] + 1e-12
        records.append(dict(gen=gen, skus=len(keys), donors=sum(x is not None for x in donors),
                            gap=gap, weeks=weeks, model=model, scale=scale, **out, **scores(stats, y),
                            first_mean=mu[0].sum(), first_ss90=(q[0] - mu[0]).sum(),
                            first_policy_buffer=(target[0] - mu[0]).sum()))
        if traced:
            examples(panel, keys, starts, model, stats, scale, trace, decisions, scenarios)
    return dict(gen=gen, gap=gap, **bound)


def validate(panels, scales):
    records, audit, decisions, scenarios, bounds = [], [], [], [], []
    for gap, panel in panels.items():
        for gen, weeks in [(4, 52), (5, 13)]:
            bounds.append(evaluate_generation(panel, gen, weeks, gap, scales, records,
                                              audit, decisions, scenarios))
    write("service_bound.csv", bounds)
    write("outcomes.csv", records)
    write("cohorts.csv", audit)
    write("decisions.csv", decisions)
    write("scenarios.csv", scenarios)
