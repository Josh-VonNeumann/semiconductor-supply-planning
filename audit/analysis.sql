-- One row per observed SKU, distribution center and week. Never fill absent rows.
CREATE TEMP VIEW history AS
SELECT *,
       forecast - orders AS delta,
       week - LAG(week) OVER (PARTITION BY sku, dc ORDER BY week) - 1 AS skipped
FROM orders_by_week;

-- Reconcile the LAG count against the span from first to last observation.
CREATE TEMP VIEW series AS
SELECT sku, dc, COALESCE(SUM(skipped), 0) AS gaps,
       MAX(week) - MIN(week) + 1 - COUNT(*) AS span_gaps
FROM history
GROUP BY sku, dc;

-- Aggregate before dividing to weight each unit equally, including small SKUs.
CREATE TEMP VIEW by_center AS
WITH gaps AS (
    SELECT dc, SUM(gaps) AS skipped_weeks FROM series GROUP BY dc
)
SELECT dc, COUNT(*) AS observations, skipped_weeks,
       SUM(forecast) AS forecast, SUM(orders) AS orders,
       1.0 * SUM(delta) / NULLIF(SUM(orders), 0) AS relative_gap
FROM history JOIN gaps USING (dc)
GROUP BY dc, skipped_weeks;

-- Aggregate within an SKU-week only. Pooling signed gaps can hide local differences.
CREATE TEMP VIEW by_sku_week AS
SELECT sku, week, COUNT(*) AS centers,
       MIN(delta) < 0 AND MAX(delta) > 0 AS both_signs,
       SUM(ABS(delta)) AS absolute_local,
       ABS(SUM(delta)) AS absolute_net,
       MIN(SUM(MAX(delta, 0)), SUM(MAX(-delta, 0))) AS overlap
FROM history
GROUP BY sku, week;
