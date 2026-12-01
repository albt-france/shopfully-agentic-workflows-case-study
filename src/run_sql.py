"""Build the DuckDB database: load data/*.csv, run sql/01..09 in order, then sql/99_tests.sql.

    python src/run_sql.py
Output: build/platform.duckdb (rebuilt each time, not published) and output/sql_tests.csv.
"""
import os
import sys
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.agents.semantic_layer import SemanticLayer  # noqa: E402

DB = ROOT / "build" / "platform.duckdb"
OUT = ROOT / "output"
TABLES = ["retailers", "campaigns", "daily_delivery", "invoices", "credit_notes", "crm_accounts", "support_tickets",
          "campaign_notes", "process_catalog", "process_timesheets"]
PUBLIC = ["ai_adoption", "retail_volume", "food_prices", "online_buyers", "holidays"]


def generate_metrics_sql() -> None:
    sl = SemanticLayer()
    (ROOT / "sql" / "03_metrics.sql").write_text(sl.views_sql(), encoding="utf-8")
    (ROOT / "docs" / "metrics_dictionary.md").write_text(sl.dictionary_md(), encoding="utf-8")


def build(db_path: Path = DB, verbose: bool = True) -> pd.DataFrame:
    generate_metrics_sql()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = db_path.with_suffix(".tmp.duckdb")
    if tmp.exists():
        tmp.unlink()
    con = duckdb.connect(str(tmp))
    for t in TABLES:
        con.execute(f"CREATE TABLE raw_{t} AS SELECT * FROM read_csv(?, header = true, all_varchar = true)", [str(ROOT / "data" / f"{t}.csv")])
    for t in PUBLIC:
        con.execute(f"CREATE TABLE raw_{'public_' if t != 'holidays' else ''}{t} AS SELECT * FROM read_csv(?, header = true)",
                    [str(ROOT / "data" / "public" / f"{t}.csv")])
    for f in sorted((ROOT / "sql").glob("0*.sql")):
        con.execute(f.read_text(encoding="utf-8"))
    tests = con.execute((ROOT / "sql" / "99_tests.sql").read_text(encoding="utf-8")).df()
    con.close()
    if db_path.exists():
        db_path.unlink()
    os.replace(tmp, db_path)
    OUT.mkdir(exist_ok=True)
    tests.to_csv(OUT / "sql_tests.csv", index=False)
    if verbose:
        print(f"SQL tests: {int(tests.passed.sum())}/{len(tests)} passed")
        for _, r in tests[~tests.passed.astype(bool)].iterrows():
            print("  FAILED:", r.test, r.detail)
    hidden = ROOT / "data" / "_hidden_truth.csv"
    if hidden.exists() and verbose:          # local only: the answer key is never published
        print(f"hidden truth (local): {len(pd.read_csv(hidden))} events, each covered by an 'event N' test above")
    return tests


def connect(read_only: bool = True) -> duckdb.DuckDBPyConnection:
    if not DB.exists():
        build(verbose=False)
    return duckdb.connect(str(DB), read_only=read_only)


if __name__ == "__main__":
    t = build()
    sys.exit(0 if t.passed.astype(bool).all() else 1)
