-- 01 staging: typing and deduplication. raw_* tables are loaded from data/*.csv by src/run_sql.py.
-- Tracking exports one batch per campaign, event type and day. A batch seen twice with the same timestamp
-- (to the second) is a duplicate: keep the first row only.
CREATE OR REPLACE TABLE stg_events AS
WITH typed AS (
    SELECT campaign_id,
           CAST(event_ts AS TIMESTAMP) AS event_ts,
           event_type,
           CAST(event_count AS BIGINT) AS event_count
    FROM raw_daily_delivery
), ranked AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY campaign_id, event_ts, event_type ORDER BY event_count) AS rn
    FROM typed
)
SELECT campaign_id, event_ts, CAST(event_ts AS DATE) AS date, event_type, event_count, rn > 1 AS is_duplicate
FROM ranked;

CREATE OR REPLACE TABLE stg_retailers AS SELECT * FROM raw_retailers;
CREATE OR REPLACE TABLE stg_campaigns AS
SELECT campaign_id, retailer_id, country, CAST(start_date AS DATE) AS start_date, CAST(end_date AS DATE) AS end_date,
       format, CAST(price_per_1000_views_eur AS DECIMAL(10, 2)) AS price_per_1000_views_eur
FROM raw_campaigns;

-- delivery per campaign and day, two versions: deduplicated (used everywhere) and raw (only to measure the issue)
CREATE OR REPLACE TABLE stg_delivery_daily_all AS
SELECT e.date, e.campaign_id, c.retailer_id, r.country, r.sector, r.region_nuts2, c.format,
       e.is_duplicate,
       SUM(e.event_count) FILTER (WHERE e.event_type = 'impression')      AS impressions,
       SUM(e.event_count) FILTER (WHERE e.event_type = 'flyer_view')      AS flyer_views,
       SUM(e.event_count) FILTER (WHERE e.event_type = 'click')           AS clicks,
       SUM(e.event_count) FILTER (WHERE e.event_type = 'store_visit_est') AS store_visits_est
FROM stg_events e
JOIN stg_campaigns c USING (campaign_id)
JOIN stg_retailers r ON r.retailer_id = c.retailer_id
GROUP BY ALL;

CREATE OR REPLACE TABLE stg_delivery_daily AS
SELECT date, campaign_id, retailer_id, country, sector, region_nuts2, format,
       COALESCE(impressions, 0) AS impressions, COALESCE(flyer_views, 0) AS flyer_views,
       COALESCE(clicks, 0) AS clicks, COALESCE(store_visits_est, 0) AS store_visits_est
FROM stg_delivery_daily_all WHERE NOT is_duplicate;

CREATE OR REPLACE TABLE stg_delivery_daily_raw AS
SELECT date, campaign_id, retailer_id, country, sector, region_nuts2, format,
       SUM(COALESCE(impressions, 0)) AS impressions, SUM(COALESCE(flyer_views, 0)) AS flyer_views,
       SUM(COALESCE(clicks, 0)) AS clicks, SUM(COALESCE(store_visits_est, 0)) AS store_visits_est
FROM stg_delivery_daily_all GROUP BY ALL;

CREATE OR REPLACE TABLE stg_invoices AS
SELECT invoice_id, campaign_id, retailer_id, CAST(service_month || '-01' AS DATE) AS service_month_start,
       CAST(billable_views AS BIGINT) AS billable_views, CAST(price_per_1000_views_eur AS DECIMAL(10, 2)) AS price_per_1000_views_eur,
       CAST(amount_eur AS DECIMAL(12, 2)) AS amount_eur, CAST(issue_date AS DATE) AS issue_date
FROM raw_invoices;

CREATE OR REPLACE TABLE stg_credit_notes AS
SELECT credit_note_id, invoice_id, campaign_id, retailer_id, CAST(service_month || '-01' AS DATE) AS service_month_start,
       CAST(amount_eur AS DECIMAL(12, 2)) AS amount_eur, CAST(booking_date AS DATE) AS booking_date,
       CAST(DATE_TRUNC('month', CAST(booking_date AS DATE)) AS DATE) AS posting_month_start, reason
FROM raw_credit_notes;

-- billing per campaign and service month (source of the finance metrics in metrics.yml)
CREATE OR REPLACE TABLE stg_billing_monthly AS
WITH cn AS (SELECT campaign_id, service_month_start, SUM(amount_eur) AS credited_eur FROM stg_credit_notes GROUP BY ALL)
SELECT i.service_month_start, i.campaign_id, i.retailer_id, r.country, r.sector, c.format,
       i.amount_eur AS invoiced_eur, COALESCE(cn.credited_eur, 0) AS credited_eur,
       i.amount_eur - COALESCE(cn.credited_eur, 0) AS net_eur
FROM stg_invoices i
JOIN stg_campaigns c USING (campaign_id)
JOIN stg_retailers r ON r.retailer_id = i.retailer_id
LEFT JOIN cn USING (campaign_id, service_month_start);

CREATE OR REPLACE TABLE stg_crm_accounts AS
SELECT contract_id, retailer_id, account_manager, CAST(contract_start AS DATE) AS contract_start,
       CAST(renewal_date AS DATE) AS renewal_date, renewal_status_final
FROM raw_crm_accounts;
CREATE OR REPLACE TABLE stg_support_tickets AS
SELECT ticket_id, retailer_id, CAST(opened_date AS DATE) AS opened_date, category FROM raw_support_tickets;
CREATE OR REPLACE TABLE stg_campaign_notes AS
SELECT note_id, campaign_id, retailer_id, CAST(note_date AS DATE) AS note_date, author_role, note_text FROM raw_campaign_notes;
CREATE OR REPLACE TABLE stg_holidays AS SELECT country, CAST(date AS DATE) AS date, name FROM raw_holidays;
CREATE OR REPLACE TABLE stg_process_catalog AS
SELECT function, process, CAST(step_no AS INTEGER) AS step_no, step, frequency, CAST(assumed_minutes AS INTEGER) AS assumed_minutes,
       CAST(error_rate AS DOUBLE) AS error_rate, CAST(automatable_share AS DOUBLE) AS automatable_share,
       CAST(risk_1to5 AS INTEGER) AS risk_1to5, CAST(feasibility_1to5 AS INTEGER) AS feasibility_1to5
FROM raw_process_catalog;
CREATE OR REPLACE TABLE stg_process_timesheets AS
SELECT CAST(date AS DATE) AS date, function, process, step, role, CAST(minutes AS INTEGER) AS minutes, CAST(rework AS BOOLEAN) AS rework
FROM raw_process_timesheets;
