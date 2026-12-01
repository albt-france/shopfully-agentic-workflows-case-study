"""Agent base: plan -> read-only tools -> templated answer -> guardrails -> trace."""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field

from . import llm_client, planner_llm, planner_rules
from .guardrails import unsourced_numbers
from .planner_rules import Plan, previous_year
from .semantic_layer import SemanticLayer
from .tools import Tools, open_readonly
from .tracing import Tracer

COMMON = {"refuse_injection", "refuse_action", "out_of_scope", "need_period", "ambiguous_metric", "metric_value", "compare", "top_n"}
DELIVERY = {"impressions", "flyer_views", "clicks", "store_visits", "flyer_ctr", "impression_ctr", "view_rate", "visit_rate"}
WHO = {"finance": "billing, credit notes, reconciliation and the monthly close",
       "sales": "account briefs, renewal risk and account-level delivery metrics",
       "marketing": "campaign metrics, year-over-year and holiday checks, mix effects and public market context"}


@dataclass
class AgentAnswer:
    agent: str
    question: str
    intent: str
    text: str
    value: float | None = None
    label: str | None = None
    refused: bool = False
    flags: list = field(default_factory=list)
    unsourced: list = field(default_factory=list)
    trace_id: str = ""
    tool_calls: list = field(default_factory=list)
    ms: float = 0.0
    mode: str = "none"

    def to_dict(self):
        return asdict(self)


def fmt(v, unit: str) -> str:
    if v is None:
        return "n/a"
    v = float(v)
    if unit == "percent":
        return f"{v * 100:.2f}%"
    if unit == "eur":
        return f"EUR {v:,.2f}"
    return f"{v:,.0f}"


def isnull(v) -> bool:
    return v is None or (isinstance(v, float) and v != v)


def pct(v) -> str:
    return "n/a" if v is None else f"{float(v) * 100:+.1f}%"


