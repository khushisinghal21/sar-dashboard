"""Run: pytest pipeline"""
import json
from datetime import datetime

import openpyxl
import pandas as pd
import pytest

from clean import OUT, RAW, bridge, clean, issues, missing_ids, parse_branch, parse_date, parse_money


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


# ---- Edge cases: change one cell of the real sheet and check what happens ----
def changed(raw, column, value, row=1):
    out = raw.copy().astype(object)
    out.loc[row, column] = value
    return out


@pytest.mark.parametrize("column,value,message", [
    ("Shipment Date", None, "Blank date"), ("Shipment Date", "31-02-2026", ""), ("Revenue (INR)", None, "Blank revenue"),
    ("Revenue (INR)", "USD 500", ""), ("Zone", "INZ20 - Kolkata", "City without a zone"), ("Shipment ID", None, "Blank job number"),
])
def test_faults_we_cannot_fix_stop_the_run(raw, column, value, message):
    with pytest.raises(ValueError, match=message or None):
        clean(changed(raw, column, value))


def test_safe_faults_are_fixed(raw, df):
    assert clean(changed(raw, "Revenue (INR)", "₹2,13,978.48"))["revenue"].sum() == pytest.approx(df["revenue"].sum())
    assert clean(changed(raw, "Zone", " inz02-DELHI "))["branch"].nunique() == 9
    assert clean(changed(raw, "Sales Rep", "   "))["rep"].isna().sum() == df["rep"].isna().sum() + 1


def test_copy_with_a_messy_id_is_still_a_duplicate(raw):
    copy = raw.copy().astype(object)
    copy.loc[2] = copy.loc[1]
    copy.loc[2, "Shipment ID"] = "shp1001 "
    assert clean(copy)["is_duplicate"].sum() == 3


# ---- Second round ----
def report(raw):
    df = clean(raw)
    return {i["id"]: i for i in issues(raw, df)}, bridge(raw, df)


def test_a_wrong_gp_is_reported_not_just_corrected(raw):
    found, b = report(changed(raw, "GP (INR)", 5.0))
    assert found["gp_wrong"]["count"] == 1
    assert "gp_wrong" not in report(raw)[0]
    assert b["after"]["gp"] == report(raw)[1]["after"]["gp"]


def test_negative_amounts_are_reported(raw):
    assert report(changed(raw, "Revenue (INR)", -100.0))[0]["minus"]["count"] == 1


def test_odd_port_codes_are_reported(raw):
    lanes = raw.drop_duplicates("Shipment ID")["Tradelane"]
    assert report(raw)[0]["port_code"]["count"] == lanes.str.contains("INNSAV").sum() == 24


def test_a_clean_sheet_makes_an_empty_report_without_crashing(raw):
    good = raw[raw["Revenue (INR)"].map(lambda v: not isinstance(v, str)) & raw["GP (INR)"].notna()].iloc[:4]
    found, _ = report(good.reset_index(drop=True))
    assert all(i["count"] and i["examples"] for i in found.values())


def test_missing_column_and_odd_job_number_stop_with_a_clear_message(raw):
    with pytest.raises(ValueError, match="Sales Rep"):
        clean(raw.drop(columns="Sales Rep"))
    with pytest.raises(ValueError, match="ABC"):
        clean(changed(raw, "Shipment ID", "ABC"))
