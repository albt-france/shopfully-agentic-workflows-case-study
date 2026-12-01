-- 07 renewal risk: features known 60 days before the renewal date (no leakage), compared with a leaky first version.
-- decided contracts: cutoff = renewal_date - 60 days; pending contracts: cutoff = as-of date (2026-11-30).
CREATE OR REPLACE TABLE retailer_daily AS
SELECT retailer_id, date, SUM(flyer_views) AS flyer_views FROM stg_delivery_daily GROUP BY ALL;

CREATE OR REPLACE TABLE risk_features AS
WITH c AS (
    SELECT *, CASE WHEN renewal_status_final IS NULL THEN DATE '2026-11-30'
                   ELSE CAST(renewal_date - INTERVAL 60 DAY AS DATE) END AS cutoff
    FROM stg_crm_accounts
), w AS (   -- weekly average views per active day, 8 weeks before the cutoff
    SELECT c.contract_id, (c.cutoff - d.date) // 7 AS weeks_back, AVG(d.flyer_views) AS views_per_day
    FROM c JOIN retailer_daily d ON d.retailer_id = c.retailer_id AND d.date > c.cutoff - 56 AND d.date <= c.cutoff
    GROUP BY ALL
), slope AS (
    SELECT contract_id, REGR_SLOPE(views_per_day, -weeks_back) / AVG(views_per_day) AS weekly_trend_8w, COUNT(*) AS weeks_observed
    FROM w GROUP BY contract_id
), v AS (
    SELECT c.contract_id,
           AVG(d.flyer_views) FILTER (WHERE d.date > c.cutoff - 56) AS views_last_8w,
           AVG(d.flyer_views) FILTER (WHERE d.date <= c.cutoff - 56) AS views_prev_8w
    FROM c JOIN retailer_daily d ON d.retailer_id = c.retailer_id AND d.date > c.cutoff - 112 AND d.date <= c.cutoff
    GROUP BY ALL
), t AS (
    SELECT c.contract_id,
           COUNT(s.ticket_id) FILTER (WHERE s.opened_date > c.cutoff - 60 AND s.opened_date <= c.cutoff) AS tickets_60d,
           COUNT(s.ticket_id) AS tickets_all_time            -- includes tickets AFTER the cutoff: leaky
    FROM c LEFT JOIN stg_support_tickets s ON s.retailer_id = c.retailer_id
    GROUP BY ALL
)
SELECT c.contract_id, c.retailer_id, c.account_manager, c.renewal_date, c.cutoff, c.renewal_status_final,
       c.renewal_date - c.cutoff AS days_to_renewal,
       v.views_last_8w, v.views_prev_8w, v.views_last_8w / NULLIF(v.views_prev_8w, 0) - 1 AS views_change_8w,
       COALESCE(slope.weekly_trend_8w, 0) AS weekly_trend_8w, t.tickets_60d, t.tickets_all_time,
       -- v1 (leaky): uses the final renewal status and tickets from the whole history
       0.6 * CASE WHEN c.renewal_status_final = 'not_renewed' THEN 1 ELSE 0 END + 0.4 * LEAST(t.tickets_all_time / 15.0, 1) AS score_v1,
       -- v2: only what was known at the cutoff
       GREATEST(-COALESCE(slope.weekly_trend_8w, 0), 0) * 10 + 0.25 * t.tickets_60d
         + GREATEST(-COALESCE(v.views_last_8w / NULLIF(v.views_prev_8w, 0) - 1, 0), 0) AS score_v2
FROM c LEFT JOIN v USING (contract_id) LEFT JOIN slope USING (contract_id) LEFT JOIN t USING (contract_id);

-- AUC (probability that a lost contract scores above a renewed one), on decided contracts
CREATE OR REPLACE TABLE risk_model_auc AS
WITH d AS (SELECT * FROM risk_features WHERE renewal_status_final IS NOT NULL),
pairs AS (
    SELECT p.score_v1 AS p1, n.score_v1 AS n1, p.score_v2 AS p2, n.score_v2 AS n2
    FROM d p JOIN d n ON p.renewal_status_final = 'not_renewed' AND n.renewal_status_final = 'renewed'
)
SELECT 'v1_leaky' AS model, AVG(CASE WHEN p1 > n1 THEN 1 WHEN p1 = n1 THEN 0.5 ELSE 0 END) AS auc,
       (SELECT COUNT(*) FROM d) AS contracts, (SELECT COUNT(*) FROM d WHERE renewal_status_final = 'not_renewed') AS lost
FROM pairs
UNION ALL
SELECT 'v2_known_at_d_minus_60', AVG(CASE WHEN p2 > n2 THEN 1 WHEN p2 = n2 THEN 0.5 ELSE 0 END),
       (SELECT COUNT(*) FROM d), (SELECT COUNT(*) FROM d WHERE renewal_status_final = 'not_renewed')
FROM pairs;

-- accounts to raise now: pending renewals, scored as of 2026-11-30
CREATE OR REPLACE TABLE risk_current AS
SELECT retailer_id, account_manager, renewal_date, days_to_renewal, views_change_8w, weekly_trend_8w, tickets_60d, score_v2,
       CASE WHEN weekly_trend_8w <= -0.04 AND tickets_60d >= 3 AND days_to_renewal <= 60 THEN 'escalate'
            WHEN score_v2 >= 1 THEN 'watch' ELSE 'ok' END AS recommendation
FROM risk_features WHERE renewal_status_final IS NULL
ORDER BY (recommendation = 'escalate') DESC, score_v2 DESC;
