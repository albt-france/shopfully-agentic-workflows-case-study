"""One end-to-end test per agent (mode none), plus the CLI."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_finance_close_october(agents):
    ans = agents["finance"].ask("Reconcile October 2026")
    assert ans.label == "timing_difference" and "R017" in ans.text and not ans.refused
    assert "tracking duplicates" in ans.text and "no unexplained gap" in ans.text
    assert ans.tool_calls and ans.trace_id


def test_finance_does_not_bill_duplicates(agents):
    ans = agents["finance"].ask("Flyer views for R044 doubled in June 2026: should we bill them?")
    assert ans.label == "tracking_duplicates" and "not billed" in ans.text


def test_sales_escalates_r052_only(agents):
    ans = agents["sales"].ask("Which accounts are at risk of not renewing?")
    assert ans.label == "R052"
    brief = agents["sales"].ask("Prepare a brief for the meeting with R052")
    assert brief.label == "escalate"


def test_sales_ctr_conflict_resolved(agents):
    ans = agents["sales"].ask("What was the CTR of R010 in September 2026?")
    assert ans.label == "ambiguous" and "Flyer CTR" in ans.text and "Impression CTR" in ans.text


def test_marketing_false_signal_not_reported_as_success(agents):
    ans = agents["marketing"].ask("Did our campaigns drive the store-visit peak in Italy in August 2026?")
    assert ans.label == "seasonal" and "not a campaign" in ans.text


def test_marketing_simpson(agents):
    ans = agents["marketing"].ask("Why did the visit rate fall in Q3 2026?")
    assert ans.label == "mix_effect" and ans.value < 0


def test_renewal_score_leak_documented(agents):
    ans = agents["sales"].ask("How good is the renewal risk score?")
    assert ans.label == "leak_removed" and 0.5 < ans.value < 0.95


def test_cli_runs():
    r = subprocess.run([sys.executable, "-m", "src.agents.cli", "ask", "--agent", "marketing", "--mode", "none",
                        "Impressions in Germany in Q3 2026"], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "Impressions for DE" in r.stdout and "trace:" in r.stdout
