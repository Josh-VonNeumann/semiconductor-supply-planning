# Inventory and cross-shipping

[Open the inventory demo](https://josh-vonneumann.github.io/semiconductor-supply-planning/inventory/) · [Return to the portfolio](../README.md) · [Replenishment methods](../METHODS.md) · [SQL data audit](../audit/summary.md)

Switch **Service requirement** from a 95% average to 95% in at least nine out of ten runs. The recommended target changes. Then select **Local only** to see what happens when cross-shipping misses the cutoff.

[![Interactive inventory comparison for 24 SKUs with four replenishment rules and 200 supplier delay paths](../inventory-preview.png)](https://josh-vonneumann.github.io/semiconductor-supply-planning/inventory/)

[Explore three technical studies](https://josh-vonneumann.github.io/semiconductor-supply-planning/extensions/) · [Methods, code and reproducible results](../extensions/README.md)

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

**Act on an exception.** In the [week 156 example](../results/week156.csv), DELTA has a local shortfall of 47,277 units of SKU-C-4. Check whether GAMMA, ALPHA and BETA can serve 33,494 before cutoff. For the other 13,783, seek an earlier date on existing purchase orders before raising another order. The simulation records those units as unmet. It assigns no benefit to an unconfirmed supplier response.

[Policy results](../results/policies.csv) · [Exception log](../results/exceptions.csv) · [Simulation](../plan.py) · [Single-week bound](../pooling_bound.py)

## Inputs and reproduction

Customer orders are historical. Stock, supplier delays, lane access and service levels are simulated. See the [data sources and build commands](../README.md#reproduce) for the original study, the archive and the offline rebuild. The source [template](../dashboard.html.in) and [build script](../run.py) generate this dashboard.
