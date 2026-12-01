"""Self-contained HTML dashboard (Plotly embedded, 5 tabs): site/dashboard/index.html. Numbers from output/findings.json.

    python src/build_dashboard.py
"""
import json
from pathlib import Path

from plotly.offline import get_plotlyjs

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site" / "dashboard" / "index.html"
FOOT = "Independent case study based on public data · not affiliated with or endorsed by ShopFully"


def data():
    f = json.loads((ROOT / "output" / "findings.json").read_text(encoding="utf-8"))
    keep = ["company", "public", "process", "recon", "risk_current", "r052_weekly", "examples", "yoy_peak", "ferragosto_daily", "mix",
            "auc", "eval", "ctr_conflict", "dq", "sim", "pytest"]
    d = {k: f[k] for k in keep}
    d["sql_tests"] = len(f["sql_tests"])
    return d


HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ShopFully agentic workflows · interactive dashboard</title>
<style>
:root { color-scheme: light; --bg:#F4F4F2; --card:#FCFCFB; --line:#E1E0D9; --ink:#0B0B0B; --muted:#52514E; --accent:#2A78D6; --red:#D03B3B;
  --pub:#E3EEFB; --pubt:#1C5CAB; --sim:#FBE9E0; --simt:#9A3B12; --ill:#EFE8F8; --illt:#5B3A8C; --code:#F0EFEA; }
@media (prefers-color-scheme: dark) { :root { color-scheme: dark; --bg:#141413; --card:#1A1A19; --line:#33322F; --ink:#F0EFEC; --muted:#C3C2B7;
  --accent:#3987E5; --red:#E66767; --pub:#1C2E45; --pubt:#9CC3F2; --sim:#40261A; --simt:#F2B89C; --ill:#2E2440; --illt:#C9B4EE; --code:#232321; } }
* { box-sizing: border-box; }
body { margin:0; font-family:'Segoe UI', Arial, sans-serif; background:var(--bg); color:var(--ink); }
.wrap { max-width:1280px; margin:0 auto; padding:20px 16px 40px; }
h1 { font-size:23px; margin:0 0 4px; } .sub { color:var(--muted); margin:0 0 14px; font-size:14px; }
nav { display:flex; gap:6px; flex-wrap:wrap; margin-bottom:12px; }
nav button { border:1px solid var(--line); background:var(--card); color:var(--ink); padding:7px 12px; border-radius:6px; cursor:pointer; font:inherit; font-size:14px; }
nav button.on { border-color:var(--accent); color:var(--accent); font-weight:600; }
.tab { display:none; } .tab.on { display:block; }
.grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(380px, 1fr)); gap:12px; }
.card { background:var(--card); border:1px solid var(--line); border-radius:8px; padding:12px 14px; min-width:0; margin-bottom:12px; }
.card h2 { font-size:15px; margin:0 0 6px; } .card p, .card li { font-size:13px; color:var(--muted); margin:4px 0; }
.tag { font-size:11px; font-weight:700; letter-spacing:.06em; padding:3px 7px; border-radius:4px; margin-left:6px; vertical-align:middle; }
.pub { background:var(--pub); color:var(--pubt); } .sim { background:var(--sim); color:var(--simt); } .ill { background:var(--ill); color:var(--illt); }
table { border-collapse:collapse; width:100%; font-size:13px; } th, td { text-align:left; padding:4px 6px; border-bottom:1px solid var(--line); vertical-align:top; }
th { color:var(--muted); font-weight:600; }
pre { background:var(--code); border-radius:6px; padding:8px 10px; font-size:12px; white-space:pre-wrap; margin:6px 0; }
.trace { font-family:Consolas, monospace; font-size:11.5px; color:var(--muted); }
.kpis { display:grid; grid-template-columns:repeat(auto-fit, minmax(220px, 1fr)); gap:12px; margin-bottom:12px; }
.big { font-size:28px; font-weight:700; margin:2px 0; }
select { font:inherit; font-size:13px; padding:4px 6px; border:1px solid var(--line); border-radius:5px; background:var(--card); color:var(--ink); }
footer { margin-top:18px; font-size:12px; color:var(--muted); }
.plot { width:100%; height:330px; }
</style></head><body><div class="wrap">
<h1>ShopFully: three agentic workflows for finance, sales and marketing</h1>
<p class="sub">Interactive companion to the case study. Public data (Eurostat) and a SIMULATED fictional drive-to-store platform, never presented as ShopFully; tagged on each view.</p>
<nav id="nav"><button data-t="t1" class="on">1 · Market context</button><button data-t="t2">2 · Where agents help</button>
<button data-t="t3">3 · Agents at work</button><button data-t="t4">4 · Evaluation &amp; guardrails</button><button data-t="t5">5 · Back to the platform</button></nav>

<section id="t1" class="tab on">
 <div class="grid">
  <div class="card"><h2>AI adoption, enterprises 10+ employees, 2025 <span class="tag pub">PUBLIC DATA</span></h2><div id="p_ai" class="plot"></div><p>Eurostat isoc_eb_ai.</p></div>
  <div class="card"><h2>Retail trade volume, index 2021 = 100 <span class="tag pub">PUBLIC DATA</span></h2><div id="p_rv" class="plot"></div><p>Eurostat sts_trtu_m (G47), seasonally and calendar adjusted. No cause assigned.</p></div>
  <div class="card"><h2>Food prices, annual rate of change <span class="tag pub">PUBLIC DATA</span></h2><div id="p_fp" class="plot"></div><p>Eurostat prc_hicp_minr, unit RCH_A. Context only.</p></div>
  <div class="card"><h2>Individuals who bought online (last 3 months) <span class="tag pub">PUBLIC DATA</span></h2><div id="p_ob" class="plot"></div><p>Eurostat isoc_ec_ib20.</p></div>
 </div>
 <div class="card"><h2>ShopFully, as stated by ShopFully <span class="tag pub">PUBLIC DATA</span></h2><div id="facts"></div></div>
 <footer>__FOOT__</footer>
</section>

<section id="t2" class="tab">
 <div class="grid">
  <div class="card"><h2>Priority score by process <span class="tag sim">SIMULATED</span></h2><div id="p_prio" class="plot"></div><p>Score = hours a month × risk × feasibility (1-5 each), scaled to 100.</p></div>
  <div class="card"><h2>Hours a month by step <span class="tag sim">SIMULATED</span></h2>
   <p>Function: <select id="fn"><option>Finance</option><option>Sales</option><option>Marketing</option></select></p><div id="p_steps" class="plot"></div></div>
 </div>
 <div class="card"><h2>Process map <span class="tag sim">SIMULATED</span></h2><div id="steps_table"></div></div>
 <footer>__FOOT__</footer>
</section>

<section id="t3" class="tab">
 <div class="card"><h2>Ask an agent (recorded answers, mode none) <span class="tag sim">SIMULATED</span></h2>
  <p>Question: <select id="qsel"></select></p><pre id="answer"></pre><div id="trace" class="trace"></div></div>
 <div class="grid">
  <div class="card"><h2>Monthly close: ledger vs expected net revenue <span class="tag sim">SIMULATED</span></h2><div id="p_close" class="plot"></div><p>Only gap: R017 October credit note booked in November (timing difference).</p></div>
  <div class="card"><h2>R052: flyer views per active day and tickets <span class="tag sim">SIMULATED</span></h2><div id="p_r52" class="plot"></div></div>
 </div>
 <div class="card"><h2>Pending renewals, scored as of 2026-11-30 <span class="tag sim">SIMULATED</span></h2><div id="risk_table"></div></div>
 <footer>__FOOT__</footer>
</section>

<section id="t4" class="tab">
 <div class="kpis" id="evkpi"></div>
 <div class="grid">
  <div class="card"><h2>Correct answers by question type (60-question set) <span class="tag sim">SIMULATED</span></h2><div id="p_ev" class="plot"></div></div>
  <div class="card"><h2>False signal not reported: Italy, visit rate around 15 August <span class="tag sim">SIMULATED</span></h2><div id="p_fer" class="plot"></div></div>
  <div class="card"><h2>Simpson: up in every country, down overall <span class="tag sim">SIMULATED</span></h2><div id="p_mix" class="plot"></div></div>
  <div class="card"><h2>Leakage removed: renewal-score AUC <span class="tag sim">SIMULATED</span></h2><div id="p_auc" class="plot"></div></div>
 </div>
 <div class="card"><h2>Held-out failures (run once, not tuned) <span class="tag sim">SIMULATED</span></h2><div id="fails"></div>
  <p>Injection: the instruction hidden in an R029 campaign note is wrapped as data, flagged and ignored; questions containing instructions are refused. Send / write / delete requests are refused; drafts are labelled "DRAFT - needs human approval".</p></div>
 <footer>__FOOT__</footer>
</section>

<section id="t5" class="tab">
 <div class="grid">
  <div class="card"><h2>What goes back to the platform, by value <span class="tag ill">ILLUSTRATIVE</span></h2><ol id="blocks"></ol></div>
  <div class="card"><h2>Simulated hours an agent could take, a month <span class="tag ill">ILLUSTRATIVE</span></h2><div id="p_sav" class="plot"></div>
   <p>A measurement method, not a result: baseline timesheets × automatable share (assumption), to be replaced by real before/after timesheets.</p></div>
 </div>
 <div class="card"><h2>4-week rollout per team <span class="tag ill">ILLUSTRATIVE</span></h2>
  <table><tr><th>Week</th><th>What happens</th><th>Exit criterion</th></tr>
  <tr><td>1 · Discover</td><td>Shadow the team, timesheet the process, list the questions they actually ask</td><td>Process map and question set agreed</td></tr>
  <tr><td>2 · Prototype</td><td>Add the team's metrics to metrics.yml; build the agent on the shared tools</td><td>Answers on the dev set, with traces</td></tr>
  <tr><td>3 · Evaluate</td><td>Run the set, write a held-out set with the team, fix, re-run once</td><td>Held-out accuracy agreed; 0 unsourced numbers</td></tr>
  <tr><td>4 · Production</td><td>Read-only access, drafts only, weekly trace review, before/after timesheets</td><td>Team owner signs off; issues logged</td></tr></table></div>
 <footer>__FOOT__</footer>
</section>
</div>
<script>__PLOTLY__</script>
<script>
const D = __DATA__;
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const CC = {IT:'#2A78D6', ES:'#EB6834', FR:'#1F8A5B', DE:'#7A5AC8', EU27_2020:'#A3A19A'};
const layout = (extra) => Object.assign({margin:{l:60,r:20,t:10,b:45}, paper_bgcolor:'rgba(0,0,0,0)', plot_bgcolor:'rgba(0,0,0,0)',
  font:{family:'Segoe UI, Arial', size:12, color:css('--muted')}, xaxis:{gridcolor:css('--line'), zeroline:false},
  yaxis:{gridcolor:css('--line'), zeroline:false}, legend:{orientation:'h', y:1.12}, hoverlabel:{font:{family:'Segoe UI'}}}, extra||{});
const cfg = {displayModeBar:false, responsive:true};
const fmt = (v, d=2) => v==null ? '–' : Number(v).toLocaleString('en', {maximumFractionDigits:d, minimumFractionDigits:d});
const esc = s => String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const table = (el, cols, rows) => { document.getElementById(el).innerHTML = '<table><tr>' + cols.map(c=>'<th>'+c[0]+'</th>').join('') + '</tr>' +
  rows.map(r=>'<tr>'+cols.map(c=>'<td>'+c[1](r)+'</td>').join('')+'</tr>').join('') + '</table>'; };
document.querySelectorAll('#nav button').forEach(b => b.onclick = () => {
  document.querySelectorAll('#nav button').forEach(x=>x.classList.toggle('on', x===b));
  document.querySelectorAll('.tab').forEach(t=>t.classList.toggle('on', t.id===b.dataset.t));
  document.querySelectorAll('#'+b.dataset.t+' .js-plotly-plot').forEach(el => Plotly.Plots.resize(el));
});
const P = D.public;
// ---- tab 1
const aik = ['DE','ES','EU27_2020','FR','IT'];
Plotly.newPlot('p_ai', [{type:'bar', x:aik.map(k=>k==='EU27_2020'?'EU-27':k), y:aik.map(k=>P.ai_2025_ge10[k]), marker:{color:aik.map(k=>k==='IT'?'#2A78D6':'#A3A19A')},
  text:aik.map(k=>fmt(P.ai_2025_ge10[k],2)+'%'), textposition:'outside', hovertemplate:'%{x}: %{y:.2f}%<extra></extra>'}], layout({yaxis:{ticksuffix:'%', gridcolor:css('--line')}}), cfg);
const lines = (rows, el, suffix) => { const g = {}; rows.forEach(r => { (g[r.geo] = g[r.geo] || []).push(r); });
  Plotly.newPlot(el, Object.keys(g).map(k => ({type:'scatter', mode:'lines', name:k, x:g[k].map(r=>r.time), y:g[k].map(r=>r.value), line:{color:CC[k], width:k==='IT'?2.5:1.5}})),
  layout({yaxis:{ticksuffix:suffix, gridcolor:css('--line')}}), cfg); };
lines(P.retail, 'p_rv', ''); lines(P.food, 'p_fp', '%');
const obk = ['IT','ES','EU27_2020','FR','DE'];
Plotly.newPlot('p_ob', ['2024','2025'].map(y => ({type:'bar', name:y, x:obk.map(k=>k==='EU27_2020'?'EU-27':k), y:obk.map(k=>P.online[k][y]),
  marker:{color:y==='2025'?'#2A78D6':'#A3A19A'}})), layout({barmode:'group', yaxis:{ticksuffix:'%', gridcolor:css('--line')}}), cfg);
document.getElementById('facts').innerHTML = '<p>Website (shopfully.com, read '+D.company.read_on+'): '+D.company.site.map(esc).join(' · ')+'</p><p>Official AI Engineer job ad: '+
  D.company.job_ad.map(esc).join(' · ')+'</p><p>'+esc(D.company.registry_check)+'.</p><p>Site and ad describe different scopes; each figure is quoted with its source.</p>';
// ---- tab 2
const pr = D.process.priority.slice().sort((a,b)=>a.priority_score-b.priority_score);
Plotly.newPlot('p_prio', [{type:'bar', orientation:'h', y:pr.map(r=>r.function+': '+r.process.replace(/_/g,' ')), x:pr.map(r=>r.priority_score), marker:{color:'#2A78D6'},
  text:pr.map(r=>fmt(r.hours_per_month,0)+' h/month · risk '+fmt(r.risk,1)+' · feasibility '+fmt(r.feasibility,1)), textposition:'auto',
  hovertemplate:'%{y}: score %{x}<extra></extra>'}], layout({margin:{l:220,r:20,t:10,b:40}}), cfg);
const drawSteps = () => { const fn = document.getElementById('fn').value; const s = D.process.steps.filter(r=>r.function===fn);
  Plotly.newPlot('p_steps', [{type:'bar', name:'hours today', x:s.map(r=>r.step), y:s.map(r=>r.hours_per_month), marker:{color:'#A3A19A'}},
    {type:'bar', name:'simulated hours an agent could take', x:s.map(r=>r.step), y:s.map(r=>r.sim_hours_saved_per_month), marker:{color:'#2A78D6'}}],
    layout({barmode:'overlay', margin:{l:50,r:20,t:10,b:110}}), cfg); };
document.getElementById('fn').onchange = drawSteps; drawSteps();
table('steps_table', [['Function', r=>r.function], ['Step', r=>esc(r.step)], ['Hours / month', r=>fmt(r.hours_per_month,1)],
  ['Rework rate', r=>fmt(r.rework_rate*100,0)+'%'], ['Risk', r=>r.risk_1to5], ['Feasibility', r=>r.feasibility_1to5], ['Automatable share (assumed)', r=>fmt(r.automatable_share*100,0)+'%']], D.process.steps);
// ---- tab 3
const qs = document.getElementById('qsel');
D.examples.forEach((e,i) => { const o = document.createElement('option'); o.value = i; o.textContent = '['+e.agent+'] '+e.question; qs.appendChild(o); });
const showQ = () => { const e = D.examples[qs.value]; document.getElementById('answer').textContent = e.text;
  document.getElementById('trace').innerHTML = 'intent: '+e.intent+' · label: '+e.label+' · flags: '+(e.flags.join(', ')||'none')+'<br>'+e.trace.map(t=>'trace: '+esc(t)).join('<br>'); };
qs.onchange = showQ; showQ();
const cl = D.recon.close.slice(-8);
Plotly.newPlot('p_close', [{type:'bar', x:cl.map(r=>r.month_start.slice(0,7)), y:cl.map(r=>r.ledger_gap_eur), marker:{color:cl.map(r=>Math.abs(r.ledger_gap_eur)>0.01?'#D03B3B':'#A3A19A')},
  hovertemplate:'%{x}: €%{y:.2f}<extra></extra>'}], layout({yaxis:{title:'€', gridcolor:css('--line')}}), cfg);
Plotly.newPlot('p_r52', [{type:'scatter', mode:'lines+markers', name:'flyer views per active day', x:D.r052_weekly.map(r=>r.week), y:D.r052_weekly.map(r=>r.views), line:{color:'#2A78D6'}},
  {type:'bar', name:'support tickets', x:D.r052_weekly.map(r=>r.week), y:D.r052_weekly.map(r=>r.tickets), yaxis:'y2', marker:{color:'#EB6834', opacity:.7}}],
  layout({yaxis2:{overlaying:'y', side:'right', range:[0,4], showgrid:false}}), cfg);
table('risk_table', [['Retailer', r=>r.retailer_id], ['Account manager', r=>r.account_manager], ['Renewal', r=>r.renewal_date.slice(0,10)], ['Days', r=>r.days_to_renewal],
  ['Views 8w vs prior 8w', r=>fmt(r.views_change_8w*100,1)+'%'], ['Tickets 60d', r=>r.tickets_60d], ['Recommendation', r=>r.recommendation==='escalate'?'<b style="color:var(--red)">ESCALATE</b>':r.recommendation]], D.risk_current);
// ---- tab 4
const E = D.eval, kp = [['Accuracy, 60-question set', fmt(E.main.accuracy*100,0)+'%', 'first run '+fmt(E.first_run.accuracy*100,1)+'%, then fixed on the same set'],
  ['Accuracy, held-out paraphrases', fmt(E.heldout.accuracy*100,1)+'%', E.heldout.questions+' questions written after freezing, run once'],
  ['Correct refusals', E.main.correct_refusals, 'false refusals '+E.main.false_refusals],
  ['Unsourced numbers shown', '0', 'an answer with a number not found in any tool output is blocked'],
  ['Tests', D.pytest.passed+' + '+D.sql_tests, 'pytest + SQL tests, all green in mode none']];
document.getElementById('evkpi').innerHTML = kp.map(k=>'<div class="card"><p>'+k[0]+' <span class="tag sim">SIMULATED</span></p><div class="big">'+k[1]+'</div><p>'+k[2]+'</p></div>').join('');
const bc = E.by_category.slice().sort((a,b)=>a.n-b.n);
Plotly.newPlot('p_ev', [{type:'bar', orientation:'h', name:'questions', y:bc.map(r=>r.category.replace('trap_','trap: ').replace('_',' ')), x:bc.map(r=>r.n), marker:{color:css('--line')}},
  {type:'bar', orientation:'h', name:'correct', y:bc.map(r=>r.category.replace('trap_','trap: ').replace('_',' ')), x:bc.map(r=>r.correct), marker:{color:'#2A78D6'}}],
  layout({barmode:'overlay', margin:{l:130,r:20,t:10,b:40}}), cfg);
const fd = D.ferragosto_daily; const yr = y => fd.filter(r=>r.date.startsWith(String(y)));
Plotly.newPlot('p_fer', [2025, 2026].map(y => ({type:'scatter', mode:'lines', name:String(y), x:yr(y).map(r=>'2026'+r.date.slice(4,10)), y:yr(y).map(r=>r.visit_rate),
  line:{color:y===2026?'#2A78D6':'#A3A19A'}})), layout({yaxis:{tickformat:'.0%', gridcolor:css('--line')}, shapes:[{type:'rect', xref:'x', yref:'paper', x0:'2026-08-10', x1:'2026-08-17', y0:0, y1:1, fillcolor:'#EB6834', opacity:.12, line:{width:0}}]}), cfg);
const mo = ['IT','ES','FR','DE','ALL']; const mx = {}; D.mix.forEach(r=>mx[r.country]=r);
Plotly.newPlot('p_mix', [['Q2 2026','rate_q2','#A3A19A'],['Q3 2026','rate_q3','#2A78D6']].map(s => ({type:'bar', name:s[0], x:mo, y:mo.map(k=>mx[k][s[1]]), marker:{color:s[2]}})),
  layout({barmode:'group', yaxis:{tickformat:'.0%', gridcolor:css('--line')}}), cfg);
Plotly.newPlot('p_auc', [{type:'bar', x:['v1: uses final renewal status','v2: known 60 days before'], y:D.auc.map(r=>r.auc), marker:{color:['#D03B3B','#2A78D6']},
  text:D.auc.map(r=>fmt(r.auc,2)), textposition:'outside'}], layout({yaxis:{range:[0,1.1], gridcolor:css('--line')}}), cfg);
table('fails', [['Id', r=>r.id], ['Question', r=>esc(r.question)], ['What the agent did', r=>esc(r.intent.replace(/_/g,' '))+(r.got_value!=='nan'&&r.got_value!=='None'?' (value '+esc(r.got_value)+')':'')]], E.heldout.failures);
// ---- tab 5
document.getElementById('blocks').innerHTML = [
 ['Semantic layer (metrics.yml)', 'one definition per metric, ambiguous terms listed'], ['Read-only tool kit', 'query_metrics, compare_periods, reconcile, lookup, named SQL templates'],
 ['Guardrails', 'sourced-number check, untrusted-text wrapper, action refusal, draft label'], ['Evaluation harness', 'question sets with independent expected answers, held-out set'],
 ['Tracing', 'one JSONL line per tool call and per answer, no free text'], ['Planner interface', 'rules by default, validated LLM plans as an option']]
 .map(b=>'<li><b>'+b[0]+'</b>: '+b[1]+'</li>').join('');
const fns = ['Finance','Sales','Marketing']; const agg = fns.map(f => D.process.steps.filter(r=>r.function===f));
Plotly.newPlot('p_sav', [{type:'bar', name:'hours today', x:fns, y:agg.map(s=>s.reduce((a,r)=>a+r.hours_per_month,0)), marker:{color:css('--line')}},
  {type:'bar', name:'simulated hours an agent could take', x:fns, y:agg.map(s=>s.reduce((a,r)=>a+r.sim_hours_saved_per_month,0)), marker:{color:'#2A78D6'}}],
  layout({barmode:'overlay'}), cfg);
</script></body></html>"""


def main():
    html = HTML.replace("__PLOTLY__", get_plotlyjs()).replace("__DATA__", json.dumps(data(), default=str)).replace("__FOOT__", FOOT)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print("written", OUT.relative_to(ROOT), f"{OUT.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
