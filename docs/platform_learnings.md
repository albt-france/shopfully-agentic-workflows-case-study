# Platform learnings: what goes back into the AI platform, by value

ILLUSTRATIVE. The agents themselves are thin (about 100-150 lines each). What took the time, and what the next embedded
project can reuse, sits underneath.

1. **Semantic layer (`data/metrics.yml` + `semantic_layer.py`)**. One definition per metric, owner, unit, synonyms, and a
   list of ambiguous terms. Highest value: without it, two agents give two numbers for the same question (CTR: 5.59% vs
   0.39% for the same retailer and month). Each new team adds its metrics here first.
2. **Read-only tool kit (`tools.py`)**. `query_metrics`, `compare_periods`, `reconcile`, `lookup`, named SQL templates,
   `draft_summary`, `compute`. Security properties come for free: read-only connection, no external access, whitelists,
   bound parameters, row cap, tracing.
3. **Guardrails (`guardrails.py`)**. Sourced-number check, untrusted-text wrapper with injection patterns, action-request
   refusal, draft label. Shared by every agent; tested once.
4. **Evaluation harness (`eval/`)**. Question sets with expected answers from independent SQL, trap categories, held-out
   set, scores by function and trap type, first-run vs fixed vs held-out reporting. Reusable as is for any new agent.
5. **Tracing (`tracing.py`)**. JSONL per tool call and answer, no free text. Enough to debug, review weekly and measure
   latency; small enough to keep.
6. **Planner interface (`planner_rules.py`, `planner_llm.py`)**. A closed plan format (intent + arguments) that a rule set
   or a model can fill, always validated by code. Lets the platform swap or compare planners without touching tools.
7. **Data-quality checks (`sql/02_data_quality.sql`)** and the data-issues log: duplicates, gaps, breaks. Agents are only
   as right as the tables they read.

## What I would change next on the platform

- Ask for clarification when two metrics match one question (held-out H02).
- Add "forward" and "share" to the action patterns (held-out H05).
- Compare the optional LLM planner with the rules on the held-out set; keep the rules as the fallback.
- Per-team access control on views, and a retention rule for traces.
