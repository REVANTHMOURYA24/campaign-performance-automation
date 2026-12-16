-- Whole-period performance per campaign, flagged against target ACOS.
-- Ratios are built from totals, never by averaging daily ratios.
WITH totals AS (
    SELECT campaign, campaign_type,
           SUM(impressions) AS impressions, SUM(clicks) AS clicks,
           SUM(spend) AS spend, SUM(orders) AS orders, SUM(sales) AS sales
    FROM ad_daily
    GROUP BY campaign, campaign_type
)
SELECT campaign, campaign_type, impressions, clicks,
       ROUND(spend, 2) AS spend, orders, ROUND(sales, 2) AS sales,
       ROUND(1.0 * clicks / NULLIF(impressions, 0), 4) AS ctr,
       ROUND(1.0 * orders / NULLIF(clicks, 0), 4)      AS cvr,
       ROUND(spend / NULLIF(sales, 0), 4)              AS acos,
       ROUND(sales / NULLIF(spend, 0), 2)              AS roas,
       CASE
           WHEN spend < :min_spend_to_flag THEN 'Low spend'
           WHEN sales = 0 OR spend / sales > :target_acos THEN 'Above target'
           ELSE 'On target'
       END AS status,
       RANK() OVER (ORDER BY spend DESC) AS spend_rank
FROM totals
ORDER BY spend DESC;
