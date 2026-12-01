# Rebuild everything in mode none (no key needed). Run from the repository root:  .\run_all.ps1
$ErrorActionPreference = "Stop"
python src/collect_public.py        # public data (Eurostat, Nager.Date, VIES check), 1 request per second
python src/simulate_platform.py     # fictional platform, seed 42
python src/run_sql.py               # DuckDB build + SQL tests
python -m pytest                    # unit and end-to-end tests
python eval/run_eval.py --mode none
python eval/run_eval.py --mode none --heldout
python src/findings.py              # every number used in the report
python src/build_dashboard.py       # site/dashboard/index.html
python src/build_report.py          # site/report/shopfully-agentic-workflows.pdf (needs Edge or Chrome)
python src/build_notebook.py        # notebooks/agentic_workflows.ipynb, executed
