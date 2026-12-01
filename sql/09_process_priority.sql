-- 09 process map and prioritisation (SIMULATED timesheets, before automation).
-- priority = volume x time (hours per month) x risk x feasibility; simulated savings = hours x automatable share.
CREATE OR REPLACE TABLE process_steps AS
WITH n AS (SELECT COUNT(DISTINCT DATE_TRUNC('month', date)) AS months FROM stg_process_timesheets),
t AS (
    SELECT function, process, step, COUNT(*) AS occurrences, SUM(minutes) / 60.0 AS hours, AVG(CAST(rework AS INTEGER)) AS rework_rate
    FROM stg_process_timesheets GROUP BY ALL
)
SELECT t.function, t.process, c.step_no, t.step, t.occurrences / n.months AS occurrences_per_month,
       t.hours / n.months AS hours_per_month, t.rework_rate, c.risk_1to5, c.feasibility_1to5, c.automatable_share,
       t.hours / n.months * c.automatable_share AS sim_hours_saved_per_month
FROM t CROSS JOIN n JOIN stg_process_catalog c USING (process, step)
ORDER BY t.function, c.step_no;

CREATE OR REPLACE TABLE process_priority AS
WITH p AS (
    SELECT function, process, SUM(hours_per_month) AS hours_per_month,
           SUM(hours_per_month * risk_1to5) / SUM(hours_per_month) AS risk,
           SUM(hours_per_month * feasibility_1to5) / SUM(hours_per_month) AS feasibility,
           SUM(hours_per_month * rework_rate) / SUM(hours_per_month) AS rework_rate,
           SUM(sim_hours_saved_per_month) AS sim_hours_saved_per_month
    FROM process_steps GROUP BY ALL
)
SELECT *, hours_per_month * risk / 5 * feasibility / 5 AS raw_score,
       ROUND(100 * hours_per_month * risk * feasibility / MAX(hours_per_month * risk * feasibility) OVER (), 0) AS priority_score
FROM p ORDER BY priority_score DESC;
