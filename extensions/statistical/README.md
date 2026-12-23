# Statistical forecasts and inventory decisions

Does the most accurate four-week point forecast also give the highest service level? In weeks 136–187, SARIMA13 has the lower forecast error. After calibrating safety stock, AR(1) serves more units with less average stock. In the earlier window the historical-block policy has the highest fill, with more stock. The ranking depends on the metric and cohort.

| Weeks 136–187, absent rows set to zero | Four-week WAPE | Mean fill | Closing stock in weeks | Runs reaching 95% fill |
|---|---:|---:|---:|---:|
| Historical block P90 | — | 95.44% | 2.455 | 75% |
| AR(1) mean | 39.90% | 85.24% | 1.277 | 0% |
| AR(1) P90 | 39.90% | 96.20% | 2.484 | 96% |
| SARIMA13 mean | 36.37% | 84.66% | 1.223 | 0% |
| SARIMA13 P90 | 36.37% | 95.46% | 2.539 | 72% |

## Reproduce

Run from the repository root with the main NumPy requirements. The default command loads the same checksum-verified public order file as the [main study](../../README.md). Pass a local copy as the optional first argument for an offline run. Tests use synthetic inputs only.

```sh
python extensions/statistical/forecast.py
python extensions/statistical/forecast.py path/to/msom.2020.0933.csv
python -m unittest discover -s extensions/statistical -v
```

The [20 result rows](forecast_comparison.csv) cover two separate 52-week windows, two missing-row treatments and five policies. The [simulator](../../plan.py) retains the original replenishment timing, cross-shipping constraints, 20% weekly delay probability and 200 paired paths with seed 42. Only the stock target changes. The script verifies that replaying the historical block targets reproduces every original simulation metric.

## Forecast and calibration

At each weekly origin, fit each SKU–center series separately on its preceding 32 calendar weeks. AR(1) uses conditional least squares with an intercept. The seasonal candidate is multiplicative SARIMA(1,0,0) × (1,0,0) with period 13. Its predictor includes lags 1, 13 and 14 with coefficients a, s and −as. Search a grid for a in steps of 0.05 and fit s and the intercept conditionally. Both autoregressive coefficients are bounded to ±0.90. Forecast recursively for four weeks and truncate each reported forecast at zero.

The 13-week cycle is an exploratory hypothesis. The seasonal fit has only 18 usable regression rows per origin. Only six of the 80 later-window pairs have 104 consecutive recorded weeks at the cutoff. Two annual cycles are therefore unavailable for most pairs.

- **Mean** uses 80% of the forecast three-week total plus 20% of the four-week total. There is no explicit safety buffer.
- **P90** adds 12 historical cumulative forecast errors to each horizon's current forecast. At week t, use origins t−15 through t−4 so the latest outcome is t−1. Floor each adjusted total at zero. The 12 three-week scenarios share 80% probability mass and the 12 four-week scenarios share 20%. Use the first value whose weighted cumulative mass reaches 90%.
- **Block P90** uses the [original 12-week rule](../../METHODS.md). It has no point forecast, so its WAPE field is blank.

## Reading the CSV

WAPE4 sums absolute errors of cumulative four-week point forecasts across pairs and 49 complete origins, then divides by total realized four-week volume. Mean and P90 rows from the same model share this forecast. The same origins score each target against three- and four-week demand with weights 0.8 and 0.2. The fields p90_loss and coverage measure mean 90th-percentile pinball loss in units and the fraction of totals at or below the target. They also score the mean target as a diagnostic.

Inventory service uses all 52 weeks. The paired percentile columns report the 5th and 95th percentiles of pathwise fill differences from Block P90 in percentage points. All other rates are fractions. Overlapping errors are dependent, missing orders are imputed and the policies carry different stock levels. The simulation varies supply delays while holding historical orders fixed.

Use `--match-stock` to print a separate retrospective comparison for weeks 136–187. It rescales P90 targets to within 0.001 weeks of the block rule's mean inventory using the evaluation outcomes. This diagnostic cannot be used to select a policy in advance. It does not alter the reported CSV.
