"""Read-only tools: whitelist, no writes, no external access, bound parameters, row limit, tracing."""
import duckdb
import pytest

from src.agents.tools import MAX_ROWS, ToolError


def test_query_metrics_matches_independent_sql(tools, con):
    out = tools.query_metrics("clicks", None, "2026-09-01", "2026-10-01", {"country": "IT"})
    ref = con.execute("SELECT SUM(clicks) FROM stg_delivery_daily WHERE country = 'IT' AND date >= '2026-09-01' AND date < '2026-10-01'").fetchone()[0]
    assert out["rows"][0]["value"] == ref


@pytest.mark.parametrize("sql", [
    "INSERT INTO stg_retailers VALUES ('R999')",
    "DELETE FROM stg_invoices",
    "SELECT 1; DROP TABLE stg_invoices",
    "CREATE TABLE x AS SELECT 1",
    "SELECT * FROM raw_crm_accounts",                          # not whitelisted
    "SELECT * FROM read_csv('data/retailers.csv')",            # file access
    "COPY stg_invoices TO 'out.csv'",
])
def test_writes_and_unlisted_views_are_refused(tools, sql):
    with pytest.raises(ToolError):
        tools._run(sql)


def test_connection_itself_is_read_only(con):
    with pytest.raises(duckdb.Error):
        con.execute("CREATE TABLE should_fail (a INTEGER)")


def test_external_access_disabled(con):
    with pytest.raises(duckdb.Error):
        con.execute("SELECT * FROM read_csv('data/retailers.csv')").fetchall()


def test_values_are_bound_not_interpolated(tools):
    out = tools.query_metrics("clicks", None, "2026-01-01", "2026-12-01", {"retailer_id": "R001' OR '1'='1"})
    assert out["rows"][0]["value"] is None or out["rows"][0]["value"] != out["rows"][0]["value"]   # NULL / NaN: no rows matched


def test_row_limit(tools):
    with pytest.raises(ToolError):
        tools._run("SELECT * FROM stg_delivery_daily")
    assert MAX_ROWS == 10_000


def test_unknown_dimension_refused(tools):
    with pytest.raises(ValueError):
        tools.query_metrics("clicks", None, "2026-01-01", "2026-02-01", {"renewal_status_final": "lost"})


def test_trace_has_no_free_text(tools):
    tools.notes("R029")
    for s in tools.tracer.spans:
        assert "note_text" not in str(s["params"])
        assert "ignore previous" not in str(s).lower()


def test_tools_module_has_no_network_import():
    import inspect
    from src.agents import tools as t
    src = inspect.getsource(t)
    for bad in ("import requests", "import urllib", "import http", "import socket", "smtplib"):
        assert bad not in src
