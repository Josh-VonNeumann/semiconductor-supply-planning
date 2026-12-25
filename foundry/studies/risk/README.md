# B · Stochastic yield and cycle time

[Open the risk demo](https://josh-vonneumann.github.io/semiconductor-supply-planning/foundry/studies/risk/) · [Simulation](../risk.py) · [Plan results](risk.csv) · [Product results](parts.csv) · [Weekly profiles](profile.csv) · [All 21 floors](grid.csv)

**What changes at the supplier review?** Early pull-ins lower the backlog charge but have no effect on these later deadlines. Getting from four P1 starts to five does. For an illustrative 80% joint service screen, 6% cover is the lowest-premium point on the tested integer-percentage grid that clears the screen in the main simulation. The later-cohort check is close enough to 80% that a hard commitment would be premature.

## Paired results

The main stress assumes a 10% chance of a shared one-week disruption and a four-percentage-point decline in mean yield for every newly started lot. This probability is a scenario input. Plans come from [study A](../allocation/README.md) before lot outcomes are sampled. All figures below are simulated.

| Fixed plan | Premium | All gates met | Mean deficit | Worst 5% mean deficit | Mean premium + delay |
|---|---:|---:|---:|---:|---:|
| Minimum premium | $37,785 | 20.20% | 15,704 | 116,088 | $52,265 |
| Shared | $41,335 | 20.20% | 15,704 | 116,088 | $50,606 |
| 5% cover | $42,875 | 65.20% | 13,244 | 106,520 | $51,564 |
| 6% cover | $46,190 | 81.15% | 8,539 | 97,436 | $54,608 |
| 10% cover | $47,565 | 81.17% | 7,973 | 90,502 | $55,655 |

- **Cost.** The shared plan has the lowest average modeled cost among these five. Moving to 6% cover adds $4,855 in premiums and about $4,002 in average total cost. The assumed penalty alone does not justify that expenditure. A separate service requirement could.
- **Severity.** Going from 6% to 10% buys a 6,934-die reduction in the worst 5% mean deficit, but only two more successes. The extra stock helps P4 and P9. P1 remains the main limitation.
- **Dependence.** Under separate 10% events by lot, 6% cover clears 68.46% of paths with 45,813 die short on average in the worst 5%. The shared event concentrates disruption in fewer paths. Joint clearance rises while the tail gap more than doubles. This comparison holds the per-lot shock probability fixed. Lots still share a sampled release cohort.
- **Robustness.** With a 25% shared shock, 6% cover clears 68.11%. Replacing the original cycle distribution with later simulated cohorts at 10% gives 80.18%. Neither replay can validate a real supplier promise.

## Simulation assumptions and accounting

1. Draw a benchmark release cohort, with probability proportional to ordinary starts. All products share this cohort. For each new lot independently sample its elapsed week count with replacement from the [product and cohort histogram](../cycle_counts.csv). A start at the beginning of W13 with an elapsed duration of $L$ weeks arrives at the close of week $12+L$. Cycle windows count from release. The [timing comparison](timing.csv) includes a lognormal reference fitted by matching the mean and variance in days. The empirical model preserves the cohort structure and observed completion bins. It cannot describe unseen delays without an added stress assumption.
2. For the main experiment draw one $Z$ per path with probability 0.10 of disruption. Add $Z$ weeks to each new lot and set its mean yield to $m_i=\mu_i-0.04Z$. The unstressed means are 90%, 92% and 88%. For each lot draw $Y\sim\operatorname{Beta}(140m_i,140(1-m_i))$, then $G\mid Y\sim\operatorname{Binomial}(D_i,Y)$ good die out of its gross quantity $D_i$. Concentration 140 controls lot-to-lot dispersion. Both concentration and the shock size are assumptions.
3. Couple ordinary and disrupted outputs with independent gamma masses $A,B,C$ of shapes $140(\mu_i-0.04)$, $140(0.04)$ and $140(1-\mu_i)$, all with unit scale. Ordinary success probability is $(A+B)/(A+B+C)$. Thin ordinary successes with probability $A/(A+B)$ for the disrupted outcome. The conditional probability becomes $A/(A+B+C)$. The coupling preserves both beta-binomial marginals and prevents the same lot from improving under the adverse yield event.
4. Give each product a fixed set of potential lots on each of 10,000 paths. A plan buying $x_i$ lots takes the first $x_i$ outcomes. Every plan uses the same draws. Hold the bank, earlier production, five previously delayed lots and regular receipts fixed. A lot enters inventory only on completion. A W22 completion remains in transit at W21. Backlog carries forward. No new decision is made during a path.
5. Test every W16 checkpoint and every close from the product deadline through W21. Score each path using the premium plus product-specific weekly backlog charges through W21. There is no terminal penalty beyond the W21 charge. The mean score and CVaR of score in [risk.csv](risk.csv) include penalties. The dashboard also reports the **quantity** at risk.

The deadline deficit in die is

$$
S=B_{\mathrm{P4},18}+B_{\mathrm{P9},19}+B_{\mathrm{P1},20}.
$$

W16 is guaranteed by fixed receipts in this experiment, and no product has new uncovered orders beyond its gate. Thus $S=0$ exactly when every required close is clear. [Tests](../test_studies.py) check this equivalence. CVaR at 95% is the mean of the largest 500 values of $S$, retaining the correct probability mass when values tie. Summing product-level CVaRs would combine different sets of paths. Cumulative die-weeks of delay are a different measure.

For the paired change in success, let $D_s$ be the plan’s success indicator minus the shared plan’s indicator on the same path. The approximate 95% Monte Carlo half-width in percentage points is $196\,s_D/\sqrt{10000}$. At 6% cover the change is +60.95 points with a half-width of 0.96 points. The uncertainty describes resampling error conditional on the specified model. It excludes parameter, cohort and supplier uncertainty.

## An analytical ceiling before simulation

At most 3,000 P1 reserve die remain after covering the earlier gap. P1 needs 88,000 additional die. Three perfect lots plus the reserve deliver only 78,000. At least four of five starts must finish by W20 regardless of yield. Within cohort $c$ let $q_{c,t}$ be the empirical chance of finishing in $t$ weeks. Write $f(q)=q^5+5q^4(1-q)$. For a shared delay with probability $p$, the joint clearance probability is bounded by

$$
\sum_c w_c[(1-p)f(q_{c,8})+p f(q_{c,7})],
$$

where $w_c$ is the cohort share of starts. For independent delays conditional on the cohort, apply $f$ after mixing the two completion probabilities. The [calculated ceiling](ceilings.csv) is **84.79%** under the 10% shared shock, ignoring every yield loss and every P4 and P9 failure. A 90% joint commitment would require different supply, timing or model assumptions.

## Reproduction and limits

[Build instructions and attribution](../README.md) · [Capacity actions](../allocation/actions.csv) · [Tests](../test_studies.py)

The primary seed is 73193. The later-period replay uses 73194. The 0–20% sweep is exploratory and uses the same 10,000 paired draws. The named 6% breakpoint follows from the integer stock constraint. A later-period replay checks the fixed releases. No claim of a globally risk-optimal policy is made. Neither simulation includes an emergency order, a mid-cycle replan or feedback from the changed release mix into fab queues.
