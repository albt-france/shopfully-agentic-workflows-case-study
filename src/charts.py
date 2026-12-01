"""Matplotlib charts for the PDF and the README (docs/img/*.png). Every number is read from output/findings.json.

Style: light page, white cards, blue for the data, grey for comparison, red for alerts, Segoe UI.
The data type (PUBLIC DATA / SIMULATED / ILLUSTRATIVE) is written in each chart footer and on each PDF card.
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mtick  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "docs" / "img"
BLUE, GREY, RED, INK, MUTED, GRID, ORANGE, GREEN = "#2A78D6", "#A3A19A", "#D03B3B", "#0B0B0B", "#52514E", "#E1E0D9", "#EB6834", "#1F8A5B"
CC = {"IT": BLUE, "ES": ORANGE, "FR": GREEN, "DE": "#7A5AC8", "EU27_2020": GREY}
plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "figure.facecolor": "white", "axes.facecolor": "white", "legend.frameon": False,
    "axes.titlesize": 11, "axes.titleweight": "semibold", "axes.titlecolor": INK, "axes.titlelocation": "left",
})
SIZE = (6.4, 3.3)


def tag(fig, text):
    fig.text(0.99, 0.01, text, ha="right", va="bottom", fontsize=7.5, color=MUTED)


def save(fig, name):
    IMG.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(IMG / f"{name}.png", dpi=170)
    plt.close(fig)


def build_all(f=None):
    f = f or json.loads((ROOT / "output" / "findings.json").read_text(encoding="utf-8"))
    p = f["public"]
    # 1 AI adoption 2025
    fig, ax = plt.subplots(figsize=SIZE)
    d = p["ai_2025_ge10"]
    order = ["DE", "ES", "EU27_2020", "FR", "IT"]
    vals = [d[k] for k in order]
    bars = ax.bar(["DE", "ES", "EU-27", "FR", "IT"], vals, color=[BLUE if k == "IT" else GREY for k in order])
    ax.bar_label(bars, labels=[f"{v:.1f}%" for v in vals], fontsize=9, color=INK)
    ax.set_title("Enterprises (10+ employees) using at least one AI technology, 2025")
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    tag(fig, "PUBLIC DATA · Eurostat isoc_eb_ai")
    save(fig, "ai_adoption")
    # 2 retail volume
    fig, ax = plt.subplots(figsize=SIZE)
    r = pd.DataFrame(p["retail"])
    r["time"] = pd.to_datetime(r["time"])
    for cc, g in r.groupby("geo"):
        ax.plot(g.time, g.value, color=CC[cc], lw=1.8 if cc == "IT" else 1.2, label=cc)
    ax.set_title("Retail trade volume, index 2021 = 100 (seasonally adjusted)")
    ax.legend(ncol=4, loc="lower left", fontsize=8)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    tag(fig, "PUBLIC DATA · Eurostat sts_trtu_m (G47)")
    save(fig, "retail_volume")
    # 3 food prices
    fig, ax = plt.subplots(figsize=SIZE)
    fp = pd.DataFrame(p["food"])
    fp["time"] = pd.to_datetime(fp["time"])
    for cc, g in fp.groupby("geo"):
        ax.plot(g.time, g.value, color=CC[cc], lw=1.8 if cc == "IT" else 1.2, label=cc)
    ax.set_title("Food prices, annual rate of change (HICP CP01)")
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.legend(ncol=4, loc="upper left", fontsize=8)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    tag(fig, "PUBLIC DATA · Eurostat prc_hicp_minr, unit RCH_A")
    save(fig, "food_prices")
    # 4 online buyers
    fig, ax = plt.subplots(figsize=SIZE)
    o = p["online"]
    keys = ["IT", "ES", "EU27_2020", "FR", "DE"]
    x = range(len(keys))
    ax.bar([i - .2 for i in x], [o[k]["2024"] for k in keys], .4, color=GREY, label="2024")
    b = ax.bar([i + .2 for i in x], [o[k]["2025"] for k in keys], .4, color=BLUE, label="2025")
    ax.bar_label(b, labels=[f"{o[k]['2025']:.0f}%" for k in keys], fontsize=8.5)
    ax.set_xticks(list(x), ["IT", "ES", "EU-27", "FR", "DE"])
    ax.set_title("Individuals who bought online in the last 3 months")
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.legend(fontsize=8, loc="upper left")
    tag(fig, "PUBLIC DATA · Eurostat isoc_ec_ib20")
    save(fig, "online_buyers")
    # 5 close gaps by month
    fig, ax = plt.subplots(figsize=SIZE)
    c = pd.DataFrame(f["recon"]["close"])
    c["m"] = pd.to_datetime(c.month_start).dt.strftime("%b %y")
    c = c.tail(8).reset_index(drop=True)
    ax.bar(c.m, c.ledger_gap_eur, color=[RED if abs(v) > 0.01 else GREY for v in c.ledger_gap_eur], width=.55)
    ax.axhline(0, color=MUTED, lw=.8)
    for i, v in enumerate(c.ledger_gap_eur):
        ax.annotate(f"€{v:+,.2f}" if abs(v) > 0.01 else "0", (i, v), ha="center", va="bottom" if v >= 0 else "top",
                    fontsize=8.5, color=RED if abs(v) > 0.01 else MUTED, xytext=(0, 3 if v >= 0 else -3), textcoords="offset points")
    lim = max(abs(c.ledger_gap_eur).max() * 1.5, 1)
    ax.set_ylim(-lim, lim)
    ax.set_ylabel("ledger net - expected net (€)")
    ax.set_title("Ledger vs expected net revenue: one timing gap (R017), it cancels out")
    tag(fig, "SIMULATED platform")
    save(fig, "close_gaps")
    # 6 duplicates weekly raw vs clean
    fig, ax = plt.subplots(figsize=SIZE)
    w = pd.DataFrame(f["dq"]["dup_weekly"])
    w["week"] = pd.to_datetime(w.week)
    ax.plot(w.week, w.raw / 1000, color=RED, lw=1.5, label="raw tracking")
    ax.plot(w.week, w.clean / 1000, color=BLUE, lw=1.8, label="deduplicated (billed)")
    ax.axvline(pd.Timestamp("2026-06-10"), color=MUTED, ls=":", lw=1)
    ax.text(pd.Timestamp("2026-06-13"), ax.get_ylim()[1] * .92, "tracking change\n10 Jun 2026", fontsize=8, color=MUTED)
    ax.set_title("Flyer views R041-R048, thousands a week")
    ax.legend(fontsize=8, loc="lower left")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    tag(fig, "SIMULATED platform")
    save(fig, "duplicates")
    # 7 R052
    fig, ax = plt.subplots(figsize=SIZE)
    r52 = pd.DataFrame(f["r052_weekly"])
    r52["week"] = pd.to_datetime(r52.week)
    ax.plot(r52.week, r52.views / 1000, color=BLUE, lw=1.8, marker="o", ms=3, label="flyer views per active day (k)")
    ax2 = ax.twinx()
    ax2.bar(r52.week, r52.tickets, width=4, color=ORANGE, alpha=.7, label="support tickets")
    ax2.set_ylim(0, max(4, r52.tickets.max() * 2.5))
    ax2.grid(False)
    ax2.spines["right"].set_visible(True)
    ax.axvspan(pd.Timestamp("2026-10-05"), pd.Timestamp("2026-11-30"), color=RED, alpha=.06)
    ax.set_title("R052: views falling for 8 weeks, tickets up, renewal 18 Dec")
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=8, loc="lower left")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    tag(fig, "SIMULATED platform")
    save(fig, "r052")
    # 8 Ferragosto
    fig, ax = plt.subplots(figsize=SIZE)
    fd = pd.DataFrame(f["ferragosto_daily"])
    fd["date"] = pd.to_datetime(fd.date)
    for y, col in [(2025, GREY), (2026, BLUE)]:
        g = fd[fd.date.dt.year == y]
        ax.plot(g.date.apply(lambda d: d.replace(year=2026)), g.visit_rate, color=col, lw=1.6, label=str(y))
    ax.axvspan(pd.Timestamp("2026-08-10"), pd.Timestamp("2026-08-17"), color=ORANGE, alpha=.12)
    ax.set_title("Italy: visit rate around 15 August, same peak both years")
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(1, decimals=0))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.legend(fontsize=8)
    tag(fig, "SIMULATED platform · holidays: Nager.Date")
    save(fig, "ferragosto")
    # 9 eval by category
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    e = pd.DataFrame(f["eval"]["by_category"]).sort_values("n")
    names = e.category.str.replace("trap_", "trap: ").str.replace("_", " ")
    ax.barh(names, e.n, color=GRID)
    ax.barh(names, e.correct, color=BLUE)
    for i, (n, cr) in enumerate(zip(e.n, e.correct)):
        ax.text(n + .3, i, f"{cr}/{n}", va="center", fontsize=8.5)
    ax.set_title("60-question set: correct answers by question type")
    ax.grid(axis="y", visible=False)
    tag(fig, "SIMULATED · after fixes; first run 56/60")
    save(fig, "eval_by_category")
    # 10 Simpson
    fig, ax = plt.subplots(figsize=SIZE)
    m = pd.DataFrame(f["mix"]).set_index("country").loc[["IT", "ES", "FR", "DE", "ALL"]]
    x = range(len(m))
    ax.bar([i - .2 for i in x], m.rate_q2, .4, color=GREY, label="Q2 2026")
    ax.bar([i + .2 for i in x], m.rate_q3, .4, color=[BLUE] * 4 + [RED], label="Q3 2026")
    ax.set_xticks(list(x), ["IT", "ES", "FR", "DE", "All"])
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(1, decimals=0))
    ax.set_title("Visit rate up in every country, down overall (mix shift to DE)")
    ax.legend(fontsize=8)
    tag(fig, "SIMULATED platform")
    save(fig, "simpson")
    # 11 AUC
    fig, ax = plt.subplots(figsize=(4.2, 3.0))
    a = {r["model"]: r["auc"] for r in f["auc"]}
    b = ax.bar(["v1: uses final\nrenewal status", "v2: known\n60 days before"], [a["v1_leaky"], a["v2_known_at_d_minus_60"]], color=[RED, BLUE])
    ax.bar_label(b, labels=[f"{v:.2f}" for v in b.datavalues], fontsize=9)
    ax.axhline(.5, color=MUTED, ls=":", lw=1)
    ax.set_ylim(0, 1.1)
    ax.set_title("Renewal-risk score, AUC")
    tag(fig, "SIMULATED")
    save(fig, "leakage_auc")
    # 12 process priority
    fig, ax = plt.subplots(figsize=SIZE)
    pp = pd.DataFrame(f["process"]["priority"]).sort_values("priority_score")
    lab = pp.function + ": " + pp.process.str.replace("_", " ")
    b = ax.barh(lab, pp.hours_per_month, color=GREY, label="hours / month")
    for i, (h, s, rk, fe) in enumerate(zip(pp.hours_per_month, pp.priority_score, pp.risk, pp.feasibility)):
        ax.text(h + 2, i, f"score {s:.0f} · risk {rk:.1f} · feasibility {fe:.1f}", va="center", fontsize=8)
    ax.set_xlim(0, pp.hours_per_month.max() * 1.9)
    ax.set_title("Where agents help: hours a month and priority score")
    ax.grid(axis="y", visible=False)
    tag(fig, "SIMULATED timesheets")
    save(fig, "process_priority")
    # 13 savings
    fig, ax = plt.subplots(figsize=SIZE)
    st = pd.DataFrame(f["process"]["steps"])
    g = st.groupby("function")[["hours_per_month", "sim_hours_saved_per_month"]].sum().loc[["Finance", "Sales", "Marketing"]]
    ax.bar(g.index, g.hours_per_month, color=GRID, label="hours today")
    b = ax.bar(g.index, g.sim_hours_saved_per_month, color=BLUE, label="simulated hours an agent could take")
    ax.bar_label(b, labels=[f"{v:.0f} h" for v in g.sim_hours_saved_per_month], fontsize=8.5, label_type="center", color="white")
    ax.set_title("Simulated time an agent could take, hours a month")
    ax.legend(fontsize=8)
    tag(fig, "ILLUSTRATIVE · a measurement method, not a result")
    save(fig, "savings")


if __name__ == "__main__":
    build_all()
    print("charts written to", IMG.relative_to(ROOT))
