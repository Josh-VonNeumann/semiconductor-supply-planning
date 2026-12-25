# Semiconductor supply planning

[**Open the interactive portfolio**](https://josh-vonneumann.github.io/semiconductor-supply-planning/) · [Two-page decision brief](Semiconductor-Supply-Planning.pdf)

Two independent cases examine how to protect customer service with limited stock and capacity. The [overview](https://josh-vonneumann.github.io/semiconductor-supply-planning/) links directly to both cases and all five technical studies.

Use **All pages** to switch between cases and studies. **Copy view** shares the current inputs and results. **Reset** restores the starting assumptions.

| | 01 · Inventory & cross-shipping | 02 · Foundry delivery recovery |
|---|---|---|
| **Decision** | Which stock target sustains 95% unit fill when a supplier slips? | Which lots should move forward after a 207,000-die shortfall? |
| **Demo** | [Compare inventory policies](https://josh-vonneumann.github.io/semiconductor-supply-planning/inventory/) | [Review the supplier plan](https://josh-vonneumann.github.io/semiconductor-supply-planning/foundry/) |
| **Try it** | Switch from mean fill to [95% in nine of ten runs](https://josh-vonneumann.github.io/semiconductor-supply-planning/inventory/?goal=reliable). | Compare [minimum spend](https://josh-vonneumann.github.io/semiconductor-supply-planning/foundry/?choice=Min.+spend) with four pull-ins under the downside release date. |
| **Finding** | With transfers enabled at 20% delay risk, 0.28 extra weeks of stock raises the simulated share of years reaching 95% fill from 75% to 96%. | Paying $3,200 for four early lots cuts modeled worst-case delay charges by $3,600 at two cents per late die-week. |
| **Evidence** | [Case notes](inventory/README.md) · [SQL audit](audit/summary.md) · [Policies](results/policies.csv) | [Case notes](foundry/README.md) · [Weekly flows](foundry/weekly.csv) · [Sensitivity](foundry/sensitivity.csv) |

[![Portfolio preview showing two side-by-side planning decisions and links to their technical studies](portfolio-preview.png)](https://josh-vonneumann.github.io/semiconductor-supply-planning/)

## Technical studies

| [Inventory studies](https://josh-vonneumann.github.io/semiconductor-supply-planning/extensions/) | [Foundry studies](https://josh-vonneumann.github.io/semiconductor-supply-planning/foundry/studies/) |
|---|---|
| [Statistical forecasting](https://josh-vonneumann.github.io/semiconductor-supply-planning/extensions/statistical/) compares AR(1), seasonal ARIMA and percentile targets. | [Shared capacity](https://josh-vonneumann.github.io/semiconductor-supply-planning/foundry/studies/allocation/) uses mixed-integer programming to allocate starts, early completions, reserve die and overtime across three products. |
| [TimesFM](https://josh-vonneumann.github.io/semiconductor-supply-planning/extensions/timesfm/) tests a pretrained model with short histories. | [Yield and cycle risk](https://josh-vonneumann.github.io/semiconductor-supply-planning/foundry/studies/risk/) replays fixed orders with a cohort bootstrap, beta-binomial yield and common disruptions. |
| [New product planning](https://josh-vonneumann.github.io/semiconductor-supply-planning/extensions/launch/) tests warehouse pooling and transfer across product generations. | Compare [5%](https://josh-vonneumann.github.io/semiconductor-supply-planning/foundry/studies/risk/?plan=light) and [6% cover](https://josh-vonneumann.github.io/semiconductor-supply-planning/foundry/studies/risk/?plan=step). A fifth P1 lot lifts joint deadline clearance from 65.20% to 81.15% in the 10% shared shock [simulation](foundry/studies/risk/grid.csv). |

## Reproduce

For offline viewing, extract the repository and open `index.html`. The dashboards use bundled data. There is no live supplier connection or inference service.

Run the following from the repository root with Python 3.12. The core inventory model uses NumPy and SQLite. The original foundry model uses the standard library. The two expanded foundry studies also use SciPy with HiGHS.

```sh
python -m pip install -r requirements.txt -r foundry/studies/requirements.txt
python run.py
python foundry/model.py
python foundry/studies/build.py
python foundry/studies/build.py --check
python site/layout.py --check
python -m unittest -v test_plan test_site
python -m unittest discover -s foundry -v
python -m unittest discover -s foundry/studies -v
```

[run.py](run.py) verifies a pinned [research CSV](https://raw.githubusercontent.com/INFORMSJoC/2022.0136/2400e151fbebcfd814ee210a79b4e8b8240768aa/data/MSOM_data/msom.2020.0933.csv) by SHA-256 and generates the SQL audit, result tables and `inventory/index.html`. For a local copy use `python run.py path/to/msom.2020.0933.csv`. The portfolio homepage stays unchanged. Both foundry builds run offline from the supplied assumptions and aggregates.

[Inventory methods](METHODS.md) · [Forecast and launch study environments](extensions/README.md) · [Foundry study inputs and verification](foundry/studies/README.md) · [Website layout and fonts](site/README.md)

## Data and attribution

**Distribution.** The [Manary and Willems study](https://doi.org/10.1287/msom.2020.0933) covers historical Intel orders for 86 microprocessor SKUs across five distribution centers over 187 weeks. The [INFORMS Journal on Computing archive by Böttcher, Asikis and Fragkos](https://github.com/INFORMSJoC/2022.0136/blob/main/README.md) hosts the 26,114-row file. Stock, delays, shipping permissions and outcomes are modeled.

**Manufacturing.** The single-part brief is synthetic. The three-product studies use route times and simulated lot completions from the [SMT2020 testbed by Kopp et al.](https://doi.org/10.1109/TSM.2020.3001933), available via [FernUniversität in Hagen](https://p2schedgen.fernuni-hagen.de/downloads/simulation). The orders, yield assumptions, prices, capacity limits and added disruptions are illustrative.

Raw datasets remain external. These cases make no claim of internal company access, operational deployment or realized savings.
