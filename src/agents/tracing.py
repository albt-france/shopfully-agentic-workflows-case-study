"""Tracing: one JSONL line per tool call (tool, parameters, duration, rows) and one per answer.

No free text from the data and no personal content is written: parameters are metric names, ids, dates and filters.
Files: traces/<mode>_<date>.jsonl (LLM runs: traces/llm_<date>.jsonl, kept local).
"""
from __future__ import annotations

import json
import time
import uuid
from contextlib import contextmanager
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TRACES = ROOT / "traces"
SAFE_KEYS = {"metric", "grain", "start", "end", "filters", "group_by", "month", "view", "period_a", "period_b", "retailer_id",
             "country", "year", "indicator", "limit", "by", "rank_by", "kind", "n_facts"}


class Tracer:
    def __init__(self, agent: str, mode: str = "none", write: bool = True):
        self.agent, self.mode, self.write = agent, mode, write
        self.trace_id = uuid.uuid4().hex[:12]
        self.spans: list[dict] = []

    @contextmanager
    def span(self, tool: str, params: dict):
        rec = {"trace_id": self.trace_id, "agent": self.agent, "tool": tool,
               "params": {k: v for k, v in params.items() if k in SAFE_KEYS}, "rows": None, "status": "ok"}
        t0 = time.perf_counter()
        try:
            yield rec
        except Exception as e:  # noqa: BLE001 - recorded, then re-raised
            rec["status"] = f"error: {type(e).__name__}"
            raise
        finally:
            rec["ms"] = round((time.perf_counter() - t0) * 1000, 2)
            self.spans.append(rec)

    def finish(self, intent: str, refused: bool, flags: list, ms: float) -> dict:
        summary = {"trace_id": self.trace_id, "agent": self.agent, "mode": self.mode, "intent": intent, "refused": refused,
                   "flags": flags, "tool_calls": len(self.spans), "ms": round(ms, 2)}
        if self.write:
            TRACES.mkdir(exist_ok=True)
            path = TRACES / f"{self.mode}_{date.today().isoformat()}.jsonl"
            with path.open("a", encoding="utf-8") as fh:
                for s in self.spans:
                    fh.write(json.dumps(s, default=str) + "\n")
                fh.write(json.dumps({"type": "answer", **summary}, default=str) + "\n")
        return summary

    def summary_lines(self) -> list[str]:
        return [f"{s['tool']}({', '.join(f'{k}={v}' for k, v in s['params'].items())}) -> {s['rows']} rows, {s['ms']} ms"
                for s in self.spans]
