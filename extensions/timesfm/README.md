# Does a pretrained forecast reduce the stock needed for service?

This experiment asks two separate questions. Can TimesFM forecast four weeks of orders from a short history? Does a replenishment policy based on its forecasts hold less inventory at a specified service level?

**Short histories.** With eight observed weeks, four-week WAPE was 40.44% for TimesFM mean and 38.89% for AR(1). The paired difference was +1.55 percentage points, with a 95% SKU-cluster bootstrap interval of −3.26 to +6.46 points. The results do not establish a consistent advantage.

**Inventory.** Requiring at least 180 of 200 supplier-delay paths to reach 95% unit fill, the lowest-stock feasible policy in weeks 84–135 used TimesFM mean at 125% of the calibrated target. It held 5.800 weeks of stock with 182 successful paths. Applying that same policy in weeks 136–187 produced 4.065 weeks and 200 successes. Searching again with knowledge of the later outcomes favored AR(1) at 99%, with 2.433 weeks and 187 successes. That last comparison uses hindsight.

## Reproduce the results

The [five CSV summaries](#outputs) can be read directly. The main repository run and the offline tests require only the root dependencies. The optional inference step uses a local checkpoint and a separate Python 3.12 environment. Neither script downloads data or weights.

From the repository root, create and activate a virtual environment with `python -m venv .venv` and the activation command for your shell. On Windows use `.venv\Scripts\Activate.ps1` in PowerShell. On Linux or macOS use `source .venv/bin/activate`.

Download these two files into the ignored `data/` directory at the repository root, keeping their filenames.

- [msom.2020.0933.csv](https://raw.githubusercontent.com/INFORMSJoC/2022.0136/2400e151fbebcfd814ee210a79b4e8b8240768aa/data/MSOM_data/msom.2020.0933.csv) from the [INFORMS replication archive](https://github.com/INFORMSJoC/2022.0136/blob/main/README.md). [Manary and Willems](https://doi.org/10.1287/msom.2020.0933) report masked Intel microprocessor orders across five distribution centers. The [shared loader](../../pooling_bound.py) verifies the CSV digest. Use the original bytes.
- [model.safetensors](https://huggingface.co/google/timesfm-2.5-200m-pytorch/resolve/1d952420fba87f3c6dee4f240de0f1a0fbc790e3/model.safetensors) from [Google TimesFM 2.5 200M](https://huggingface.co/google/timesfm-2.5-200m-pytorch), approximately 925 MB. Inference checks SHA-256 `2f776efe6245e42b24bc4153ffdf61810140210e4bd3b01fb21f7aa779ab6ce8` before loading the weights.

The published results used PyTorch 2.9.1 CPU, TimesFM 2.0.2 and NumPy 2.4.6. On Windows or Linux, the first command selects the CPU wheel. On macOS skip that command and use the requirements file directly.

```sh
python -m pip install torch==2.9.1 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r extensions/timesfm/requirements.txt
python extensions/timesfm/inference.py data/msom.2020.0933.csv data/model.safetensors
python extensions/timesfm/evaluate.py data/msom.2020.0933.csv
python -m unittest discover -s extensions/timesfm -v
```

Inference creates an ignored `timesfm_outputs.npz` beside the scripts. Both scripts accept `--cache FILE.npz`. Evaluation checks the model identifier, input hashes, shapes and finite nonnegative forecasts. It uses NumPy alone once the cache exists. Supply `--out DIRECTORY` to evaluate without overwriting the published summaries. Floating-point results can vary across hardware.

## Design

- **Inputs.** A frozen model receives only one SKU and location's prior weekly orders at a time. Each context fits in one 32-week patch. Channel 0 supplies weekly means and channel 5 supplies weekly medians as a sensitivity check. The sum of weekly medians need not equal the median of total demand. No model tuning or additional predictors are used. Overlap between public data and pretraining cannot be ruled out.
- **Short histories.** The `first` sample starts at a pair's first recorded order, excluding pairs visible in week 1. The first order is a proxy for initial activity. The `same` sample holds pairs and forecast dates fixed after 16 complete weeks and varies how much history is shown. Both require all four future outcomes for scoring. With eight weeks in `first`, 76 of 86 eligible pairs have complete outcomes, covering 44 SKUs. This may favor consistently active products. WAPE4 sums each pair's four weekly errors before taking the absolute value, then divides the sum of these absolute errors by total observed volume. The bootstrap resamples SKUs with their locations 5,000 times using seed 42.
- **Rolling inventory.** Each 52-week window resets the [inventory simulator](../../plan.py) and fixes its cohort using the preceding eight weeks. Missing rows are zero in the main scenario. Carrying the last observed value forward is a sensitivity check. Each model uses a 32-week context. The [shared calibration method](../statistical/forecast.py) adds each of 12 realized cumulative errors to the current three- or four-week prediction. At decision week t, the calibration origins run from t−15 to t−4, so the first decision requires 47 weeks of history. This is separate from the short-history test. Forecast scores use 49 origins with complete four-week horizons.
- **Controls.** The supplier takes two weeks, or three with probability 0.20. Weekly review adds one week of protection. The policy weights the three- and four-week scenarios by 0.80 and 0.20 respectively and takes their weighted 90th percentile. Block P90 uses historical cumulative orders directly. The multiplier scales the rounded target, then the order covers any shortfall after counting available and inbound stock. All policies use the same cross-shipping rules.
- **Search.** For each window, enumerate four policies and 61 target multipliers from 90% through 150% by one percentage point. The upper bound was expanded after 120% yielded no feasible early policy under the 180-path criterion. Minimize average ending on-hand stock in weeks of demand among feasible candidates, breaking ties by higher successful-path count and then higher mean fill. An empty feasible set yields no recommendation. The search is exploratory and limited to this grid. The 200 common paths use seed 42 and vary only weekly supplier delays, shared across products and sites. Historical orders remain fixed. Passing a simulated constraint provides no guarantee under future demand.

## Outputs

All ratios are fractions. Inventory in weeks divides average closing stock by average weekly orders. Ending inventory position includes open orders.

| Summary | Interpretation |
|---|---|
| [short_history.csv](short_history.csv) | Four-week total WAPE, weekly absolute error, bias, pair wins and SKU-cluster intervals against AR(1). |
| [inventory.csv](inventory.csv) | Unscaled policy performance. Paired 5th and 95th percentiles describe fill differences against Block P90 under common delays. Its point WAPE is blank because the block rule forecasts a quantile directly. |
| [grid.csv](grid.csv) | All 488 policy and multiplier comparisons under zero imputation. |
| [frozen_policy.csv](frozen_policy.csv) | Early-window choices carried forward under three service tests. Both windows reuse the same supplier paths and have different cohorts. |
| [matched_stock_diagnostic.csv](matched_stock_diagnostic.csv) | Later-window fill after retrospective scaling to within 0.001 weeks of Block P90 inventory. Scaling uses the full assessment window. |
