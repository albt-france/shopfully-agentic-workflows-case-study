# ShopFully: three agentic workflows for finance, sales and marketing, built to be measured before they are trusted

**[Read the report (PDF)](https://albt-france.github.io/shopfully-agentic-workflows-case-study/report/shopfully-agentic-workflows.pdf) · [Open the interactive dashboard](https://albt-france.github.io/shopfully-agentic-workflows-case-study/dashboard/)**

<sub>Fallback links in this repository: [site/report/shopfully-agentic-workflows.pdf](site/report/shopfully-agentic-workflows.pdf) · [site/dashboard/index.html](site/dashboard/index.html)</sub>

An independent case study for an AI Engineer role working as a forward deployed engineer: how to choose which finance,
sales and marketing processes to automate on a drive-to-store platform, build agents on shared read-only tools and one
semantic layer, prove they answer right, and turn what was learned into reusable platform pieces.

Real context comes from public data (Eurostat) and ShopFully's own published statements. **All platform data is simulated**:
a fictional digital-flyer and drive-to-store platform with fictional retailers (`R001`-`R060`), never presented as ShopFully.

## Key results

1. **Measured before trusted**: 60/60 on the 60-question set after fixes (first run 56/60), and **10/15 on held-out
   paraphrases written after the planner was frozen**. The second number is the honest one; the gap is the main lesson.
2. **No unsourced numbers shown**: every number in an answer must come from a tool output, otherwise the answer is blocked.
   In development the guardrail blocked 6 of my own templates.
3. **The traps are caught**: duplicated tracking not billed, a timing gap not called a loss, a holiday peak not credited
   to campaigns, two CTR definitions named apart, a Simpson effect explained, a leaky renewal score rebuilt
   (AUC 1.00 → 0.68), an instruction hidden in a campaign note ignored, and the one at-risk account (R052) escalated.
4. **Where agents help** (simulated timesheets): 238 hours a month across the 3 processes; campaign analysis and meeting
   prep carry the hours, the monthly close carries the risk. 161 hours a month is the simulated share an agent could
   take, shown as a measurement method, not a result.

![Dashboard, market context tab](docs/img/dashboard.png)

## Architecture

```mermaid
flowchart LR
    Q[Question] --> S{Safety checks}
    S -- injection / action --> R[Refusal]
    S --> P[Planner: rules by default, LLM optional]
    P -->|validated plan| A[Finance / Sales / Marketing agent]
    A --> T[Read-only tools]
    T --> SL[Semantic layer metrics.yml]
    T --> DB[(DuckDB read-only)]
    A --> G[Guardrails: sourced numbers, data wrapped, drafts]
    G --> O[Answer or DRAFT for a person]
    T -.-> TR[Traces JSONL]
```

Details: [docs/agent_design.md](docs/agent_design.md).

| Folder | Content |
|---|---|
| `src/agents/` | semantic layer, read-only tools, planners (rules, optional LLM), the three agents, guardrails, tracing, CLI |
| `sql/` | DuckDB: staging and deduplication, data quality, metrics (generated from `metrics.yml`), reconciliation, year over year and holidays, mix effect, renewal risk at D-60, market context, process priority, tests |
| `eval/` | 60 questions + 15 held-out paraphrases, runner, results |
| `tests/` | pytest: tools, semantic layer, guardrails, end-to-end per agent, LLM mode with a fake client, public-data decoding |
| `docs/` | process maps, agent design, metrics dictionary, evaluation report, guardrails and risks, rollout playbook, platform learnings, data issues log, assumptions |
| `notebooks/` | one notebook, executed end to end in mode `none` |
| `site/` | GitHub Pages: landing page, PDF report, dashboard |

## Methods

- Public data via official APIs only (Eurostat, Nager.Date, VIES), at most one request per second, neutral User-Agent.
  ShopFully figures are quoted as stated by ShopFully (website and official job ad, read 2026-12-01).
- Simulated platform (seed 42): 60 retailers, 4 countries, 18 months (2025-06 to 2026-11), 873 campaigns, invoices,
  credit notes, CRM contracts, tickets, notes and process timesheets, with 8 hidden events. Calibration and assumptions:
  [docs/assumptions.md](docs/assumptions.md).
- DuckDB SQL with CTEs and window functions; 16 SQL tests; 51 pytest tests.
- Agents: deterministic planner by default (`LLM_PROVIDER=none`), optional LLM planner through a generic chat-completions
  client; the model only proposes a plan that the code validates.
- Evaluation: expected answers from independent SQL over raw tables; first run, after-fix and held-out scores reported
  separately ([docs/evaluation_report.md](docs/evaluation_report.md)).
- AI-assisted workflow: I used Claude, mainly to write scripts faster. I drove the project: I defined the questions, chose and validated the data sources, made the analytical decisions and checked every result.

## How to rerun

Everything reruns without a key. From the repository root (Python 3.10+; Edge or Chrome for the PDF):

```
pip install -r requirements.txt
python src/collect_public.py
python src/simulate_platform.py
python src/run_sql.py
python -m pytest
python eval/run_eval.py --mode none
python eval/run_eval.py --mode none --heldout
python src/findings.py
python src/build_dashboard.py
python src/build_report.py
```

On Windows, `.\run_all.ps1` runs the whole chain (and rebuilds the notebook). Ask an agent directly:

```
python -m src.agents.cli ask --agent marketing "Did our campaigns drive the store-visit peak in Italy in August 2026?"
python -m src.agents.cli ask --agent finance "Reconcile October 2026"
python -m src.agents.cli ask --agent sales "Which accounts are at risk of not renewing?"
```

Optional LLM mode: copy `.env.example` to `.env` (never committed), set `LLM_PROVIDER=chat_completions`, `LLM_BASE_URL`,
`LLM_MODEL` and `LLM_API_KEY`, then `python eval/run_eval.py --mode llm`. Results go to `eval/results_llm.csv`, labelled
"optional LLM run, <date>", never mixed with the reference run.

## Sources and licences

| Data | Source | Use |
|---|---|---|
| AI use by enterprises | Eurostat `isoc_eb_ai` | context (page 1) |
| Retail trade volume (G47) | Eurostat `sts_trtu_m` | context, monthly level of the simulation |
| Food prices, annual rate | Eurostat `prc_hicp_minr` (unit `RCH_A`) | context, unit trap in the evaluation |
| Individuals buying online | Eurostat `isoc_ec_ib20` | context, country gaps in the simulation |
| Public holidays | Nager.Date API | simulation calendar, holiday check |
| Company registration | EU VIES service | company check (validity and name only) |

Eurostat data: reuse authorised with acknowledgement of the source (European Commission reuse policy). Extraction date:
2026-12-01; Eurostat revises some series monthly.

## Limits

- No access to ShopFully's tools or data: every internal number is simulated, on a fictional platform.
- No real users: processes, timesheets and savings are simulated; savings are a measurement method, not a result.
- The evaluation set was written by the author and the planner was fixed on it; the held-out set is small (15).
- Public data are context only; no cause is assigned to moves in retail sales, prices, online buying or AI adoption.
- No LLM run is reported; the LLM mode is covered by tests with a fake client.

---
Independent case study based on public data · not affiliated with or endorsed by ShopFully
