"""Semantic layer: one definition per metric, ambiguous terms never resolved silently, generated SQL up to date."""
from pathlib import Path

import pytest

from src.agents.semantic_layer import AmbiguousMetric, SemanticLayer

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def sl():
    return SemanticLayer()


def test_no_metric_defined_twice(sl):
    keys = [(m.source, m.numerator, m.denominator) for m in sl.metrics.values()]
    assert len(keys) == len(set(keys))


def test_no_synonym_points_to_two_metrics(sl):
    seen = {}
    for m in sl.metrics.values():
        for s in m.synonyms:
            assert s.lower() not in seen, f"'{s}' used by {seen.get(s.lower())} and {m.name}"
            seen[s.lower()] = m.name


def test_ctr_is_ambiguous(sl):
    with pytest.raises(AmbiguousMetric) as e:
        sl.resolve("CTR")
    assert set(e.value.candidates) == {"flyer_ctr", "impression_ctr"}


def test_two_ctr_definitions_give_two_numbers(tools):
    a = tools.query_metrics("flyer_ctr", None, "2026-07-01", "2026-10-01")["rows"][0]["value"]
    b = tools.query_metrics("impression_ctr", None, "2026-07-01", "2026-10-01")["rows"][0]["value"]
    assert a > 5 * b        # same word, very different numbers: why the definitions are named


def test_synonyms_resolve(sl):
    assert sl.resolve("footfall") == "store_visits"
    assert sl.resolve("turnover") == "net_revenue"


def test_query_is_parameterised(sl):
    sql, params = sl.query("visit_rate", "month", "2026-01-01", "2026-04-01", {"country": "IT"}, ["sector"])
    assert "?" in sql and "IT" not in sql and params == ["2026-01-01", "2026-04-01", "IT"]


def test_generated_metrics_sql_is_up_to_date(sl):
    assert (ROOT / "sql" / "03_metrics.sql").read_text(encoding="utf-8") == sl.views_sql()


def test_ratio_is_ratio_of_sums(tools, con):
    v = tools.query_metrics("visit_rate", None, "2026-07-01", "2026-10-01", {"country": "DE"})["rows"][0]["value"]
    num, den = con.execute("SELECT SUM(store_visits_est), SUM(clicks) FROM stg_delivery_daily WHERE country = 'DE' "
                           "AND date >= '2026-07-01' AND date < '2026-10-01'").fetchone()
    assert v == pytest.approx(num / den)
