"""eurostat_to_df() on a small known JSON-stat case, and the collected values used in the report."""
from pathlib import Path

import pandas as pd

from src.collect_public import eurostat_to_df

ROOT = Path(__file__).resolve().parents[1]


def test_eurostat_decoding_known_case():
    js = {"id": ["geo", "time"], "size": [2, 3],
          "dimension": {"geo": {"category": {"index": {"IT": 0, "DE": 1}}},
                        "time": {"category": {"index": {"2023": 0, "2024": 1, "2025": 2}}}},
          "value": {"0": 1.0, "2": 3.0, "4": 5.0}}
    df = eurostat_to_df(js)
    assert df.set_index(["geo", "time"]).value.to_dict() == {("IT", "2023"): 1.0, ("IT", "2025"): 3.0, ("DE", "2024"): 5.0}


def test_collected_reference_values():
    ai = pd.read_csv(ROOT / "data" / "public" / "ai_adoption.csv")
    v = ai[(ai.geo == "IT") & (ai.time == 2025) & (ai.size_emp == "GE10")].value.iloc[0]
    assert v == 16.4
    rv = pd.read_csv(ROOT / "data" / "public" / "retail_volume.csv")
    assert rv[(rv.geo == "IT") & (rv.time == "2026-09")].value.iloc[0] == 97.6
