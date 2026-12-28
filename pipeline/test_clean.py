"""Run: pytest pipeline"""
import json
from datetime import datetime

import openpyxl
import pandas as pd
import pytest

from clean import OUT, RAW, clean, missing_ids, parse_branch, parse_date, parse_money


@pytest.fixture(scope="module")
def raw():
    return pd.read_excel(RAW, sheet_name="Raw Data")


@pytest.fixture(scope="module")
def df(raw):
    return clean(raw)


def test_money():
    assert parse_money("INR 602,353.41") == 602353.41
    assert parse_money(10) == 10.0
    with pytest.raises(ValueError):
        parse_money("USD 500")  # never silently treat dollars as rupees


def test_dates():
    assert parse_date("22-02-2026")[0] == pd.Timestamp(2026, 2, 22)
    assert parse_date("05/18/2025")[0] == pd.Timestamp(2025, 5, 18)
    assert parse_date("08/05/2025") == (pd.Timestamp(2025, 8, 5), pd.Timestamp(2025, 5, 8))
    with pytest.raises(ValueError):
        parse_date("2025.08.05")


def test_branch():
    assert parse_branch("INZ02 - DELHI") == parse_branch("INZ02 - Delhi") == ("INZ02", "Delhi")


def test_row_counts(df):
    assert len(df) == 200 and df["is_duplicate"].sum() == 2
    assert missing_ids(df["id"]) == ["SHP1005", "SHP1180"]


def test_calculated_gp_matches_reported(df):
    has = df["gp_reported"].notna()
    assert has.sum() == 196
    assert (df.loc[has, "gp"] - df.loc[has, "gp_reported"]).abs().max() < 0.011


def test_same_id_with_other_details_stops_the_run(raw):
    bad = raw.copy()
    bad.loc[5, "Cost (INR)"] = 1.0
    with pytest.raises(ValueError, match="Same ID"):
        clean(bad)


def test_totals_against_a_second_method():
    """Recount without pandas or any code from clean.py."""
    ws = openpyxl.load_workbook(RAW)["Raw Data"]
    seen, rev, cost = set(), 0, 0
    for r in ws.iter_rows(min_row=2, values_only=True):
        if r[0] in seen:
            continue
        seen.add(r[0])
        rev += round(float(str(r[8]).replace("INR", "").replace(",", "")) * 100)
        cost += round(r[9] * 100)
    out = json.loads((OUT / "shipments.json").read_text())
    assert len(out) == len(seen) == 198
    assert rev == round(sum(j["revenue"] for j in out) * 100) == 8749227516
    assert rev - cost == round(sum(j["gp"] for j in out) * 100) == 2809390301


def test_all_dates_in_the_year():
    out = json.loads((OUT / "shipments.json").read_text())
    dates = [datetime.strptime(j["date"], "%Y-%m-%d") for j in out]
    assert min(dates) >= datetime(2025, 4, 1) and max(dates) <= datetime(2026, 3, 31)
