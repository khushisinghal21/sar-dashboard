"""Made-up rows in the brief's format, each with one fault and a known answer."""
import json

import pandas as pd
import pytest

from clean_csv import clean_csv

BASE = dict(job_no="J0", booking_date="2026-01-10", branch="Pune", zone="West", salesperson="Test Rep", customer="Test Co",
            mode="Sea", direction="Export", origin="INNSA", destination="AEJEA", revenue="1000", cost="800", currency="INR",
            invoice_date="2026-01-20", payment_date="2026-02-19", status="Delivered")
RATES = {"USD": 80.0}


def run(*changes, rates=RATES):
    rows = [{**BASE, "job_no": f"J{n}", **c} for n, c in enumerate(changes)]
    return clean_csv(pd.DataFrame(rows), rates, "2026-06-30")


def found(q):
    return {i["id"]: i["count"] for i in q["issues"]}


def test_clean_row_has_no_issues():
    jobs, q = run({})
    assert q["issues"] == [] and jobs[0]["revenue"] == 1000 and jobs[0]["gp"] == 200


def test_foreign_currency_is_converted_and_never_guessed():
    assert run({"currency": "usd"})[0][0]["revenue"] == 80000
    with pytest.raises(ValueError, match="No rate for EUR"):
        run({"currency": "EUR"})
    jobs, q = run({}, {"currency": ""})
    assert len(jobs) == 1 and found(q)["currency_blank"] == 1


def test_cancelled_jobs_earn_nothing():
    jobs, q = run({}, {"status": "CANCELED"})
    assert q["bridge"]["after"]["jobs"] == len(jobs) == 1


def test_duplicates_and_clashes():
    jobs, q = run({"job_no": "A"}, {"job_no": " a "}, {"job_no": "A", "revenue": "5"})
    assert [j["revenue"] for j in jobs] == [1000]
    assert found(q)["duplicates"] == 1 and found(q)["clash"] == 1


def test_labels_are_merged():
    jobs, _ = run({}, {}, {"branch": "PUNE", "zone": "north", "mode": "OCEAN", "direction": "exp", "status": "in-transit"})
    assert (jobs[2]["branch"], jobs[2]["zone"], jobs[2]["mode"], jobs[2]["direction"], jobs[2]["status"]) == ("Pune", "West", "Sea", "Export", "In transit")


@pytest.mark.parametrize("bad", [{"revenue": ""}, {"revenue": "TBC"}, {"cost": "n/a"}, {"booking_date": ""}, {"booking_date": "31-02-2026"}, {"job_no": ""}])
def test_unusable_rows_are_left_out_not_guessed(bad):
    jobs, _ = run({}, bad)
    assert len(jobs) == 1


def test_every_left_out_row_is_reported():
    _, q = run({}, {"booking_date": ""})
    assert q["issues"], "a row vanished without a word"


def test_money_styles():
    jobs, _ = run({"revenue": "₹1,00,000"}, {"revenue": "Rs. 5,000"}, {"revenue": "(500)"})
    assert [j["revenue"] for j in jobs] == [100000, 5000, -500]


def test_date_faults():
    jobs, q = run({"payment_date": "2026-01-01"}, {"invoice_date": ""}, {"invoice_date": "2027-01-01", "payment_date": ""})
    f = found(q)
    assert (f["pay_before_invoice"], f["pay_no_invoice"], f["future"]) == (1, 1, 1)
    assert jobs[0]["flags"] == ["pay_before_invoice"]


def test_missing_column_stops_the_run():
    with pytest.raises(ValueError, match="currency"):
        clean_csv(pd.DataFrame([BASE]).drop(columns="currency"), {}, "2026-06-30")


def test_bridge_adds_up():
    _, q = run({}, {"revenue": "INR 2,000"}, {"currency": "USD"}, {"job_no": "J0"}, {"status": "Cancelled"}, {"cost": ""})
    b = q["bridge"]
    for k in ("revenue", "gp"):
        assert b["before"][k] + sum(s[k] for s in b["steps"]) == pytest.approx(b["after"][k], abs=0.01)
    assert b["after"]["revenue"] == 1000 + 2000 + 80000


def test_blank_dates_are_null_in_the_json():
    """pandas turns None into NaN, which is not valid JSON and broke the build."""
    jobs, q = run({}, {"payment_date": ""}, {"invoice_date": "", "payment_date": ""})
    json.dumps([jobs, q], allow_nan=False)
    assert jobs[1]["payment_date"] is None and jobs[2]["invoice_date"] is None
