# Intel weekly order audit

The [research CSV](https://github.com/INFORMSJoC/2022.0136/blob/2400e151fbebcfd814ee210a79b4e8b8240768aa/data/MSOM_data/msom.2020.0933.csv) contains 26,114 unique SKU × distribution center × week records covering 86 SKUs, 5 centers and 187 weeks.

**Missing weeks.** 321 of 394 SKU–center pairs have internal gaps totaling 4,721 weeks between first and last records. The file contains 1,295 explicit zero forecasts and 0 explicit zero orders. The audit leaves missing rows unfilled.

## Recorded forecasts and orders

| Center | Observations | Missing weeks | Forecast units | Order units | Signed gap |
|---|---:|---:|---:|---:|---:|
| ALPHA | 4,439 | 1,369 | 33,831,160 | 29,923,552 | +13.1% |
| BETA | 2,121 | 1,257 | 1,589,137 | 1,502,405 | +5.8% |
| DELTA | 6,584 | 701 | 175,072,519 | 70,092,309 | +149.8% |
| EPSILON | 6,916 | 570 | 690,026,765 | 145,440,034 | +374.4% |
| GAMMA | 6,054 | 824 | 118,530,946 | 74,889,495 | +58.3% |

Signed gap = (total forecast − total orders) / total orders on observed rows. The CSV gives no forecast issue date or horizon. Verify timing and units before using these differences to judge forecast accuracy.

## What aggregation hides

In **3,802 of 6,704 SKU-weeks (56.7%)** with two or more reporting centers, orders exceeded forecast at one center and fell below it at another. Summing across centers within each SKU-week before taking absolute differences reduces their total by **5.5%**. This is arithmetic cancellation. Inventory and transport data would be needed to assess transfers.

Run `python audit/run.py PATH_TO_CSV` from the project root to regenerate this report. The script checks key uniqueness, quantity and week ranges, dataset dimensions, gap counts and the reconciliation of local and net differences.
