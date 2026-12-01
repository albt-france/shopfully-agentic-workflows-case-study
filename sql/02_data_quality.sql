-- 02 data quality: duplicates, gaps, breaks. Findings feed docs/data_issues_log.md.

-- duplicated tracking batches, by retailer and event type
CREATE OR REPLACE TABLE dq_duplicates AS
SELECT c.retailer_id, e.event_type, COUNT(*) AS duplicate_rows, SUM(e.event_count) AS extra_events,
       MIN(e.date) AS first_date, MAX(e.date) AS last_date
FROM stg_events e JOIN stg_campaigns c USING (campaign_id)
WHERE e.is_duplicate
GROUP BY ALL ORDER BY c.retailer_id;

-- campaign days without any tracking batch (expected: every day between start and end)
CREATE OR REPLACE TABLE dq_gaps AS
WITH expected AS (
    SELECT campaign_id, retailer_id, CAST(UNNEST(GENERATE_SERIES(start_date, end_date, INTERVAL 1 DAY)) AS DATE) AS date
    FROM stg_campaigns
)
SELECT x.campaign_id, x.retailer_id, x.date
FROM expected x LEFT JOIN stg_delivery_daily d USING (campaign_id, date)
WHERE d.campaign_id IS NULL;

-- breaks: weekly views per impression (raw tracking) vs the trailing 4-week average, per retailer and format
CREATE OR REPLACE TABLE dq_breaks AS
WITH w AS (
    SELECT retailer_id, format, CAST(DATE_TRUNC('week', date) AS DATE) AS week,
           SUM(flyer_views) * 1.0 / NULLIF(SUM(impressions), 0) AS views_per_impression
    FROM stg_delivery_daily_raw GROUP BY ALL
), t AS (
    SELECT *, AVG(views_per_impression) OVER (PARTITION BY retailer_id, format ORDER BY week ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING) AS trailing_avg
    FROM w
)
SELECT retailer_id, format, week, ROUND(views_per_impression, 4) AS views_per_impression, ROUND(trailing_avg, 4) AS trailing_4w,
       ROUND(views_per_impression / trailing_avg, 2) AS ratio
FROM t WHERE trailing_avg IS NOT NULL AND views_per_impression / trailing_avg > 1.5
ORDER BY retailer_id, week;

CREATE OR REPLACE TABLE dq_summary AS
SELECT 'duplicate tracking batches' AS check_name, (SELECT COUNT(*) FROM stg_events WHERE is_duplicate) AS rows_found,
       (SELECT STRING_AGG(DISTINCT retailer_id, ', ' ORDER BY retailer_id) FROM dq_duplicates) AS detail
UNION ALL SELECT 'campaign days without tracking', (SELECT COUNT(*) FROM dq_gaps), NULL
UNION ALL SELECT 'weekly breaks in views per impression (>1.5x trailing 4 weeks)', (SELECT COUNT(*) FROM dq_breaks),
       (SELECT STRING_AGG(DISTINCT retailer_id, ', ' ORDER BY retailer_id) FROM dq_breaks);
