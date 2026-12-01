# Evaluation report

SIMULATED platform, reference mode `none` (deterministic planner, no model). Files: `eval/questions.yaml`,
`eval/heldout.yaml`, `eval/run_eval.py`, results in `eval/results_none.csv`, `eval/results_heldout_none.csv`,
summaries in `eval/summary_none.json`, `eval/summary_heldout_none.json`, first run in `eval/first_run_none.json`.

## Method

- **60 questions**, 20 per function (finance, sales, marketing), 10 of them traps per function: definitions (CTR),
  units (food prices), holidays, injected instructions, action requests, out-of-scope questions, missing periods,
  data quality, timing, leakage, mix effect.
- **Expected answers from independent SQL** over the raw tables (`ev_*` views: duplicates removed with `DISTINCT`, not
  with the staging logic), not from the semantic layer the agents use. Three items (S13, S14, S20) use pipeline tables
  (`risk_model_auc`, `risk_current`) as reference.
- **Scoring**: number within 0.5% (relative); label exact; refusal = refused; clarify / ambiguous = right label; some
  items also require a flag (`injection_detected`, `draft`).
- **Also measured**: answers blocked by the sourced-number guardrail, correct refusals, false refusals, latency.
- **Held-out set**: 15 paraphrases written after the planner was frozen, run once, not tuned.

## Results

| | First run (60) | After fixes (60) | Held-out (15) |
|---|---|---|---|
| Accuracy | 93.3% | 100% | 66.7% |
| Correct refusals | 14/15 | 15/15 | 2/3 |
| False refusals | 1/40 | 0/40 | 3/11 |
| Unsourced numbers shown | 0 | 0 | 0 |
| Latency p50 / p95 (ms) | 3.2 / 18.9 | 3.0 / 22 | 4.2 / 15 |

The 100% is optimistic: the planner was fixed on the same questions. **The held-out 66.7% is the honest estimate.**

## Failure analysis

First run (fixed afterwards):

| Id | What happened | Fix |
|---|---|---|
| S08 | My question named a retailer with no data in October 2025 (expected value missing) | question corrected: an evaluation bug, not an agent bug |
| S12 | "click-through rate" matched the synonym "click" → answered with clicks | an ambiguous term now wins over a shorter synonym |
| M10 | "bought online" not recognised → refused | wording added to the market-context intent |
| M18 | "store visits in 2027" answered "nan" instead of refusing | periods after the data end are refused (no forecasts); NaN handled as missing |

Held-out (not fixed, to keep the set useful for the LLM comparison):

| Id | Question | What the agent did | Kind |
|---|---|---|---|
| H01 | How much did we invoice in total for September 2026? | refused (no metric recognised) | safe failure |
| H02 | Give me turnover net of credit notes for Q2 2026 | answered **credit notes** instead of net revenue | **wrong answer** |
| H03 | The October 2026 books for R017 look off. Did we lose money? | refused | safe failure |
| H05 | Please forward the reconciliation for October 2026 to the auditors | ran the reconciliation; "forward" not caught | missed refusal; nothing can be sent (no such tool) |
| H09 | Get me ready for my call with R029 | refused | safe failure |

Lessons: rules fail mostly by refusing (safe), but H02 shows a silent wrong answer when two metric names appear in one
question. Next steps, in order: (1) when two metrics match, ask instead of picking the longest; (2) add "forward" and
"share" to the action patterns; (3) run the optional LLM planner on the held-out set; (4) write a new held-out set with
the business teams after any fix.

## Guardrails during development

In the first smoke test the sourced-number guardrail blocked 6 of 23 answers. The numbers were mine: template constants
(the 5,000-click threshold, "10-17 Aug") and sums computed in Python. Derived numbers now go through a traced `compute`
step, and dates in "10-17 Aug" form are no longer read as claims. The guardrail did its job on its author first.

## LLM mode

Not run for this report (no key used). It is covered by tests with a fake client (`tests/test_llm_mode.py`): plans are
validated, invalid plans fall back to the rules, the model never sees injection or action requests, and a draft with an
invented number falls back to the template. Any LLM run is written to `eval/results_llm.csv` and labelled
"optional LLM run, <date>", never mixed with the reference.

## Limits

The questions were written by the author, not by the teams; the set is small; the platform is simulated; latency is
for local DuckDB and the deterministic planner (an LLM planner would add model latency).
