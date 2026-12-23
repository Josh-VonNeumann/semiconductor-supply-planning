# Semiconductor supply planning

**[Open the inventory demo](https://josh-vonneumann.github.io/semiconductor-supply-planning/) · [Run the foundry scenario](https://josh-vonneumann.github.io/semiconductor-supply-planning/foundry/) · [Read the two-page brief](https://josh-vonneumann.github.io/semiconductor-supply-planning/Semiconductor-Supply-Planning.pdf)**

Two weekly planning decisions in Python, NumPy and SQL. The first uses historical Intel orders with simulated inventory and supplier delays. The second uses a synthetic foundry shortfall to compare purchasing and production options.

**Try this first.** In the [inventory demo](https://josh-vonneumann.github.io/semiconductor-supply-planning/), switch **Service requirement** from a 95% average to 95% in at least nine out of ten runs. The recommended target changes. Then select **Local only** to see what happens when cross-shipping misses the cutoff.

[SQL data audit](audit/summary.md) · [Model assumptions](METHODS.md) · [Simulation code](plan.py) · [Offline brief](Semiconductor-Supply-Planning.pdf)

[![Interactive inventory comparison for 24 SKUs with four replenishment rules and 200 supplier delay paths](inventory-preview.png)](https://josh-vonneumann.github.io/semiconductor-supply-planning/)

## 01 · Inventory and cross-shipping

[Explore three technical studies](https://josh-vonneumann.github.io/semiconductor-supply-planning/extensions/) · [Methods, code and reproducible results](extensions/README.md)

**Decision.** In a simulation with a 20% weekly supplier delay probability and same-week cross-shipping, the adaptive P90 rule uses the least average stock among tested policies that meet **95% mean unit fill**. If the requirement is to achieve 95% fill in at least 90% of the simulated years, choose the **five-week target**. Its extra 0.28 weeks of stock increases the share of qualifying runs from 75% to 96%. Verify lane times, shipment eligibility and premiums before relying on cross-shipping.

| Buy target with cross-shipping | Mean fill | Mean closing stock in weeks | Runs reaching 95% fill | Orders cross-shipped by volume |
|---|---:|---:|---:|---:|
| 4 weeks | 90.92% | 1.70 | 0% | 2.42% |
| 4.75 weeks | 95.11% | 2.47 | 56.5% | 1.91% |
| 5 weeks | 96.01% | 2.74 | 96% | 1.73% |
| P90 of protection demand | 95.44% | 2.45 | 75% | 1.54% |

All rows use the same 52 weeks of historical orders, the same 200 simulated supplier paths and zero orders for absent rows. The reported 0.28-week difference uses unrounded values. Buy targets include inbound orders. Closing stock only counts physical inventory left after serving demand.

**Isolate the effect of cross-shipping.** Under the P90 rule, mean fill changes from 94.06% with local fulfillment to 95.44% with cross-shipping. The mean paired difference is **+1.38 percentage points**. The middle 90% of path differences spans +1.21 to +1.58 points. The five-week local rule also misses 95% on average. A same-week shipping cutoff is a key operational dependency.

**Check the counterexample.** At 40% delay probability, only P90 with cross-shipping clears 95% on average. It does so in just 63% of paths. In the earlier weeks 84–135, with a separately selected cohort and 20% delay probability, the best mean fill is 93.56%. A change in cohort, demand mix or lead times calls for re-evaluation. The model cannot establish a general service guarantee.

**Act on an exception.** In the [week 156 example](results/week156.csv), DELTA has a local shortfall of 47,277 units of SKU-C-4. Check whether GAMMA, ALPHA and BETA can serve 33,494 before cutoff. For the other 13,783, seek an earlier date on existing purchase orders before raising another order. The simulation records those units as unmet. It assigns no benefit to an unconfirmed supplier response.

[Policy results](results/policies.csv) · [Exception log](results/exceptions.csv) · [Simulation](plan.py) · [Single-week bound](pooling_bound.py)

## 02 · Foundry delivery recovery

A separate, **entirely synthetic** case begins with 693,000 good die delivered against a 900,000 commitment. The [supplier brief](https://josh-vonneumann.github.io/semiconductor-supply-planning/foundry/) separates lower starts, delayed lots and yield loss, then tests 3,996 discrete plans against three possible release outcomes. Only 144 plans keep backlog at zero from week 16 through week 21 in every scenario.

Under a two-cent penalty per late die-week, draw 107,000 qualified reserve die and pull four lots forward. The plan clears the backlog by week 15 in all three scenarios. It reduces the modeled worst-case cost by only $400 versus the cheapest feasible plan. Validate the penalty and quotes first. Additional wafer starts arrive too late to meet the deadline.

[Assumptions, sensitivity and accounting](foundry/README.md) · [Solver](foundry/model.py) · [Weekly reconciliation](foundry/weekly.csv)

## Reproduce

For offline viewing, extract the repository and open `index.html` in a browser. To rebuild both analyses, use Python 3.11 or later and NumPy. Tested with Python 3.12 and NumPy 2.4.6. SQLite is part of the Python standard library. Run from this directory.

```sh
python -m pip install -r requirements.txt
python run.py
python foundry/model.py
python -m unittest -v test_plan
python -m unittest discover -s foundry -v
```

The first model fetches a pinned [research CSV](https://raw.githubusercontent.com/INFORMSJoC/2022.0136/2400e151fbebcfd814ee210a79b4e8b8240768aa/data/MSOM_data/msom.2020.0933.csv) into a temporary folder, verifies its SHA-256 digest and regenerates the SQL audit, result tables and dashboard. To use a previously downloaded file, run `python run.py path/to/msom.2020.0933.csv`. The foundry simulation and tests run offline. The PDF is a snapshot of both dashboards in their default states. The narrative examples describe this fixed experiment.

## Data and attribution

The original Intel study by [Manary & Willems (2022)](https://doi.org/10.1287/msom.2020.0933) covers 86 microprocessor SKUs across five distribution centers in one sales geography over 187 weeks. The [INFORMS Journal on Computing archive by Böttcher, Asikis & Fragkos](https://github.com/INFORMSJoC/2022.0136/blob/main/README.md) hosts the 26,114-row research file used here. The source CSV is external. The project includes original code and derived results.

Customer orders are observed. Inventory, supplier delays, shipping permissions and service outcomes are modeled. The foundry exercise has its own assumptions and no dependency on Intel data. This independent analysis makes no claim of internal company access, operational deployment or realized savings.
