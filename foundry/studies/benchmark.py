"""Reduce an external SMT2020 archive to route loads and binned cycle times.

Run with the local ZIP path and --check to verify the published inputs. No
extraction to disk, simulator installation or execution of third-party code.
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
import hashlib
import io
import math
from pathlib import Path
from statistics import mean, median, pstdev, quantiles
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
SHA256 = "19c07bfb68cbc5838429531f27d51428155bb11baf58dc79f8caf84b09856872"
BASE = "SMT_2020 - Final/AutoSched/dataset 2/LVHM_Model/"
INPUT = "LVHM_Model.asd/"
IDS = (1, 4, 9)
STATIONS = {"litho": ("Litho_FE_92", "per_piece"), "etch": ("DE_FE_51", "per_lot")}
CUTS = {"fit": (date(2019, 1, 1), date(2021, 1, 1)),
        "check": (date(2021, 1, 1), date(2021, 10, 1))}
DAY = 86_400


def table(archive, name):
    with archive.open(BASE + name) as member, io.TextIOWrapper(member, encoding="utf-16") as f:
        yield from csv.DictReader(f, delimiter="\t")


def route_load(archive):
    """Sum nominal processing time over all visits, without setup or rework."""
    tools = {r["STNFAM"]: r for r in table(archive, INPUT + "tool.txt") if r["STNFAM"]}
    regular = {r["PART"]: int(r["PIECES"]) for r in table(archive, INPUT + "order.txt")
               if r["LOT"].startswith("Lot_")}
    for i in IDS:
        wafers = regular[f"part_{i}"]
        route = [r for r in table(archive, INPUT + f"route_{i}.txt") if r["STNFAM"]]
        result = dict(part=f"P{i}", wafers=wafers, steps=len(route))
        for label, (station, unit) in STATIONS.items():
            visits = [r for r in route if r["STNFAM"] == station]
            if not visits or tools[station]["STNCAP"] not in ("", "1"):
                raise ValueError(f"Check station configuration at {station}")
            if any(r["PTPER"] != unit or r["PTUNITS"] != "min" or
                   r["PartInterval"] or r["BatchInterval"] or
                   r["StepPercent"] not in ("", "100") for r in visits):
                raise ValueError(f"Unexpected times, sampling or overlap at {station}")
            minutes = sum(Decimal(r["PTIME"]) for r in visits)
            result[label + "_visits"] = len(visits)
            result[label + "_minutes"] = minutes * (wafers if unit == "per_piece" else 1)
        yield result


def parse_date(raw):
    m, d, y = raw[:10].split("/")
    return date(int(y), int(m), int(d))


def cycle_distribution(archive):
    """Group completed normal-priority lots by release cohort, never by due date."""
    daily = defaultdict(list)
    weeks = defaultdict(Counter)
    seen = set()
    for r in table(archive, "lot.rep"):
        if r["PART"] not in {f"part_{i}" for i in IDS} or not r["LOT"].startswith("Lot_"):
            continue
        start = parse_date(r["STARTDATE"])
        for period, (first, end) in CUTS.items():
            if first <= start < end:
                break
        else:
            continue
        if r["LOT"] in seen or not r["COMPDATE"] or not r["CYCLEMAX"]:
            raise ValueError("Duplicate or right-censored release in the calibration window")
        seen.add(r["LOT"])
        h, m, s = map(int, r["CYCLEMAX"].split(":"))  # hours can exceed 24
        seconds = h * 3600 + m * 60 + s
        if abs((parse_date(r["COMPDATE"]) - start).days - seconds / DAY) > 1.01:
            raise ValueError("Inconsistent elapsed time")
        part = "P" + r["PART"].split("_")[1]
        daily[period, part].append(seconds / DAY)
        cohort = (start - first).days // 7
        weeks[period, part, cohort][math.ceil(seconds / (7 * DAY))] += 1

    stats, bins = [], []
    for (period, part), values in sorted(daily.items()):
        p90 = quantiles(values, n=10, method="inclusive")[8]
        stats.append(dict(split=period, part=part, lots=len(values), mean_days=round(mean(values), 5),
                          sd_days=round(pstdev(values), 5), median_days=round(median(values), 5),
                          p90_days=round(p90, 5)))
    for (period, part, cohort), hist in sorted(weeks.items()):
        for lag, count in sorted(hist.items()):
            bins.append(dict(split=period, part=part, cohort=cohort, weeks=lag, lots=count))
    return stats, bins


def csv_text(rows):
    f = io.StringIO(newline="")
    writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue()


def write_or_verify(outputs, check):
    for name, value in outputs.items():
        path = ROOT / name
        if check:
            if path.read_text(encoding="utf-8") != value:
                raise ValueError(f"Unexpected contents of {name}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value, encoding="utf-8", newline="\n")
        print("Verified" if check else "Wrote", name)


def reduce_archive(path):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != SHA256:
            raise ValueError("Unexpected archive digest. Verify the upstream version.")
        with ZipFile(f) as archive:
            loads = list(route_load(archive))
            stats, bins = cycle_distribution(archive)
    return {"route_load.csv": csv_text(loads), "cycle_stats.csv": csv_text(stats),
            "cycle_counts.csv": csv_text(bins)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    write_or_verify(reduce_archive(args.archive), args.check)
