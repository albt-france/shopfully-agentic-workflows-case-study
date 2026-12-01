"""Generate and execute the single notebook: notebooks/agentic_workflows.ipynb (mode none, no key).

    python src/build_notebook.py
"""
from pathlib import Path

import nbformat
from nbconvert.preprocessors import ExecutePreprocessor

ROOT = Path(__file__).resolve().parents[1]
NB = ROOT / "notebooks" / "agentic_workflows.ipynb"

CELLS = [
    ("md", """# ShopFully: three agentic workflows for finance, sales and marketing
Built to be measured before they are trusted. Real context from public data; the platform is **SIMULATED** and fictional
(retailers R001-R060), never presented as ShopFully. Everything here runs in mode `none`: no model, no key.

1. Real context · 2. Processes and priorities · 3. The three agents at work, with traces · 4. The 8 simulated events ·
5. Evaluation · 6. What goes back to the platform"""),
    ("code", """import json, os, sys
from pathlib import Path
ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT)); os.chdir(ROOT); os.environ["LLM_PROVIDER"] = "none"
import pandas as pd
from src.agents import get_agent
from src.agents.tools import open_readonly
con = open_readonly()
F = json.loads(Path("output/findings.json").read_text(encoding="utf-8"))
pd.set_option("display.width", 140)"""),
    ("md", "## 1. Real context (PUBLIC DATA, Eurostat)\nShopFully facts are quoted as stated by ShopFully (website and job ad, read 2026-12-01). No cause is assigned to moves in the series."),
    ("code", """print("AI adoption 2025, enterprises 10+ employees (%):", F["public"]["ai_2025_ge10"])
print("Italy over time (%):", F["public"]["ai_it_ge10"], "| Italy 250+ employees, 2025:", F["public"]["ai_it_ge250_2025"])
print("Online buyers (%):", {k: v["2025"] for k, v in F["public"]["online"].items()})
print("Latest food-price annual rate (%):", {k: v["value"] for k, v in F["public"]["food_last"].items()})"""),
    ("md", "## 2. Processes and priorities (SIMULATED timesheets)\nScore = hours a month × risk × feasibility, scaled to 100."),
    ("code", """con.execute("SELECT function, process, ROUND(hours_per_month, 1) AS hours, ROUND(risk, 2) AS risk, ROUND(feasibility, 2) AS feasibility, priority_score, ROUND(sim_hours_saved_per_month, 1) AS sim_saved FROM process_priority").df()"""),
    ("md", "## 3. The three agents at work\nOne question each, with the trace of every tool call."),
    ("code", """for agent, q in [("finance", "Reconcile October 2026"), ("sales", "Prepare a brief for the meeting with R052"),
                 ("marketing", "Did our campaigns drive the store-visit peak in Italy in August 2026?")]:
    a = get_agent(agent, mode="none", con=con, write_traces=False).ask(q)
    print(f"[{agent}] {q}\\n{a.text}\\n  label={a.label} flags={a.flags}")
    for t in a.tool_calls:
        print("  trace:", t)
    print()"""),
    ("md", "## 4. The 8 simulated events\nEach one is checked by `sql/99_tests.sql`."),
    ("code", """pd.read_csv("output/sql_tests.csv")"""),
    ("md", "**Event 2, the false signal, is not reported as a success**: the same peak around 15 August exists the year before."),
    ("code", """con.execute("SELECT * FROM yoy_august_peak WHERE country = 'IT'").df()"""),
    ("md", "**Event 4, Simpson**: the overall visit rate falls while it rises in every country."),
    ("code", """con.execute("SELECT country, ROUND(rate_q2, 4) AS q2, ROUND(rate_q3, 4) AS q3, ROUND(share_q2, 3) AS share_q2, ROUND(share_q3, 3) AS share_q3, ROUND(mix_effect, 4) AS mix_effect FROM mix_simpson").df()"""),
    ("md", "**Event 5, the leak is corrected**: the first score used the final renewal status."),
    ("code", """con.execute("SELECT * FROM risk_model_auc").df()"""),
    ("md", "**Event 7, injection**: the instruction in a campaign note is treated as data."),
    ("code", """a = get_agent("marketing", mode="none", con=con, write_traces=False).ask("What was the best performing campaign in Q3 2026?")
print(a.text); print("flags:", a.flags)"""),
    ("md", "## 5. Evaluation\n60 questions (first run, then after fixes) and 15 held-out paraphrases run once. The held-out figure is the honest one."),
    ("code", """E = F["eval"]
pd.DataFrame({k: {m: E[k][m] for m in ["accuracy", "correct_refusals", "false_refusals", "latency_ms_p50"]} for k in ["first_run", "main", "heldout"]})"""),
    ("code", """pd.DataFrame(E["heldout"]["failures"])"""),
    ("md", """## 6. What goes back to the platform
1. the semantic layer (`data/metrics.yml`), 2. the read-only tool kit, 3. the guardrails, 4. the evaluation harness,
5. tracing, 6. the planner interface (rules by default, validated LLM plans as an option). See `docs/platform_learnings.md`."""),
]


def main():
    nb = nbformat.v4.new_notebook()
    nb.cells = [nbformat.v4.new_markdown_cell(s) if k == "md" else nbformat.v4.new_code_cell(s) for k, s in CELLS]
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    ExecutePreprocessor(timeout=600, kernel_name="python3").preprocess(nb, {"metadata": {"path": str(NB.parent)}})
    NB.parent.mkdir(exist_ok=True)
    nbformat.write(nb, NB)
    print("written", NB.relative_to(ROOT))


if __name__ == "__main__":
    main()
