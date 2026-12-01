-- 05 year-over-year and holidays: is a visit peak a campaign effect or the calendar?
CREATE OR REPLACE TABLE visits_daily_country AS
SELECT d.country, d.date, SUM(d.clicks) AS clicks, SUM(d.store_visits_est) AS visits,
       SUM(d.store_visits_est) * 1.0 / NULLIF(SUM(d.clicks), 0) AS visit_rate, ANY_VALUE(h.name) AS holiday
FROM stg_delivery_daily d
LEFT JOIN stg_holidays h ON h.country = d.country AND h.date = d.date
GROUP BY d.country, d.date;

-- visit rate around 15 August (10-17 Aug) vs the surrounding weeks (20 Jul - 6 Sep), for each year
CREATE OR REPLACE TABLE yoy_august_peak AS
WITH t AS (
    SELECT country, YEAR(date) AS year, clicks, visits,
           CASE WHEN STRFTIME(date, '%m-%d') BETWEEN '08-10' AND '08-17' THEN 'peak'
                WHEN STRFTIME(date, '%m-%d') BETWEEN '07-20' AND '09-06' THEN 'baseline' END AS win
    FROM visits_daily_country
)
SELECT country, year,
       SUM(visits) FILTER (WHERE win = 'peak') * 1.0 / SUM(clicks) FILTER (WHERE win = 'peak')         AS peak_visit_rate,
       SUM(visits) FILTER (WHERE win = 'baseline') * 1.0 / SUM(clicks) FILTER (WHERE win = 'baseline') AS baseline_visit_rate,
       (SUM(visits) FILTER (WHERE win = 'peak') * 1.0 / SUM(clicks) FILTER (WHERE win = 'peak'))
         / (SUM(visits) FILTER (WHERE win = 'baseline') * 1.0 / SUM(clicks) FILTER (WHERE win = 'baseline')) - 1 AS peak_uplift
FROM t WHERE win IS NOT NULL
GROUP BY ALL ORDER BY country, year;

-- monthly metrics by country with the same month one year earlier
CREATE OR REPLACE TABLE yoy_country_month AS
WITH m AS (
    SELECT country, CAST(DATE_TRUNC('month', date) AS DATE) AS month_start, SUM(impressions) AS impressions,
           SUM(clicks) AS clicks, SUM(store_visits_est) AS visits
    FROM stg_delivery_daily GROUP BY ALL
)
SELECT *, visits * 1.0 / NULLIF(clicks, 0) AS visit_rate,
       LAG(visits, 12) OVER (PARTITION BY country ORDER BY month_start) AS visits_prev_year,
       LAG(visits * 1.0 / NULLIF(clicks, 0), 12) OVER (PARTITION BY country ORDER BY month_start) AS visit_rate_prev_year
FROM m ORDER BY country, month_start;
