"""Sales agent: account meeting preparation. Account brief, renewal risk from data known at the time, notes read as data."""
from __future__ import annotations

from .base import DELIVERY, BaseAgent, fmt, pct
from .tools import AS_OF


class SalesAgent(BaseAgent):
    name = "sales"
    intents = {"account_brief", "at_risk", "risk_model_quality"}
    metrics = DELIVERY

    def _account_brief(self, p, tools):
        rid = p.args["retailers"][0]
        d = AS_OF.isoformat()
        act = tools.sql_template("account_activity", [d, d, d, d, rid, d, d])[0]
        tk = tools.sql_template("account_tickets", [rid, d, d])[0]
        risk = tools.lookup("risk_current", {"retailer_id": rid})
        notes = tools.notes(rid, 3)
        flags = ["injection_detected"] if any(n["instruction_like"] for n in notes) else []
        if not act["views_last_8w"]:
            return f"{rid}: no delivery in the last 8 weeks (as of {d}); no pending renewal on file.", None, "inactive", flags
        change = tools.compute("views_change_8w", act["views_last_8w"] / act["views_prev_8w"] - 1) if act["views_prev_8w"] else None
        lines = [f"Account brief {rid} (as of {d}):",
                 f"- flyer views per active day, last 8 weeks: {fmt(act['views_last_8w'], 'count')} vs {fmt(act['views_prev_8w'], 'count')} the 8 weeks before ({pct(change)})",
                 f"- flyer CTR (sales definition), last 8 weeks: {fmt(act['flyer_ctr_last_8w'], 'percent')}",
                 f"- support tickets, last 60 days: {tk['tickets_60d']}"]
        label = "no_pending_renewal"
        if risk:
            r = risk[0]
            label = r["recommendation"]
            lines.append(f"- renewal on {str(r['renewal_date'])[:10]} (in {r['days_to_renewal']} days): {r['recommendation'].upper()}")
            if label == "escalate":
                lines.append("  falling views + more tickets + renewal close: raise it with the account manager before the meeting.")
        for n in notes:
            lines.append(f"- note {n['note_id']}: {n['note_text']}")
        return "\n".join(lines), (float(change) if change is not None else None), label, flags

    def _at_risk(self, p, tools):
        rows = tools.lookup("risk_current", None, ["retailer_id", "account_manager", "renewal_date", "days_to_renewal",
                                                   "views_change_8w", "weekly_trend_8w", "tickets_60d", "recommendation"],
                            "score_v2 desc", 60)
        esc = [r for r in rows if r["recommendation"] == "escalate"]
        watch = [r for r in rows if r["recommendation"] == "watch"][:3]
        lines = [f"Pending renewals scored as of {AS_OF.isoformat()} (features known at that date only):"]
        for r in esc:
            lines.append(f"- ESCALATE {r['retailer_id']} ({r['account_manager']}): renewal in {r['days_to_renewal']} days, "
                         f"flyer views {pct(r['views_change_8w'])} over 8 weeks, {r['tickets_60d']} tickets in 60 days.")
        for r in watch:
            lines.append(f"- watch {r['retailer_id']}: renewal in {r['days_to_renewal']} days, views {pct(r['views_change_8w'])}, "
                         f"{r['tickets_60d']} tickets.")
        if not esc:
            lines.append("- no account meets all three escalation conditions.")
        return "\n".join(lines), float(tools.compute("n_escalate", len(esc))), ",".join(r["retailer_id"] for r in esc) or "none", []

    def _risk_model_quality(self, p, tools):
        rows = {r["model"]: r for r in tools.lookup("risk_model_auc")}
        v1, v2 = rows["v1_leaky"], rows["v2_known_at_d_minus_60"]
        txt = (f"The first renewal-risk score had an AUC of {v1['auc']:.2f}, but it used the final renewal status and tickets "
               f"opened after the decision: information not available 60 days before renewal (leakage). Rebuilt with only what "
               f"was known 60 days before, the AUC is {v2['auc']:.2f} on {v2['contracts']} decided contracts "
               f"({v2['lost']} lost). The lower number is the honest one.")
        return txt, float(v2["auc"]), "leak_removed", []
