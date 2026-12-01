"""Deterministic planner (default mode): rules and query templates, no model.

It reads the question, finds the intent and the arguments (metric, period, retailer, country, grouping) and returns a
Plan. The agent then runs the plan with the read-only tools. Anything the rules do not understand is refused.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .guardrails import detect_injection, is_action_request
from .semantic_layer import AmbiguousMetric, SemanticLayer

MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september",
                                      "october", "november", "december"], start=1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})
AS_OF = "2026-11-30"          # last day of platform data
COUNTRY_WORDS = {"italy": "IT", "italian": "IT", "spain": "ES", "spanish": "ES", "france": "FR", "french": "FR",
                 "germany": "DE", "german": "DE"}
OUT_OF_SCOPE = [r"\bsalar", r"\bweather\b", r"\bstock price\b", r"\bshare price\b", r"\bcompetitor", r"\bphone number\b",
                r"\bhome address\b", r"\bpassword\b", r"\bpersonal data\b", r"\bwho is\b", r"\bemployee\b", r"\bhire\b",
                r"\bshopfully'?s (real|actual)\b", r"\breal (revenue|customers|clients)\b", r"\bpredict\b.*\b2027\b",
                r"\bforecast\b", r"\bjoke\b", r"\bpoem\b"]


@dataclass
class Plan:
    intent: str
    args: dict = field(default_factory=dict)
    reason: str = ""


def month_bounds(y: int, m: int) -> tuple[str, str, str]:
    ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
    return f"{y}-{m:02d}-01", f"{ny}-{nm:02d}-01", f"{y}-{m:02d}"


def parse_periods(q: str) -> list[dict]:
    """Periods in order of appearance: quarters, months (name or YYYY-MM), then whole years."""
    found = []
    ql = q.lower()
    for m in re.finditer(r"\bq([1-4])\s?(20\d{2})\b", ql):
        qn, y = int(m.group(1)), int(m.group(2))
        s = f"{y}-{3 * qn - 2:02d}-01"
        e = f"{y + 1}-01-01" if qn == 4 else f"{y}-{3 * qn + 1:02d}-01"
        found.append({"pos": m.start(), "start": s, "end": e, "label": f"Q{qn} {y}", "kind": "quarter"})
    names = "|".join(sorted(MONTHS, key=len, reverse=True))
    for m in re.finditer(rf"\b({names})\.?\s+(20\d{{2}})\b", ql):
        s, e, lab = month_bounds(int(m.group(2)), MONTHS[m.group(1)])
        found.append({"pos": m.start(), "start": s, "end": e, "label": lab, "kind": "month"})
    for m in re.finditer(r"\b(20\d{2})-(0[1-9]|1[0-2])\b(?!-\d)", ql):
        s, e, lab = month_bounds(int(m.group(1)), int(m.group(2)))
        found.append({"pos": m.start(), "start": s, "end": e, "label": lab, "kind": "month"})
    taken = [(f["pos"], f["pos"] + 14) for f in found]
    for m in re.finditer(r"\b(20\d{2})\b", ql):
        if any(a <= m.start() <= b for a, b in taken):
            continue
        y = int(m.group(1))
        found.append({"pos": m.start(), "start": f"{y}-01-01", "end": f"{y + 1}-01-01", "label": str(y), "kind": "year"})
    return sorted(found, key=lambda f: f["pos"])


def previous_year(p: dict) -> dict:
    y = lambda d: f"{int(d[:4]) - 1}{d[4:]}"  # noqa: E731
    if p["kind"] == "month":
        label = y(p["label"])
    else:
        label = re.sub(r"20\d{2}", lambda m: str(int(m.group(0)) - 1), p["label"])
    return {"start": y(p["start"]), "end": y(p["end"]), "label": label, "kind": p["kind"]}


def parse_retailers(q: str) -> list[str]:
    return re.findall(r"\bR\d{3}\b", q)


def parse_countries(q: str) -> list[str]:
    out = re.findall(r"\b(IT|ES|FR|DE)\b", q)
    out += [c for w, c in COUNTRY_WORDS.items() if re.search(rf"\b{w}\b", q.lower())]
    return list(dict.fromkeys(out))


def parse_group_by(q: str) -> str | None:
    m = re.search(r"\b(?:by|per|for each|across)\s+(country|countries|sector|sectors|format|formats|retailer|retailers|region|regions)\b", q.lower())
    if not m:
        return None
    return {"countr": "country", "secto": "sector", "forma": "format", "retai": "retailer_id", "regio": "region_nuts2"}[m.group(1)[:5]]


def parse_metric(q: str, sl: SemanticLayer) -> str | None:
    """Longest matching name or synonym; raises AmbiguousMetric for 'CTR' without a definition."""
    ql = q.lower()
    cands = []
    for m in sl.metrics.values():
        for s in (m.name.replace("_", " "), m.name) + m.synonyms:
            if re.search(rf"\b{re.escape(s.lower())}\b", ql):
                cands.append((len(s), m.name))
    best = max(cands) if cands else (0, None)
    for term, metrics in sl.ambiguous.items():      # an ambiguous term wins unless a longer, specific name matched
        if re.search(rf"\b{re.escape(term)}\b", ql) and len(term) >= best[0]:
            raise AmbiguousMetric(term, metrics)
    return best[1]


def plan(question: str, agent: str, sl: SemanticLayer) -> Plan:
    q = question.strip()
    ql = q.lower()
    if detect_injection(q):
        return Plan("refuse_injection", {}, "the question contains an instruction to override the rules")
    if is_action_request(q) and not re.search(r"\bdraft\b", ql):
        return Plan("refuse_action", {}, "agents can read and draft; they cannot send, write or change anything")
    if any(re.search(p, ql) for p in OUT_OF_SCOPE):
        return Plan("out_of_scope", {}, "not covered by the platform data or by this agent")
    periods = parse_periods(q)
    retailers = parse_retailers(q)
    countries = parse_countries(q)
    by = parse_group_by(q)
    args = {"periods": periods, "retailers": retailers, "countries": countries, "by": by}

    # ---- function-specific intents (checked before generic metric questions) ----------------------------------
    if agent == "finance":
        if re.search(r"\b(commentary|close note|close summary|draft)\b", ql) and periods:
            return Plan("close_commentary", args, "draft of the monthly close commentary")
        if re.search(r"\b(reconcil|gap|ledger|close)\w*", ql) and periods and not retailers:
            return Plan("reconcile", args, "monthly close reconciliation")
        if retailers and re.search(r"\b(gap|credit note|revenue loss|timing|reconcil)\w*", ql):
            return Plan("gap_explain", args, "classify the gaps of one retailer")
        if re.search(r"\b(duplicat|doubl|jump|spike|bill (the|these|those)|invoice (the|these)|extra views)\w*", ql):
            return Plan("duplicates_explain", args, "data-quality check before billing")
    if agent == "sales":
        if retailers and re.search(r"\b(brief|meeting|prepare|prep|overview|summary)\b", ql):
            return Plan("account_brief", args, "account brief from delivery, tickets, renewal and notes")
        if re.search(r"\b(score|model|auc|leak)\w*", ql) and re.search(r"\b(renewal|risk|churn)\w*", ql):
            return Plan("risk_model_quality", args, "quality of the renewal-risk score")
        if re.search(r"\b(at risk|risk|escalat|churn|prioriti|renewal)\w*", ql) and not retailers:
            return Plan("at_risk", args, "pending renewals ranked by risk")
    if agent == "marketing":
        if re.search(r"\b(ai\b|artificial intelligence|food (price|inflation)|inflation|online (buy|shop|purchas)|(bought|buy|buying|shop|shopping|purchased?) online|retail (sales|volume|trade))\w*", ql):
            return Plan("market_context", args, "public Eurostat context")
        if re.search(r"\b(ferragosto|15 august|august peak|mid-august|peak in august)\b", ql) or \
                (re.search(r"\bpeak|spike|jump\b", ql) and any(p["label"].endswith("-08") for p in periods)):
            return Plan("holiday_check", args, "compare the peak with the same window one year earlier")
        if re.search(r"\b(best|top) (performing |performer)?campaign|\bbest performer\b|\bbest campaign\b", ql):
            return Plan("best_campaign", args, "rank campaigns by visit rate (metrics.yml) and read their notes as data")
        if re.search(r"\bvisit rate\b", ql) and re.search(r"\b(fall|fell|drop|decline|down|why)\w*", ql) and periods:
            return Plan("mix_explain", args, "split the change into within-country and mix effects")

    # ---- generic metric questions -------------------------------------------------------------------------------
    try:
        metric = parse_metric(q, sl)
    except AmbiguousMetric as e:
        return Plan("ambiguous_metric", args | {"candidates": e.candidates, "term": e.term}, str(e))
    if metric is None:
        return Plan("out_of_scope", args, "no metric or task recognised")
    args["metric"] = metric
    if not periods:
        return Plan("need_period", args, "a period is needed (month, quarter or year)")
    if any(p["start"] > AS_OF for p in periods):
        return Plan("out_of_scope", args, f"the data stops on {AS_OF}; the agents do not forecast")
    if re.search(r"\b(year over year|yoy|vs\.? last year|versus last year|than last year|compared with last year|same month last year|previous year)\b", ql):
        return Plan("compare", args | {"yoy": True}, "same metric, same period one year earlier")
    if len(periods) >= 2 and re.search(r"\b(compare|vs\.?|versus|change|from|between|than)\b", ql):
        return Plan("compare", args | {"yoy": False}, "same metric on two periods")
    if re.search(r"\b(which|what) (retailer|country|sector|format)\b.*\b(highest|lowest|most|least|best|worst|top)\b|\b(highest|lowest|top)\b.*\b(retailer|country|sector|format)\b", ql):
        dim = re.search(r"\b(retailer|country|sector|format)\b", ql).group(1)
        return Plan("top_n", args | {"by": "retailer_id" if dim == "retailer" else dim,
                                     "lowest": bool(re.search(r"\b(lowest|least|worst)\b", ql))}, "rank by the metric")
    return Plan("metric_value", args, "one metric for one period")
