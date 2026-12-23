"""Rebuild summary.md from the unmodified Intel CSV using only Python and SQLite."""

import argparse
import csv
import sqlite3
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(db, path):
    db.execute("""
        CREATE TABLE orders_by_week (
            sku TEXT NOT NULL CHECK (length(trim(sku)) > 0),
            dc TEXT NOT NULL CHECK (length(trim(dc)) > 0),
            week INTEGER NOT NULL CHECK (week BETWEEN 1 AND 187),
            forecast INTEGER NOT NULL CHECK (forecast >= 0),
            orders INTEGER NOT NULL CHECK (orders >= 0),
            PRIMARY KEY (sku, dc, week)
        ) WITHOUT ROWID
    """)
    with path.open(encoding="utf-8-sig", newline="") as source:
        rows = csv.DictReader(source)
        db.executemany("INSERT INTO orders_by_week VALUES (?, ?, ?, ?, ?)", (
            (r["SKU"], r["Distribution Center"], int(r["Week"]),
             int(r["Forecasted Demand"]), int(r["Customer Orders"])) for r in rows
        ))
    db.executescript((HERE / "analysis.sql").read_text(encoding="utf-8"))


def summarize(db):
    n, skus, dcs, weeks, zeros_f, zeros_q = db.execute("""
        SELECT COUNT(*), COUNT(DISTINCT sku), COUNT(DISTINCT dc), COUNT(DISTINCT week),
               SUM(forecast = 0), SUM(orders = 0) FROM orders_by_week
    """).fetchone()
    if (n, skus, dcs, weeks) != (26114, 86, 5, 187):
        raise ValueError("Unexpected Intel data dimensions. Check the CSV version.")

    pairs, affected, missing, bad_spans = db.execute("""
        SELECT COUNT(*), SUM(gaps > 0), SUM(gaps), SUM(gaps <> span_gaps) FROM series
    """).fetchone()
    centers = db.execute("SELECT * FROM by_center ORDER BY dc").fetchall()
    if bad_spans or sum(c[1] for c in centers) != n or sum(c[2] for c in centers) != missing:
        raise ValueError("Observation or gap counts do not reconcile.")

    both, multi, gross, net, inconsistent = db.execute("""
        SELECT SUM(both_signs), COUNT(*), SUM(absolute_local), SUM(absolute_net),
               SUM(absolute_local - absolute_net <> 2 * overlap)
        FROM by_sku_week WHERE centers >= 2
    """).fetchone()
    if inconsistent:
        raise ValueError("Absolute within-week differences do not reconcile.")

    table = "\n".join(
        f"| {dc} | {rows:,} | {gaps:,} | {forecast:,} | {orders:,} | {gap:+.1%} |"
        for dc, rows, gaps, forecast, orders, gap in centers
    )
    return f"""# Intel weekly order audit

The [research CSV](https://github.com/INFORMSJoC/2022.0136/blob/2400e151fbebcfd814ee210a79b4e8b8240768aa/data/MSOM_data/msom.2020.0933.csv) contains {n:,} unique SKU × distribution center × week records covering {skus} SKUs, {dcs} centers and {weeks} weeks.

**Missing weeks.** {affected} of {pairs} SKU–center pairs have internal gaps totaling {missing:,} weeks between first and last records. The file contains {zeros_f:,} explicit zero forecasts and {zeros_q:,} explicit zero orders. The audit leaves missing rows unfilled.

## Recorded forecasts and orders

| Center | Observations | Missing weeks | Forecast units | Order units | Signed gap |
|---|---:|---:|---:|---:|---:|
{table}

Signed gap = (total forecast − total orders) / total orders on observed rows. The CSV gives no forecast issue date or horizon. Verify timing and units before using these differences to judge forecast accuracy.

## What aggregation hides

In **{both:,} of {multi:,} SKU-weeks ({both / multi:.1%})** with two or more reporting centers, orders exceeded forecast at one center and fell below it at another. Summing across centers within each SKU-week before taking absolute differences reduces their total by **{1 - net / gross:.1%}**. This is arithmetic cancellation. Inventory and transport data would be needed to assess transfers.

Run `python audit/run.py PATH_TO_CSV` from the project root to regenerate this report. The script checks key uniqueness, quantity and week ranges, dataset dimensions, gap counts and the reconciliation of local and net differences.
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    with closing(sqlite3.connect(":memory:")) as connection:
        load(connection, args.csv)
        report = summarize(connection)
    (HERE / "summary.md").write_text(report, encoding="utf-8", newline="\n")
    print("Audit checks passed. Wrote audit/summary.md")
