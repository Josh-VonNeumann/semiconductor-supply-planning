"""One-week inventory pooling diagnostic on Intel orders. Python 3.10+, no packages."""

import csv
import hashlib
import io
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.request import urlopen

SOURCE = (
    "https://raw.githubusercontent.com/INFORMSJoC/2022.0136/"
    "2400e151fbebcfd814ee210a79b4e8b8240768aa/data/MSOM_data/msom.2020.0933.csv"
)
DIGEST = "bcead4191e43b4fd6fe401705e8a73db3f4336123e442eda7975327d77372a7b"


def read_orders(path=None):
    if path:
        raw = Path(path).read_bytes()
    else:
        with urlopen(SOURCE, timeout=30) as response:
            raw = response.read()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unexpected file contents. Use the unmodified CSV at SOURCE.")
    panel = defaultdict(dict)
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        key = row["SKU"], row["Distribution Center"]
        week, qty = int(row["Week"]), int(row["Customer Orders"])
        if week in panel[key] or not 1 <= week <= 187 or qty < 0:
            raise ValueError(f"Check the entry for {key} in week {week}")
        panel[key][week] = qty
    return panel


def eligible_series(panel, start=136, stop=187):
    """Select locations from past orders alone. Keep missing outcomes explicit."""
    groups = defaultdict(dict)
    for (sku, dc), series in panel.items():
        for t in range(start, stop + 1):
            history = [series.get(w) for w in range(t - 4, t)]
            if None not in history:
                groups[t, sku][dc] = (sum(history) / 4, series.get(t))
    return {k: g for k, g in groups.items() if len(g) >= 2}


def evaluate(groups, wos=1.25, *, missing_as_zero=False):
    """Each SKU-week resets stock. Transfers occur after weekly orders are known."""
    totals = Counter()
    for group in groups.values():
        if not missing_as_zero and any(q is None for _, q in group.values()):
            totals["unscored"] += 1
            continue
        short = spare = capped = 0
        for mean, qty in group.values():
            opening = round(mean * wos)
            orders = 0 if qty is None else qty
            surplus = max(opening - orders, 0)
            short += max(orders - opening, 0)
            spare += surplus
            capped += min(surplus, opening // 10)
            totals["orders"] += orders
            totals["opening"] += opening
        totals["scored"] += 1
        totals["short"] += short
        totals["limited"] += min(short, capped)
        totals["ceiling"] += min(short, spare)
        totals["mixed"] += int(short > 0 and spare > 0)
    return totals


def report(panel):
    gaps = [max(s) - min(s) + 1 - len(s) for s in panel.values()]
    print(f"{sum(map(len, panel.values())):,} records | {len(panel)} SKU/DC pairs | "
          f"{sum(gaps):,} internal gaps across {sum(g > 0 for g in gaps)} pairs")
    print("Weekly order coverage under hypothetical opening stock and same-week transfers")
    print("Weeks    WOS   Scored   Mixed      Local     10% cap     Pooled    Shortfall offset")
    for start, stop in [(5, 135), (136, 187)]:
        groups = eligible_series(panel, start, stop)
        for wos in (1.0, 1.25, 1.5):
            c = evaluate(groups, wos)
            local = c["orders"] - c["short"]
            coverage = [(local + extra) / c["orders"] for extra in (0, c["limited"], c["ceiling"])]
            print(f"{start:3}-{stop} {wos:5.2f} {c['scored']:8} {c['mixed']:7}"
                  + "".join(f"{x:11.2%}" for x in coverage)
                  + f"{c['ceiling'] / c['short']:18.2%}")
    print("Final 52 weeks, 1.25 WOS. Quantities across independent weekly scenarios")
    print("Complete outcomes:", dict(evaluate(groups)))
    print("Sensitivity only, missing outcomes set to zero:", dict(evaluate(groups, missing_as_zero=True)))
    print("Week 156, SKU-C-4. Positive balance indicates transferable stock in this scenario.")
    print("DC         Opening     Orders    Balance")
    for dc, (mean, qty) in sorted(groups[156, "SKU-C-4"].items()):
        opening = round(1.25 * mean)
        print(f"{dc:8} {opening:9,} {qty:10,} {opening - qty:+10,}")


if __name__ == "__main__":
    report(read_orders(sys.argv[1] if len(sys.argv) > 1 else None))
