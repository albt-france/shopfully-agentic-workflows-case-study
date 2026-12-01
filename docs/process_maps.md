# Process maps and prioritisation

SIMULATED. The three processes below are what an embedded AI engineer would map in week 1 with each team. The timesheets
(`data/process_timesheets.csv`) are simulated for a fictional drive-to-store platform; the steps, error types and scores
are assumptions written to be checked with the real teams, not ShopFully data.

Priority score = hours a month (volume × time) × risk (1-5) × feasibility (1-5), scaled so the top process = 100
(`sql/09_process_priority.sql`). Risk = cost of a wrong output; feasibility = how much of the step can be done from
structured data with read-only tools.

| Process | Function | Hours / month | Risk | Feasibility | Score | Simulated hours an agent could take |
|---|---|---|---|---|---|---|
| Campaign analysis | Marketing | 103 | 3.1 | 4.2 | 100 | 73 |
| Account meeting preparation | Sales | 107 | 2.8 | 4.2 | 94 | 71 |
| Monthly revenue close | Finance | 28 | 4.5 | 3.7 | 34 | 17 |

Total: 238 hours a month today, 161 hours an agent could take (simulated; see `rollout_playbook.md` for how it would be measured).

## 1. Monthly revenue close (Finance)

| # | Step | Occurrences / month | Hours / month | Rework | Risk | Feasibility | Agent share (assumed) |
|---|---|---|---|---|---|---|---|
| 1 | Export delivery and billing data | 3 | 3.9 | 11% | 3 | 5 | 90% |
| 2 | Match invoices and credit notes to delivery | 3 | 11.7 | 6% | 5 | 4 | 70% |
| 3 | Investigate and classify gaps | 3 | 7.9 | 15% | 5 | 3 | 50% |
| 4 | Draft close commentary | 1 | 2.9 | 11% | 3 | 4 | 60% |
| 5 | Review and sign-off | 1 | 1.9 | 0% | 4 | 1 | 0% (stays human) |

Frequent errors: billing on raw tracking (duplicated events), treating a credit note booked in another month as a revenue
loss, unexplained rounding gaps. **Agent**: `finance_agent.py` (reconcile, classify gaps, draft commentary for sign-off).

## 2. Account meeting preparation (Sales)

| # | Step | Occurrences / month | Hours / month | Rework | Risk | Feasibility | Agent share (assumed) |
|---|---|---|---|---|---|---|---|
| 1 | Pull campaign results for the account | 59 | 33.6 | 10% | 2 | 5 | 90% |
| 2 | Read support tickets and notes | 60 | 19.5 | 4% | 3 | 4 | 60% |
| 3 | Build the account brief | 60 | 39.5 | 9% | 3 | 4 | 60% |
| 4 | Spot renewal risk and upsell | 60 | 14.4 | 20% | 4 | 3 | 40% |

Frequent errors: quoting "CTR" with the wrong definition, missing a renewal date, scoring risk with information that was
not available yet. **Agent**: `sales_agent.py` (account brief, pending renewals ranked by risk, score quality).

## 3. Campaign analysis (Marketing)

| # | Step | Occurrences / month | Hours / month | Rework | Risk | Feasibility | Agent share (assumed) |
|---|---|---|---|---|---|---|---|
| 1 | Pull campaign metrics | 48.5 | 23.9 | 11% | 2 | 5 | 90% |
| 2 | Compare with last year and benchmarks | 48.5 | 35.6 | 14% | 4 | 4 | 70% |
| 3 | Check holidays and data anomalies | 48.5 | 20.0 | 25% | 4 | 4 | 60% |
| 4 | Write the campaign summary | 48.5 | 23.6 | 5% | 2 | 4 | 60% |

Frequent errors: crediting a campaign with a holiday peak, reading a mix effect as a performance drop, using another
team's metric definition. **Agent**: `marketing_agent.py` (metrics, year-over-year, holiday check, mix effect, public context).

## Reading the scores

Marketing and sales carry the hours; finance carries the risk with fewer hours. The recommendation is therefore one pilot
on hours (campaign analysis or meeting prep) and the close in shadow mode, because a wrong close costs more than a slow one.
