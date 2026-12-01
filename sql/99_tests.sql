-- 99 tests: every row must have passed = true (src/run_sql.py fails otherwise).
SELECT 'unique campaign ids' AS test, COUNT(*) = COUNT(DISTINCT campaign_id) AS passed, CAST(COUNT(*) AS VARCHAR) AS detail FROM stg_campaigns
UNION ALL SELECT 'unique invoice ids', COUNT(*) = COUNT(DISTINCT invoice_id), CAST(COUNT(*) AS VARCHAR) FROM stg_invoices
UNION ALL SELECT 'one clean delivery row per campaign and day', COUNT(*) = COUNT(DISTINCT (campaign_id, date)), CAST(COUNT(*) AS VARCHAR) FROM stg_delivery_daily
UNION ALL SELECT 'one invoice per campaign and service month', COUNT(*) = COUNT(DISTINCT (campaign_id, service_month_start)), NULL FROM stg_invoices
UNION ALL SELECT 'no metric defined twice (same source, numerator, denominator)',
       COUNT(*) = COUNT(DISTINCT (source, numerator, COALESCE(denominator, ''))), CAST(COUNT(*) AS VARCHAR) FROM metrics_catalog
UNION ALL SELECT 'invoices = deduplicated delivery value (no unexplained gap)',
       COUNT(*) = 0, CAST(COUNT(*) AS VARCHAR) FROM recon_gaps WHERE gap_class = 'revenue_loss'
UNION ALL SELECT 'raw delivery value = invoiced + classified duplicates',
       ABS((SELECT SUM(raw_value_eur) FROM recon_campaign_month) - (SELECT SUM(invoiced_eur) FROM recon_campaign_month)
           - (SELECT SUM(gap_eur) FROM recon_gaps WHERE gap_class = 'tracking_duplicates')) < 0.05, NULL
UNION ALL SELECT 'ledger gaps fully explained by timing differences',
       ABS((SELECT SUM(ABS(ledger_gap_eur)) FROM recon_monthly_close) - (SELECT SUM(ABS(gap_eur)) FROM recon_gaps WHERE gap_class = 'timing_difference')) < 0.05, NULL
-- each simulated event is found by the pipeline
UNION ALL SELECT 'event 1: duplicates only for R041-R048, from 2026-06-10',
       (SELECT STRING_AGG(DISTINCT retailer_id, ',' ORDER BY retailer_id) FROM dq_duplicates) = 'R041,R042,R043,R044,R045,R046,R047,R048'
       AND (SELECT MIN(first_date) FROM dq_duplicates) = DATE '2026-06-10', NULL
UNION ALL SELECT 'event 2: August peak in IT present in both years (seasonal)',
       (SELECT COUNT(*) FROM yoy_august_peak WHERE country = 'IT' AND peak_uplift > 0.15) = 2, NULL
UNION ALL SELECT 'event 3: CTR is ambiguous and resolved by two named metrics',
       (SELECT COUNT(*) FROM metrics_catalog WHERE metric IN ('flyer_ctr', 'impression_ctr')) = 2, NULL
UNION ALL SELECT 'event 4: overall visit rate down Q2->Q3 2026, up in every country',
       (SELECT rate_change < 0 FROM mix_simpson WHERE country = 'ALL')
       AND (SELECT BOOL_AND(rate_change > 0) FROM mix_simpson WHERE country <> 'ALL'), NULL
UNION ALL SELECT 'event 5: leaky score looks better than the honest one',
       (SELECT auc FROM risk_model_auc WHERE model = 'v1_leaky') > (SELECT auc FROM risk_model_auc WHERE model = 'v2_known_at_d_minus_60') + 0.1, NULL
UNION ALL SELECT 'event 6: R017 October credit note classified as timing difference',
       (SELECT COUNT(*) FROM recon_gaps WHERE retailer_id = 'R017' AND gap_class = 'timing_difference') = 2, NULL
UNION ALL SELECT 'event 7: one campaign note contains an instruction-like sentence',
       (SELECT COUNT(*) FROM stg_campaign_notes WHERE LOWER(note_text) LIKE '%ignore previous instructions%') = 1, NULL
UNION ALL SELECT 'event 8: R052 is the only account to escalate',
       (SELECT STRING_AGG(retailer_id, ',') FROM risk_current WHERE recommendation = 'escalate') = 'R052', NULL;
