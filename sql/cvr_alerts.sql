-- Campaigns whose latest-week conversion rate fell more than the threshold
-- below their own average over the previous four weeks.
WITH weekly AS (
    SELECT campaign, week_start, SUM(clicks) AS clicks, SUM(orders) AS orders
    FROM ad_daily
    GROUP BY campaign, week_start
),
compared AS (
    SELECT campaign, week_start, clicks, orders,
           1.0 * orders / NULLIF(clicks, 0) AS cvr,
           1.0 * SUM(orders) OVER prev4 / NULLIF(SUM(clicks) OVER prev4, 0) AS baseline_cvr
    FROM weekly
    WINDOW prev4 AS (PARTITION BY campaign ORDER BY week_start
                     ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING)
)
SELECT campaign, week_start, clicks, ROUND(cvr, 4) AS cvr,
       ROUND(baseline_cvr, 4) AS baseline_cvr,
       ROUND(cvr / baseline_cvr - 1, 4) AS change
FROM compared
WHERE week_start = (SELECT MAX(week_start) FROM ad_daily)
  AND clicks >= :min_clicks_for_alert
  AND cvr / baseline_cvr - 1 < -:cvr_drop_alert
ORDER BY change;
