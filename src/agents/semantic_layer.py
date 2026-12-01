"""Semantic layer: reads data/metrics.yml and turns a metric request into parameterised, read-only SQL.

The agents never write metric SQL. They ask for a metric by name; this module checks every identifier against the
YAML (metrics, dimensions, grains) and binds every value as a parameter.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
METRICS_YML = ROOT / "data" / "metrics.yml"
GRAINS = {"day": "date", "week": "week", "month": "month", "quarter": "quarter", "year": "year", None: None}


@dataclass(frozen=True)
class Metric:
    name: str
    label: str
    description: str
    type: str
    source: str
    numerator: str
    denominator: str | None
    unit: str
    owner: str
    synonyms: tuple


class AmbiguousMetric(ValueError):
    def __init__(self, term, candidates):
        super().__init__(f"'{term}' means different things to different teams: {', '.join(candidates)}")
        self.term, self.candidates = term, candidates


class SemanticLayer:
    def __init__(self, path: Path = METRICS_YML):
        cfg = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        self.sources = cfg["sources"]
        self.metrics = {k: Metric(name=k, label=v["label"], description=v["description"], type=v["type"], source=v["source"],
                                  numerator=v["numerator"], denominator=v.get("denominator"), unit=v["unit"], owner=v["owner"],
                                  synonyms=tuple(v.get("synonyms", []))) for k, v in cfg["metrics"].items()}
        self.ambiguous = {k.lower(): v for k, v in (cfg.get("ambiguous_terms") or {}).items()}

    # ---- lookup -------------------------------------------------------------------------------------------------
    def resolve(self, term: str) -> str:
        """Metric name from a name or synonym. Raises AmbiguousMetric for terms that teams define differently."""
        t = term.lower().strip()
        if t in self.metrics:
            return t
        if t in self.ambiguous:
            raise AmbiguousMetric(term, self.ambiguous[t])
        hits = [m.name for m in self.metrics.values() if t in [s.lower() for s in m.synonyms]]
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            raise AmbiguousMetric(term, hits)
        raise KeyError(f"unknown metric: {term}")

    def dimensions(self, metric: str) -> list[str]:
        return list(self.sources[self.metrics[metric].source]["dimensions"])

    # ---- SQL ----------------------------------------------------------------------------------------------------
    def query(self, metric: str, grain: str | None = None, start: str | None = None, end: str | None = None,
              filters: dict | None = None, group_by: list | None = None) -> tuple[str, list]:
        """SQL + parameters for one metric. `end` is exclusive. Identifiers are whitelisted, values are bound."""
        m = self.metrics[metric]
        src = self.sources[m.source]
        if grain not in GRAINS:
            raise ValueError(f"grain must be one of {[g for g in GRAINS if g]}")
        dims = list(group_by or [])
        for d in dims + list((filters or {}).keys()):
            if d not in src["dimensions"]:
                raise ValueError(f"dimension '{d}' is not allowed for {metric}")
        tcol = src["time_column"]
        select, group = [], []
        if grain:
            select.append(f"CAST(DATE_TRUNC('{grain}', {tcol}) AS DATE) AS period")
            group.append("period")
        select += dims
        group += dims
        num = f"SUM({m.numerator})"
        if m.type == "ratio":
            den = f"SUM({m.denominator})"
            select += [f"{num} AS numerator", f"{den} AS denominator", f"{num} * 1.0 / NULLIF({den}, 0) AS value"]
        else:
            select.append(f"{num} AS value")
        where, params = [], []
        if start:
            where.append(f"{tcol} >= CAST(? AS DATE)")
            params.append(start)
        if end:
            where.append(f"{tcol} < CAST(? AS DATE)")
            params.append(end)
        for d, v in (filters or {}).items():
            if isinstance(v, (list, tuple)):
                where.append(f"{d} IN ({', '.join('?' for _ in v)})")
                params += list(v)
            else:
                where.append(f"{d} = ?")
                params.append(v)
        sql = f"SELECT {', '.join(select)} FROM {src['view']}"
        if where:
            sql += " WHERE " + " AND ".join(where)
        if group:
            sql += " GROUP BY " + ", ".join(group) + " ORDER BY " + ", ".join(group)
        return sql, params

    def views_sql(self) -> str:
        """sql/03_metrics.sql: one monthly view per source with every metric, plus the metric catalogue."""
        out = ["-- 03 metrics: GENERATED from data/metrics.yml by src/agents/semantic_layer.py. Do not edit by hand.", ""]
        for sname, s in self.sources.items():
            ms = [m for m in self.metrics.values() if m.source == sname]
            cols = []
            for m in ms:
                if m.type == "ratio":
                    cols.append(f"    SUM({m.numerator}) * 1.0 / NULLIF(SUM({m.denominator}), 0) AS {m.name}")
                else:
                    cols.append(f"    SUM({m.numerator}) AS {m.name}")
            dims = [d for d in s["dimensions"] if d not in ("campaign_id",)]
            out.append(f"CREATE OR REPLACE VIEW metrics_{sname}_monthly AS\nSELECT CAST(DATE_TRUNC('month', {s['time_column']}) AS DATE) AS month_start, "
                       f"{', '.join(dims)},\n" + ",\n".join(cols) + f"\nFROM {s['view']}\nGROUP BY ALL;\n")
        rows = ",\n".join(f"    ('{m.name}', '{m.label}', '{m.type}', '{m.source}', '{m.numerator}', "
                          f"{repr(m.denominator) if m.denominator else 'NULL'}, '{m.unit}', '{m.owner}', '{m.description.replace(chr(39), chr(39) * 2)}')"
                          for m in self.metrics.values())
        out.append("CREATE OR REPLACE TABLE metrics_catalog AS SELECT * FROM (VALUES\n" + rows +
                   "\n) AS t(metric, label, type, source, numerator, denominator, unit, owner, description);\n")
        return "\n".join(out)

    def dictionary_md(self) -> str:
        lines = ["# Metrics dictionary", "", "Generated from `data/metrics.yml` (one definition per metric). SIMULATED platform.", "",
                 "| Metric | Label | Definition | Formula | Unit | Owner |", "|---|---|---|---|---|---|"]
        for m in self.metrics.values():
            f = f"SUM({m.numerator}) / SUM({m.denominator})" if m.type == "ratio" else f"SUM({m.numerator})"
            lines.append(f"| `{m.name}` | {m.label} | {m.description} | `{f}` | {m.unit} | {m.owner} |")
        lines += ["", "## Terms that need a choice", "",
                  "Some words mean different things to different teams. The agents never pick one silently; they return both, named.", ""]
        for t, c in self.ambiguous.items():
            lines.append(f"- **{t}** -> {', '.join(f'`{x}`' for x in c)}")
        return "\n".join(lines) + "\n"
