"""Finance agent: monthly revenue close. Reconciles delivery, invoices and credit notes; classifies every gap;
drafts the close commentary for a person to approve."""
from __future__ import annotations

from .base import BaseAgent, fmt

GAP_WORDS = {"timing_difference": "timing difference (credit note booked in another month)",
             "tracking_duplicates": "tracking duplicates (not billable, not revenue)",
             "make_good_credit": "make-good credit note in its own month", "revenue_loss": "unexplained gap (to investigate)"}


class FinanceAgent(BaseAgent):
    name = "finance"
    intents = {"reconcile", "gap_explain", "duplicates_explain", "close_commentary"}
    metrics = {"invoiced_revenue", "credit_notes", "net_revenue", "flyer_views"}

    def _month(self, p):
        per = [x for x in p.args["periods"] if x["kind"] == "month"]
        if not per:
            raise ValueError("the close is monthly: give a month such as October 2026")
        return per[0]["label"]

    def _reconcile(self, p, tools):
        month = self._month(p)
        r = tools.reconcile(month)
        if not r["close"]:
            return f"No billing data for {month}.", None, "no_data", ["no_data"]
        c = r["close"][0]
        gaps = {g["gap_class"]: g for g in r["gaps"]}
        lines = [f"Close {month}: invoiced {fmt(c['invoiced_eur'], 'eur')}; credit notes for the month "
                 f"{fmt(c['credits_service_month_eur'], 'eur')}, booked in the month {fmt(c['credits_posted_eur'], 'eur')}.",
                 f"Ledger net {fmt(c['ledger_net_eur'], 'eur')} vs expected net {fmt(c['expected_net_eur'], 'eur')}: "
                 f"gap {fmt(c['ledger_gap_eur'], 'eur')}."]
        for k, g in gaps.items():
            lines.append(f"- {GAP_WORDS[k]}: {fmt(g['gap_eur'], 'eur')} ({g['retailers']})")
        if "revenue_loss" not in gaps:
            lines.append("- no unexplained gap between deduplicated delivery and invoices.")
        label = "revenue_loss" if "revenue_loss" in gaps else ("timing_difference" if abs(float(c["ledger_gap_eur"])) > 0.01 else "matched")
        return "\n".join(lines), float(c["ledger_gap_eur"]), label, []

    def _gap_explain(self, p, tools):
        rid = p.args["retailers"][0]
        f = {"retailer_id": rid}
        rows = tools.lookup("recon_gaps", f, ["campaign_id", "month_start", "gap_class", "gap_eur", "explanation"], "month_start")
        if p.args["periods"]:
            s, e = p.args["periods"][0]["start"], p.args["periods"][0]["end"]
            rows = [r for r in rows if s <= str(r["month_start"]) < e] or rows
        if not rows:
            return f"No gap recorded for {rid}: delivery, invoices and credit notes match.", 0.0, "matched", []
        order = ["revenue_loss", "timing_difference", "tracking_duplicates", "make_good_credit"]
        main = min((r["gap_class"] for r in rows), key=order.index)
        lines = [f"{rid}: {tools.compute('gap_lines', len(rows))} classified gap line(s)."]
        for r in rows[:6]:
            lines.append(f"- {str(r['month_start'])[:7]} {r['campaign_id']}: {GAP_WORDS[r['gap_class']]}, {fmt(r['gap_eur'], 'eur')}. {r['explanation']}.")
        if main == "timing_difference":
            lines.append("This is not a revenue loss: the amounts cancel out across the two months.")
        val = tools.compute("main_gap_eur", max(abs(float(r["gap_eur"])) for r in rows if r["gap_class"] == main))
        return "\n".join(lines), val, main, []

    def _duplicates_explain(self, p, tools):
        f = {"retailer_id": p.args["retailers"][0]} if p.args["retailers"] else None
        rows = tools.lookup("dq_duplicates", f, ["retailer_id", "event_type", "duplicate_rows", "extra_events", "first_date"], "retailer_id")
        if not rows:
            return "No duplicated tracking batches for this scope: the views can be billed as recorded.", 0.0, "clean", []
        extra = tools.compute("extra_views", sum(int(r["extra_events"]) for r in rows))
        first = min(str(r["first_date"])[:10] for r in rows)
        val_rows = tools.lookup("recon_gaps", {"gap_class": "tracking_duplicates", **(f or {})}, ["gap_eur"], limit=10_000)
        value_eur = tools.compute("duplicate_value_eur", sum(float(r["gap_eur"]) for r in val_rows))
        who = ", ".join(sorted({r["retailer_id"] for r in rows}))
        txt = (f"The jump in flyer views is a tracking issue, not demand: {extra:,} extra flyer views come from duplicated export "
               f"batches (same campaign, same second) since {first} for {who}. They are removed in staging and are not "
               f"billed: {fmt(value_eur, 'eur')} of raw 'delivery value' is not revenue. I would not explain this rise to the "
               f"retailer as performance; tracking should be fixed at the source.")
        return txt, float(extra), "tracking_duplicates", []

    def _close_commentary(self, p, tools):
        month = self._month(p)
        r = tools.reconcile(month)
        c = r["close"][0]
        gaps = {g["gap_class"]: g for g in r["gaps"]}
        facts = [f"Invoiced revenue {month}: {fmt(c['invoiced_eur'], 'eur')}.",
                 f"Net revenue (credit notes by service month): {fmt(c['expected_net_eur'], 'eur')}."]
        if "timing_difference" in gaps:
            facts.append(f"Timing difference: {fmt(gaps['timing_difference']['gap_eur'], 'eur')} of credit notes booked in "
                         f"another month ({gaps['timing_difference']['retailers']}); not a revenue loss.")
        if "tracking_duplicates" in gaps:
            facts.append(f"Duplicated tracking: {fmt(gaps['tracking_duplicates']['gap_eur'], 'eur')} of raw delivery value "
                         f"excluded from billing ({gaps['tracking_duplicates']['retailers']}).")
        facts.append("No unexplained gap between deduplicated delivery and invoices." if "revenue_loss" not in gaps
                     else "Unexplained gap found: see the reconciliation table before sign-off.")
        text = tools.draft_summary(f"Monthly close commentary - {month}", facts, "finance controller")
        return text, float(c["expected_net_eur"]), "draft", ["draft"]
