-- 03 metrics: GENERATED from data/metrics.yml by src/agents/semantic_layer.py. Do not edit by hand.

CREATE OR REPLACE VIEW metrics_delivery_monthly AS
SELECT CAST(DATE_TRUNC('month', date) AS DATE) AS month_start, retailer_id, country, sector, format, region_nuts2,
    SUM(impressions) AS impressions,
    SUM(flyer_views) AS flyer_views,
    SUM(clicks) AS clicks,
    SUM(store_visits_est) AS store_visits,
    SUM(clicks) * 1.0 / NULLIF(SUM(flyer_views), 0) AS flyer_ctr,
    SUM(clicks) * 1.0 / NULLIF(SUM(impressions), 0) AS impression_ctr,
    SUM(flyer_views) * 1.0 / NULLIF(SUM(impressions), 0) AS view_rate,
    SUM(store_visits_est) * 1.0 / NULLIF(SUM(clicks), 0) AS visit_rate
FROM stg_delivery_daily
GROUP BY ALL;

CREATE OR REPLACE VIEW metrics_billing_monthly AS
SELECT CAST(DATE_TRUNC('month', service_month_start) AS DATE) AS month_start, retailer_id, country, sector, format,
    SUM(invoiced_eur) AS invoiced_revenue,
    SUM(credited_eur) AS credit_notes,
    SUM(net_eur) AS net_revenue
FROM stg_billing_monthly
GROUP BY ALL;

CREATE OR REPLACE TABLE metrics_catalog AS SELECT * FROM (VALUES
    ('impressions', 'Impressions', 'sum', 'delivery', 'impressions', NULL, 'count', 'Marketing', 'Number of times a flyer or offer was displayed in a feed.'),
    ('flyer_views', 'Flyer views', 'sum', 'delivery', 'flyer_views', NULL, 'count', 'Sales', 'Number of times a digital flyer was opened (deduplicated tracking events).'),
    ('clicks', 'Clicks', 'sum', 'delivery', 'clicks', NULL, 'count', 'Marketing', 'Clicks on an offer, a store locator or a store page inside a flyer.'),
    ('store_visits', 'Estimated store visits', 'sum', 'delivery', 'store_visits_est', NULL, 'count', 'Marketing', 'Modelled store visits attributed to the campaign (an estimate, not a count of people).'),
    ('flyer_ctr', 'Flyer CTR (sales definition)', 'ratio', 'delivery', 'clicks', 'flyer_views', 'percent', 'Sales', 'Clicks divided by flyer views. Used by Sales in account reviews.'),
    ('impression_ctr', 'Impression CTR (marketing definition)', 'ratio', 'delivery', 'clicks', 'impressions', 'percent', 'Marketing', 'Clicks divided by impressions. Used by Marketing in campaign analysis.'),
    ('view_rate', 'View rate', 'ratio', 'delivery', 'flyer_views', 'impressions', 'percent', 'Marketing', 'Flyer views divided by impressions.'),
    ('visit_rate', 'Visit rate', 'ratio', 'delivery', 'store_visits_est', 'clicks', 'percent', 'Marketing', 'Estimated store visits divided by clicks.'),
    ('invoiced_revenue', 'Invoiced revenue', 'sum', 'billing', 'invoiced_eur', NULL, 'eur', 'Finance', 'Invoiced amount for the service month, before credit notes (EUR).'),
    ('credit_notes', 'Credit notes', 'sum', 'billing', 'credited_eur', NULL, 'eur', 'Finance', 'Credit notes for the service month (EUR, positive amounts), whatever the month they were booked in.'),
    ('net_revenue', 'Net revenue', 'sum', 'billing', 'net_eur', NULL, 'eur', 'Finance', 'Invoiced revenue minus credit notes, by service month (EUR).')
) AS t(metric, label, type, source, numerator, denominator, unit, owner, description);
