"""Collect the public data used for context and calibration (official APIs only, at most 1 request per second).

    python src/collect_public.py

Sources: Eurostat dissemination API (isoc_eb_ai, sts_trtu_m, prc_hicp_minr, isoc_ec_ib20) and Nager.Date public holidays.
Raw responses go to data/raw/ (dated, not published); tidy tables go to data/public/*.csv.
"""
import itertools
import json
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PUB = ROOT / "data" / "public"
UA = {"User-Agent": "shopfully-case-study/1.0"}
EUROSTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
COUNTRIES = ["IT", "ES", "FR", "DE"]

DATASETS = {
    "ai_adoption": "isoc_eb_ai?geo=IT&geo=ES&geo=FR&geo=DE&geo=EU27_2020&indic_is=E_AI_TANY&unit=PC_ENT&sinceTimePeriod=2023",
    "retail_volume": "sts_trtu_m?geo=IT&geo=ES&geo=FR&geo=DE&nace_r2=G47&indic_bt=VOL_SLS&s_adj=SCA&unit=I21&sinceTimePeriod=2024-01",
    "food_prices": "prc_hicp_minr?geo=IT&geo=ES&geo=FR&geo=DE&coicop18=CP01&unit=RCH_A&sinceTimePeriod=2025-06",
    "online_buyers": "isoc_ec_ib20?geo=IT&geo=ES&geo=FR&geo=DE&geo=EU27_2020&indic_is=I_BUY3&ind_type=IND_TOTAL&unit=PC_IND&time=2024&time=2025",
}

_last_call = [0.0]


def get(url: str) -> requests.Response:
    """GET with a neutral User-Agent and at most one request per second."""
    wait = 1.0 - (time.time() - _last_call[0])
    if wait > 0:
        time.sleep(wait)
    r = requests.get(url, headers=UA, timeout=60)
    _last_call[0] = time.time()
    r.raise_for_status()
    return r


def eurostat_to_df(js: dict) -> pd.DataFrame:
    """Decode a Eurostat JSON-stat 2.0 response into a long table.

    `value` is keyed by the flat position of a combination of categories, in the order of `id` with sizes `size`
    (row-major). Each category position is read from dimension[d].category.index.
    """
    ids, sizes = js["id"], js["size"]
    labels = []
    for d in ids:
        idx = js["dimension"][d]["category"]["index"]
        labels.append([k for k, _ in sorted(idx.items(), key=lambda kv: kv[1])])
    values = js.get("value", {})
    if isinstance(values, list):
        values = {str(i): v for i, v in enumerate(values) if v is not None}
    rows = []
    for flat, combo in enumerate(itertools.product(*[range(s) for s in sizes])):
        v = values.get(str(flat))
        if v is None:
            continue
        rows.append({d: labels[i][combo[i]] for i, d in enumerate(ids)} | {"value": float(v)})
    return pd.DataFrame(rows, columns=ids + ["value"])


def collect_eurostat(today: str) -> dict:
    meta = {}
    for name, q in DATASETS.items():
        r = get(EUROSTAT + q)
        js = r.json()
        (RAW / f"{name}_{today}.json").write_text(r.text, encoding="utf-8")
        df = eurostat_to_df(js)
        if name == "ai_adoption":
            df = df[df["size_emp"].isin(["GE10", "GE250", "10-49", "50-249"])]   # filter the size class by hand (see data_issues_log)
        keep = [c for c in ["geo", "time", "size_emp", "value"] if c in df.columns]
        df[keep].sort_values(keep[:-1]).to_csv(PUB / f"{name}.csv", index=False)
        meta[name] = {"dataset": q.split("?")[0], "query": q, "updated": js.get("updated"), "rows": len(df),
                      "extracted": today, "last_period": str(df["time"].max())}
    return meta


def collect_holidays(today: str) -> dict:
    rows = []
    for year, cc in itertools.product([2025, 2026], COUNTRIES):
        r = get(f"https://date.nager.at/api/v3/PublicHolidays/{year}/{cc}")
        (RAW / f"holidays_{year}_{cc}_{today}.json").write_text(r.text, encoding="utf-8")
        for h in r.json():
            if h.get("global", True):          # national holidays only
                rows.append({"country": cc, "date": h["date"], "name": h["name"]})
    pd.DataFrame(rows).drop_duplicates().to_csv(PUB / "holidays.csv", index=False)
    return {"holidays": {"source": "date.nager.at /api/v3/PublicHolidays", "rows": len(rows), "extracted": today}}


def check_company(today: str) -> dict:
    """VIES check of the VAT number shown in the footer of the company website: keep only validity and name."""
    r = get("https://ec.europa.eu/taxation_customs/vies/rest-api/ms/IT/vat/03156531208")
    js = r.json()
    return {"vies": {"isValid": js.get("isValid"), "name": js.get("name"), "checked": today}}


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    PUB.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    meta = collect_eurostat(today) | collect_holidays(today) | check_company(today)
    (PUB / "sources.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    for k, v in meta.items():
        print(k, {x: v[x] for x in v if x in ("rows", "last_period", "updated", "isValid")})


if __name__ == "__main__":
    main()
