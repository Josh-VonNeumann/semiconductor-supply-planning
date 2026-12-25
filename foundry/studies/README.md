# Foundry planning under shared capacity and uncertain output

[Open both studies](https://josh-vonneumann.github.io/semiconductor-supply-planning/foundry/studies/) · [A · Allocate capacity](https://josh-vonneumann.github.io/semiconductor-supply-planning/foundry/studies/allocation/) · [B · Test delivery risk](https://josh-vonneumann.github.io/semiconductor-supply-planning/foundry/studies/risk/) · [Original supplier review](../README.md)

**What to take to the supplier meeting.** Five early finishes can reduce the backlog before W15. They cannot add supply for later orders. With the stated delay prices, give P4 three early lots and P1 two. Check whether a fifth P1 start can finish by W20 before accepting a high service commitment.

| Decision at W12 close | What changes | What stays fixed |
|---|---|---|
| [A · Allocate shared resources](allocation/README.md) | Integer starts, reserve releases, early completions and overtime | Nominal yields, mean cycle weeks, deadlines and charges |
| [B · Test the same releases](risk/README.md) | Realized yield and cycle time of newly started lots | The entire selected order, including the timing of previously confirmed receipts |

At a 10% chance of a common disruption, the 6% stock floor buys a fifth P1 lot and raises simulated joint clearance from **65.20% to 81.15%** versus 5% cover. Raising cover to 10% costs another $1,375 and reduces the average deficit in the worst 500 of 10,000 cases by 6,934 die. Only two additional paths clear all deadlines. The trade-off depends on whether the priority is cash, frequency of a miss or severity of a miss.

The numerical scenario expands the [single-product decision](../README.md). It inherits the 207,000 P1 gap and fixes the five held lots at the original downside receipt of 100,000 die in W15. New call-offs, different cycle assumptions and two competing products change the problem. The original three-scenario guarantee and total cost do not carry over.

## Which data are public?

| Input | Source and scope |
|---|---|
| Route loads and 25-wafer lot size | Derived from the low-volume, high-mix (LVHM) model in [SMT2020 from FernUniversität in Hagen](https://p2schedgen.fernuni-hagen.de/downloads/simulation). Two station families and three products were chosen to illustrate different demands on shared tools. |
| Completion times | Derived from the *simulated* start and completion report in the same benchmark. These are full-cycle durations for new production, unrelated to a hold-release forecast. |
| Orders, hold release, prices, available hours, overtime, priority slots, individual product caps, gross die, yield and shocks | Illustrative assumptions specified in [A](allocation/README.md) and [B](risk/README.md). No company records, measured customer service or realized savings. |

Kopp, Hassoun, Kalir and Mönch, [SMT2020—A Semiconductor Manufacturing Testbed](https://doi.org/10.1109/TSM.2020.3001933), *IEEE Transactions on Semiconductor Manufacturing* 33(4), 522–531 (2020). The authors describe a testbed open to public use. This repository links to the provider and includes original analysis and aggregated statistics. It does not assign an open-data license to the archive or redistribute the source files.

Other public sources considered include the [MIMAC models](https://p2schedgen.fernuni-hagen.de/downloads/simulation) and [UCI SECOM](https://archive.ics.uci.edu/dataset/179/secom). SMT2020 contains both the chosen route definitions and a matching lot report. SECOM is available under CC BY 4.0, but its pass/fail examples cannot supply a good-die fraction per 25-wafer lot for these routes. Treating those labels as chip yield would silently change the unit of analysis.

### From the archive to the two models

Use the [provider’s ZIP](https://p2schedgen.fernuni-hagen.de/fileadmin/ess/uploads_p2schedgen/SMT2020/SMT2020.zip) externally. [benchmark.py](benchmark.py) verifies SHA-256 `19c07bfb68cbc5838429531f27d51428155bb11baf58dc79f8caf84b09856872` and reads UTF-16 tab-separated files inside `SMT_2020 - Final/AutoSched/dataset 2/LVHM_Model/`. It neither extracts the simulator nor runs any third-party files.

1. Read `LVHM_Model.asd/order.txt`, `tool.txt` and `route_{1,4,9}.txt`. For each station family sum nominal PTIME across visits, checking units and the absence of overlapping or sampled processing on those visits. Multiply per-piece times by PIECES only. The resulting [per-lot loads](route_load.csv) cover each complete route once.
2. Select ordinary `Lot_` releases for those parts from `lot.rep`. Exclude initial WIP, priority lots and the 2018 warm-up. Use release dates to choose the windows. Retain a three-month margin before the end of the simulation to avoid censoring slow lots. Reject duplicated or unfinished releases inside either window. Cross-check CYCLEMAX against STARTDATE and COMPDATE. DUEDATE never enters a cycle estimate.
3. Use the benchmark's 2019–2020 starts to plan and January–September 2021 starts for a later-period check. The [cycle summaries](cycle_stats.csv) contain 12,219 fit and 4,563 check observations across products. The [binned counts](cycle_counts.csv) retain product, seven-day release cohort within each split, elapsed weeks rounded up, and frequency. Cohorts begin at the split boundary. The final fit cohort is shorter.
4. Preserve these aggregates for offline use. Full route loads are a rough capacity proxy. Replaying cycle times assumes the marginal order mix does not itself alter congestion. A larger intervention would require a fresh simulation of resource contention.

| Route | Nominal lithography h/lot | Dry etch h/lot | Mean days | P90 days | Later P90 days |
|---|---:|---:|---:|---:|---:|
| P1 | 12.245 | 5.408 | 47.73 | 55.68 | 55.80 |
| P4 | 10.023 | 1.208 | 30.09 | 35.32 | 35.48 |
| P9 | 5.960 | 9.778 | 38.47 | 44.87 | 44.69 |

## Reproduce

From the repository root, open `foundry/studies/index.html` offline or run the following with Python 3.12. The checked-in aggregates are sufficient. The core foundry brief still uses only the standard library.

```sh
python -m pip install -r foundry/studies/requirements.txt
python foundry/studies/build.py
python foundry/studies/build.py --check
python -m unittest discover -s foundry/studies -v
```

To verify the input aggregates against the original archive, run this optional step. Keep the downloaded archive outside the repository.

```sh
python foundry/studies/benchmark.py /path/to/SMT2020.zip --check
```

[build.py](build.py) solves the named plans, cross-checks their costs with [integer enumeration](verify.py), generates CSVs and bundles the same values into offline JavaScript. The site compares precomputed results. Changing scenario assumptions also requires reviewing explanatory text and known-result tests.
