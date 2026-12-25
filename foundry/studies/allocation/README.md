# A · Multi-product capacity allocation

[Open the allocation demo](https://josh-vonneumann.github.io/semiconductor-supply-planning/foundry/studies/allocation/) · [Model](../allocation.py) · [Plans](plans.csv) · [Actions](actions.csv) · [Weekly ledger](ledger.csv) · [B · Delivery risk](../risk/README.md)

**Operational decision.** At W12 close the buyer can advance five qualified W15 lots into W13. Separate teams would request nine. Protect the current dates with two P1 and three P4 pull-ins, 139,000 reserve die, 13 new wafer starts and one extra eight-hour block on each of two tools. This minimizes modeled premium plus accumulated backlog charges given the specified contracts.

## Incremental orders and supply

P1 carries a 207,000-die shortfall. Its standard weekly flow of 900,000 die equals regular weekly demand in W13–W21. The five previously held lots are fixed at 100,000 die delivered in W15. P4 and P9 have W13 orders of 55,200 and 52,800 die respectively, already matched to W15 receipts. Their other business is outside the modeled slice. There is no additional opening inventory.

| Assumed term | P1 | P4 | P9 |
|---|---:|---:|---:|
| Additional call-offs in die | 44,000 W18 and 44,000 W19 | 105,000 W17 | 60,000 W17 and 64,000 W18 |
| Gross die per wafer | 1,000 | 800 | 1,200 |
| Planning yield | 90% | 92% | 88% |
| Good die per 25-wafer lot | 22,500 | 18,400 | 26,400 |
| W13 start delivery at rounded-up mean cycle | W19 | W17 | W18 |
| Final zero-backlog gate | W20 | W18 | W19 |
| Maximum new lots / premium each | 5 / $1,500 | 7 / $1,050 | 6 / $1,800 |
| Maximum 1,000-die reserve blocks / price each | 110 / $120 | 45 / $130 | 45 / $145 |
| Eligible W15 lots / pull-in cost each | 5 / $800 | 3 / $650 | 2 / $900 |
| Delay cost per die-week | $0.020 | $0.035 | $0.018 |

Reserve stock is already tested and arrives W14. Product qualifications are fixed. A common release limit caps the total at 150 blocks. Pull-ins move the exact same die from W15 to W13, with five slots in total. These moves do not change the completion of the five held P1 lots. Inventory and backorders carry forward within product. Every earlier order must be cleared at W16. Later call-offs may cause new backlog until the final product gate. Partial shipment is allowed, with no transit time.

[Lithography and dry etch hours](../route_load.csv) are charged against assumed available route budgets of 120 and 66 hours. Up to four and three extra eight-hour blocks cost $950 and $1,100 per block respectively. These are contract limits for all future visits by this W13 cohort. They do not imply that all operations take place in one week. The two selected stations represent plausible constraints in this experiment. A factory schedule would also require tool calendars, setups, downtime, rework, batching and queue interactions.

## Integer program

Let $x_i$, $b_i$ and $u_i$ count new lots, reserve blocks and pull-ins for product $i$. Let $o_j$ count purchased blocks for tool $j$. All are nonnegative integers with the table bounds. Let $g_i$ be planned good die per lot, $a_i$ its receipt week, and $F_{it}$ the fixed cumulative net balance through week $t$, including opening backlog.

$$
N_{it}=F_{it}+g_i x_i\mathbf{1}_{t\ge a_i}
+1000 b_i\mathbf{1}_{t\ge14}
+g_i u_i\mathbf{1}_{13\le t<15}.
$$

Impose $\sum_i b_i\le150$, $\sum_i u_i\le5$ and $\sum_i h_{ji}x_i\le H_j+8o_j$ on each tool. Closing backlog $B_{it}$ is bounded below by zero and $-N_{it}$. Set it to zero at W16 and from the product gate onward. In the cover experiments also require $N_{i,gate}\ge\lceil f Q_i\rceil$, where $Q_i$ is the quantity of additional call-offs and $f$ is the minimum stock fraction.

$$
\min \sum_i(c_i x_i+r_i b_i+p_i u_i)+\sum_j d_j o_j+\sum_{i,t}\lambda_i B_{it}.
$$

The four premium terms are starts, bank, pull-ins and overtime. Delay rates are product specific. [SciPy MILP](../allocation.py) uses HiGHS, 11 integer actions, 27 continuous backlog variables and a zero requested relative MIP gap. Quantities in the solver are scaled to thousands of die. [Weekly replay](ledger.csv) reconstructs shipments, inventory and actual backlog in individual die. This matters for the minimum-cash run because it assigns zero objective weight to backlog. That run is then scored with the same delay prices for comparison.

## How to challenge the plan

| Plan | Starts P1 / P4 / P9 | Premium | Late die-weeks | Total with delay |
|---|---|---:|---:|---:|
| Minimum premium | 4 / 5 / 4 | $37,785 | 576,000 | $50,510.80 |
| Shared capacity | 4 / 5 / 4 | $41,335 | 388,600 | $48,851.80 |
| 5% cover | 4 / 6 / 4 | $42,875 | 370,600 | $50,055.80 |
| 6% cover | 5 / 6 / 4 | $46,190 | 374,600 | $53,454.80 |
| 10% cover | 5 / 6 / 4 | $47,565 | 364,600 | $54,649.80 |

- **Do the pull-ins pay?** The shared plan spends $3,550 on earlier lots to avoid $5,209 in modeled delay charges. The resulting $1,659 difference depends on the rates. A pulled lot adds no supply after W15.
- **Can overtime be denied?** At 150 reserve blocks no feasible order remains. At least two overtime blocks are necessary. Without overtime the smallest feasible bank is 158 blocks, split 107 / 32 / 19. At unchanged unit prices this conditional option scores $48,115.80. Any extra authorization fee above $736 would erase that advantage. Confirm the stock exists and has no competing commitment.
- **Can teams optimize separately?** Relaxing shared limits yields nine pulls, 138.915 lithography hours and 77.7711 etch hours. That request exceeds the ordinary budgets. Its apparent score omits procurement of missing capacity.
- **Why does 6% matter?** At four P1 starts and 110 reserve blocks the largest surplus is $4(22500)+110000+100000-207000-88000=5000$ die. A 6% floor requires 5,280. Only the fifth start can close the difference under the stated limits.

[verify.py](../verify.py) independently checks the reported optimum by enumerating the 336 start combinations and allowed pull-ins. Per start vector it takes the least feasible bank and fewest overtime blocks. Extra reserve cannot improve the score in this calendar. After the W16 recovery constraint, it could save delay only in W14 and at most one later pre-arrival week. Two weeks of delay on 1,000 die cost at most $70, below even the cheapest reserve block. This pruning argument depends on the stated orders and prices.

No premium includes standard production cost. The score excludes holding, residual stock value, material refill, switching and relationship costs. Hours, fees and customer obligations need supplier confirmation. [Study B](../risk/README.md) varies the output and timing of the ordered lots.
