# Foundry delivery recovery

[Portfolio](../README.md) · [Open the two technical studies](https://josh-vonneumann.github.io/semiconductor-supply-planning/foundry/studies/) · [Study data and assumptions](studies/README.md)

Open [the interactive supplier review](https://josh-vonneumann.github.io/semiconductor-supply-planning/foundry/) or open `foundry/index.html` offline. Switch between seven actions and three release scenarios to see weekly receipts, shipments, backlog and stock. Print the default view on A4 for a one-page decision brief.

**All operational figures, costs, constraints and timing are synthetic.** This stand-alone exercise uses no company records or forecasts. Its decision is made at the close of week 12 (W12) for a single fungible part. A die is one chip cut from a wafer. Only tested, qualified die can be shipped.

## Decision

Request a 107,000-die reserve release in W14 and pull four W15 lots into W13. Do not buy additional W13 wafer starts to fix this gap. They arrive in W21, five weeks beyond the W16 cutoff. Among 3,996 integer actions, 144 keep the backlog at zero from W16 through W21 in every scenario.

The recommended plan costs **$16,040** in incremental premiums. Its worst path accumulates 127,000 late die-weeks. The cheapest feasible plan spends $12,840 and accumulates 307,000. At an assumed $0.02 per late die-week, the higher spend reduces the worst-case score from $18,980 to $18,580. The $400 difference is small enough that a buyer should validate expedite quotes and the delay charge first.

## Assumption register

| Input | Assumption | What to check with a supplier |
|---|---|---|
| Standard flow | 40 lots per week × 25 wafers per lot × 1,000 gross die per wafer × 90% yield. Eight weeks from start to delivery. | Lot sizes, actual cycle times and availability of test slots |
| W12 variance | 38 lots started W04, five slipped, 33 delivered at 84% yield. No initial inventory or earlier backlog. | Wafer starts, completed lots, yield disposition and identities of delayed work in process |
| Delayed lots | The five slipped lots return once. Base W14 at 84%, downside W15 at 80%, upside W14 at 88%. No probabilities. | Hold-release confidence and lot-level yield forecasts |
| Demand | 900,000 die due each week, no lost orders, full carryover. Shipping within the bucket is unconstrained, with no transit delay. | Shipment cutoffs, order due dates and downstream assembly capacity |
| Bank | Up to 110 blocks of 1,000 already tested die delivered W14 at $120 per block. One-time unallocated reserve. | Qualification, availability, displacement and replacement cost |
| Pull-in | Up to five normal W15 lots can finish in W13 at $800 per lot. W15 loses exactly the early quantity. | Routing, overtime, test, engineering release and customer qualification |
| New starts | W13 capacity can rise from 40 to 45 lots. Each added lot costs $1,500 in premiums and contributes 22,500 die in W21. | Bottleneck tools, lead time, yield and lasting capacity impact |
| Scope | All three actions can coexist. Other than the affected five lots, regular supply stays at plan. Remaining factory headroom and logistics support the indicated moves. | Conflicts between products, tools, lots, testing and transport |
| Economics | Illustrative USD premiums above standard production and transfer values. No holding, terminal stock, refill, opportunity or other penalties beyond the specified backlog charge. | Incremental overtime, reserve value, contractual penalties and future demand |

## Accounting and optimization

W12 delivered 693,000 of 900,000 die on time, a 77% unit attainment rate. This quantity measure does not identify the share of orders delivered on time. The 207,000 gap reconciles without overlap.

| Sequential attribution | Missing good die |
|---|---:|
| Two lost starts at planned yield | 45,000 |
| Five slipped lots at planned yield | 112,500 |
| Six percentage points lost on 33 completed lots | 49,500 |

Timing and yield interact. Attributing slipped lots at planned yield leaves their eventual yield uncertainty in the recovery paths. The initial loss decomposition alone cannot establish why the supplier missed the plan.

Each action commits three integers before W13. The solver enumerates all 111 × 6 × 6 combinations. The same decision must work in every path, without adjusting after the path is revealed. A plan is feasible only if backlog is zero at **every** close from W16 through W21, inclusive.

For each scenario and week, opening net balance plus receipts less 900,000 due becomes closing net balance. Positive balances become stock and negative balances become backlog. Weekly shipments cannot exceed available stock plus receipts or outstanding demand including prior backlog. The score is the incremental action premium plus the assumed unit charge times the largest cumulative end-of-week backlog across paths, W13 through W21. The W12 shortfall is already incurred and equal across actions. Ties favor lower cash spend, then the first enumerated action.

The first four pull-ins each remove 45,000 die-weeks of downside exposure for $800 per lot. The fifth removes only 32,500 because the remaining W14 downside gap is just 10,000. At 2¢ its $650 modeled benefit falls below its $800 quote. Changing the charge to 1¢ selects zero pull-ins. At 3¢ all five are justified. A lower downside yield, later hold release or reserve below 107,000 invalidates the clearance guarantee and requires replanning.

## Extend the decision

- [A · Shared capacity](studies/allocation/README.md) adds two products, new orders, route-specific tool hours and integer overtime purchases. Under a five-slot limit the nine separate pull-in requests cannot be honored.
- [B · Yield and cycle risk](studies/risk/README.md) tests the fixed releases from A on 10,000 paired paths. A fifth P1 start materially changes deadline reliability, but an arrival ceiling still constrains service.

These studies reuse the opening gap with the downside W15 receipt fixed. Their new orders and cycle assumptions differ from this single-part exercise. [SMT2020](studies/README.md) supplies benchmark route loads and simulated lot completions. The original brief remains fully synthetic.

## Reproduce

From this folder, use Python 3.10 or newer. No external libraries, private inputs or network calls are needed.

```sh
python model.py
python -m unittest discover -v
```

[model.py](model.py) computes the plans. [weekly.csv](weekly.csv) contains the complete 189 policy–scenario–week rows in individual die. [sensitivity.csv](sensitivity.csv) contains five reoptimized penalty settings in cents per late die-week and their cash and score values in dollars. [brief.template.html](brief.template.html) is the source template. The generated [index.html](index.html) embeds the results and runs offline. The narrative and callouts describe the fixed scenario above. Update them and the known-result tests if changing the assumptions.
