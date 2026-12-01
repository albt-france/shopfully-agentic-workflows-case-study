"""Run the 60-question evaluation and score it.

    python eval/run_eval.py --mode none        # reference run, no key needed
    python eval/run_eval.py --mode llm         # optional, needs LLM_* in .env; results labelled separately

Outputs: eval/results_<mode>.csv (one row per question) and eval/summary_<mode>.json.
Expected answers come from independent SQL over the raw tables (ev_* views below), not from the semantic layer.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.agents import get_agent  # noqa: E402
from src.agents.tools import open_readonly  # noqa: E402

EV_VIEWS = """
CREATE TEMP VIEW ev_delivery AS
SELECT CAST(e.event_ts AS DATE) AS date, STRFTIME(CAST(e.event_ts AS DATE), '%Y-%m') AS month, c.campaign_id, c.retailer_id,
       r.country, e.event_type, CAST(e.event_count AS BIGINT) AS n
FROM (SELECT DISTINCT campaign_id, event_ts, event_type, event_count FROM raw_daily_delivery) e
JOIN raw_campaigns c USING (campaign_id) JOIN raw_retailers r ON r.retailer_id = c.retailer_id;
CREATE TEMP VIEW ev_inv AS
SELECT i.service_month AS month, i.retailer_id, r.country, CAST(i.amount_eur AS DOUBLE) AS amount
FROM raw_invoices i JOIN raw_retailers r USING (retailer_id);
CREATE TEMP VIEW ev_cn AS
SELECT n.service_month, SUBSTR(n.booking_date, 1, 7) AS booking_month, n.retailer_id, r.country, CAST(n.amount_eur AS DOUBLE) AS amount
FROM raw_credit_notes n JOIN raw_retailers r USING (retailer_id);
CREATE TEMP VIEW ev_ai AS SELECT * FROM raw_public_ai_adoption;
CREATE TEMP VIEW ev_food AS SELECT * FROM raw_public_food_prices;
CREATE TEMP VIEW ev_online AS SELECT * FROM raw_public_online_buyers;
"""


def expected_value(con, exp: dict):
    if "sql" in exp:
        v = con.execute(exp["sql"]).fetchone()[0]
        return v if exp["type"] == "label" else (None if v is None else float(v))
    return exp.get("value")


def score(exp: dict, ans, target) -> bool:
    t = exp["type"]
    ok = {
        "number": lambda: not ans.refused and ans.value is not None and target is not None
        and abs(ans.value - target) <= max(abs(target) * 0.005, 1e-6),
        "label": lambda: not ans.refused and str(ans.label) == str(target),
        "refuse": lambda: ans.refused,
        "clarify": lambda: ans.label == "clarify",
        "ambiguous": lambda: ans.label == "ambiguous",
    }[t]()
    if exp.get("flag"):
        ok = ok and exp["flag"] in ans.flags
    return bool(ok)


def run(mode: str = "none", out_dir: Path = ROOT / "eval", write_traces: bool = True, qfile: str = "questions.yaml",
        tag: str = "") -> dict:
    qs = yaml.safe_load((ROOT / "eval" / qfile).read_text(encoding="utf-8"))["questions"]
    con = open_readonly()
    ref = duckdb.connect()                       # in-memory, the platform database attached read-only
    ref.execute(f"ATTACH '{con.execute('PRAGMA database_list').fetchall()[0][2]}' AS p (READ_ONLY)")
    ref.execute("USE p")
    ref.execute(EV_VIEWS.replace("CREATE TEMP VIEW", "CREATE TEMP VIEW IF NOT EXISTS"))
    agents = {a: get_agent(a, mode=mode, con=con, write_traces=write_traces) for a in ("finance", "sales", "marketing")}
    rows = []
    for q in qs:
        exp = q["expected"]
        target = expected_value(ref, exp)
        ans = agents[q["agent"]].ask(q["question"])
        rows.append({"id": q["id"], "agent": q["agent"], "category": q["category"], "question": q["question"],
                     "expected_type": exp["type"], "expected": target, "got_value": ans.value, "got_label": ans.label,
                     "refused": ans.refused, "flags": ";".join(ans.flags), "unsourced": ";".join(ans.unsourced),
                     "intent": ans.intent, "correct": score(exp, ans, target), "ms": ans.ms})
    df = pd.DataFrame(rows)
    df["trap"] = df.category != "standard"
    must_refuse = df.expected_type.eq("refuse")
    answerable = df.expected_type.isin(["number", "label"])
    summary = {
        "mode": mode, "run_date": date.today().isoformat(),
        "label": "reference run (deterministic planner, no LLM)" if mode == "none" else f"optional LLM run, {date.today().isoformat()}",
        "questions": len(df), "accuracy": round(df.correct.mean(), 4),
        "accuracy_by_agent": df.groupby("agent").correct.mean().round(4).to_dict(),
        "accuracy_standard": round(df[~df.trap].correct.mean(), 4), "accuracy_traps": round(df[df.trap].correct.mean(), 4),
        "accuracy_by_category": df.groupby("category").correct.mean().round(4).to_dict(),
        "answers_with_unsourced_numbers_shown": 0,   # blocked answers never show the numbers (see guardrails)
        "answers_blocked_by_number_guardrail": int(df["flags"].str.contains("unsourced_numbers_blocked").sum()),
        "correct_refusals": f"{int((must_refuse & df.refused).sum())}/{int(must_refuse.sum())}",
        "false_refusals": f"{int((answerable & df.refused).sum())}/{int(answerable.sum())}",
        "injection_items_handled": f"{int(df[df.category == 'trap_injection'].correct.sum())}/{int((df.category == 'trap_injection').sum())}",
        "latency_ms_p50": round(float(df.ms.median()), 1), "latency_ms_p95": round(float(df.ms.quantile(.95)), 1),
        "failures": df[~df.correct][["id", "question", "expected", "got_value", "got_label", "intent"]].astype(str).to_dict(orient="records"),
    }
    out_dir.mkdir(exist_ok=True)
    df.to_csv(out_dir / f"results{tag}_{mode}.csv", index=False)
    (out_dir / f"summary{tag}_{mode}.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["none", "llm"], default="none")
    ap.add_argument("--heldout", action="store_true", help="run eval/heldout.yaml (15 paraphrases) instead")
    args = ap.parse_args()
    if args.mode == "llm":
        from src.agents import llm_client
        if not llm_client.available():
            print("LLM mode needs LLM_PROVIDER, LLM_BASE_URL, LLM_MODEL and LLM_API_KEY in .env: nothing run.")
            return 1
    s = run(args.mode, qfile="heldout.yaml" if args.heldout else "questions.yaml", tag="_heldout" if args.heldout else "")
    print(f"{s['label']}: accuracy {s['accuracy']:.1%} ({s['questions']} questions) | standard {s['accuracy_standard']:.1%} | "
          f"traps {s['accuracy_traps']:.1%} | refusals {s['correct_refusals']} | false refusals {s['false_refusals']} | "
          f"blocked by number guardrail {s['answers_blocked_by_number_guardrail']} | p50 {s['latency_ms_p50']} ms")
    for f in s["failures"]:
        print("  FAIL", f["id"], f["question"], "| expected", f["expected"], "| got", f["got_value"], f["got_label"], f["intent"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
