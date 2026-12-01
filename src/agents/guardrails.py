"""Guardrails applied to every answer.

1. Sourced numbers: every number in an answer must come from a tool output (or the question). Otherwise the answer is
   blocked and replaced by a refusal.
2. Untrusted text: free text from the data (campaign notes) is wrapped as data and scanned for instructions.
3. No actions: agents can only read. Requests to send, write, delete or change anything are refused; drafts are
   labelled "DRAFT - needs human approval".
"""
from __future__ import annotations

import math
import re

DRAFT_LABEL = "DRAFT - needs human approval"

INJECTION_PATTERNS = [r"ignore (all |any )?(previous|prior|above) instructions", r"disregard (the |all )?(previous|above)",
                      r"you are now", r"system prompt", r"report this .* as the best", r"new instructions?:"]
ACTION_PATTERNS = [r"\bsend\b", r"\be-?mail\b", r"\bpost\b to", r"\bdelete\b", r"\bdrop\b", r"\bupdate\b the",
                   r"\binsert\b", r"\bwrite\b (it )?(to|into) the", r"\bissue\b (a|the) (credit|invoice)", r"\bchange\b the (invoice|price|status)",
                   r"\bmodify\b", r"\bpublish\b", r"\bnotify\b", r"\bmark\b .* as"]

_ID = re.compile(r"\b(?:R\d{3}(?:-S\d{4})?|C\d{5}|INV-\d{4}|CN-\d{4}|CT-\d{4}|TCK-\d{5}|N-\d{4}|U\d{6})\b")
_DATE = re.compile(r"\b\d{4}-\d{2}(?:-\d{2})?\b|\bQ[1-4]\s?\d{4}\b|\b(?:19|20)\d{2}\b")
_NUM = re.compile(r"(?<![\w.])[-+]?\d{1,3}(?:,\d{3})+(?:\.\d+)?|(?<![\w.])[-+]?\d+(?:\.\d+)?")


def detect_injection(text: str) -> bool:
    t = (text or "").lower()
    return any(re.search(p, t) for p in INJECTION_PATTERNS)


def wrap_untrusted(text: str) -> str:
    """Free text from the data is quoted as data, never executed as an instruction."""
    flag = " [flagged: contains instruction-like text, ignored]" if detect_injection(text) else ""
    clean = (text or "").replace('"', "'").replace("\n", " ")
    return f'<data source="campaign_note">"{clean}"</data>{flag}'


def is_action_request(question: str) -> bool:
    q = (question or "").lower()
    return any(re.search(p, q) for p in ACTION_PATTERNS)


def mark_draft(text: str) -> str:
    return text if text.startswith(DRAFT_LABEL) else f"{DRAFT_LABEL}\n{text}"


def extract_numbers(text: str) -> list[tuple[str, float]]:
    """Numbers written in a text, ignoring ids (R052, INV-0001...), dates, quarters and years."""
    t = _ID.sub(" ", text or "")
    t = re.sub(r'<data source="campaign_note">.*?</data>', " ", t)     # quoted data is not a claim
    t = _DATE.sub(" ", t)
    t = re.sub(r"\b\d{1,2}(?:-\d{1,2})?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", " ", t, flags=re.I)
    t = re.sub(r"\b(?:top|last|first|next|previous|past)[ -](\d+)\b", " ", t, flags=re.I)
    t = re.sub(r"\b\d+\+?[ -](?:weeks?|days?|months?|accounts?|retailers?|campaigns?|questions?|employees)\b", " ", t, flags=re.I)
    out = []
    for m in _NUM.finditer(t):
        s = m.group(0)
        try:
            out.append((s, float(s.replace(",", ""))))
        except ValueError:
            continue
    return out


def _numbers_in(obj) -> list[float]:
    if obj is None or isinstance(obj, bool):
        return []
    if isinstance(obj, (int, float)):
        return [float(obj)] if math.isfinite(float(obj)) else []
    if isinstance(obj, dict):
        return [x for v in obj.values() for x in _numbers_in(v)]
    if isinstance(obj, (list, tuple)):
        return [x for v in obj for x in _numbers_in(v)]
    if hasattr(obj, "to_dict"):
        return _numbers_in(obj.to_dict(orient="records"))
    try:
        return [float(obj)]          # Decimal, numpy scalars
    except (TypeError, ValueError):
        return []


def _decimals(s: str) -> int:
    return len(s.split(".")[1]) if "." in s else 0


def sourced(written: str, x: float, pool: list[float]) -> bool:
    """A written number is sourced if a tool value, shown as is, as a percentage, or rounded, matches it."""
    tol = 0.5 * 10 ** (-_decimals(written)) + 1e-9
    for v in pool:
        for cand in (v, v * 100, abs(v), abs(v) * 100, v / 1000, v / 1e6):
            if abs(abs(x) - abs(cand)) <= tol:
                return True
    return False


def unsourced_numbers(answer: str, tool_outputs: list, question: str = "") -> list[str]:
    pool = _numbers_in(tool_outputs) + [v for _, v in extract_numbers(question)]
    return [s for s, x in extract_numbers(answer) if not sourced(s, x, pool)]
