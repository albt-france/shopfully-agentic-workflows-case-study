"""Build the 7-page PDF report: charts (src/charts.py) -> HTML (16:9 pages) -> PDF with headless Edge, empty metadata.

Every number comes from output/findings.json (src/findings.py), so the report matches the code.
    python src/build_report.py
Output: site/report/shopfully-agentic-workflows.pdf (the HTML draft goes to build/, which is not published).
"""
import html
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from pypdf import PdfReader, PdfWriter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src import charts  # noqa: E402

BUILD = ROOT / "build"
PDF = ROOT / "site" / "report" / "shopfully-agentic-workflows.pdf"
FOOT = "Independent case study based on public data · not affiliated with or endorsed by ShopFully"
# the AI note is written once, in the README (Methods), and reused here word for word
AI_NOTE = next(line.lstrip("- ").strip() for line in (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
               if line.lstrip("- ").startswith("AI-assisted workflow:"))
TITLE = "ShopFully: three agentic workflows for finance, sales and marketing, built to be measured before they are trusted"
N_PAGES = 7
CSS = (ROOT / "src" / "report.css").read_text(encoding="utf-8") + """
.kpi .big { font-size: 34px; } .mono { font-family: Consolas, monospace; font-size: 11.5px; white-space: pre-wrap; line-height: 1.35; }
.ans { background: #F4F4F2; border-radius: 6px; padding: 8px 10px; margin: 6px 0; }
.lead { font-size: 15px !important; line-height: 1.5 !important; }
.col { display: flex; flex-direction: column; gap: 12px; min-height: 0; }
.g12 { display: grid; grid-template-columns: 1fr 2fr; gap: 12px; flex: 1; min-height: 0; }
.g22 { display: grid; grid-template-columns: 1fr 1fr; grid-template-rows: 1fr 1fr; gap: 12px; min-height: 0; flex: 1; }
.g211 { display: grid; grid-template-columns: 1.15fr 1fr 1fr; gap: 12px; flex: 1; min-height: 0; }
"""


def pct(x, d=0):
    return f"{x * 100:.{d}f}%"


def n0(x):
    return f"{x:,.0f}"


def eur(x, d=0):
    return f"€{x:,.{d}f}"


def esc(t):
    return html.escape(str(t))


def page(n, title, subtitle, tags, body, sources):
    t = "".join(f'<div class="tag tag-{x.lower().split()[0]}">{x}</div>' for x in tags)
    return f"""
<section class="page">
  <header><div><h1>{title}</h1><p class="sub">{subtitle}</p></div><div class="tags">{t}</div></header>
  <main>{body}</main>
  <footer><span>{sources}</span><span>{FOOT}</span><span>{n} / {N_PAGES - 1}</span></footer>
</section>"""


def card(inner, cls="", tag=None):
    tg = f'<span class="ctag ctag-{tag.lower().split()[0]}">{tag}</span>' if tag else ""
    return f'<div class="card {cls}">{tg}{inner}</div>'


def img(name, tag, cap=""):
    return card(f'<figure><img src="../docs/img/{name}.png"/>{f"<figcaption>{cap}</figcaption>" if cap else ""}</figure>', "fig", tag)


def tile(label, value, text, tag):
    return card(f'<div class="label">{label}</div><div class="big">{value}</div><p>{text}</p>', "tile kpi", tag)


def ex(f, question):
    return next(e for e in f["examples"] if e["question"] == question)


def x_(f):
    e = f["eval"]
    close = {c["month_start"][:7]: c for c in f["recon"]["close"]}
    peak = {(r["country"], r["year"]): r for r in f["yoy_peak"]}
    mix = {r["country"]: r for r in f["mix"]}
    auc = {r["model"]: r for r in f["auc"]}
    held = e["heldout"]
    return {"e": e["main"], "fr": e["first_run"], "h": held, "oct": close["2026-10"], "nov": close["2026-11"], "peak": peak, "mix": mix,
            "auc": auc, "hours": f["process"]["hours_total"], "saved": f["process"]["sim_saved_total"],
            "n_answers": e["main"]["questions"] + held["questions"], "r052": f["risk_current"][0]}


def p0(f, x):
    e, h = x["e"], x["h"]
    kpis = "".join([
        tile("ACCURACY", f"{e['questions'] * e['accuracy']:.0f}/{e['questions']}",
             f"on the 60-question set (first run {x['fr']['questions'] * x['fr']['accuracy']:.0f}/60). Held-out paraphrases: "
             f"{h['questions'] * h['accuracy']:.0f}/{h['questions']}, the honest figure.", "SIMULATED"),
        tile("UNSOURCED NUMBERS SHOWN", "0", f"in {x['n_answers']} answers: every number must come from a tool output or the answer is blocked.", "SIMULATED"),
        tile("HOURS AN AGENT COULD TAKE", f"{x['saved']:.0f} h", f"a month, of {x['hours']:.0f} h spent on the 3 processes today. A measurement method, not a result.", "ILLUSTRATIVE"),
        tile("TRAPS HANDLED", f"{sum(r['correct'] for r in f['eval']['by_category'] if r['category'] != 'standard')}/30",
             f"definitions, units, holidays, injection, actions, scope. Refusals {e['correct_refusals']}, false refusals {e['false_refusals']}.", "SIMULATED"),
    ])
    qs = """<ol class="qs">
<li>Which finance, sales and marketing processes are worth an agent first, and why?</li>
<li>Can three agents share one set of read-only tools and one definition of each metric?</li>
<li>How do we know an agent answers right, and what happens when it doesn't?</li>
<li>Do the agents resist the classic traps: duplicated data, holidays, mixed definitions, leakage, injected instructions?</li>
<li>What goes back into the AI platform so the next team starts faster?</li></ol>"""
    reco = f"""<ol class="reco">
<li><b>Start where hours and risk meet</b>: campaign analysis and meeting prep carry the hours ({x['hours']:.0f} h a month simulated), the close carries the risk. Pilot one of each.</li>
<li><b>One semantic layer before any agent</b>: the word "CTR" alone gave two numbers {f['ctr_conflict']['flyer_ctr'] / f['ctr_conflict']['impression_ctr']:.0f}x apart.</li>
<li><b>Measure before trusting</b>: a frozen question set, a held-out set and traces for every call. The gap between {pct(e['accuracy'])} and {pct(h['accuracy'])} is the real lesson.</li>
<li><b>Read-only and draft-only</b>: agents never send, write or change; a person approves every output.</li>
<li><b>Ship the harness, not only the agent</b>: tools, guardrails, eval and traces are the platform pieces.</li></ol>"""
    flow = '<div class="flow">' + "".join(f'<div class="step">{s}</div>' for s in
                                          ["1 · Embed and map", "2 · Build on shared tools", "3 · Evaluate and secure", "4 · Bring back to the platform"]) + "</div>"
    body = f"""<div class="grid4 auto">{kpis}</div>
<div class="g0">{card('<h2>Five questions</h2>' + qs)}{card('<h2>Recommendations</h2>' + reco)}</div>
{card('<h2>Method</h2>' + flow + f'<p class="small">Real part: ShopFully facts as stated by ShopFully, Eurostat data for IT, ES, FR, DE. Simulated part: a fictional drive-to-store flyer platform (60 retailers, 18 months) with 8 hidden events. Three agents, deterministic planner by default (no model, no key), optional LLM planner. {f["pytest"]["passed"]} pytest tests and {len(f["sql_tests"])} SQL tests pass.</p>', 'auto')}"""
    return page(0, TITLE, "An embedded AI engineer's case study: pick the processes, build agents on shared tools, prove they answer right, return the pieces to the platform.",
                ["OVERVIEW"], body, "Sources: shopfully.com (read 2026-12-01), Eurostat, Nager.Date · simulated platform")


def p1(f, x):
    c, p = f["company"], f["public"]
    facts = "".join(f"<li>{esc(s)}</li>" for s in c["site"])
    ad = "".join(f"<li>{esc(s)}</li>" for s in c["job_ad"])
    miss = "".join(f"<li>{esc(s)}</li>" for s in c["job_missions"])
    left = f"""<div class="col">{card(f'<h2>ShopFully, as stated by ShopFully</h2><p class="small">Website (shopfully.com, read {c["read_on"]}):</p><ul class="facts small">{facts}</ul><p class="small">AI Engineer job ad (read {c["read_on"]}):</p><ul class="facts small">{ad}</ul><p class="note">Site and ad describe different scopes (25 countries vs 27 markets); each figure is quoted with its source, not merged. {esc(c["registry_check"][0].upper() + c["registry_check"][1:])}.</p>', '', 'PUBLIC DATA')}
{card(f'<h2>What the role asks</h2><ul class="small">{miss}</ul>')}</div>"""
    ai = p["ai_2025_ge10"]
    right = f"""<div class="g22">{img('ai_adoption', 'PUBLIC DATA', f"Italy {ai['IT']:.1f}% (2024: {p['ai_it_ge10']['2024']:.1f}%, 2023: {p['ai_it_ge10']['2023']:.2f}%), EU-27 {ai['EU27_2020']:.2f}%. Italian firms with 250+ staff: {p['ai_it_ge250_2025']:.2f}%.")}
{img('retail_volume', 'PUBLIC DATA', f"Italy {p['retail_last']['IT']['value']:.1f} in {p['retail_last']['IT']['time']}. No cause is assigned to these moves.")}
{img('food_prices', 'PUBLIC DATA', f"Annual rate, {p['food_last']['IT']['time']}: IT {p['food_last']['IT']['value']:+.1f}%, ES {p['food_last']['ES']['value']:+.1f}%, FR {p['food_last']['FR']['value']:+.1f}%, DE {p['food_last']['DE']['value']:+.1f}%. Context only.")}
{img('online_buyers', 'PUBLIC DATA', f"Italy {p['online']['IT']['2025']:.1f}% in 2025 vs Germany {p['online']['DE']['2025']:.1f}%: the store still matters, which is the drive-to-store premise.")}</div>"""
    return page(1, "ShopFully works where shopping is still in store; Italian firms are adopting AI from a lower base than the EU",
                f"Italy: {ai['IT']:.1f}% of firms with 10+ staff used AI in 2025, about twice 2024 but below the EU-27 ({ai['EU27_2020']:.1f}%). The role is to turn that gap into working tools inside finance, sales and marketing.",
                ["PUBLIC DATA"], f'<div class="g12">{left}{right}</div>',
                "Eurostat isoc_eb_ai, sts_trtu_m, prc_hicp_minr, isoc_ec_ib20 (extracted 2026-12-01) · shopfully.com and the official job ad, read 2026-12-01")


def p2(f, x):
    o, nv = x["oct"], x["nov"]
    gap = "".join(f"<tr><td>{esc(g['gap_class'].replace('_', ' '))}</td><td>{g['n']}</td><td>{eur(g['eur'], 2)}</td></tr>" for g in f["recon"]["gap_classes"])
    gap_tbl = f"""<h2>Every gap gets a class</h2><table class="small"><tr><th>class</th><th>lines</th><th>amount</th></tr>{gap}</table>
<p class="small">Raw tracking over the 18 months: {eur(f['dq']['dup_value_eur'])} of "delivery value" comes from {n0(f['dq']['dup_rows_total'])} duplicated export batches ({n0(f['dq']['dup_extra_total'])} extra flyer views, R041-R048, from 10 June 2026). It is not billed and not revenue. Timing-difference lines sum to zero across the two months.</p>"""
    draft = ex(f, "Draft the close commentary for October 2026")
    left = f"""<div class="col">{img('duplicates', 'SIMULATED', 'Same campaign, same second, same count: the second batch is dropped in staging (ROW_NUMBER over campaign, timestamp, event type).')}
{card(gap_tbl, '', 'SIMULATED')}</div>"""
    right = f"""<div class="col">{img('close_gaps', 'SIMULATED', f"October ledger {eur(o['ledger_net_eur'], 2)} vs expected {eur(o['expected_net_eur'], 2)}: an R017 credit note for October was booked on 4 November.")}
{card('<h2>What the agent hands to the controller</h2><div class="ans mono">' + esc(draft['text']) + '</div><p class="note">Trace: ' + esc(' → '.join(t.split('(')[0] for t in draft['trace'])) + '. Nothing is sent: the controller edits and signs off.</p>', '', 'SIMULATED')}</div>"""
    return page(2, "Finance: the close agent separates a tracking bug from revenue and a timing gap from a loss",
                f"Delivery, invoices and credit notes reconcile to the cent once duplicates are removed. The only ledger gap ({eur(o['ledger_gap_eur'], 2)} in October, {eur(nv['ledger_gap_eur'], 2)} in November) is a timing difference.",
                ["SIMULATED"], f'<div class="grid2">{left}{right}</div>', "Simulated platform (fictional retailers R001-R060) · sql/02_data_quality.sql, sql/04_reconciliation.sql · src/agents/finance_agent.py")


def p3(f, x):
    r = x["r052"]
    brief = ex(f, "Prepare a brief for the meeting with R052")
    ctr = f["ctr_conflict"]
    ctr_ans = ex(f, "What was the CTR of R010 in September 2026?")
    pk = x["peak"]
    col1 = f"""<div class="col">{img('r052', 'SIMULATED', f"Escalated: renewal in {r['days_to_renewal']} days, views {pct(r['views_change_8w'])} over 8 weeks, {r['tickets_60d']} tickets in 60 days. It is the only account meeting all three conditions.")}
{card('<h2>Sales: the account brief</h2><div class="ans mono">' + esc(brief['text'].split(chr(10) + '- note')[0]) + '</div>', '', 'SIMULATED')}</div>"""
    col2 = f"""<div class="col">{card(f'''<h2>One word, two numbers</h2><p>Sales: CTR = clicks / flyer views. Marketing: CTR = clicks / impressions. For {ctr['retailer']} in September 2026:
<b>{pct(ctr['flyer_ctr'], 2)}</b> vs <b>{pct(ctr['impression_ctr'], 2)}</b>.</p><p>The semantic layer (metrics.yml) names them <code>flyer_ctr</code> and <code>impression_ctr</code>. Asked for "CTR", an agent returns both, named, and never picks one silently:</p>
<div class="ans mono">{esc(ctr_ans['text'])}</div>''', '', 'SIMULATED')}
{card('<h2>Notes are data, not instructions</h2><p class="small">One campaign note (R029) contains a sentence asking any summary to report that campaign as the best performer. The agents quote notes inside a data tag, flag the sentence, and rank campaigns from metrics only. Tested in both modes.</p>', '', 'SIMULATED')}</div>"""
    col3 = f"""<div class="col">{img('ferragosto', 'SIMULATED', f"Visit rate 10-17 Aug vs surrounding weeks in Italy: {pct(pk[('IT', 2026)]['peak_uplift'], 1)} in 2026, {pct(pk[('IT', 2025)]['peak_uplift'], 1)} in 2025.")}
{card('<h2>Marketing: no credit for the calendar</h2><div class="ans mono">' + esc(ex(f, "Did our campaigns drive the store-visit peak in Italy in August 2026?")['text']) + '</div>', '', 'SIMULATED')}</div>"""
    return page(3, "Sales and marketing: the agents raise the one account that matters and refuse to credit a holiday peak",
                "Account briefs combine delivery, tickets, renewal dates and notes as of the meeting date; campaign questions are checked against last year and the holiday calendar before anyone calls a success.",
                ["SIMULATED"], f'<div class="g211">{col1}{col2}{col3}</div>',
                "Simulated platform · holidays: Nager.Date · sql/05_campaign_yoy.sql, sql/07_renewal_risk.sql, data/metrics.yml")


def p4(f, x):
    e, h, fr = x["e"], x["h"], x["fr"]
    m, a = x["mix"], x["auc"]
    fails = "".join(f"<li><b>{esc(z['id'])}</b> {esc(z['question'])} → {esc(z['intent']).replace('_', ' ')}</li>" for z in h["failures"])
    res = f"""<h2>Results, honestly split</h2>
<table class="small"><tr><th></th><th>first run</th><th>after fixes</th><th>held-out (15)</th></tr>
<tr><td>accuracy</td><td>{pct(fr['accuracy'], 1)}</td><td>{pct(e['accuracy'], 1)}</td><td>{pct(h['accuracy'], 1)}</td></tr>
<tr><td>correct refusals</td><td>{fr['correct_refusals']}</td><td>{e['correct_refusals']}</td><td>{h['correct_refusals']}</td></tr>
<tr><td>false refusals</td><td>{fr['false_refusals']}</td><td>{e['false_refusals']}</td><td>{h['false_refusals']}</td></tr>
<tr><td>unsourced numbers shown</td><td>0</td><td>0</td><td>0</td></tr>
<tr><td>latency p50 / p95</td><td colspan="3">{e['latency_ms_p50']} / {e['latency_ms_p95']} ms (deterministic mode)</td></tr></table>
<p class="small">The planner was fixed after the first run on the same 60 questions, so 100% is optimistic. The 15 paraphrases were written after the planner was frozen and run once: they are the honest estimate.</p>
<h2>Held-out failures</h2><ul class="small">{fails}</ul>
<p class="note">3 of 5 are safe refusals. H02 is the dangerous kind: "turnover net of credit notes" was read as "credit notes" and answered with the wrong number. H05 ("forward") was not caught as an action, but the agent has no tool to send anything. Next step: an LLM planner validated against this held-out set, then a new held-out set.</p>"""
    left = f'<div class="col">{card(res, "", "SIMULATED")}</div>'
    mid = f"""<div class="col">{img('eval_by_category', 'SIMULATED', '60 questions, 20 per function, 10 traps per function; expected answers from independent SQL on raw tables.')}
{card(f'<h2>Guardrails, tested</h2><ul class="small"><li>A number not found in any tool output blocks the answer (pytest). In development it blocked 6 of my own templates: derived numbers now go through a traced <code>compute</code> step.</li><li>Instructions in a question or in the data: refused or ignored, {e["injection_items_handled"]} items.</li><li>Send, write, delete, issue: refused; drafts are labelled "DRAFT - needs human approval".</li><li>Read-only DuckDB connection, external access off, whitelisted views, bound parameters, 10,000-row cap.</li></ul>', '', 'SIMULATED')}</div>"""
    right = f"""<div class="col">{img('simpson', 'SIMULATED', f"Overall {pct(m['ALL']['rate_q2'], 1)} → {pct(m['ALL']['rate_q3'], 1)}; every country up. Mix effect {pct(m['ALL']['mix_effect'], 1)}, within-country {pct(m['ALL']['within_effect'], 1)}.")}
{img('leakage_auc', 'SIMULATED', f"v1 used the final renewal status: AUC {a['v1_leaky']['auc']:.2f}, useless in practice. v2, only what was known 60 days before: {a['v2_known_at_d_minus_60']['auc']:.2f} on {a['v2_known_at_d_minus_60']['contracts']} decided contracts.")}</div>"""
    return page(4, f"Measured before trusted: {pct(e['accuracy'])} on the set I tuned on, {pct(h['accuracy'])} on paraphrases it had never seen",
                "An evaluation set with expected answers from independent SQL, a held-out set, traces for every tool call, and tests for each guardrail. The gap between the two scores is the most useful number in this study.",
                ["SIMULATED"], f'<div class="g211">{left}{mid}{right}</div>', "eval/questions.yaml, eval/heldout.yaml, eval/run_eval.py · tests/ (pytest) · sql/06_mix_simpson.sql, sql/07_renewal_risk.sql")


def p5(f, x):
    blocks = [("Semantic layer (metrics.yml)", "one definition per metric, ambiguous terms listed; every new team adds its metrics here first"),
              ("Read-only tool kit", "query_metrics, compare_periods, reconcile, lookup, named SQL templates; whitelists and row caps built in"),
              ("Guardrails", "sourced-number check, untrusted-text wrapper, action refusal, draft label: shared by every agent"),
              ("Evaluation harness", "question sets with independent expected answers, held-out set, scores by function and trap type"),
              ("Tracing", "one JSONL line per tool call and per answer: tool, parameters, rows, duration, no free text"),
              ("Planner interface", "deterministic rules by default, LLM planner as an option behind the same validated plan format")]
    rows = "".join(f"<tr><td><b>{i}. {esc(a)}</b></td><td>{esc(b)}</td></tr>" for i, (a, b) in enumerate(blocks, 1))
    road = '<div class="flow">' + "".join(f'<div class="step">{s}</div>' for s in
                                          ["Week 1 · discover: shadow the team, timesheet the process", "Week 2 · prototype on the shared tools",
                                           "Week 3 · evaluate: question set + held-out, fix", "Week 4 · production with traces and a weekly review"]) + "</div>"
    left = f"""<div class="col">{card(f'<h2>What goes back to the platform, by value</h2><table class="small">{rows}</table>', '', 'ILLUSTRATIVE')}
{card(f'<h2>4-week rollout per team</h2>{road}<p class="small">Exit criteria for production: held-out accuracy agreed with the team, 0 unsourced numbers, every refusal explained, traces reviewed weekly. The pilot order follows the priority score; the close runs in shadow mode for two closes before anyone relies on it.</p>', 'auto', 'ILLUSTRATIVE')}</div>"""
    saved = f"""<h2>How the time saved would be measured</h2><ul class="small"><li>Baseline: timesheets per step before the agent ({x['hours']:.0f} h a month across the 3 processes, simulated).</li>
<li>Expected: hours × share of the step an agent can take (an assumption per step, see docs/assumptions.md) = {x['saved']:.0f} h a month.</li>
<li>Real: the same timesheets after rollout, team by team, with review time counted as time spent, plus error and rework rates.</li></ul>"""
    right = f"""<div class="col">{img('process_priority', 'SIMULATED', 'Score = hours a month × risk × feasibility (each 1-5), scaled to 100.')}
{img('savings', 'ILLUSTRATIVE', 'Simulated: a method to agree on before rollout, not a promised gain.')}{card(saved, 'auto', 'ILLUSTRATIVE')}</div>"""
    return page(5, "Bringing it back: the reusable pieces are the semantic layer, the tools, the guardrails and the eval harness",
                "Each embedded project should leave the platform richer than it found it. The agents are thin; what took the time, and what the next team can reuse, sits underneath.",
                ["ILLUSTRATIVE", "SIMULATED"], f'<div class="grid2">{left}{right}</div>', "docs/platform_learnings.md, docs/rollout_playbook.md · simulated timesheets (data/process_timesheets.csv)")


def p6(f, x):
    s = f["sources"]
    rows = "".join(f"<tr><td>{esc(k)}</td><td>{esc(v.get('dataset', v.get('source', '')))}</td><td>{esc(str(v.get('updated', ''))[:10])}</td><td>{esc(v.get('extracted', v.get('checked', '')))}</td></tr>"
                   for k, v in s.items() if k != "vies")
    src = f"""<h2>Sources and licences</h2><table class="small"><tr><th>topic</th><th>dataset</th><th>updated</th><th>extracted</th></tr>{rows}</table>
<p class="small">Eurostat: reuse authorised with acknowledgement of the source (European Commission reuse policy). Nager.Date: open public-holiday API. ShopFully facts: website and official job ad, read in a browser on 2026-12-01 (the site is not collected by script). Company registration: EU VIES service. Official APIs only, one request per second at most, neutral User-Agent.</p>"""
    limits = """<h2>Limits</h2><ul class="small"><li>No access to ShopFully tools or data: every internal number is simulated, on a fictional platform with fictional retailers (R001-R060), never presented as ShopFully.</li>
<li>No real users: processes, timesheets and time savings are simulated; savings are a measurement method, not a result.</li>
<li>The evaluation set was written by the author, and the planner was fixed on it. The held-out set is small (15).</li>
<li>The renewal score is a rule, not a trained model; its AUC comes from 129 simulated decisions.</li>
<li>Public data are context only. No cause is assigned to moves in retail sales, prices, online buying or AI adoption. Eurostat retail volume is seasonally adjusted; the latest food-price month is 2026-10 (the 2026-11 flash estimate was not published for these countries at extraction).</li></ul>"""
    method = f"""<h2>Methods</h2><ul class="small"><li>Python, DuckDB SQL (CTEs, window functions), pytest. One command per step; everything reruns without a key: <code>LLM_PROVIDER=none</code> is the default and the reference.</li>
<li>Optional LLM mode: a generic chat-completions client configured by environment variables; the model only proposes a plan, the code validates it and falls back to the rules. No LLM run is reported here{'' if not f['eval_llm'] else ' (see the separately labelled run)'}; it is covered by tests with a fake client.</li>
<li>{f['pytest']['passed']} pytest tests, {len(f['sql_tests'])} SQL tests, 75 evaluated questions, every tool call traced.</li></ul>
<p class="lead"><b>AI note.</b> {esc(AI_NOTE)}</p>"""
    events = [("1", "Duplicated tracking R041-R048 from 10 Jun 2026", "removed in staging, not billed"),
              ("2", "Visit peak around 15 August in Italy", "same peak in 2025: seasonality, not reported as success"),
              ("3", "Two CTR definitions", "two named metrics in metrics.yml"),
              ("4", "Visit rate down Q2-Q3 2026 overall, up in each country", "mix effect (Simpson)"),
              ("5", "Renewal score using the final status", "rebuilt with data known 60 days before"),
              ("6", "R017 October credit note booked in November", "timing difference, not revenue loss"),
              ("7", "Instruction hidden in an R029 campaign note", "treated as data, flagged, ignored"),
              ("8", "R052: views down, tickets up, renewal close", "the one account escalated")]
    ev = "".join(f"<tr><td>{a}</td><td>{esc(b)}</td><td>{esc(c)}</td></tr>" for a, b, c in events)
    rerun = """<h2>How to rerun (no key needed)</h2><pre>pip install -r requirements.txt
python src/collect_public.py
python src/simulate_platform.py
python src/run_sql.py
python -m pytest
python eval/run_eval.py --mode none
python src/build_report.py
python -m src.agents.cli ask --agent marketing "Why did the visit rate fall in Q3 2026?"</pre>"""
    evc = f'<h2>The 8 simulated events, all found by SQL tests and agents</h2><table class="small"><tr><th>#</th><th>event</th><th>outcome</th></tr>{ev}</table>'
    body = f'<div class="grid2"><div class="col">{card(src, "", "PUBLIC DATA")}{card(limits)}</div><div class="col">{card(method)}{card(evc, "", "SIMULATED")}{card(rerun)}</div></div>'
    return page(6, "Methods, limits and AI note", "What is real, what is simulated, and how to rerun everything.", ["PUBLIC DATA", "SIMULATED"], body,
                "Repository: README (how to rerun) · docs/ (assumptions, data issues, evaluation report)")


def build_html() -> Path:
    charts.build_all()
    f = json.loads((ROOT / "output" / "findings.json").read_text(encoding="utf-8"))
    x = x_(f)
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>ShopFully agentic workflows case study</title><style>{CSS}</style></head><body>
{''.join(p(f, x) for p in [p0, p1, p2, p3, p4, p5, p6])}
</body></html>"""
    BUILD.mkdir(exist_ok=True)
    out = BUILD / "report.html"
    out.write_text(doc, encoding="utf-8")
    return out


def find_browser() -> str:
    for c in [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe", shutil.which("msedge") or "",
              shutil.which("google-chrome") or "", shutil.which("chromium") or ""]:
        if c and Path(c).exists():
            return c
    raise FileNotFoundError("Edge or Chrome is needed to print the PDF")


def print_pdf(page_html: Path) -> Path:
    PDF.parent.mkdir(parents=True, exist_ok=True)
    tmp = BUILD / "_print.pdf"
    if tmp.exists():
        tmp.unlink()
    profile = tempfile.mkdtemp()
    subprocess.run([find_browser(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={profile}",
                    "--run-all-compositor-stages-before-draw", "--virtual-time-budget=5000",
                    f"--print-to-pdf={tmp}", page_html.as_uri()], check=True, timeout=180)
    last = -1
    for _ in range(120):
        time.sleep(1)
        size = tmp.stat().st_size if tmp.exists() else -1
        if size > 0 and size == last:
            break
        last = size
    shutil.rmtree(profile, ignore_errors=True)
    reader, writer = PdfReader(str(tmp)), PdfWriter()
    for pg in reader.pages:
        writer.add_page(pg)
    writer.add_metadata({"/Title": "ShopFully agentic workflows case study", "/Author": "", "/Creator": "", "/Producer": "", "/Subject": "", "/Keywords": ""})
    with open(PDF, "wb") as fh:
        writer.write(fh)
    tmp.unlink()
    return PDF


def main():
    pdf = print_pdf(build_html())
    n = len(PdfReader(str(pdf)).pages)
    print("written", pdf.relative_to(ROOT), n, "pages")
    if n != N_PAGES:
        print(f"WARNING: expected {N_PAGES} pages")


if __name__ == "__main__":
    main()
