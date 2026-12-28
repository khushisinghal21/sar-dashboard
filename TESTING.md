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

## Held up from the start

Broken storage, a browser that refuses to save, a volume of 0.5, an endless volume, two tabs open at once, HTML typed as a name, filters that match nothing, a date such as 31-02-2026, an unknown city, a blank revenue.

## Known limits

- Two people cannot share enquiries. They live in one browser.
- A damaged enquiry is dropped for good the next time anything is saved.
- `clean_csv.py` has only seen made-up data.
- If a file has the same job number with different details, the sheet cleaner stops and the second cleaner counts the first row and reports the rest.
