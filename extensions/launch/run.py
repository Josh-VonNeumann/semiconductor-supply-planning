"""Rebuild launch-study tables from the pinned order CSV or an offline copy."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from demand import read
from pooling_bound import SOURCE
from calibrate import fit
from validate import validate
from equal_stock import match_stock


def rebuild(path):
    panel = read(path)
    scales = fit(panel)
    print("Frozen Gen 3 multipliers (%)", scales, flush=True)
    validate({"zero": panel, "carry": read(path, gap="carry")}, scales)
    match_stock(panel, scales)
    print("Wrote eight CSVs beside the launch study.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, nargs="?", help="optional unmodified research CSV")
    args = parser.parse_args()
    if args.csv:
        rebuild(args.csv)
    else:
        with TemporaryDirectory() as folder:
            path = Path(folder) / "orders.csv"
            with urlopen(SOURCE, timeout=30) as response:
                path.write_bytes(response.read())
            rebuild(path)
