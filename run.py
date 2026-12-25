"""Rebuild the portfolio from a pinned public CSV, or supply its path offline."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.request import urlopen

import numpy as np

from pooling_bound import SOURCE, read_orders, eligible_series, evaluate
from plan import cohort, simulate

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
PATHS = 200
POLICIES = [("fixed", "4 weeks"), ("fixed475", "4.75 weeks"), ("fixed5", "5 weeks"),
            ("adaptive", "P90 blocks")]


def save(name, rows):
    with (OUT / name).open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def experiment(panel):
    # Reuse the same random uniforms across policies and disruption scenarios.
    draws = np.random.default_rng(42).random((PATHS, 52))
    out, examples = [], []
    for cutoff, gap, risks in [(135, "zero", [0, 20, 40]), (135, "carry", [0, 20, 40]),
                              (83, "zero", [20])]:
        c = cohort(panel, cutoff, 52, gap)
        observed = c.observed[cutoff:].sum()
        volume = c.orders[cutoff:].sum()
        for risk in risks:
            p = risk / 100
            for rule, label in POLICIES:
                local = None
                for transfer in [False, True]:
                    case = (cutoff, gap, risk, rule, transfer) == (135, "zero", 20, "adaptive", True)
                    stats, trace = simulate(c, draws < p, p, rule, transfer, trace=case)
                    if not transfer:
                        local = stats["fill"]
                    paired = stats["fill"] - local
                    row = dict(start=cutoff + 1, gap=gap, risk=risk, rule=label, ship=int(transfer),
                               skus=len(c.skus), pairs=int(c.active.sum()), observed=int(observed),
                               volume=int(volume))
                    for key, arr in stats.items():
                        row[key] = round(float(np.mean(arr)), 7)
                    for name, series in [("fill", stats["fill"]), ("lift", paired)]:
                        for q in (5, 95):
                            row[f"{name}{q}"] = round(float(np.percentile(series, q)), 7)
                    row["lift"] = round(float(paired.mean()), 7)
                    row["hit95"] = float(np.mean(stats["fill"] >= 0.95))
                    out.append(row)
                    if case:
                        examples = trace
    return out, examples


def exceptions(trace):
    # Export only derived actions, not the full underlying order panel.
    rows = []
    for week in range(136, 188):
        active = [r for r in trace if r["week"] == week and r["unmet"] + r["received"] > 0]
        for rec in sorted(active, key=lambda r: -(r["unmet"] + r["received"]))[:5]:
            rows.append(dict(week=week, sku=rec["sku"], dc=rec["dc"],
                            local_gap=rec["unmet"] + rec["received"], covered=rec["received"],
                            residual=rec["unmet"], new_po=rec["buy"],
                            prior_inbound=rec["on_order"]))
    return rows


def rebuild(path):
    panel = read_orders(path)
    subprocess.run([sys.executable, str(ROOT / "audit" / "run.py"), str(path)], check=True)
    OUT.mkdir(exist_ok=True)
    rows, trace = experiment(panel)
    actions = exceptions(trace)
    save("policies.csv", rows)
    save("exceptions.csv", actions)
    case = [r for r in trace if r["week"] == 156 and r["sku"] == "SKU-C-4"]
    save("week156.csv", case)
    groups = eligible_series(panel)
    save("pooling_bound.csv", [dict(wos=w, missing=mode, **evaluate(groups, w, missing_as_zero=mode=="zero"))
                              for mode in ("complete", "zero") for w in (1, 1.25, 1.5)])
    template = (ROOT / "dashboard.html.in").read_text(encoding="utf-8")
    data = json.dumps(dict(rows=rows, actions=actions), separators=(",", ":"), allow_nan=False)
    html = template.replace("/*RESULTS*/", data)
    dashboard = ROOT / "inventory" / "index.html"
    dashboard.parent.mkdir(exist_ok=True)
    dashboard.write_text(html, encoding="utf-8", newline="\n")
    print(f"Built {len(rows)} policy comparisons and {len(actions)} weekly exceptions.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, nargs="?", help="optional path to unmodified msom.2020.0933.csv")
    args = parser.parse_args()
    if args.csv:
        rebuild(args.csv)
    else:
        with tempfile.TemporaryDirectory() as folder:
            temp = Path(folder) / "intel.csv"
            with urlopen(SOURCE, timeout=30) as response:
                temp.write_bytes(response.read())
            rebuild(temp)
