"""Compare weekly statistical forecasts and safety buffers in the stock simulator.

Run this file directly to write forecast_comparison.csv. The importable
functions also accept forecasts from other models in the same panel format.
All week indices in this module are zero-based, except in result files.
"""

import argparse
import csv
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import plan
from pooling_bound import read_orders

LAG, WINDOW, CALIB = 13, 32, 12
P, TAU = 0.20, 0.90
PATHS, WEEKS, SEED = 200, 52, 42


def fit_forecast(history, seasonal):
    """Forecast four weeks for each column by bounded conditional least squares."""
    x = np.asarray(history[-WINDOW:], dtype=float)
    if x.ndim != 2 or len(x) != WINDOW or not np.isfinite(x).all():
        raise ValueError(f"Expected at least {WINDOW} finite weeks by series")
    if seasonal:
        # SARIMA(1,0,0)x(1,0,0)[13] with intercept b.
        # y[t] - a*y[t-1] = b + s*(y[t-13] - a*y[t-14]) + innovation[t].
        # Profile the intercept and seasonal coefficient for each candidate a.
        grid = np.linspace(-0.90, 0.90, 37)[:, None, None]
        z = x[None, 1:] - grid * x[None, :-1]
        y, u = z[:, LAG:], z[:, :-LAG]
        ym, um = y.mean(1), u.mean(1)
        yc, uc = y - ym[:, None], u - um[:, None]
        ss = (uc * uc).sum(1)
        slopes = np.clip((yc * uc).sum(1) / np.maximum(ss, 1e-12), -0.90, 0.90)
        losses = ((yc - slopes[:, None] * uc) ** 2).sum(1)
        idx = losses.argmin(0), np.arange(x.shape[1])
        a, s = grid[idx[0], 0, 0], slopes[idx]
        b = ym[idx] - s * um[idx]
    else:
        y, u = x[1:], x[:-1]
        yc, uc = y - y.mean(0), u - u.mean(0)
        a = np.clip((yc * uc).sum(0) / np.maximum((uc * uc).sum(0), 1e-12), -0.90, 0.90)
        b, s = y.mean(0) - a * u.mean(0), 0.0
    pred = []
    for _ in range(4):
        value = b + a * x[-1] + s * (x[-LAG] - a * x[-LAG-1])
        # Recurse on the linear process. Truncate only reported order forecasts.
        x = np.vstack([x, value])
        pred.append(np.maximum(0.0, value))
    return np.array(pred)


def forecasts(x, origin, seasonal):
    """Cache rolling forecasts. Key k predicts rows k:k+4 using rows before k."""
    first = origin - CALIB - 3
    if first < WINDOW:
        raise ValueError("Insufficient pre-period history for residual calibration")
    return {k: fit_forecast(x[:k], seasonal) for k in range(first, len(x))}


def policy_values(x, preds, origin, tau=TAU):
    """Return [week, policy, series] targets for mean and calibrated quantile.

    Use errors of complete cumulative forecasts for both horizons. Forecasts
    from t-15,...,t-4 have four observed outcomes by the start of week t.
    """
    if origin < CALIB + 3 or not 0 < tau < 1:
        raise ValueError("Require enough calibration weeks and an interior quantile")
    out = []
    weights = np.repeat([1 - P, P], CALIB) / CALIB
    for t in range(origin, len(x)):
        sample, point = [], []
        for h in (3, 4):
            base = preds[t][:h].sum(0)
            point.append(base)
            errors = [x[k:k+h].sum(0) - preds[k][:h].sum(0)
                      for k in range(t - 3 - CALIB, t - 3)]
            sample.append(np.maximum(0.0, base + np.array(errors)))
        values = np.concatenate(sample)
        order = values.argsort(0)
        cdf = weights[order].cumsum(0)
        pos = (cdf >= tau - 1e-12).argmax(0)
        sorted_values = np.take_along_axis(values, order, 0)
        quantile = np.take_along_axis(sorted_values, pos[None], 0)[0]
        mean = (1 - P) * point[0] + P * point[1]
        out.append([mean, quantile])
    return np.rint(np.array(out)).astype(np.int64)


def wape4(x, preds, origin):
    """Fractional WAPE of cumulative four-week point forecasts over valid origins."""
    numerator, denominator = 0.0, 0.0
    for t in range(origin, len(x) - 3):
        actual = x[t:t+4].sum(0)
        numerator += np.abs(actual - preds[t][:4].sum(0)).sum()
        denominator += actual.sum()
    if denominator <= 0:
        raise ValueError("Four-week WAPE needs positive realized volume")
    return float(numerator / denominator)


