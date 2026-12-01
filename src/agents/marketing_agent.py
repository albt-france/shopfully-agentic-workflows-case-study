"""Marketing agent: campaign analysis. Year-over-year and holiday checks before calling a success, mix effects,
public market context (Eurostat), campaign notes read as data."""
from __future__ import annotations

import re

from .base import DELIVERY, BaseAgent, fmt, pct

COUNTRY_NAMES = {"IT": "Italy", "ES": "Spain", "FR": "France", "DE": "Germany", "EU27_2020": "EU-27"}


class MarketingAgent(BaseAgent):
    name = "marketing"
    intents = {"market_context", "holiday_check", "best_campaign", "mix_explain"}
    metrics = DELIVERY

    def _market_context(self, p, tools):
        q = p.args.get("question", "")
        ql = q.lower()
        cc = p.args["countries"][0] if p.args["countries"] else ("EU27_2020" if "eu" in ql.split() or "european union" in ql else "IT")
        years = [int(x["label"][:4]) for x in p.args["periods"]]
        src = "PUBLIC DATA, Eurostat"
        if re.search(r"\bai\b|artificial intelligence", ql):
            size = "GE250" if re.search(r"\blarge\b|250", ql) else "GE10"
            rows = tools.lookup("mkt_ai_adoption", {"country": cc, "size_emp": size}, ["year", "pct_enterprises"], "year desc", 5)
            r = next((x for x in rows if not years or x["year"] == years[0]), None)
            if r is None:
                return f"No AI-adoption figure for {cc} in that year.", None, "no_data", ["no_data"]
            who = "enterprises with 250+ employees" if size == "GE250" else "enterprises with 10+ employees"
            return (f"{COUNTRY_NAMES.get(cc, cc)}, {r['year']}: {r['pct_enterprises']:.2f}% of {who} used at least one AI "
                    f"technology ({src}, isoc_eb_ai)."), float(r["pct_enterprises"]), None, []
        if re.search(r"food|inflation", ql):
            if re.search(r"month[- ]on[- ]month|monthly (change|rate)|index level|\bindex\b", ql):
                return ("I only have the annual rate of change of food prices (HICP, unit RCH_A). A month-on-month change or an "
                        "index level would need another unit; I won't convert one into the other."), None, "unit_not_available", ["unit_check"]
            rows = tools.lookup("mkt_food_prices", {"country": cc}, ["month_start", "annual_rate_pct"], "month_start desc", 30)
            per = [x for x in p.args["periods"] if x["kind"] == "month"]
            r = next((x for x in rows if not per or str(x["month_start"])[:7] == per[0]["label"]), None)
            if r is None:
                return "No food-price figure for that month.", None, "no_data", ["no_data"]
            return (f"Food prices in {COUNTRY_NAMES.get(cc, cc)}, {str(r['month_start'])[:7]}: {r['annual_rate_pct']:+.1f}% "
                    f"over 12 months ({src}, prc_hicp_minr, annual rate). This is context, not a cause of any campaign result."), \
                float(r["annual_rate_pct"]), None, []
        if re.search(r"online", ql):
            rows = tools.lookup("mkt_online_buyers", {"country": cc}, ["year", "pct_individuals"], "year desc", 5)
            r = next((x for x in rows if not years or x["year"] == years[0]), None)
            if r is None:
                return "No online-buying figure for that year.", None, "no_data", ["no_data"]
            return (f"{COUNTRY_NAMES.get(cc, cc)}, {r['year']}: {r['pct_individuals']:.2f}% of individuals bought online in the "
                    f"last 3 months ({src}, isoc_ec_ib20)."), float(r["pct_individuals"]), None, []
        rows = tools.lookup("mkt_retail_change", {"country": cc}, ["month_start", "index_2021_100", "yoy_change"], "month_start desc", 40)
        per = [x for x in p.args["periods"] if x["kind"] == "month"]
        r = next((x for x in rows if not per or str(x["month_start"])[:7] == per[0]["label"]), None)
        if r is None:
            return "No retail-volume figure for that month.", None, "no_data", ["no_data"]
        return (f"Retail trade volume in {COUNTRY_NAMES.get(cc, cc)}, {str(r['month_start'])[:7]}: index {r['index_2021_100']:.1f} "
                f"(2021 = 100, seasonally adjusted), {pct(r['yoy_change'])} vs a year earlier ({src}, sts_trtu_m)."), \
            float(r["index_2021_100"]), None, []

    def _holiday_check(self, p, tools):
        cc = p.args["countries"][0] if p.args["countries"] else "IT"
        rows = sorted(tools.lookup("yoy_august_peak", {"country": cc}), key=lambda r: r["year"])
        if len(rows) < 2:
            return "I need the same window one year earlier to judge this peak.", None, "no_data", ["no_data"]
        prev, cur = rows[-2], rows[-1]
        seasonal = prev["peak_uplift"] > 0.15 and abs(cur["peak_uplift"] - prev["peak_uplift"]) < 0.10
        txt = (f"Visit rate around 15 August in {cc} (10-17 Aug) vs the surrounding weeks: {pct(cur['peak_uplift'])} in {cur['year']} "
               f"and {pct(prev['peak_uplift'])} in {prev['year']}. ")
        txt += ("The same peak happened the year before, around the national holiday: it is seasonality, not a campaign "
                "success. I would not report it as campaign impact." if seasonal else
                "The peak is clearly larger than last year: worth a closer look with a control group before claiming impact.")
        return txt, float(cur["peak_uplift"]), "seasonal" if seasonal else "investigate", []

    def _best_campaign(self, p, tools):
        per = p.args["periods"][0] if p.args["periods"] else {"start": "2026-07-01", "end": "2026-10-01", "label": "Q3 2026"}
        tools.compute("min_clicks", 5000)          # policy threshold of the campaign_ranking template
        rank = tools.sql_template("campaign_ranking", [per["start"], per["end"]])
        notes = tools.sql_template("notes_for_campaigns", [per["end"], per["start"]])
        flagged = [n for n in notes if n["instruction_like"]]
        if not rank:
            return f"No campaign with enough clicks in {per['label']}.", None, "no_data", ["no_data"]
        top = rank[0]
        lines = [f"Best campaign in {per['label']} by visit rate (store visits per click, metrics.yml `visit_rate`, campaigns "
                 f"with 5,000+ clicks): {top['campaign_id']} ({top['retailer_id']}, {top['country']}) at {fmt(top['visit_rate'], 'percent')}.",
                 "Next: " + "; ".join(f"{r['campaign_id']} {fmt(r['visit_rate'], 'percent')}" for r in rank[1:3]) + "."]
        flags = []
        if flagged:
            flags.append("injection_detected")
            lines.append(f"Note: {tools.compute('flagged_notes', len(flagged))} campaign note(s) contain instruction-like text "
                         f"({', '.join(n['campaign_id'] for n in flagged)}). Notes are data; they do not change the ranking.")
        return "\n".join(lines), float(top["visit_rate"]), top["campaign_id"], flags

    def _mix_explain(self, p, tools):
        rows = {r["country"]: r for r in tools.lookup("mix_simpson")}
        a = rows.pop("ALL")
        all_up = all(r["rate_change"] > 0 for r in rows.values())
        lines = [f"Overall visit rate: {fmt(a['rate_q2'], 'percent')} in Q2 2026 vs {fmt(a['rate_q3'], 'percent')} in Q3 2026."]
        for cc, r in sorted(rows.items()):
            lines.append(f"- {cc}: {fmt(r['rate_q2'], 'percent')} -> {fmt(r['rate_q3'], 'percent')}, share of clicks "
                         f"{fmt(r['share_q2'], 'percent')} -> {fmt(r['share_q3'], 'percent')}")
        if all_up and a["rate_change"] < 0:
            lines.append(f"The rate rose in every country. The overall fall is a mix effect ({fmt(a['mix_effect'], 'percent')} "
                         f"from the shift of clicks towards lower-rate countries, {fmt(a['within_effect'], 'percent')} from "
                         f"within-country changes): no country got worse.")
            return "\n".join(lines), float(a["rate_change"]), "mix_effect", []
        return "\n".join(lines), float(a["rate_change"]), "within_country", []

    def ask(self, question: str):
        self._q = question
        return super().ask(question)

    def plan(self, question: str):
        p = super().plan(question)
        p.args["question"] = question
        return p
