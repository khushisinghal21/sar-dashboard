"""Third round: every table against a separate calculation, plus unusual browser conditions.

Needs: pip install playwright openpyxl && playwright install chromium
Run:   npm run build && npm run preview, then python tests/tables_and_conditions.py from the repo root
"""
from datetime import datetime

import openpyxl
from playwright.sync_api import sync_playwright

U = "http://localhost:4173/"
ZONE = {"Delhi": "North", "Mumbai": "West", "Gandhidham": "West", "Bangalore": "South", "Chennai": "South"}
passed = []


def check(name, ok, info=""):
    passed.append(bool(ok))
    print("PASS" if ok else "FAIL", name, "|", str(info)[:400])


def inr(v):
    return f"₹{v / 1e7:.2f} Cr" if v >= 99.95e5 else f"₹{v / 1e5:.1f} L" if v >= 1e5 else f"₹{v:,.0f}"


jobs = {}
for r in openpyxl.load_workbook("data/raw_dataset.xlsx")["Raw Data"].iter_rows(min_row=2, values_only=True):
    if r[0] in jobs:
        continue
    d = r[1] if not isinstance(r[1], str) else datetime.strptime(r[1], "%d-%m-%Y" if "-" in r[1] else "%m/%d/%Y")
    code, city = [x.strip() for x in r[2].split(" - ")]
    rev = float(str(r[8]).replace("INR", "").replace(",", ""))
    jobs[r[0]] = dict(id=r[0], month=d.strftime("%b %Y"), zone=ZONE[city.title()], branch=f"{code} {city.title()}", rep=r[4] or "Unassigned",
                      customer=r[3], rev=rev, gp=rev - r[9])


def groups(key, rows):
    out = {}
    for j in rows:
        g = out.setdefault(j[key], [0, 0, 0])
        g[0] += j["rev"]; g[1] += j["gp"]; g[2] += 1
    return out


with sync_playwright() as p:
    b = p.chromium.launch()
    errors = []

    def page(path="", **kw):
        g = b.new_context(**{"viewport": {"width": 1280, "height": 900}, **kw}).new_page()
        g.on("pageerror", lambda e: errors.append(str(e)))
        g.goto(U + path); g.wait_for_selector("h1")
        return g

    cells = lambda g, sel: [[c.strip() for c in row.locator("td").all_inner_texts()] for row in g.locator(sel).all()]
    g = page()

    def tables(label, rows):
        avg = sum(j["gp"] for j in rows) / sum(j["rev"] for j in rows) * 100
        for n, key in ((0, "zone"), (1, "branch")):
            want = groups(key, rows); bad = []
            for name, rev, gp, pct, gap, count in cells(g, f".compare >> nth={n} >> tbody tr"):
                w = want.pop(name); wp = w[1] / w[0] * 100
                shown = float(gap.replace("▲", "").replace("▼", "-").replace("pts", "").replace(" ", ""))
                if [rev, gp, pct, count] != [inr(w[0]), inr(w[1]), f"{wp:.1f}%", str(w[2])] or abs(shown - (wp - avg)) > 0.051:
                    bad.append((name, rev, gp, pct, gap, w, wp - avg))
            check(f"{label}: {key} table", not bad and not want, bad)
        want = groups("rep", rows); bad = [r for r in cells(g, ".two table tbody tr") if r[2:] != [inr(want[r[1]][0]), inr(want[r[1]][1]), f"{want[r[1]][1] / want[r[1]][0] * 100:.1f}%", str(want[r[1]][2])]]
        check(f"{label}: salesperson table", not bad, bad)

    tables("whole year", list(jobs.values()))
    want = groups("month", jobs.values())
    got = [x.locator("span").all_inner_texts() for x in g.locator(".months button").all()]
    check("month figures", len(got) == 12 and all([x[-2], x[-1]] == [inr(want[x[0]][0]), f"{want[x[0]][1] / want[x[0]][0] * 100:.1f}%"] for x in got))
    for m in ("2025-04", "2025-12", "2026-01", "2026-03"):
        g.select_option("#f-month", m)
        name = datetime.strptime(m, "%Y-%m").strftime("%b %Y")
        tables(name, [j for j in jobs.values() if j["month"] == name])
    g.click("text=Clear")

    unsure = {"SHP1020", "SHP1045", "SHP1195"}
    for t in (20, 22, 25, 30):
        g.select_option("#target", str(t))
        if g.get_by_text("Show all").count():
            g.get_by_text("Show all").click()
        exp = []
        for j in jobs.values():
            pct = j["gp"] / j["rev"] * 100
            if pct < t or j["rep"] == "Unassigned" or not j["customer"] or j["id"] in unsure:
                exp.append((-(j["rev"] * t / 100 - j["gp"]) if pct < t else 0, -j["rev"], j["id"]))
        check(f"jobs needing attention under {t}%, in order", [r[0] for r in cells(g, "#exceptions tbody tr")] == [x[2] for x in sorted(exp)], f"{len(exp)} jobs")

    # Unusual conditions
    for zone in ("America/Los_Angeles", "Pacific/Kiritimati"):
        q = page("#enquiries", timezone_id=zone)
        q.click("text=Load 3 sample")
        check(f"follow-ups in time zone {zone}", q.locator("h1").inner_text() == "1 overdue, 1 due today", q.locator("h1").inner_text())
    q = b.new_context().new_page(); q.route("**/*googleapis*", lambda r: r.abort()); q.goto(U)
    check("web font blocked", q.locator(".kpi").count() == 5)
    for path in ("", "#data-quality", "#enquiries"):
        q = page(path, viewport={"width": 640, "height": 450}); q.add_style_tag(content="html{font-size:200%} body{font-size:32px}")
        q.wait_for_timeout(100)
        check(f"text at 200%, {path or 'dashboard'}", q.evaluate("document.documentElement.scrollWidth") <= 640, q.evaluate("document.documentElement.scrollWidth"))
    q = page(color_scheme="dark", forced_colors="active", reduced_motion="reduce")
    check("high contrast mode: bars still visible", q.evaluate("getComputedStyle(document.querySelector('.barcol i')).backgroundColor") != q.evaluate("getComputedStyle(document.body).backgroundColor"))
    q = page()
    reached = set()
    for _ in range(90):
        q.keyboard.press("Tab"); reached.add(q.evaluate("(e=>e.id||e.textContent.trim())(document.activeElement)"))
    check("keyboard reaches filters, tables and list", {"f-month", "f-branch", "West", "INZ01 Delhi", "By GP", "target"} <= reached, sorted(reached)[:5])
    q = page("#enquiries"); q.click("text=Load 3 sample"); q.goto(U + "#dashboard"); q.goto(U + "#enquiries")
    check("enquiries survive moving between pages", "1 overdue" in q.locator("h1").inner_text())
    q.emulate_media(media="print"); check("prints without errors", len(q.pdf()) > 5000)
    check("no script errors", not errors, errors)
print(f"{sum(passed)}/{len(passed)} passed")
