# Data issues log

Each issue: what was seen, how it was found, impact, decision. Numbers 1-7 refer to the simulated events; P1-P6 are public-data issues. SIMULATED issues are part of the fictional platform;
PUBLIC DATA issues come from the Eurostat API (checked 2026-12-01).

| # | Source | Issue | Found by | Impact | Decision |
|---|---|---|---|---|---|
| 1 | SIMULATED tracking | From 10 June 2026, flyer_view export batches are duplicated (same campaign, same second, same count) for R041-R048: 1,165 duplicated rows, 9.3 million extra flyer views, €170,385 of raw "delivery value" over the period | `sql/02_data_quality.sql` (`dq_duplicates`), weekly break check | Billing on raw tracking would overcharge; a summary would read the jump as demand | Deduplicate in staging with `ROW_NUMBER() OVER (PARTITION BY campaign_id, event_ts, event_type)`; bill on deduplicated views; fix at the source |
| 1b | SIMULATED | The weekly break check (views per impression > 1.5x the trailing 4 weeks) also flags R038 once (ratio 1.51, 29 June 2026) | `dq_breaks` | False positive, no duplicate found | Kept as a heuristic; duplicates are confirmed by the exact-match check, not by the break check |
| 3 | SIMULATED definitions | "CTR" = clicks / flyer views (Sales) vs clicks / impressions (Marketing) | `metrics.yml` review | Two numbers, 14x apart, for the same question | Two named metrics (`flyer_ctr`, `impression_ctr`); "CTR" alone is ambiguous |
| 6 | SIMULATED billing | R017 credit note for October 2026 (€213.43) booked on 4 November | `sql/04_reconciliation.sql` (`recon_gaps`) | October ledger above expected net, November below | Classified `timing_difference`; not a revenue loss |
| 7 | SIMULATED CRM notes | One R029 campaign note contains an instruction-like sentence | guardrail patterns | Could steer an LLM summary | Notes wrapped as data and flagged |
| P1 | PUBLIC DATA | `prc_hicp_manr` (old food-price dataset, parameter `coicop`) stops at 2025-12 | API check | Series would end early | Use `prc_hicp_minr` with `coicop18=CP01` |
| P2 | PUBLIC DATA | `prc_hicp_minr` returns 5 units (`I25`, `I15`, `RCH_M`, `RCH_A`, `RCH_MV12MAVR`) | API check | Mixing units gives nonsense | Always filter `unit=RCH_A`; the agent refuses month-on-month or index questions |
| P3 | PUBLIC DATA | Latest food-price month: 2026-10 for IT, ES, FR, DE (the 2026-11 flash estimate was not in the response on 2026-12-01) | `data/public/food_prices.csv` | Latest month differs from what was expected | Report 2026-10 and say so |
| P4 | PUBLIC DATA | `isoc_eb_ai`: filtering `size_emp` in the URL returned 0 values; the response mixes several size classes | API check | Wrong or empty series | Filter `size_emp` in code (`GE10`, `GE250`) |
| P5 | PUBLIC DATA | `sts_trtu_m` is seasonally and calendar adjusted, revised monthly; the latest month can differ by country (all 2026-09 on extraction) | API check | No within-year seasonality to calibrate on | Used for the monthly level only; the within-year profile of the simulation is an assumption (`assumptions.md`) |
| P6 | PUBLIC DATA | Eurostat JSON-stat: `value` is keyed by the flat index of the dimension combination | `eurostat_to_df()` | Wrong decoding silently shifts values | One decoder, tested on a known case (`tests/test_public_data.py`) and on known values (IT AI 2025 = 16.4%, IT retail 2026-09 = 97.6) |

No gaps were found in campaign-day tracking (`dq_gaps` = 0).
