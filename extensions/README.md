# Inventory studies

[Open the interactive studies](https://josh-vonneumann.github.io/semiconductor-supply-planning/extensions/) · [Return to the two planning cases](../README.md)

The [inventory dashboard](https://josh-vonneumann.github.io/semiconductor-supply-planning/inventory/) compares four replenishment rules. These studies examine three decisions behind a weekly order. Each directory contains the model, tests, assumptions, CSV results and a standalone demo.

| Study | Decision | Main finding |
|---|---|---|
| A · [Statistical forecasting](statistical/README.md) · [Demo](https://josh-vonneumann.github.io/semiconductor-supply-planning/extensions/statistical/) | Should a planner protect the mean or a high percentile of demand? | In weeks 136–187, moving AR(1) from the mean to P90 raises simulated fill from 85.24% to 96.20%. Stock rises from 1.277 to 2.484 weeks. |
| B · [TimesFM](timesfm/README.md) · [Demo](https://josh-vonneumann.github.io/semiconductor-supply-planning/extensions/timesfm/) | Does a pretrained forecast improve short-history accuracy or reduce inventory? | With eight observed weeks, TimesFM and AR(1) have four-week errors of 40.44% and 38.89%. The uncertainty interval on their difference includes zero. |
| C · [New product planning](launch/README.md) · [Demo](https://josh-vonneumann.github.io/semiconductor-supply-planning/extensions/launch/) | Can hierarchical forecasting and cross-generation demand transfer protect a launch? | On generation 4, matching earlier products by age improves early fill at a cost of 4.70 additional weeks of stock. Even with perfect service after the first new receipt, mean fill over the first 13 planning weeks cannot exceed 92.02% under the assumed starting conditions. |

All three studies use the same [historical order panel](https://doi.org/10.1287/msom.2020.0933) from the [INFORMS research archive](https://github.com/INFORMSJoC/2022.0136). The site contains derived results. Stock, supplier delays, cross-shipping and fill are simulated. The two longer-history comparisons freeze eligible SKU–center pairs at a calendar cutoff. The launch study starts each SKU after eight calendar weeks from its first network observation. Different samples answer different questions.

## Run locally

Open `extensions/index.html` from an extracted copy. All three pages read bundled numbers without a server, model download or outbound request. Select **Code and methods** on any page for the corresponding GitHub directory.

To regenerate results, follow the instructions in the relevant study above. A and C use the [root dependencies](../requirements.txt). B uses a separate optional inference environment. Rebuild the displayed data after changing the CSVs. From the repository root run

```sh
python extensions/build.py
python extensions/build.py --check
```

Use `--study statistical`, `--study timesfm` or `--study launch` to rebuild only one page's data. The following checks work offline using the root dependencies and the published summaries.

```sh
python -m unittest discover -s extensions/statistical
python -m unittest discover -s extensions/timesfm
python -m unittest discover -s extensions/launch
```
