-- 04 reconciliation: delivery x invoices x credit notes, every gap classified.
CREATE OR REPLACE TABLE recon_campaign_month AS
WITH raw AS (
    SELECT campaign_id, CAST(DATE_TRUNC('month', date) AS DATE) AS month_start, SUM(flyer_views) AS raw_views
    FROM stg_delivery_daily_raw GROUP BY ALL
), clean AS (
    SELECT campaign_id, CAST(DATE_TRUNC('month', date) AS DATE) AS month_start, SUM(flyer_views) AS clean_views
    FROM stg_delivery_daily GROUP BY ALL
), cs AS (
    SELECT campaign_id, service_month_start AS month_start, SUM(amount_eur) AS credit_service FROM stg_credit_notes GROUP BY ALL
), cp AS (
    SELECT campaign_id, posting_month_start AS month_start, SUM(amount_eur) AS credit_posted FROM stg_credit_notes GROUP BY ALL
)
SELECT c.campaign_id, c.retailer_id, r.month_start, r.raw_views, cl.clean_views, i.billable_views,
       ROUND(r.raw_views * c.price_per_1000_views_eur / 1000, 2)  AS raw_value_eur,
       ROUND(cl.clean_views * c.price_per_1000_views_eur / 1000, 2) AS clean_value_eur,
       COALESCE(i.amount_eur, 0) AS invoiced_eur,
       COALESCE(cs.credit_service, 0) AS credit_service_eur,
       COALESCE(cp.credit_posted, 0) AS credit_posted_eur
FROM raw r
JOIN stg_campaigns c USING (campaign_id)
JOIN clean cl USING (campaign_id, month_start)
LEFT JOIN stg_invoices i ON i.campaign_id = r.campaign_id AND i.service_month_start = r.month_start
LEFT JOIN cs USING (campaign_id, month_start)
LEFT JOIN cp USING (campaign_id, month_start);

-- one row per classified gap
CREATE OR REPLACE TABLE recon_gaps AS
SELECT campaign_id, retailer_id, month_start, 'tracking_duplicates' AS gap_class,
       raw_value_eur - clean_value_eur AS gap_eur, 'duplicated flyer_view batches: not billable, not revenue' AS explanation
FROM recon_campaign_month WHERE raw_value_eur - clean_value_eur > 0.01
UNION ALL
SELECT campaign_id, retailer_id, month_start, 'revenue_loss', clean_value_eur - invoiced_eur,
       'deduplicated delivery not invoiced: to investigate'
FROM recon_campaign_month WHERE ABS(clean_value_eur - invoiced_eur) > 0.02   -- 2-cent rounding tolerance
UNION ALL
SELECT n.campaign_id, n.retailer_id, n.service_month_start, 'make_good_credit', n.amount_eur,
       'credit note booked in its service month'
FROM stg_credit_notes n WHERE n.posting_month_start = n.service_month_start
UNION ALL
SELECT n.campaign_id, n.retailer_id, n.service_month_start, 'timing_difference', n.amount_eur,
       'credit note for ' || STRFTIME(n.service_month_start, '%Y-%m') || ' booked in ' || STRFTIME(n.posting_month_start, '%Y-%m')
FROM stg_credit_notes n WHERE n.posting_month_start <> n.service_month_start
UNION ALL
SELECT n.campaign_id, n.retailer_id, n.posting_month_start, 'timing_difference', -n.amount_eur,
       'credit note for ' || STRFTIME(n.service_month_start, '%Y-%m') || ' booked in ' || STRFTIME(n.posting_month_start, '%Y-%m')
FROM stg_credit_notes n WHERE n.posting_month_start <> n.service_month_start;

-- monthly close: ledger (credit notes by booking month) vs expected (credit notes by service month)
CREATE OR REPLACE TABLE recon_monthly_close AS
WITH m AS (
    SELECT month_start, SUM(raw_value_eur) AS raw_delivery_value_eur, SUM(clean_value_eur) AS clean_delivery_value_eur,
           SUM(invoiced_eur) AS invoiced_eur, SUM(credit_service_eur) AS credits_service_month_eur
    FROM recon_campaign_month GROUP BY ALL
), p AS (SELECT posting_month_start AS month_start, SUM(amount_eur) AS credits_posted_eur FROM stg_credit_notes GROUP BY ALL)
SELECT m.month_start, m.raw_delivery_value_eur, m.clean_delivery_value_eur, m.invoiced_eur,
       m.credits_service_month_eur, COALESCE(p.credits_posted_eur, 0) AS credits_posted_eur,
       m.invoiced_eur - COALESCE(p.credits_posted_eur, 0) AS ledger_net_eur,
       m.invoiced_eur - m.credits_service_month_eur AS expected_net_eur,
       m.credits_service_month_eur - COALESCE(p.credits_posted_eur, 0) AS ledger_gap_eur,
       m.raw_delivery_value_eur - m.clean_delivery_value_eur AS duplicate_value_eur
FROM m LEFT JOIN p USING (month_start)
ORDER BY m.month_start;
