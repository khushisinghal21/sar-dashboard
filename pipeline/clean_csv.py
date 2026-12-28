"""Clean the file the brief describes (shipments.csv), if SAR sends it.

    python pipeline/clean_csv.py data/shipments.csv [data/fx_rates.csv]

It writes the same two files as clean.py, so the app needs no change. The rates file
has two columns, currency and rate (rupees for one unit), and is needed only if some
amounts are not in INR. No rate is built in, because a guessed rate gives wrong totals.

Tested on made-up rows only (test_clean_csv.py). Read the printed report before
trusting it on the real file.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import pandas as pd

from clean import OUT, parse_money

NEEDED = ["job_no", "booking_date", "branch", "zone", "salesperson", "customer", "mode", "direction", "origin",
          "destination", "revenue", "cost", "currency", "invoice_date", "payment_date", "status"]
KNOWN = {
    "zone": {z.lower(): z for z in ("West", "North", "South", "East")},
    "mode": {"air": "Air", "sea": "Sea", "ocean": "Sea"},
    "direction": {"import": "Import", "imp": "Import", "export": "Export", "exp": "Export"},
    "status": {"booked": "Booked", "in transit": "In transit", "delivered": "Delivered", "cancelled": "Cancelled", "canceled": "Cancelled"},
}


MARKS = {"$": "USD", "US$": "USD", "€": "EUR", "£": "GBP", "₹": "INR", "RS": "INR", "RS.": "INR"}


def money(text: str, currency: str) -> float | None:
    """Read an amount. A mark that disagrees with the currency column is an error, not something to strip."""
    m = re.fullmatch(r"([^\d(\-]*?)\s*(-?\(?\d[\d,.]*\)?)\s*([^\d]*)", text)
    if not m:
        raise ValueError(f"Not an amount: {text!r}")
    for mark in (m[1].strip().upper(), m[3].strip().upper()):
        if mark and MARKS.get(mark, mark) != currency:
            raise ValueError(f"{text} does not match {currency}")
    return parse_money(m[2])


def day_first(values: pd.Series, sep: str) -> bool | None:
    """Work out the style of 03/04/2026 from the rows that can only be read one way. None means they do not settle it."""
    parts = values.str.extract(rf"^(\d{{1,2}}){sep}(\d{{1,2}}){sep}\d{{4}}").dropna().astype(int)
    day, month = (parts[0] > 12).any(), (parts[1] > 12).any()
    return None if day == month else bool(day)


def read_date(text: str, style: dict[str, bool | None]) -> tuple[pd.Timestamp, pd.Timestamp | None]:
    """(date, other possible reading). The second is None when the date is certain."""
    text = re.sub(r"[ T]\d{1,2}:\d{2}(:\d{2}(\.\d+)?)?$", "", text)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return pd.to_datetime(text, format="%Y-%m-%d"), None
    if re.fullmatch(r"\d{1,2}[- ][A-Za-z]{3}[- ]\d{4}", text):
        return pd.to_datetime(text.replace(" ", "-").title(), format="%d-%b-%Y"), None
    m = re.fullmatch(r"(\d{1,2})([/-])(\d{1,2})\2(\d{4})", text)
    if not m:
        raise ValueError(f"Unknown date style: {text}")
    a, b, year = int(m[1]), int(m[3]), int(m[4])
    first = style[m[2]]
    settled = first is not None or a > 12 or b > 12 or a == b
    if first is None:
        first = b <= 12  # day first, as written in India, unless that is impossible
    day, month = (a, b) if first else (b, a)
    return pd.Timestamp(year, month, day), None if settled else pd.Timestamp(year, day, month)


def attempt(fn, value):
    """(result, failed). A cell we cannot read is reported, never guessed."""
    try:
        return fn(value), False
    except (ValueError, TypeError):
        return None, True


def clean_csv(raw: pd.DataFrame, rates: dict[str, float], today: str) -> tuple[list[dict], dict]:
    df = raw.copy()
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    lacking = [c for c in NEEDED if c not in df.columns]
    if lacking:
        raise ValueError(f"Missing columns: {', '.join(lacking)}")
    for c, r in rates.items():
        if not (math.isfinite(r) and r > 0):
            raise ValueError(f"The rate for {c} must be a number above 0")
    df = df[NEEDED].map(lambda v: "" if pd.isna(v) else " ".join(str(v).split()))
    df = df[(df != "").any(axis=1)]  # empty rows are not jobs
    as_received = df.copy()
    df["row"] = df.index + 2
    issues: list[dict] = []

    def note(id, title, mask, action, impact, why, ask, show=()):
        hit = df[mask]
        if len(hit):
            ex = [{"Row": int(r["row"]), "Job": r["job_no"] or "blank", **{c: as_received.loc[i, c] or "blank" for c in show}} for i, r in hit.head(5).iterrows()]
            issues.append(dict(id=id, title=title, count=len(hit), action=action, send_back=bool(ask), impact=impact, why=why, ask=ask, examples=ex))

    # --- Labels
    df["job_no"] = df["job_no"].str.upper()
    for col, known in KNOWN.items():
        tidy = df[col].str.lower().str.replace(r"[-_]", " ", regex=True).map(known)
        note(f"{col}_unknown", f"{col.title()} blank or not recognised", tidy.isna(), "Flagged", "Shown as Unknown",
             "Kept in totals. I did not guess the value.", f"Correct the {col}.", [col])
        note(f"{col}_spelling", f"{col.title()} written in different ways", tidy.notna() & (tidy != df[col]), "Fixed", "No change to totals",
             "Matched to the standard name.", "", [col])
        df[col] = tidy.fillna("Unknown")
    # One spelling per name: the most common one. Differences in case only are safe to merge.
    for col in ("branch", "salesperson", "customer"):
        filled = df[df[col] != ""]
        common = filled.groupby(filled[col].str.lower())[col].agg(lambda s: s.mode().iloc[0])
        fixed = df[col].str.lower().map(common).fillna("")
        note(f"{col}_case", f"{col.title()} written in mixed case", fixed != df[col], "Fixed", "No change to totals", "Same name, so merged.", "", [col])
        note(f"{col}_blank", f"No {col}", df[col] == "", "Flagged", "Kept in totals", "I did not guess who or where.", f"Fill in the {col}.", [col])
        df[col] = fixed
    df["branch"] = df["branch"].replace("", "Unknown")
    main_zone = df[df["zone"] != "Unknown"].groupby("branch")["zone"].agg(lambda s: s.mode().iloc[0])
    expected = df["branch"].map(main_zone).where(df["branch"] != "Unknown").fillna(df["zone"])
    note("zone_conflict", "Branch listed under a different zone", expected != df["zone"], "Fixed", "Moves jobs between zones",
         "Used the zone that most of the branch's jobs have.", "Confirm the zone of these branches.", ["branch", "zone"])
    df["zone"] = expected

    # --- Dates
    for col in ("booking_date", "invoice_date", "payment_date"):
        if col == "booking_date":
            note("booking_blank", "No booking date", df[col] == "", "Excluded", "Job left out", "It cannot be placed in a month.", "Fill in the booking date.", ["customer", "revenue"])
        style = {sep: day_first(df[col], sep) for sep in "/-"}
        got = df[col].map(lambda v: (None, False) if v == "" else attempt(lambda x: read_date(x, style), v))
        df[col + "_alt"] = got.map(lambda g: g[0][1] if g[0] else None)
        note(f"{col}_bad", f"Unreadable {col.replace('_', ' ')}", got.map(lambda g: g[1]), "Excluded" if col == "booking_date" else "Flagged",
             "Job left out" if col == "booking_date" else "Treated as blank", "The text is not a real date in a known style.", "Enter a real date.", [col])
        df[col] = got.map(lambda g: g[0][0].strftime("%Y-%m-%d") if g[0] else None)
    clear = df.loc[df["booking_date"].notna() & df["booking_date_alt"].isna(), "booking_date"]
    lo, hi = (clear.min(), clear.max()) if len(clear) else ("9999", "0000")
    df["date_unsure"] = df["booking_date_alt"].map(lambda a: not pd.isna(a) and lo <= a.strftime("%Y-%m-%d") <= hi)
    note("date_unsure", "Booking dates that can be read two ways", df["date_unsure"], "Flagged", "May sit in the wrong month",
         "No other row settles whether the day or the month comes first, so I read the day first.", "Confirm the date.", ["booking_date"])
    inv, pay, book = (df[c].fillna("") for c in ("invoice_date", "payment_date", "booking_date"))
    df["pay_before_invoice"] = (inv != "") & (pay != "") & (pay < inv)
    note("pay_before_invoice", "Paid before invoiced", df["pay_before_invoice"], "Flagged", "Left out of average days to payment",
         "One of the two dates must be wrong.", "Correct the dates.", ["invoice_date", "payment_date"])
    note("pay_no_invoice", "Paid but no invoice date", (inv == "") & (pay != ""), "Flagged", "Left out of average days to payment", "Days cannot be counted.", "Fill in the invoice date.", ["payment_date"])
    note("invoice_before_booking", "Invoiced before booked", (inv != "") & (book != "") & (inv < book), "Flagged", "None on totals", "Possible, but unusual.", "Check the dates.", ["booking_date", "invoice_date"])
    note("future", "Dates in the future", (inv > today) | (pay > today) | (book > today), "Flagged", "None on totals", "Later than the day this ran.", "Correct the dates.", ["booking_date", "invoice_date", "payment_date"])

    # --- Money
    plain = {c: pd.to_numeric(raw.set_axis([str(x).strip().lower().replace(" ", "_") for x in raw.columns], axis=1)[c], errors="coerce").loc[df.index] for c in ("revenue", "cost")}
    df["currency"] = df["currency"].str.upper().replace(MARKS)
    df["money_bad"] = False
    for col in ("revenue", "cost"):
        got = pd.Series([attempt(lambda v: money(v, c), v) for v, c in zip(df[col], df["currency"])], index=df.index)
        bad = got.map(lambda g: g[0] is None)
        note(f"{col}_bad", f"{col.title()} blank or unreadable", bad, "Excluded", "Job left out", "Profit cannot be worked out without it. This includes amounts marked with a different currency from the currency column.", f"Enter the {col}.", [col, "currency"])
        note(f"{col}_text", f"{col.title()} stored as text", ~bad & plain[col].isna(), "Fixed", "Adds amounts that SUM() skipped", "Removed the currency mark and commas.", "Enter a plain number.", [col])
        df[col] = got.map(lambda g: g[0]).astype(float)
        note(f"{col}_negative", f"Negative {col}", df[col] < 0, "Flagged", "Kept in totals", "It may be a credit note.", "Confirm the amount.", [col])
        df["money_bad"] |= bad
    note("currency_blank", "No currency", df["currency"] == "", "Excluded", "Job left out", "Reading dollars as rupees would be badly wrong, so I did not assume INR.", "Fill in the currency.", ["revenue", "currency"])
    use = ~df["money_bad"] & df["booking_date"].notna() & (df["currency"] != "") & (df["job_no"] != "")
    rate = {"INR": 1.0, **rates}
    unknown = sorted(set(df.loc[use, "currency"]) - set(rate))
    if unknown:
        raise ValueError(f"No rate for {', '.join(unknown)}. Add it to the rates file.")
    fx = df["currency"].map(rate)
    note("currency", "Amounts not in INR", use & (df["currency"] != "INR"), "Fixed", "Converted to INR",
         "One rate for each currency: " + ", ".join(f"{k} {v:g}" for k, v in rates.items()) + ".", "", ["revenue", "currency"])

    # --- Rows
    note("job_blank", "No job number", df["job_no"] == "", "Excluded", "Job left out", "It cannot be checked for duplicates.", "Fill in the job number.", ["customer", "revenue"])
    exact = df.duplicated(NEEDED, keep="first") & (df["job_no"] != "")
    note("duplicates", "Same job entered twice", exact, "Excluded", "Second copy left out", "Every column matches.", "Remove the extra row.", ["customer", "revenue"])
    cancelled = df["status"] == "Cancelled"
    # Of several rows for one job, count the first usable one that is not cancelled.
    order = (~use * 2 + cancelled * 1).sort_values(kind="stable").index
    clash = df["job_no"].reindex(order).duplicated(keep="first").reindex(df.index) & ~exact & (df["job_no"] != "")
    note("clash", "One job number, different details", clash, "Excluded", "Only one row is counted", "Counting both would count the job twice. I kept the first usable row that is not cancelled.", "Say which row is right.", ["customer", "revenue", "status"])
    note("cancelled", "Cancelled jobs", cancelled & use & ~exact & ~clash, "Excluded", "Removed from revenue, GP and job count", "A cancelled job earns nothing.", "", ["revenue", "status"])

    # --- Before and after. "As received" is SUM() of the raw columns, whatever the currency.
    rev, gp = df["revenue"], df["revenue"] - df["cost"]
    start = {"revenue": plain["revenue"].sum(), "gp": plain["revenue"].sum() - plain["cost"].sum(), "jobs": len(df)}
    keep = use.copy()
    stages = [("Read amounts stored as text, leave out unusable rows", rev[keep].sum(), gp[keep].sum())]
    stages.append(("Convert to INR", (rev * fx)[keep].sum(), (gp * fx)[keep].sum()))
    for label, drop in (("Remove duplicate rows", exact | clash), ("Remove cancelled jobs", cancelled)):
        keep &= ~drop
        stages.append((label, (rev * fx)[keep].sum(), (gp * fx)[keep].sum()))
    steps, last = [], start
    for label, r, g in stages:
        steps.append({"label": label, "revenue": round(r - last["revenue"], 2), "gp": round(g - last["gp"], 2)})
        last = {"revenue": r, "gp": g}

    jobs = []
    for i, r in df[keep].iterrows():
        revenue, cost = round(r["revenue"] * fx[i], 2), round(r["cost"] * fx[i], 2)
        flags = [n for n, on in (("no_rep", not r["salesperson"]), ("no_customer", not r["customer"]),
                                 ("date_unsure", r["date_unsure"]), ("pay_before_invoice", r["pay_before_invoice"])) if on]
        jobs.append(dict(id=r["job_no"], date=r["booking_date"], zone=r["zone"], branch=r["branch"], customer=r["customer"] or None,
                         rep=r["salesperson"] or None, mode=r["mode"], direction=r["direction"], type="", origin=r["origin"].upper(),
                         destination=r["destination"].upper(), revenue=revenue, cost=cost, gp=round(revenue - cost, 2), flags=flags,
                         status=r["status"], invoice_date=inv[i] or None, payment_date=pay[i] or None))
    if not jobs:
        raise ValueError("No usable jobs in this file")
    total = lambda k: round(sum(j[k] for j in jobs), 2)
    dates = [j["date"] for j in jobs]
    quality = {"source": "csv", "rows_received": len(df), "period": [min(dates), max(dates)],
               "bridge": {"before": {"revenue": round(float(start["revenue"]), 2), "gp": round(float(start["gp"]), 2), "jobs": len(df)}, "steps": steps,
                          "after": {"revenue": total("revenue"), "gp": total("gp"), "jobs": len(jobs)}},
               "issues": issues}
    return jobs, quality


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    raw = pd.read_csv(sys.argv[1], dtype=str, keep_default_na=False)
    rates = {}
    if len(sys.argv) > 2:
        table = pd.read_csv(sys.argv[2])
        rates = {str(c).strip().upper(): float(r) for c, r in zip(table["currency"], table["rate"])}
        if len(rates) != len(table):
            sys.exit("The rates file lists a currency twice")
    jobs, quality = clean_csv(raw, rates, pd.Timestamp.now().strftime("%Y-%m-%d"))
    (OUT / "shipments.json").write_text("[\n" + ",\n".join(json.dumps(j, ensure_ascii=False, allow_nan=False) for j in jobs) + "\n]\n")
    (OUT / "quality.json").write_text(json.dumps(quality, indent=1, ensure_ascii=False, allow_nan=False) + "\n")
    print(json.dumps(quality["bridge"], indent=1))
    for i in quality["issues"]:
        print(f'{i["count"]:>4}  {i["action"]:<9} {i["title"]}')


if __name__ == "__main__":
    main()
