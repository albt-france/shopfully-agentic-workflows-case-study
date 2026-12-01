# Agent design

Three thin agents on one shared, read-only foundation. The default mode needs no model and no key.

```mermaid
flowchart LR
    Q[Question from a team] --> S{Safety checks<br/>injection · action request}
    S -- refused --> R[Refusal, explained]
    S --> P[Planner<br/>rules by default · LLM optional]
    P -->|validated plan: intent + arguments| A[Finance / Sales / Marketing agent]
    A --> T[Read-only tools<br/>query_metrics · compare_periods · reconcile · lookup · SQL templates · draft_summary]
    T --> SL[Semantic layer<br/>data/metrics.yml]
    T --> DB[(DuckDB, read-only<br/>whitelisted views)]
    A --> G[Guardrails<br/>sourced numbers · data wrapped · draft label]
    G --> O[Answer or DRAFT for a person]
    T -. every call .-> TR[Traces JSONL]
    G -. every answer .-> TR
```

## Components (`src/agents/`)

| File | Role |
|---|---|
| `semantic_layer.py` | Reads `data/metrics.yml`; turns a metric request into parameterised SQL; generates `sql/03_metrics.sql` and `docs/metrics_dictionary.md`; raises on ambiguous terms ("CTR"). |
| `tools.py` | Read-only tools. DuckDB opened `read_only=True` with external access disabled; SELECT/WITH only; one statement; whitelisted views; bound parameters; 10,000-row cap; every call traced. `compute()` records any number derived in code. |
| `planner_rules.py` | Deterministic planner: regular expressions for periods, retailers, countries, groupings, metrics and intents. Unknown → refusal. Future periods → refusal (no forecasts). |
| `planner_llm.py` | Optional. The model proposes a JSON plan from a closed list of intents and metrics; the code validates it and falls back to the rules. Safety checks run before the model sees the question. The model never writes SQL. |
| `llm_client.py` | Generic chat-completions client over `requests`, configured only by `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`. The only module that can open a network connection. |
| `base.py` | Plan → tools → templated answer → guardrails → trace. A tool error becomes a refusal, never a guess. |
| `finance_agent.py` | reconcile, gap_explain, duplicates_explain, close_commentary (draft). |
| `sales_agent.py` | account_brief, at_risk, risk_model_quality. |
| `marketing_agent.py` | market_context, holiday_check, best_campaign, mix_explain. |
| `guardrails.py` | Sourced-number check, untrusted-text wrapper and injection patterns, action-request patterns, draft label. |
| `tracing.py` | One JSONL line per tool call (tool, safe parameters, rows, ms, status) and per answer (intent, refused, flags). No free text. |
| `cli.py` | `python -m src.agents.cli ask --agent marketing "..."` |

Common intents (all agents): metric_value, compare (two periods or year over year), top_n, ambiguous_metric, need_period,
refuse_action, refuse_injection, out_of_scope. Each agent only accepts its own metrics: the sales agent refuses revenue
questions, the finance agent refuses impression CTR.

## Why a deterministic planner by default

It makes the reference run reproducible, free and testable in CI, and it gives the LLM planner a baseline to beat on the
held-out set. The held-out result (10/15) shows the limit of rules on unseen wording: that is where a model adds value,
behind the same validated plan format.

## Example trace (mode none)

```
lookup(view=yoy_august_peak, filters={'country': 'IT'}, limit=50) -> 2 rows, 1.2 ms
```

Traces from LLM runs (`traces/llm_*.jsonl`) stay local.
