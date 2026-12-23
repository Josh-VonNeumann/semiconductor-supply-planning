"""Rebuild the short-history benchmark and service-constrained inventory search."""
import argparse
import csv
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from extensions.statistical import forecast as fc
from extensions.timesfm import inference as fm

NAMES = ("TimesFM mean", "TimesFM median")
GRID_MODELS = ("Block P90", "AR(1)", "SARIMA13", "TimesFM mean")
SCALES = range(90, 151)


def save(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{path.name}: {len(rows)} rows", flush=True)


def short_ar(x):
    """Fit the same bounded AR(1) as the rolling model on histories of 4–32 weeks."""
    u, y = x[:, :-1], x[:, 1:]
    uc, yc = u - u.mean(1, keepdims=True), y - y.mean(1, keepdims=True)
    slope = np.clip((yc * uc).sum(1) / np.maximum((uc ** 2).sum(1), 1e-12), -.9, .9)
    intercept = y.mean(1) - slope * u.mean(1)
    prev = x[:, -1]
    preds = []
    for _ in range(4):
        prev = slope * prev + intercept
        preds.append(np.maximum(prev, 0))
    return np.stack(preds, 1)


def short_forecasts(x, outputs):
    t = np.arange(x.shape[1])
    slope = (x @ (t - t.mean())) / ((t - t.mean()) ** 2).sum()
    trend = x.mean(1, keepdims=True) + slope[:, None] * (np.arange(len(t), len(t) + 4) - t.mean())
    return {
        "Last": np.repeat(x[:, -1:], 4, 1),
        "Average": np.repeat(x.mean(1, keepdims=True), 4, 1),
        "Trend": np.maximum(trend, 0),
        "AR(1)": short_ar(x),
        **{name: outputs[:, :, i].astype(float) for i, name in enumerate(NAMES)},
    }


def short_study(panel, cache):
    rows = []
    for kind, n, age, key in fm.short_designs():
        keys, x, y, eligible = fm.short_sample(panel, n, age)
        pred = short_forecasts(x, cache[key])
        total = y.sum(1)
        # Resample entire SKUs so locations for one product stay together.
        skus, group = np.unique([s for s, _ in keys], return_inverse=True)
        indices = np.random.default_rng(fc.SEED).integers(0, len(skus), size=(5000, len(skus)))
        denominator = np.bincount(group, weights=total)[indices].sum(1)
        errors = {name: np.abs(q.sum(1) - total) for name, q in pred.items()}
        for name, q in pred.items():
            abs_err = errors[name]
            delta = abs_err - errors["AR(1)"]
            boot = np.bincount(group, weights=delta)[indices].sum(1) / denominator
            rows.append(dict(
                sample=kind, weeks=n, eligible=eligible, pairs=len(keys), skus=len(skus),
                model=name, volume=int(total.sum()), wape4=abs_err.sum() / total.sum(),
                wape1_by_week=np.abs(q - y).sum() / total.sum(),
                bias4=(q.sum() - total.sum()) / total.sum(), median_ape4=np.median(abs_err / total),
                wins_vs_AR=int((delta < 0).sum()), delta_vs_AR=delta.sum() / total.sum(),
                cluster_p025=np.quantile(boot, .025), cluster_p975=np.quantile(boot, .975),
            ))
    return rows


def schedules(c, outputs):
    """Convert all rolling forecasts into comparable order-up-to targets."""
    cutoff = c.cutoff
    x = c.orders[:, c.active]
    block = np.array([fc.plan.target(c.orders[:t], fc.P, "adaptive")[c.active]
                      for t in range(cutoff, len(x))])
    yield "Block P90", block, ""
    first = cutoff - fc.CALIB - 3
    forecasts = {"AR(1)": fc.forecasts(x, cutoff, False),
                 "SARIMA13": fc.forecasts(x, cutoff, True)}
    for channel, name in enumerate(NAMES):
        forecasts[name] = {first + k: row[:, :, channel].astype(float).T
                           for k, row in enumerate(outputs)}
    for name, pred in forecasts.items():
        yield name, fc.policy_values(x, pred, cutoff)[:, 1], fc.wape4(x, pred, cutoff)


def search(c, delay, model, target, unscaled):
    """Enumerate every allowed multiplier. Scale target positions before netting stock."""
    for pct in SCALES:
        scaled = np.rint(target * (pct / 100)).astype(np.int64)
        stats = unscaled if pct == 100 else fc.replay(c, delay, scaled)
        yield dict(start=c.cutoff + 1, model=model, target_pct=pct, fill=stats["fill"].mean(),
                   hits=int((stats["fill"] >= .95).sum()), paths=len(delay),
                   wos=stats["wos"].mean(), end_wos=stats["end_wos"].mean())


def select(rows, min_hits):
    """Minimize stock subject to the specified service test. None means infeasible."""
    def feasible(row):
        return row["fill"] >= .95 if min_hits is None else row["hits"] >= min_hits

    return min((r for r in rows if feasible(r)),
               key=lambda r: (r["wos"], -r["hits"], -r["fill"]), default=None)


def frozen_policy(grid):
    """Select using weeks 84–135 only, then look up the same rule in weeks 136–187."""
    early = [r for r in grid if r["start"] == fm.CUTOFFS[0] + 1]
    late = {(r["model"], r["target_pct"]): r for r in grid if r["start"] == fm.CUTOFFS[1] + 1}
    rows = []
    for threshold in (None, 180, 194):
        winner = select(early, threshold)
        criterion = "mean_fill_95" if threshold is None else f"hit95_at_least_{threshold}"
        other = late[winner["model"], winner["target_pct"]] if winner else None
        for cutoff, row in zip(fm.CUTOFFS, (winner, other)):
            result = dict(criterion=criterion, start=cutoff + 1, model="infeasible",
                          target_pct="", fill="", hits="", paths=fc.PATHS, wos="", end_wos="")
            if row:
                result.update(row)
            rows.append(result)
    return rows


def rolling_study(panel, cache):
    delay = np.random.default_rng(fc.SEED).random((fc.PATHS, fc.WEEKS)) < fc.P
    rows, matches, grid = [], [], []
    for cutoff in fm.CUTOFFS:
        for gap in fm.GAPS:
            c = fc.plan.cohort(panel, cutoff, fc.WEEKS, gap)
            y = c.orders[cutoff:, c.active]
            base, _ = fc.plan.simulate(c, delay, fc.P, "adaptive", True)
            for name, target, wape in schedules(c, cache[f"inv_{cutoff}_{gap}"]):
                stats = fc.replay(c, delay, target)
                if name == "Block P90":
                    for key, values in base.items():
                        np.testing.assert_array_equal(stats[key], values)
                loss, cover = fc.score_quantile(y, target)
                delta = stats["fill"] - base["fill"]
                rows.append(dict(
                    start=cutoff + 1, end=cutoff + fc.WEEKS, gap=gap, model=name, pairs=y.shape[1],
                    WAPE4=wape, p90_loss=loss, p90_coverage=cover, fill=stats["fill"].mean(),
                    wos=stats["wos"].mean(), hit95=np.mean(stats["fill"] >= .95),
                    end_wos=stats["end_wos"].mean(), cross_ship=stats["transfer"].mean(),
                    net_short=stats["short"].mean(), fill_delta=delta.mean(),
                    paired_p05=np.quantile(delta, .05), paired_p95=np.quantile(delta, .95),
                ))
                if gap == "zero" and name in GRID_MODELS:
                    print(f"Searching W{cutoff + 1}-{cutoff + fc.WEEKS}, {name}", flush=True)
                    grid.extend(search(c, delay, name, target, stats))
                if cutoff == 135 and gap == "zero" and name != "Block P90":
                    # This diagnostic uses the whole evaluation period to match stock.
                    scale, matched = fc.match_retrospectively(c, delay, target, base["wos"].mean())
                    matches.append(dict(model=name, scale=scale, wos=matched["wos"].mean(),
                                        fill=matched["fill"].mean(), hit95=np.mean(matched["fill"] >= .95)))
    return rows, matches, grid


def rebuild(csv_path, cache_path, out):
    panel = fc.read_orders(csv_path)
    with np.load(cache_path, allow_pickle=False) as stored:
        cache = fm.checked_forecasts(stored, fm.input_groups(panel))
    out.mkdir(exist_ok=True, parents=True)
    save(out / "short_history.csv", short_study(panel, cache))
    rows, matches, grid = rolling_study(panel, cache)
    save(out / "inventory.csv", rows)
    save(out / "matched_stock_diagnostic.csv", matches)
    save(out / "grid.csv", grid)
    save(out / "frozen_policy.csv", frozen_policy(grid))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="Unmodified msom.2020.0933.csv")
    parser.add_argument("--cache", type=Path, default=fm.CACHE)
    parser.add_argument("--out", type=Path, default=HERE, help="Directory for the five summary files")
    args = parser.parse_args()
    rebuild(args.csv, args.cache, args.out)
