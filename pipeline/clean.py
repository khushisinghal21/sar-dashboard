"""Clean the raw shipment sheet and measure what cleaning changed.

Reads   data/raw_dataset.xlsx  (never modified)
Writes  src/data/shipments.json  one record per clean job
        src/data/quality.json    issues, examples and the before/after bridge

Run: python pipeline/clean.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw_dataset.xlsx"
OUT = ROOT / "src" / "data"

COLUMNS = {
    "Shipment ID": "id", "Shipment Date": "date", "Zone": "zone_raw",
    "Customer Name": "customer", "Sales Rep": "rep", "Tradelane": "lane",
    "Shipment Type": "type", "Containers": "containers",
    "Revenue (INR)": "revenue", "Cost (INR)": "cost", "GP (INR)": "gp",
}
# The sheet has no West/North/South/East column. This grouping is an assumption.
REGION = {"Delhi": "North", "Mumbai": "West", "Gandhidham": "West",
          "Bangalore": "South", "Chennai": "South"}


def parse_money(value) -> float | None:
    """'INR 602,353.41' -> 602353.41. Numbers pass through."""
    if pd.isna(value):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = re.sub(r"^(INR|Rs\.?|₹)\s*", "", str(value).strip(), flags=re.I).replace(",", "").strip()
    if not text:
        return None
    if re.fullmatch(r"\(.*\)", text):  # accounting style: (500) means -500
        text = "-" + text[1:-1]
    return float(text)  # raises on anything unexpected, on purpose


def parse_date(value) -> tuple[pd.Timestamp, pd.Timestamp | None]:
    """Return (date, other possible reading).

    Text dates come in two styles. Rows with a day above 12 prove which is which:
    dashes are DD-MM-YYYY (22-02-2026), slashes are MM/DD/YYYY (05/18/2025).
    """
    if not isinstance(value, str):
        if pd.isna(value):
            raise ValueError("Blank date")
        return pd.Timestamp(value), None
    text = value.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return pd.to_datetime(text, format="%Y-%m-%d"), None
    if re.fullmatch(r"\d{2}-\d{2}-\d{4}", text):
        fmt, other = "%d-%m-%Y", "%m-%d-%Y"
    elif re.fullmatch(r"\d{2}/\d{2}/\d{4}", text):
        fmt, other = "%m/%d/%Y", "%d/%m/%Y"
    else:
        raise ValueError(f"Unknown date style: {value!r}")
    main = pd.to_datetime(text, format=fmt)
    alt = pd.to_datetime(text, format=other, errors="coerce")
    return main, (None if pd.isna(alt) or alt == main else alt)


def parse_branch(value: str) -> tuple[str, str]:
    """'INZ02 - DELHI' -> ('INZ02', 'Delhi')."""
    m = re.fullmatch(r"\s*(\w+)\s*-\s*(.+?)\s*", value)
    if not m:
        raise ValueError(f"Unknown branch: {value!r}")
    return m[1].upper(), m[2].title()


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    lacking = [c for c in COLUMNS if c not in raw.columns]
    if lacking:
        raise ValueError(f"Missing columns: {', '.join(lacking)}")
    df = raw.rename(columns=COLUMNS).copy()
    df["row"] = df.index + 2  # row number in the Excel sheet
    if df["id"].isna().any():
        raise ValueError("Blank job number")
    df["id"] = df["id"].astype(str).str.strip().str.upper()
    odd = df.loc[~df["id"].str.fullmatch(r"SHP\d+"), "id"].tolist()
    if odd:
        raise ValueError(f"Job numbers in an unknown style: {odd}")
    for c in ("customer", "rep"):
        df[c] = df[c].map(lambda v: None if pd.isna(v) or not str(v).strip() else " ".join(str(v).split()))
    df["revenue_was_text"] = df["revenue"].map(lambda v: isinstance(v, str))
    df["date_was_text"] = df["date"].map(lambda v: isinstance(v, str))
    blank_dates = df.loc[df["date"].isna(), "id"].tolist()
    if blank_dates:
        raise ValueError(f"Blank date on {blank_dates}")
    df["gp_was_blank"] = df["gp"].isna()
    df["revenue"] = df["revenue"].map(parse_money)
    df["cost"] = df["cost"].map(parse_money)
    if df[["revenue", "cost"]].isna().any().any():
        raise ValueError("Blank revenue or cost: decide how to handle before publishing")

    parsed = df["date"].map(parse_date)
    start, end = df.loc[~df["date_was_text"], "date"].agg(["min", "max"])
    df["date"] = parsed.map(lambda p: p[0])
    df["date_alt"] = parsed.map(lambda p: p[1])
    # Only a real doubt if the other reading also falls inside the sheet's period.
    df["date_unsure"] = df["date_alt"].map(lambda a: a is not None and not pd.isna(a) and start <= a <= end)

    branch = df["zone_raw"].map(parse_branch)
    df["code"], df["city"] = branch.map(lambda b: b[0]), branch.map(lambda b: b[1])
    df["branch"] = df["code"] + " " + df["city"]
    df["zone"] = df["city"].map(REGION)
    if df["zone"].isna().any():
        raise ValueError("City without a zone")

    df["gp_reported"] = df["gp"].map(parse_money)
    df["gp"] = (df["revenue"] - df["cost"]).round(2)
    df["gp_wrong"] = (df["gp"] - df["gp_reported"]).abs() > 0.011

    same = [c for c in COLUMNS.values() if c != "gp"]
    df["is_duplicate"] = df.duplicated(same, keep="first")
    left = df[~df["is_duplicate"]]
    if left["id"].duplicated().any():
        raise ValueError("Same ID with different details: needs a person to decide")
    return df


def missing_ids(ids: pd.Series) -> list[str]:
    n = ids.str.extract(r"(\d+)")[0].astype(int)
    return [f"SHP{i}" for i in range(n.min(), n.max() + 1) if i not in set(n)]


def bridge(raw: pd.DataFrame, df: pd.DataFrame) -> dict:
    """Walk the headline numbers from 'as received' to 'clean', one fix at a time.

    'As received' is what SUM() gives on the untouched sheet: Excel skips text
    revenue and blank GP cells without a warning.
    """
    text, blank, dup = df["revenue_was_text"], df["gp_was_blank"], df["is_duplicate"]
    rev0 = pd.to_numeric(raw["Revenue (INR)"], errors="coerce").sum()
    gp0 = pd.to_numeric(raw["GP (INR)"], errors="coerce").sum()
    steps = [
        {"label": "Read revenue stored as text", "revenue": df.loc[text, "revenue"].sum(), "gp": 0.0},
        {"label": "Fill blank GP", "revenue": 0.0, "gp": df.loc[blank, "gp"].sum()},
        {"label": "Correct wrong GP", "revenue": 0.0, "gp": (df["gp"] - pd.to_numeric(raw["GP (INR)"], errors="coerce").fillna(0))[~blank].sum()},
        {"label": "Remove duplicate rows", "revenue": -df.loc[dup, "revenue"].sum(), "gp": -df.loc[dup, "gp"].sum()},
    ]
    steps = [s for s in steps if abs(s["revenue"]) > 0.05 or abs(s["gp"]) > 0.05]
    ok = df[~dup]
    out = {
        "before": {"revenue": rev0, "gp": gp0, "jobs": len(raw)},
        "steps": steps,
        "after": {"revenue": ok["revenue"].sum(), "gp": ok["gp"].sum(), "jobs": len(ok)},
        # The other way people get GP: total revenue minus total cost.
        "before_gp_from_totals": rev0 - raw["Cost (INR)"].sum(),
    }
    for m in ("revenue", "gp"):
        assert abs(out["before"][m] + sum(s[m] for s in steps) - out["after"][m]) < 0.05, m
    return json.loads(json.dumps(out), parse_float=lambda x: round(float(x), 2))


def issues(raw: pd.DataFrame, df: pd.DataFrame) -> list[dict]:
    ok = df[~df["is_duplicate"]]
    day = lambda s: s.dt.strftime("%d %b %Y")
    raw_text = raw["Shipment Date"].map(lambda v: v if isinstance(v, str) else None)
    inr = lambda v: f"{v:,.2f}"
    lakh = lambda s: f"₹{s.sum() / 1e5:.1f} lakh"

    def rows(d, **cols):
        return [dict(zip(["Row", "Job", *cols], [int(r["row"]), r["id"], *[str(f(r)) for f in cols.values()]]))
                for _, r in d.head(5).iterrows()]

    dups = df[df["is_duplicate"]]
    gaps = missing_ids(df["id"])
    # In SAR's sheet, job SHP1000+n sits in row n. Only then can we say what took a missing job's place.
    slot = lambda g: int(g[3:]) - int(df["id"].iloc[0][3:])
    replaced = [g for g in gaps if slot(g) in dups.index]
    case = df[df["zone_raw"].map(lambda z: z.split(" - ")[1].isupper())]
    unsure = ok[ok["date_unsure"]]
    text_date = df.assign(orig=raw_text)[df["date_was_text"]]
    lcl = ok[ok["type"] == "LCL"]
    odd_port = ok[~ok["lane"].str.fullmatch(r"[A-Z]{5}-[A-Z]{5}")]
    odd_codes = sorted({c for lane in odd_port["lane"] for c in lane.split("-") if len(c) != 5})
    reps = ok.groupby("customer")["rep"].nunique()
    codes = ok.groupby("city")["code"].agg(lambda s: sorted(set(s)))
    codes = codes[codes.map(len) > 1]

    wrong, minus = df[df["gp_wrong"]], ok[(ok["revenue"] <= 0) | (ok["cost"] < 0)]
    agree = int((df["gp_reported"].notna() & ~df["gp_wrong"]).sum())

    found = [
        dict(id="revenue_text", title="Revenue stored as text", count=int(df["revenue_was_text"].sum()), action="Fixed", send_back=True,
             impact=f"Adds {lakh(df.loc[df['revenue_was_text'], 'revenue'])} of revenue that SUM() skipped",
             why="Stripped the INR prefix and commas. For these rows revenue minus cost equals the reported GP, so the amount is certain.",
             ask="Enter revenue as a plain number.",
             examples=rows(df[df["revenue_was_text"]], **{"As received": lambda r: raw.loc[r.name, "Revenue (INR)"], "Clean": lambda r: inr(r["revenue"])})),
        dict(id="duplicates", title="Same job entered twice", count=len(dups), action="Excluded", send_back=True,
             impact=f"Removes {lakh(dups['revenue'])} of revenue and {lakh(dups['gp'])} of GP",
             why="Every column matches, so I kept the first copy and dropped the second.",
             ask="Do not paste over rows. See the missing job numbers below.",
             examples=rows(df[df["id"].isin(dups["id"])], Customer=lambda r: r["customer"], Revenue=lambda r: inr(r["revenue"]), Kept=lambda r: "No" if r["is_duplicate"] else "Yes")),
        dict(id="missing_ids", title="Job numbers missing from the sequence", count=len(gaps), action="Flagged", send_back=True,
             impact="Unknown. True revenue may be higher than shown",
             why=f"The numbers run in order from {df['id'].min()} to {df['id'].max()} with {len(gaps)} gaps. "
                 + ("Each duplicate sits exactly where a missing job should be, so real jobs were probably overwritten. " if gaps and len(replaced) == len(gaps) == len(dups) else "")
                 + "I cannot recover them, so I did not estimate them.",
             ask="Find and resend " + " and ".join(gaps) + ".",
             examples=[{"Missing job": g, "Row where it should be": slot(g) + 2, "Row holds instead": df.loc[slot(g), "id"] if g in replaced else "not clear"} for g in gaps[:5]]),
        dict(id="gp_blank", title="GP left blank", count=int(df["gp_was_blank"].sum()), action="Fixed", send_back=False,
             impact=f"Adds {lakh(df.loc[df['gp_was_blank'], 'gp'])} of GP",
             why=f"Recalculated as revenue minus cost. {agree} other rows match that formula to the paisa, so GP is now always calculated and never read from the sheet.",
             ask="", examples=rows(df[df["gp_was_blank"]], Revenue=lambda r: inr(r["revenue"]), Cost=lambda r: inr(r["cost"]), **{"Calculated GP": lambda r: inr(r["gp"])})),
        dict(id="gp_wrong", title="GP does not equal revenue minus cost", count=len(wrong), action="Fixed", send_back=True,
             impact=f"Changes GP by {lakh(wrong['gp'] - wrong['gp_reported'])}", why="Used revenue minus cost, not the typed figure.", ask="Check the revenue and cost of these jobs.",
             examples=rows(wrong, **{"As received": lambda r: inr(r["gp_reported"]), "Calculated": lambda r: inr(r["gp"])})),
        dict(id="minus", title="Zero or negative amounts", count=len(minus), action="Flagged", send_back=True, impact="Kept in totals", why="It may be a credit note or a typing error.",
             ask="Confirm the amounts.", examples=rows(minus, Revenue=lambda r: inr(r["revenue"]), Cost=lambda r: inr(r["cost"]))),
        dict(id="date_text", title="Dates typed as text in two styles", count=len(text_date), action="Fixed", send_back=True,
             impact="No change to totals. Jobs would drop out of, or land in, the wrong month",
             why="Dashes are day first (22-02-2026) and slashes are month first (05/18/2025). Rows with a day above 12 prove each style.",
             ask="Use a real date cell, not typed text.",
             examples=rows(text_date.iloc[[n for n in (0, 1, 2, 7, 10) if n < len(text_date)]], **{"As received": lambda r: r["orig"], "Read as": lambda r: r["date"].strftime("%d %b %Y")})),
        dict(id="date_unsure", title="Dates that can be read two ways", count=len(unsure), action="Flagged", send_back=True,
             impact=f"{lakh(unsure['revenue'])} of revenue may sit in the wrong month",
             why="Day and month are both 12 or below, and both readings fall inside the year. I used the style rule above and marked the jobs.",
             ask="Confirm the booking date of these jobs.",
             examples=rows(unsure, **{"As received": lambda r: raw_text[r.name], "Read as": lambda r: r["date"].strftime("%d %b %Y"), "Could be": lambda r: r["date_alt"].strftime("%d %b %Y")})),
        dict(id="rep_missing", title="No salesperson", count=int(ok["rep"].isna().sum()), action="Flagged", send_back=True,
             impact=f"{lakh(ok.loc[ok['rep'].isna(), 'revenue'])} of revenue is credited to nobody",
             why="Kept in all totals and shown as Unassigned, outside the ranking. I did not guess: every customer is handled by several reps, so the customer does not tell us who it was.",
             ask="Fill in the salesperson.",
             examples=rows(ok[ok["rep"].isna()], Branch=lambda r: r["branch"], Customer=lambda r: r["customer"], Revenue=lambda r: inr(r["revenue"]))),
        dict(id="customer_missing", title="No customer name", count=int(ok["customer"].isna().sum()), action="Flagged", send_back=True,
             impact=f"{lakh(ok.loc[ok['customer'].isna(), 'revenue'])} of revenue has no customer",
             why="Kept in totals and shown as Unknown customer.", ask="Fill in the customer.",
             examples=rows(ok[ok["customer"].isna()], Branch=lambda r: r["branch"], Salesperson=lambda r: r["rep"], Revenue=lambda r: inr(r["revenue"]))),
        dict(id="branch_case", title="Branch names in mixed case", count=len(case), action="Fixed", send_back=False,
             impact="No change to totals. Five branches would each split in two",
             why="INZ02 - DELHI and INZ02 - Delhi are one branch. I match on the code and tidy the city name.", ask="",
             examples=rows(case, **{"As received": lambda r: r["zone_raw"], "Clean": lambda r: r["branch"]})),
        dict(id="branch_codes", title="Several codes for one city", count=sum(map(len, codes)), action="Flagged", send_back=True,
             impact="No change to totals. Affects branch comparison only",
             why="I kept each code as its own branch, because merging real branches would hide poor ones. SDL also breaks the INZ pattern.",
             ask="Confirm which codes are separate branches.",
             examples=[{"City": c, "Codes": ", ".join(v), "Jobs": int((ok["city"] == c).sum())} for c, v in codes.items()]),
        dict(id="port_code", title="Port codes that are not five letters", count=len(odd_port), action="Flagged", send_back=True,
             impact="None on totals. Routes would not match other systems",
             why=f"Standard port codes have five letters. {', '.join(odd_codes)} does not. INNSAV is probably INNSA (Nhava Sheva), but I left the code as received.",
             ask="Confirm the port and use the standard code.",
             examples=rows(odd_port, Lane=lambda r: r["lane"], Branch=lambda r: r["branch"])),
        dict(id="lcl_containers", title="LCL jobs with a container count", count=len(lcl), action="Flagged", send_back=True,
             impact="None. Containers are not used in any figure",
             why="LCL means sharing part of a container, so 1 to 20 containers per LCL job looks wrong. Either the type or the count is off, so I report neither per-container revenue nor volume.",
             ask="Say what Containers means for LCL, or record CBM.",
             examples=rows(lcl, Type=lambda r: r["type"], Containers=lambda r: r["containers"], Lane=lambda r: r["lane"])),
        dict(id="rep_spread", title="Customers with several salespeople", count=int((reps > 1).sum()), action="Flagged", send_back=True,
             impact="None on totals. The ranking shows who booked, not who owns the account",
             why="The brief calls the salesperson the owner of the customer, but customers here have more than one.",
             ask="Confirm whether this column is the owner or the booker.",
             examples=[{"Customer": c, "Salespeople": int(n)} for c, n in reps.sort_values(ascending=False).head(5).items()]),
    ]
    return [i for i in found if i["count"]]


def main() -> None:
    raw = pd.read_excel(RAW, sheet_name="Raw Data").dropna(how="all")  # empty rows below the table
    df = clean(raw)
    ok = df[~df["is_duplicate"]]
    records = []
    for _, r in ok.iterrows():
        origin, dest = r["lane"].split("-")
        flags = [name for name, on in [("no_rep", pd.isna(r["rep"])), ("no_customer", pd.isna(r["customer"])),
                                       ("date_unsure", bool(r["date_unsure"]))] if on]
        records.append(dict(
            id=r["id"], date=r["date"].strftime("%Y-%m-%d"), zone=r["zone"], branch=r["branch"],
            customer=None if pd.isna(r["customer"]) else r["customer"], rep=None if pd.isna(r["rep"]) else r["rep"],
            # Every job is FCL or LCL (sea terms) and leaves an Indian port.
            mode="Sea", direction="Export" if origin.startswith("IN") else "Import",
            type=r["type"], origin=origin, destination=dest,
            revenue=round(r["revenue"], 2), cost=round(r["cost"], 2), gp=r["gp"], flags=flags,
        ))
    quality = {"source": "sheet", "rows_received": len(raw), "period": [ok["date"].min().strftime("%Y-%m-%d"), ok["date"].max().strftime("%Y-%m-%d")],
               "bridge": bridge(raw, df), "issues": issues(raw, df)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "shipments.json").write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, allow_nan=False) for r in records) + "\n]\n")
    (OUT / "quality.json").write_text(json.dumps(quality, indent=1, ensure_ascii=False, allow_nan=False) + "\n")
    print(json.dumps(quality["bridge"], indent=1))
    for i in quality["issues"]:
        print(f'{i["count"]:>4}  {i["action"]:<9} {i["title"]}  |  {i["impact"]}')


if __name__ == "__main__":
    main()
