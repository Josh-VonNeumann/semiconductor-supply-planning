# Launch inventory after eight weeks of orders

**Decision.** Keep the local demand history as the default for annual planning. For the launch quarter, review initial stock and the earliest possible receipt before raising the buy target. With the assumed starting stock, even perfect service after first replenishment would deliver only **92.02% average fill** in the Gen 4 launch quarter. None of the 200 supply paths could reach 95% in that quarter.

The [Intel research data](https://doi.org/10.1287/msom.2020.0933) contain orders and customer forecasts for 86 microprocessor SKUs in five distribution centers. The first observed order anywhere in the network serves as a launch proxy. No verified launch dates, inventories, costs or supply performance are available. All supply outcomes below are simulations.

## What changed in the holdout?

Gen 4 results use the zero-order assumption for missing weeks. The first purchase follows eight calendar weeks of observation. Each SKU then gets 52 weekly decisions.

| Method | Target multiplier | First four-week WAPE | First 13 weeks fill | First 13 weeks stock | Full-period fill | Full-period stock | Paths ≥95% fill |
|---|---:|---:|---:|---:|---:|---:|---:|
| Local | 1.50 | 68.34% | 86.06% | 2.01 wk | 95.90% | 2.56 wk | 193/200 |
| Network | 1.58 | 67.90% | 85.80% | 2.08 wk | 96.03% | 2.62 wk | 195/200 |
| Transfer | 1.57 | 67.62% | 85.25% | 1.94 wk | 95.92% | 2.57 wk | 194/200 |
| AgeMatch, exploratory | 1.57 | 50.03% | 89.82% | 6.70 wk | 96.62% | 3.23 wk | 200/200 |

AgeMatch improved the first four-week forecast, but the advantage reversed across ten weekly forecast origins. WAPE rose to 49.30% versus 44.75% for Local. Its launch stock was over three times the Local level. A [retrospective stock match](equal_stock.csv) brought the two methods within 0.001 weeks of full-period stock. AgeMatch then cleared 95% fill on only 104 paths, compared with 193 for Local. This diagnostic uses realized outcomes and cannot set a buying rule in advance.

In the shorter Gen 5 check, AgeMatch delivered 90.52% fill with 4.16 weeks of stock. Local delivered 83.84% with 2.03 weeks. Neither reached 95% on any path.

## Study design

The [Intel inventory planning case, page 56](https://seanwillems.com/wp-content/uploads/2020/11/ManaryEtAl_IJOAA_2019_v49n1_.pdf#page=6) describes borrowing demand variability from similar prior products and a 22-week history threshold. Intel used seven matching dimensions at each site. This study uses the available product offering field and transfers network growth ratios. The 50% weight is an experimental assumption.

| Role | SKUs | Scoring weeks across SKUs | Decisions per SKU | Supply seed |
|---|---:|---|---:|---:|
| Gen 3 calibration | 14 | 27–81 | 52 | 42 |
| Gen 4 primary evaluation | 21 | 82–143 | 52 | 43 |
| Gen 5 short follow-up | 15 | 166–186 | 13 | 44 |

Eligibility requires at least two centers reporting within the first eight weeks and enough remaining calendar time. Week-one appearances are left-censored. All five centers remain in scope, including sites with no initial orders. A site with zero historical share cannot receive a positive target until its first orders appear. Earlier generations may still be selling during later launches. The scoring periods are disjoint. The study aligns each SKU to its own age, so the 52-week results span several calendar start dates.

[Demand estimation](demand.py) uses orders through the preceding week only. The forecast column lacks issue timestamps. Missing observations default to zero. The carry-forward sensitivity repeats the last reported quantity, using zero until first observation. It changes both forecasts and scored orders.

- **Local** uses the six contiguous three-week totals and five four-week totals from the last eight weeks at each site. The respective groups receive 80% and 20% probability mass, distributed equally within each horizon.
- **Network** sums each scenario across centers and reallocates it by recent site shares. Each scenario retains its network total. Sums of marginal quantiles need not equal a network quantile.
- **Transfer** mixes Network scenarios equally with a predecessor's relative growth scenarios. Use the latest known earlier generation of the same product offering. For each of up to 12 recent origins with four completed weeks, divide the following three- or four-week mean by the preceding eight-week mean. Multiply this ratio by the new SKU's recent network mean, horizon and site share. Skip zero denominators. Fall back to Network with fewer than four usable origins or at 22 weeks of observed age. Product similarity is assumed. Only the demand pattern transfers between products.
- **AgeMatch** instead chooses the 12 available origins closest in observed age. This exploratory check was added after inspecting Gen 4. Left-censored predecessors revert to recent origins, so Gen 3 calibration is unchanged. Both AgeMatch and the NetworkSameScale control reuse Transfer's frozen multiplier.

## Inventory decisions and interpretation

[Calibration](calibrate.py) tested multipliers from 0.90 through 1.80 in 0.01 steps for each of three rules. Among candidates meeting 95% unit fill on at least 180 of 200 Gen 3 paths, select the lowest mean closing stock. Freeze the three multipliers before [evaluation](validate.py). Local won on Gen 3.

The raw buffer equals the weighted marginal P90 minus expected protection demand and can be negative. Multiply the entire P90 by the calibrated scale, round to whole units and subtract on-hand and outstanding purchases. Buy only positive differences. For example, SKU-C-4 at DELTA in week 83 under AgeMatch has a target of 82,619. With 9,359 on hand and 4,680 inbound, the purchase is 68,580. It can arrive no earlier than week 85.

[Replay](replay.py) starts with two weeks of mean orders on hand and another week due next week. A shared calendar-week shock delays all new purchases from two to three weeks with 20% probability. Shocks are independent across weeks. After local service, centers can cross-ship identical SKUs in the same week, retaining a one-week reserve and sending up to 10% of opening inventory. Remaining shortages are lost. Paths vary delays only. Fixed demand, unrestricted lanes, overlapping histories, free freight and synthetic initial stock limit generalization.

Fill is total units served divided by demand. Stock is mean closing inventory divided by weekly mean demand. The service ceiling counts losses before the earliest possible first replenishment and assumes perfect service thereafter. It holds under the stated initial stocks and fulfillment rules. Four-week WAPE sums absolute site-level forecast errors and divides by total volume. Pinball loss and coverage compare the unscaled P90 to three- and four-week outcomes with the same 80/20 weighting. Suffixes 1 and 10 denote forecast origins scored.

## Reproduce

From the repository root with [the project dependencies](../../requirements.txt) installed, run

```sh
python extensions/launch/run.py
python -m unittest discover -s extensions/launch
```

The script retrieves the [pinned public research CSV](https://github.com/INFORMSJoC/2022.0136/blob/2400e151fbebcfd814ee210a79b4e8b8240768aa/data/MSOM_data/msom.2020.0933.csv) from the [INFORMS Journal on Computing replication archive](https://github.com/INFORMSJoC/2022.0136) in a temporary directory and verifies the source digest. For an offline rebuild, append the unmodified CSV path to the first command. Tests use synthetic inputs and the derived tables.

[Calibration grid](calibration.csv) · [Frozen rules](frozen.csv) · [Cohorts](cohorts.csv) · [Outcomes](outcomes.csv) · [First purchases](decisions.csv) · [Week 83 scenarios](scenarios.csv) · [Service ceilings](service_bound.csv) · [Matched stock](equal_stock.csv)
