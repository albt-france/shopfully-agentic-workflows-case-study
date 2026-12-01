"""Every number used by the report, the dashboard and the README, computed once: output/findings.json.

    python src/findings.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.agents import get_agent  # noqa: E402
from src.agents.tools import open_readonly  # noqa: E402

OUT = ROOT / "output"
PUB = ROOT / "data" / "public"

COMPANY = {  # as stated by ShopFully, read in a browser on 2026-12-01 (the site is not collected by script)
    "read_on": "2026-12-01",
    "site_url": "https://shopfully.com/",
    "site": ["200M shoppers", "25 countries", "450 digital retail experts", "500 top clients", "The Leader in Drive To Store"],
    "job_ad": ["joined the North American group Flipp in 2024", "400 million households", "over 1,000 top retailers and brands across 27 markets",
               "450 people of 30 different nationalities"],
    "job_missions": ["contribute to the AI strategy and the AI platform",
                     "work as a forward deployed engineer embedded with product, finance, sales and marketing to bring agentic methods into their processes",
                     "bring what is learned back into the platform",
                     "ship quality code that holds up in production, with a product mindset (user impact, business value)"],
    "registry_check": "company VAT registration shown on the website checked in the EU VIES service on 2026-12-01: valid, registered in Milan",
}


def q(con, sql):
    return con.execute(sql).df()


def records(df):
    return json.loads(df.to_json(orient="records", date_format="iso"))


def pytest_count() -> dict:
    r = subprocess.run([sys.executable, "-m", "pytest", "-p", "no:cacheprovider"], cwd=ROOT, capture_output=True, text=True, timeout=600)
    m = re.search(r"(\d+) passed", r.stdout)
    f = re.search(r"(\d+) failed", r.stdout)
    return {"passed": int(m.group(1)) if m else 0, "failed": int(f.group(1)) if f else 0}


def main():
    con = open_readonly()
    src = json.loads((PUB / "sources.json").read_text(encoding="utf-8"))
    ai = pd.read_csv(PUB / "ai_adoption.csv")
    rv = pd.read_csv(PUB / "retail_volume.csv")
    fp = pd.read_csv(PUB / "food_prices.csv")
    ob = pd.read_csv(PUB / "online_buyers.csv")
    f = {"company": COMPANY, "sources": src}
    f["public"] = {
        "ai_2025_ge10": ai[(ai.time == 2025) & (ai.size_emp == "GE10")].set_index("geo").value.to_dict(),
        "ai_it_ge10": ai[(ai.geo == "IT") & (ai.size_emp == "GE10")].set_index("time").value.to_dict(),
        "ai_it_ge250_2025": float(ai[(ai.geo == "IT") & (ai.time == 2025) & (ai.size_emp == "GE250")].value.iloc[0]),
        "retail": records(rv), "retail_last": rv.sort_values("time").groupby("geo").tail(1).set_index("geo")[["time", "value"]].to_dict(orient="index"),
        "food": records(fp), "food_last": fp.sort_values("time").groupby("geo").tail(1).set_index("geo")[["time", "value"]].to_dict(orient="index"),
        "online": ob.pivot(index="geo", columns="time", values="value").to_dict(orient="index"),
    }
    # ---- simulated platform -----------------------------------------------------------------------------------
    f["sim"] = {
        "retailers": int(q(con, "SELECT COUNT(*) n FROM stg_retailers").n[0]),
        "campaigns": int(q(con, "SELECT COUNT(*) n FROM stg_campaigns").n[0]),
        "campaign_days": int(q(con, "SELECT COUNT(*) n FROM stg_delivery_daily").n[0]),
        "event_rows": int(q(con, "SELECT COUNT(*) n FROM stg_events").n[0]),
        "invoices": int(q(con, "SELECT COUNT(*) n FROM stg_invoices").n[0]),
        "credit_notes": int(q(con, "SELECT COUNT(*) n FROM stg_credit_notes").n[0]),
        "contracts": int(q(con, "SELECT COUNT(*) n FROM stg_crm_accounts").n[0]),
        "tickets": int(q(con, "SELECT COUNT(*) n FROM stg_support_tickets").n[0]),
    }
    f["dq"] = {"summary": records(q(con, "SELECT * FROM dq_summary")),
               "duplicates": records(q(con, "SELECT retailer_id, SUM(duplicate_rows) AS dup_rows, SUM(extra_events) AS extra, MIN(first_date) AS first_date FROM dq_duplicates GROUP BY 1 ORDER BY 1")),
               "dup_extra_total": int(q(con, "SELECT SUM(extra_events) n FROM dq_duplicates").n[0]),
               "dup_rows_total": int(q(con, "SELECT SUM(duplicate_rows) n FROM dq_duplicates").n[0]),
               "dup_value_eur": float(q(con, "SELECT SUM(gap_eur) v FROM recon_gaps WHERE gap_class = 'tracking_duplicates'").v[0]),
               "break_retailers": q(con, "SELECT COUNT(DISTINCT retailer_id) n FROM dq_breaks").n[0].item(),
               "dup_weekly": records(q(con, """SELECT CAST(DATE_TRUNC('week', date) AS DATE) AS week, SUM(flyer_views) AS clean FROM stg_delivery_daily
                   WHERE retailer_id BETWEEN 'R041' AND 'R048' AND date >= '2026-04-01' AND date < '2026-11-30' GROUP BY 1 ORDER BY 1""").merge(
                   q(con, """SELECT CAST(DATE_TRUNC('week', date) AS DATE) AS week, SUM(flyer_views) AS raw FROM stg_delivery_daily_raw
                   WHERE retailer_id BETWEEN 'R041' AND 'R048' AND date >= '2026-04-01' GROUP BY 1"""), on="week"))}
    f["recon"] = {"close": records(q(con, "SELECT * FROM recon_monthly_close ORDER BY month_start")),
                  "gap_classes": records(q(con, "SELECT gap_class, COUNT(*) n, SUM(gap_eur) eur FROM recon_gaps GROUP BY 1 ORDER BY 1")),
                  "r017": records(q(con, "SELECT * FROM recon_gaps WHERE retailer_id = 'R017' AND gap_class = 'timing_difference'"))}
    f["yoy_peak"] = records(q(con, "SELECT * FROM yoy_august_peak ORDER BY country, year"))
    f["ferragosto_daily"] = records(q(con, """SELECT date, visit_rate FROM visits_daily_country WHERE country = 'IT'
        AND STRFTIME(date, '%m-%d') BETWEEN '07-20' AND '09-06' ORDER BY date"""))
    f["mix"] = records(q(con, "SELECT * FROM mix_simpson ORDER BY country"))
    f["auc"] = records(q(con, "SELECT * FROM risk_model_auc"))
    f["risk_current"] = records(q(con, "SELECT * FROM risk_current LIMIT 8"))
    f["r052_weekly"] = records(q(con, """WITH v AS (SELECT CAST(DATE_TRUNC('week', date) AS DATE) AS week, SUM(flyer_views) * 1.0 / COUNT(DISTINCT date) AS views FROM stg_delivery_daily
        WHERE retailer_id = 'R052' AND date >= '2026-07-01' GROUP BY 1), t AS (SELECT CAST(DATE_TRUNC('week', opened_date) AS DATE) AS week,
        COUNT(*) AS tickets FROM stg_support_tickets WHERE retailer_id = 'R052' AND opened_date >= '2026-07-01' GROUP BY 1)
        SELECT v.week, v.views, COALESCE(t.tickets, 0) AS tickets FROM v LEFT JOIN t USING (week) ORDER BY 1"""))
    f["process"] = {"priority": records(q(con, "SELECT * FROM process_priority")),
                    "steps": records(q(con, "SELECT * FROM process_steps"))}
    f["process"]["hours_total"] = float(sum(r["hours_per_month"] for r in f["process"]["priority"]))
    f["process"]["sim_saved_total"] = float(sum(r["sim_hours_saved_per_month"] for r in f["process"]["priority"]))
    ctr = q(con, """SELECT SUM(clicks) * 1.0 / SUM(flyer_views) flyer_ctr, SUM(clicks) * 1.0 / SUM(impressions) impression_ctr
        FROM stg_delivery_daily WHERE retailer_id = 'R010' AND date >= '2026-09-01' AND date < '2026-10-01'""")
    f["ctr_conflict"] = {"retailer": "R010", "month": "2026-09", **records(ctr)[0]}
    f["sql_tests"] = records(pd.read_csv(OUT / "sql_tests.csv"))
    # ---- evaluation -------------------------------------------------------------------------------------------
    ev = {}
    for tag in ["", "_heldout"]:
        p = ROOT / "eval" / f"summary{tag}_none.json"
        if p.exists():
            ev[tag.strip("_") or "main"] = json.loads(p.read_text(encoding="utf-8"))
    fr = ROOT / "eval" / "first_run_none.json"
    if fr.exists():
        ev["first_run"] = json.loads(fr.read_text(encoding="utf-8"))
    res = pd.read_csv(ROOT / "eval" / "results_none.csv")
    ev["by_category"] = records(res.groupby("category").agg(n=("correct", "size"), correct=("correct", "sum")).reset_index())
    f["eval"] = ev
    llm = ROOT / "eval" / "summary_llm.json"
    f["eval_llm"] = json.loads(llm.read_text(encoding="utf-8")) if llm.exists() else None
    # ---- example answers with their traces (static text for the report and dashboard) --------------------------
    examples = [("finance", "Reconcile October 2026"), ("finance", "Draft the close commentary for October 2026"),
                ("sales", "Prepare a brief for the meeting with R052"), ("sales", "What was the CTR of R010 in September 2026?"),
                ("marketing", "Did our campaigns drive the store-visit peak in Italy in August 2026?"),
                ("marketing", "What was the best performing campaign in Q3 2026?")]
    f["examples"] = []
    for a, question in examples:
        ans = get_agent(a, mode="none", con=con, write_traces=False).ask(question)
        f["examples"].append({"agent": a, "question": question, "text": ans.text, "label": ans.label, "flags": ans.flags,
                              "trace": ans.tool_calls, "intent": ans.intent})
    f["pytest"] = pytest_count()
    OUT.mkdir(exist_ok=True)
    (OUT / "findings.json").write_text(json.dumps(f, indent=1, default=str), encoding="utf-8")
    print("findings written:", f["pytest"], "eval", ev["main"]["accuracy"], "heldout", ev.get("heldout", {}).get("accuracy"))


if __name__ == "__main__":
    main()
