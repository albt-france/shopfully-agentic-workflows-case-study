-- 08 market context (PUBLIC DATA, Eurostat): tidy tables used by the report and by the marketing agent.
CREATE OR REPLACE TABLE mkt_ai_adoption AS
SELECT geo AS country, CAST(time AS INTEGER) AS year, size_emp, value AS pct_enterprises
FROM raw_public_ai_adoption;
CREATE OR REPLACE TABLE mkt_retail_volume AS
SELECT geo AS country, CAST(time || '-01' AS DATE) AS month_start, value AS index_2021_100 FROM raw_public_retail_volume;
CREATE OR REPLACE TABLE mkt_food_prices AS   -- annual rate of change only (unit RCH_A)
SELECT geo AS country, CAST(time || '-01' AS DATE) AS month_start, value AS annual_rate_pct FROM raw_public_food_prices;
CREATE OR REPLACE TABLE mkt_online_buyers AS
SELECT geo AS country, CAST(time AS INTEGER) AS year, value AS pct_individuals FROM raw_public_online_buyers;

CREATE OR REPLACE TABLE mkt_retail_change AS
SELECT country, month_start, index_2021_100,
       index_2021_100 / LAG(index_2021_100, 12) OVER (PARTITION BY country ORDER BY month_start) - 1 AS yoy_change
FROM mkt_retail_volume;
