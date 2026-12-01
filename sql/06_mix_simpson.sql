-- 06 mix effect: the overall visit rate can fall while it rises in every country (Simpson's paradox).
CREATE OR REPLACE TABLE mix_quarter_country AS
SELECT country, CAST(DATE_TRUNC('quarter', date) AS DATE) AS quarter_start, SUM(clicks) AS clicks, SUM(store_visits_est) AS visits,
       SUM(store_visits_est) * 1.0 / SUM(clicks) AS visit_rate
FROM stg_delivery_daily GROUP BY ALL;

CREATE OR REPLACE TABLE mix_simpson AS
WITH q AS (
    SELECT country, quarter_start, clicks, visits, visit_rate,
           clicks * 1.0 / SUM(clicks) OVER (PARTITION BY quarter_start) AS click_share
    FROM mix_quarter_country WHERE quarter_start IN (DATE '2026-04-01', DATE '2026-07-01')
), p AS (
    SELECT country,
           MAX(clicks) FILTER (WHERE quarter_start = DATE '2026-04-01') AS clicks_q2,
           MAX(clicks) FILTER (WHERE quarter_start = DATE '2026-07-01') AS clicks_q3,
           MAX(click_share) FILTER (WHERE quarter_start = DATE '2026-04-01') AS share_q2,
           MAX(click_share) FILTER (WHERE quarter_start = DATE '2026-07-01') AS share_q3,
           MAX(visit_rate) FILTER (WHERE quarter_start = DATE '2026-04-01') AS rate_q2,
           MAX(visit_rate) FILTER (WHERE quarter_start = DATE '2026-07-01') AS rate_q3
    FROM q GROUP BY country
)
SELECT country, clicks_q2, clicks_q3, share_q2, share_q3, rate_q2, rate_q3, rate_q3 - rate_q2 AS rate_change,
       share_q3 * (rate_q3 - rate_q2) AS within_effect, (share_q3 - share_q2) * rate_q2 AS mix_effect
FROM p
UNION ALL
SELECT 'ALL', SUM(clicks_q2), SUM(clicks_q3), 1, 1, SUM(share_q2 * rate_q2), SUM(share_q3 * rate_q3),
       SUM(share_q3 * rate_q3) - SUM(share_q2 * rate_q2), SUM(share_q3 * (rate_q3 - rate_q2)), SUM((share_q3 - share_q2) * rate_q2)
FROM p;