def score_quantile(y, targets):
    """Score target quantiles at all weeks with four periods left in y.

    y contains evaluation weeks only. Use the same origins for both horizons.
    """
    if len(y) < 4 or targets.shape != y.shape:
        raise ValueError("Need aligned evaluation demand and target matrices")
    loss, covered = 0.0, 0.0
    for h, mass in [(3, 1 - P), (4, P)]:
        actual = np.array([y[i:i+h].sum(0) for i in range(len(y) - 3)])
        e = actual - targets[:len(actual)]
        loss += mass * np.maximum(TAU * e, (TAU - 1) * e).mean()
        covered += mass * (e <= 0).mean()
    return loss, covered


def replay(c, delay, schedule):
    """Inject a buy-target schedule while keeping the main simulation intact.

    The temporary module override is scoped to one call. Run serially.
    """
    expected = (len(c.orders) - c.cutoff, int(c.active.sum()))
    if schedule.shape != expected or not np.isfinite(schedule).all() or (schedule < 0).any():
        raise ValueError(f"Expected a non-negative finite target matrix of shape {expected}")

    def target(history, p, rule):
        arr = np.zeros_like(c.orders[0])
        arr[c.active] = schedule[len(history) - c.cutoff]
        return arr

    with patch.object(plan, "target", target):
        return plan.simulate(c, delay, P, "benchmark", True)[0]


def match_retrospectively(c, delay, schedule, stock):
    """Post-hoc sensitivity only. The scale depends on the evaluated outcomes."""
    lo, hi = 0.8, 1.2
    for _ in range(12):
        scale = (lo + hi) / 2
        stats = replay(c, delay, np.rint(schedule * scale).astype(np.int64))
        if stats["wos"].mean() < stock:
            lo = scale
        else:
            hi = scale
    if abs(stats["wos"].mean() - stock) >= 0.001:
        raise ValueError("Could not match the requested stock within 0.001 weeks")
    return scale, stats


def compare(panel, delay, cutoff, gap, match=False):
    """Compare five strategies within one frozen cohort and gap treatment."""
    c = plan.cohort(panel, cutoff, WEEKS, gap)
    mask, t = c.active, c.cutoff
    x = c.orders[:, mask]
    spans = t - c.observed[:t, mask].argmax(0)
    if not spans.size or spans.min() < WINDOW + CALIB + 3:
        raise ValueError("Cohort has too little historical span for the first fit")
    original, _ = plan.simulate(c, delay, P, "adaptive", True)
    block = np.array([plan.target(c.orders[:k], P, "adaptive")[mask]
                      for k in range(t, len(x))])
    schedules = {"Block P90": (block, "")}
    for seasonal, label in [(False, "AR(1)"), (True, "SARIMA13")]:
        pred = forecasts(x, t, seasonal)
        actions = policy_values(x, pred, t)
        error = wape4(x, pred, t)
        schedules[label + " mean"] = (actions[:, 0], error)
        schedules[label + " P90"] = (actions[:, 1], error)
    output = []
    for name, (schedule, error) in schedules.items():
        m = replay(c, delay, schedule)
        if name == "Block P90":
            for metric, values in original.items():
                np.testing.assert_array_equal(m[metric], values)
        loss, cover = score_quantile(x[t:], schedule)
        diff = np.percentile(100 * (m["fill"] - original["fill"]), [5, 95])
        output.append(dict(start=t+1, end=t+WEEKS, pairs=int(mask.sum()), gap=gap, rule=name,
                           fill=m["fill"].mean(), stock_weeks=m["wos"].mean(),
                           hit_95=(m["fill"] >= 0.95).mean(), p90_loss=loss,
                           coverage=cover, paired_p05_pp=diff[0], paired_p95_pp=diff[1],
                           WAPE4=error))
    if match:
        print(f"Weeks {t+1}-{t+WEEKS}, gaps {gap}. Retrospective stock matching only.")
        for label in ("SARIMA13 P90", "AR(1) P90"):
            scale, m = match_retrospectively(c, delay, schedules[label][0], original["wos"].mean())
            print(f"{label:<16} target scale={scale:.5f}  fill={m['fill'].mean():.3%}"
                  f"  WOS={m['wos'].mean():.4f}  hit95={(m['fill'] >= 0.95).mean():.1%}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, nargs="?", help="Path to the unmodified research CSV")
    parser.add_argument("--match-stock", action="store_true",
                        help="Print post-hoc WOS sensitivity for weeks 136 through 187")
    args = parser.parse_args()
    panel = read_orders(args.csv)
    delay = np.random.default_rng(SEED).random((PATHS, WEEKS)) < P
    rows = []
    for cutoff in (135, 83):
        for gap in ("zero", "carry"):
            rows.extend(compare(panel, delay, cutoff, gap, args.match_stock and cutoff == 135))
    with (HERE / "forecast_comparison.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} policy results to forecast_comparison.csv")


if __name__ == "__main__":
    main()
