-- Account-level weekly metrics with week-on-week change.
WITH weekly AS (
    SELECT week_start, SUM(clicks) AS clicks, SUM(spend) AS spend,
           SUM(orders) AS orders, SUM(sales) AS sales
    FROM ad_daily
    GROUP BY week_start
),
with_previous AS (
    SELECT *, LAG(sales) OVER (ORDER BY week_start) AS prev_sales,
              LAG(spend) OVER (ORDER BY week_start) AS prev_spend
    FROM weekly
)
SELECT week_start, clicks, ROUND(spend, 2) AS spend, orders, ROUND(sales, 2) AS sales,
       ROUND(1.0 * orders / NULLIF(clicks, 0), 4) AS cvr,
       ROUND(spend / NULLIF(sales, 0), 4)         AS acos,
       ROUND(sales / NULLIF(spend, 0), 2)         AS roas,
       ROUND(sales / NULLIF(prev_sales, 0) - 1, 4) AS sales_wow,
       ROUND(spend / NULLIF(prev_spend, 0) - 1, 4) AS spend_wow
FROM with_previous
ORDER BY week_start;
