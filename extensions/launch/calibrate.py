"""Choose multipliers using only Gen 3 outcomes observed by week 81."""

import csv

from demand import HERE, HORIZON, MODELS, cohort, prepare
from replay import best, grid


def write(name, rows):
    with (HERE / name).open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def fit(panel):
    prepared = prepare(panel, cohort(panel, 3))
    assert max(prepared[0]) + HORIZON <= 81
    rows = grid(prepared, 42)
    write("calibration.csv", rows)
    selected = []
    for name in MODELS:
        row = best(rows, name)
        if row is None:
            raise ValueError(f"No feasible rule for {name} in the candidate set")
        selected.append(dict(recommended=int(row is best(rows)), **row))
    write("frozen.csv", selected)
    return {r["model"]: r["scale"] for r in selected}
