# Inventory experiment and assumptions

## Observations and missing data

The [SQL audit](audit/analysis.sql) checks uniqueness, calculates internal gaps with a window function and reconciles counts against the span between first and last observations. There are 4,721 missing weeks across 321 of 394 SKU–center pairs. No recorded row contains zero orders. Absence could indicate no activity or missing reporting. The forecast column has no issue timestamp or explicit horizon, so the purchasing rules use historical customer orders only. Orders can themselves be constrained by available supply.

At the close of week 135, include a SKU–center pair if weeks 128–135 are present. Keep only SKUs with at least two such centers. Freeze those 80 pairs across 24 SKUs for weeks 136–187. They account for 68,395,287 of 92,322,282 recorded order units in this window, roughly 74%. This favors established products. No future retirement date or later observation is used to select them.

- **Base assumption.** No row means zero orders. The evaluation includes 262 such cells out of 4,160. The first four weeks of the 12-week history can also need imputation.
- **Sensitivity.** Carry the last observed order forward using only earlier data. Use zero before the first observation. This can overstate orders for discontinued products. With 20% delay and P90 cross-shipping, mean fill changes from 95.44% to 95.31% and the share of runs reaching 95% changes from 75% to 67%.
- **Earlier window.** Repeat selection at week 83 and replay weeks 84–135 for the 20% scenario. This selects 29 SKUs and 102 pairs. The cohort changes, so this is a separate stress check.

## Weekly sequence

1. Receive due POs. Initial on-hand equals twice the preceding eight-week mean and an additional week is due in the second period. Start with no other commitments. These assumptions are shared across policies.
2. Compute the target from past orders through week *t − 1*. Order the positive part of target less current stock less all outstanding POs. Round inventory targets to the nearest whole unit with ties to even. Assume no cancellation, minimum lot size or purchase capacity limit.
3. Draw a common shock for that week's POs. A PO raised in *t* arrives at the start of *t + 2* or, if delayed, *t + 3*. The shock is independent across weeks, shared across all sites and products in a week. Multiple orders may arrive together.
4. Observe week *t* customer orders. Fill locally first. Under cross-shipping, match unmet demand to other centers' surplus for the **same SKU**. A donor keeps one rounded week of trailing eight-week mean demand after local service, and ships at most 10% of opening stock rounded down. Allocate to largest gaps first and draw from largest offers first, with ties resolved by center name. All lanes are assumed feasible and able to deliver inside the week. Local-only runs remove this option.
5. Deduct shipments and carry closing stock forward. Unfilled demand is lost. No later recovery earns credit. Each run checks conservation by SKU, including terminal pipeline, and checks that transfers balance and demand is never exceeded.

This assumes demand can be observed and served before a common weekly cutoff. Actual routing, traceability, product revision, customer qualification, export eligibility, cutoffs, freight cost and delivery capacity need validation before any real commitment. The separate foundry case carries backlog because a supplier must fulfill the obligation there.

## Buy targets

**Fixed cover.** Multiply the preceding eight-week mean by 4, 4.75 or 5 weeks. The 4.75-week alternative was added after exploratory runs to compare similar inventory levels. Comparisons are descriptive. They do not give an unbiased estimate of the best future policy.

**Adaptive P90.** The protection period covers the weekly review interval plus replenishment lead time. From the preceding 12 weeks, collect ten overlapping three-week sums and nine overlapping four-week sums for each SKU–center pair. At delay probability *p*, assign each three-week sum weight *(1 − p)/10* and each four-week sum *p/9*. Use the smallest sum whose cumulative weight reaches 90%. Blocks retain nearby co-movement in demand, but the small set of overlapping observations limits tail estimation. The result is an order-up-to heuristic. The target percentile has a different meaning from unit fill and from the fraction of paths meeting a service target.

## Experiment and interpretation

Use 200 simulated 52-week paths from NumPy's default random generator with seed 42. Compare all buy rules and both shipping choices on identical draws. Reuse the same uniforms with 0%, 20% and 40% delay thresholds. The 0% scenario is deterministic. The random paths measure only sensitivity to the specified supply uncertainty conditional on the observed order sequence. The percentile ranges are descriptive spreads of annual path results. They cannot quantify uncertainty in future demand or the validity of the assumptions.

[Each result row](results/policies.csv) identifies the start week, gap rule, delay probability in percent, target, and cross-shipping switch. The 48 main rows and eight earlier-window rows report these fields.

| Metric | Definition |
|---|---|
| fill, fill5, fill95 | Mean and 5th/95th percentiles across paths of total same-week filled units divided by total orders |
| hit95 | Fraction of paths whose 52-week unit fill is at least 95% |
| wos | Average closing on-hand units divided by average weekly orders, averaged over paths |
| end_wos | Terminal on-hand plus pipeline divided by average weekly orders |
| transfer, short | Mean cross-shipped units as a fraction of demand, and mean unfilled units |
| lift, lift5, lift95 | Within-path difference in unit fill versus local-only at the same buy rule, with its mean and percentile endpoints |

The dashboard selects the least mean on-hand stock among qualifying candidates. If no policy qualifies, it flags that and shows the highest mean fill. No holding or transportation costs are available. This is a service and inventory comparison, without a dollar savings estimate.

## Independent diagnostic

[The one-week calculation](results/pooling_bound.csv) resets hypothetical stock each week. It requires four prior observed weeks per site and two eligible sites per SKU. Of 1,460 eligible SKU-weeks, 1,290 have complete next-week observations for those sites. With opening stock of 1.25 times the prior four-week mean, local coverage is 82.47%, a 10% donor cap with no reserve yields 86.05%, and instantaneous unrestricted pooling yields 90.45%. The last value is a same-week ceiling for this diagnostic alone. The main simulation has different stock levels, cohort membership, a reserve, open POs and carryover.