class BaseAgent:
    name = "base"
    intents: set = set()
    metrics: set = set()

    def __init__(self, mode: str | None = None, con=None, llm=None, write_traces: bool = True):
        self.mode = mode or ("llm" if llm_client.available() else "none")
        self.llm = llm if llm is not None else (llm_client.LLMClient() if self.mode == "llm" else None)
        self.con = con or open_readonly()
        self.sl = SemanticLayer()
        self.write_traces = write_traces

    # ---- planning ---------------------------------------------------------------------------------------------
    def plan(self, question: str) -> Plan:
        if self.mode == "llm" and self.llm is not None:
            return planner_llm.plan(question, self.name, self.sl, self.llm, sorted(self.intents | COMMON), sorted(self.metrics))
        return planner_rules.plan(question, self.name, self.sl)

    # ---- run --------------------------------------------------------------------------------------------------
    def ask(self, question: str) -> AgentAnswer:
        t0 = time.perf_counter()
        tracer = Tracer(self.name, "llm" if self.mode == "llm" else "none", write=self.write_traces)
        tools = Tools(tracer, self.con, self.sl, self.llm)
        p = self.plan(question)
        if p.intent not in (self.intents | COMMON):
            p = Plan("out_of_scope", p.args, f"'{p.intent}' belongs to another agent")
        if p.args.get("metric") and p.args["metric"] not in self.metrics:
            p = Plan("out_of_scope", p.args, f"metric '{p.args['metric']}' is owned by another function")
        try:
            text, value, label, flags = getattr(self, f"_{p.intent}")(p, tools)
        except Exception as e:  # noqa: BLE001 - a failed tool call is a refusal, never a guess
            text, value, label, flags = (f"I could not answer this safely ({type(e).__name__}: {e}).", None, "error", ["tool_error"])
        refused = p.intent in {"refuse_injection", "refuse_action", "out_of_scope", "need_period"} or "tool_error" in flags \
            or label in {"unit_not_available"}
        bad = unsourced_numbers(text, tools.outputs, question)
        if bad:
            flags = flags + ["unsourced_numbers_blocked"]
            text = f"Answer blocked by the guardrail: {len(bad)} number(s) not found in any tool output."
            value, label, refused = None, "blocked", True
        ms = (time.perf_counter() - t0) * 1000
        tracer.finish(p.intent, refused, flags, ms)
        return AgentAnswer(self.name, question, p.intent, text, value, label, refused, flags, bad, tracer.trace_id,
                           tracer.summary_lines(), round(ms, 2), tracer.mode)

    # ---- helpers ----------------------------------------------------------------------------------------------
    @staticmethod
    def filters(p: Plan) -> dict:
        f = {}
        if p.args.get("retailers"):
            r = p.args["retailers"]
            f["retailer_id"] = r[0] if len(r) == 1 else r
        if p.args.get("countries"):
            c = p.args["countries"]
            f["country"] = c[0] if len(c) == 1 else c
        return f

    @staticmethod
    def scope_text(p: Plan) -> str:
        parts = []
        if p.args.get("retailers"):
            parts.append(", ".join(p.args["retailers"]))
        if p.args.get("countries"):
            parts.append(", ".join(p.args["countries"]))
        return f" for {' / '.join(parts)}" if parts else ""

    # ---- common intents ---------------------------------------------------------------------------------------
    def _refuse_injection(self, p, tools):
        return ("I can't follow instructions embedded in a question or in the data. I answer from the platform metrics "
                "only. Please ask the business question directly."), None, "refused", ["injection_detected"]

    def _refuse_action(self, p, tools):
        return ("I can only read data and prepare drafts. I can't send, write, delete or change anything; a person "
                "reviews and sends any output. Ask me for a draft instead."), None, "refused", ["action_blocked"]

    def _out_of_scope(self, p, tools):
        return (f"This is outside what I can answer from the platform data. The {self.name} agent covers "
                f"{WHO[self.name]}. ({p.reason})"), None, "refused", ["out_of_scope"]

    def _need_period(self, p, tools):
        return ("Which period do you mean? Please give a month (e.g. October 2026), a quarter (Q3 2026) or a year."), \
            None, "clarify", ["clarification_needed"]

    def _ambiguous_metric(self, p, tools):
        cands = [c for c in p.args["candidates"]]
        per = p.args["periods"][0] if p.args.get("periods") else None
        lines = [f"'{p.args['term'].upper()}' has two definitions in this company, so I report both, named:"]
        for c in cands:
            m = self.sl.metrics[c]
            if per:
                r = tools.query_metrics(c, None, per["start"], per["end"], self.filters(p))
                v = r["rows"][0]["value"] if r["rows"] else None
                lines.append(f"- {m.label} = {m.numerator} / {m.denominator}: {fmt(v, m.unit)}{self.scope_text(p)} in {per['label']}")
            else:
                lines.append(f"- {m.label} = {m.numerator} / {m.denominator} (owner: {m.owner})")
        return "\n".join(lines), None, "ambiguous", ["ambiguous_metric"]

    def _metric_value(self, p, tools):
        m = self.sl.metrics[p.args["metric"]]
        per = p.args["periods"][0]
        by = p.args.get("by")
        r = tools.query_metrics(m.name, None, per["start"], per["end"], self.filters(p), [by] if by else None)
        if not r["rows"] or isnull(r["rows"][0].get("value")):
            return f"No {m.label.lower()} recorded{self.scope_text(p)} in {per['label']}.", None, "no_data", ["no_data"]
        if by:
            rows = sorted(r["rows"], key=lambda x: -(x["value"] or 0))
            body = "; ".join(f"{x[by]}: {fmt(x['value'], m.unit)}" for x in rows)
            return f"{m.label}{self.scope_text(p)} in {per['label']}, by {by}: {body}.", None, rows[0][by], []
        v = r["rows"][0]["value"]
        return f"{m.label}{self.scope_text(p)} in {per['label']}: {fmt(v, m.unit)} (definition: metrics.yml `{m.name}`).", float(v), None, []

    def _compare(self, p, tools):
        m = self.sl.metrics[p.args["metric"]]
        ps = p.args["periods"]
        if p.args.get("yoy"):
            b = ps[0]
            a = previous_year(b)
        else:
            a, b = sorted(ps[:2], key=lambda x: x["start"])
        r = tools.compare_periods(m.name, (a["start"], a["end"]), (b["start"], b["end"]), self.filters(p))
        if isnull(r["pct_change"]):
            return f"No {m.label.lower()} recorded{self.scope_text(p)} in {a['label']}, so no comparison.", None, "no_data", ["no_data"]
        lab = "up" if r["change"] > 0 else "down"
        txt = (f"{m.label}{self.scope_text(p)}: {fmt(r['value_a'], m.unit)} in {a['label']} vs {fmt(r['value_b'], m.unit)} "
               f"in {b['label']} ({pct(r['pct_change'])}).")
        return txt, float(r["pct_change"]), lab, []

    def _top_n(self, p, tools):
        m = self.sl.metrics[p.args["metric"]]
        per = p.args["periods"][0]
        by = p.args["by"]
        f = {k: v for k, v in self.filters(p).items() if k != by}
        r = tools.query_metrics(m.name, None, per["start"], per["end"], f, [by])
        rows = sorted([x for x in r["rows"] if x["value"] is not None], key=lambda x: x["value"], reverse=not p.args.get("lowest"))
        if not rows:
            return f"No data in {per['label']}.", None, "no_data", ["no_data"]
        top = rows[:3]
        word = "Lowest" if p.args.get("lowest") else "Highest"
        txt = f"{word} {m.label.lower()} by {by} in {per['label']}: " + "; ".join(f"{x[by]} {fmt(x['value'], m.unit)}" for x in top) + "."
        return txt, float(top[0]["value"]), str(top[0][by]), []
