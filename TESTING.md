# Edge cases: what broke and how it was fixed

Each case was run on the first version before anything was changed, then again after the fix. The browser cases are in `tests/edge_cases.py`; the rest are in the normal test suites.

## Broke, now fixed

| Case | What went wrong | Fix |
|---|---|---|
| Type a new follow-up date on an enquiry | Half-typed dates were saved. 15 Jan 2027 became 5 Nov 2027 | Saved only when you press Save date |
| One damaged enquiry in browser storage | The whole Enquiries page went blank | Damaged entries are skipped |
| Add an enquiry for one person while viewing another | It was saved but hidden | The view switches to Everyone |
| Follow-up year typed as 2062 | Accepted | Dates run from today to a year ahead |
| Page left open past midnight | Due today never became overdue | The date is checked every 30 seconds |
| Page served over plain http | Add enquiry did nothing | IDs no longer need a secure page |
| Very long customer name on a phone | The page became 2,762 px wide | Long names wrap |
| Mode and direction filters | Missing, though the brief asks for them | Added |
| Month with no change on the last | Showed "+0.0%" | Shows "Same as last month" |
| Job with zero revenue | GP % would show as NaN or -Infinity | Shows a dash |
| Loss under 50 paise | Showed as "-₹0" | Shows ₹0 |
| Payment dated before its invoice | Pulled the average days down | Left out of the average and flagged |
| Cancelled job | Would be chased as unpaid | Left out |
| Same job number in another case, or with a space | Counted twice | Job numbers are tidied before comparing |
| Row with no job number | Accepted | The run stops and says so |
| Amount with ₹, or branch as `INZ02-Delhi` | The run stopped for no good reason | Read correctly |

Zero revenue, payment dates and cancelled jobs do not occur in the sheet we were sent. They were tested with made-up jobs.

## Broke while adding the second cleaner, now fixed

| Case | What went wrong | Fix |
|---|---|---|
| Blank booking date | The job vanished without being reported | Listed as "No booking date" |
| Blank invoice or payment date | Written as NaN, which is not valid JSON, so the build failed | Written as null, and writing NaN is now an error |
| Tests run with another file loaded | Three tests failed because they relied on the current data | They use their own fixed job |

## Second round: more faults found and fixed

| Case | What went wrong | Fix |
|---|---|---|
| Saved enquiry with a damaged volume or history | The Enquiries page went blank. The first fix checked too few fields | Every field is checked |
| Typed GP that does not equal revenue minus cost | Corrected without being reported | Listed as an issue and as its own step in the before and after table |
| Zero or negative amount in the sheet | Accepted without a word | Flagged |
| Sheet with a renamed column or an odd job number | Stopped with an unclear error | Stops and names the problem |
| Empty rows under the table | The run stopped | Ignored |
| Sheet with no text dates | The report crashed | Works |

These were in `clean_csv.py`, the cleaner for the file we have not received:

| Case | What went wrong | Fix |
|---|---|---|
| Dates like 03/02/2026 in a day-first file | Read as 2 March, because that rule came from SAR's sheet | The style is learned from the rows that can only be read one way |
| "INR 500" in a row marked USD | Read as 500 dollars | Left out and reported |
| First of two rows for a job is unusable or cancelled | The good row was dropped too, so the job was lost | The first usable row that is not cancelled is kept |
| Dates with a time, or like 10-Jan-2026 | Job left out | Read correctly |
| Amounts like "$500" in a row marked USD | Job left out | Read correctly |
| Exchange rate of zero or blank | Revenue became zero or blank | The run stops |

What the second round confirmed: the KPI cards match a separate calculation, made straight from the Excel file, in 1,014 filter combinations. The ranking order is right both ways. An axe accessibility scan found nothing on any page. No page scrolls sideways at 320, 768 or 1024 px. Typing stays quick with 500 enquiries.

## Third round, after submitting

| Case | What went wrong | Fix |
|---|---|---|
| Port codes | 24 jobs use INNSAV, which has six letters. The report had missed it | Flagged as a data issue |
| READ ME tab in the workbook | Names a different role. Not mentioned anywhere | Now on the Data quality page and in the README |
| High contrast mode | The chart bars disappeared | They keep their colours |

What it confirmed, against figures worked out straight from the Excel file: the zone, branch and salesperson tables for the whole year and four single months, the month figures, and the jobs needing attention, in order, at all four margin levels. Follow-up dates are right in time zones on both sides of the date line. Everything can be reached by keyboard, and text at 200% does not cause sideways scrolling. These checks are in `tests/tables_and_conditions.py`.

Not tested: Safari and Firefox. All browser checks ran in Chromium.

## Held up from the start

Broken storage, a browser that refuses to save, a volume of 0.5, an endless volume, two tabs open at once, HTML typed as a name, filters that match nothing, a date such as 31-02-2026, an unknown city, a blank revenue.

## Known limits

- Two people cannot share enquiries. They live in one browser.
- A damaged enquiry is dropped for good the next time anything is saved.
- `clean_csv.py` has only seen made-up data. Years written with two digits (10/01/26) are left out and reported.
- If a file has the same job number with different details, the sheet cleaner stops and the second cleaner counts the first row and reports the rest.
