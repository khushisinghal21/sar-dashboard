# SAR sales and operations dashboard

A dashboard, a data quality report and an enquiry tracker, built for the AI Product Engineer Intern assignment.

- **Live URL:** https://khushisinghal21.github.io/sar-dashboard/
- **Pages:** Dashboard, Data quality (full report), Enquiries
- **AI log:** [AI_LOG.md](AI_LOG.md)

## Read this first: the file does not match the brief

The brief describes `shipments.csv`: about 1,500 jobs, 3 months, 12 branches, with invoice dates, payment dates, status, currency, mode and direction. The dataset link gave a workbook with 200 rows over 12 months, 9 branch codes and none of those columns. Its READ ME tab is titled "AI Dashboard Analyst — Assignment Dataset", a different role from this one, so it may be the wrong file.

I built on the file I was given and did not make up the missing data.

| Asked for | What the app does |
|---|---|
| Average days from invoice to payment | The card says "No data" and why |
| Unpaid over 60 days; delivered with no invoice | Not shown, and the page says why. Built and tested, ready for a file with those columns |
| Mode and direction filters | Present, but every job is a sea export, so each has one choice. FCL/LCL is added as an extra filter |
| Zones West, North, South, East | Assumed from the branch city. Delhi is North, Mumbai and Gandhidham are West, Bangalore and Chennai are South |

### If the full file arrives

```bash
python pipeline/clean_csv.py data/shipments.csv data/fx_rates.csv
npm run build
```

This cleaner reads the columns in the brief and fills in everything above. It leaves cancelled jobs out of revenue. The rates file (`currency,rate`) is needed only for amounts not in INR; it stops if a rate is missing, because a guessed rate gives wrong totals.

I tested it on 1,500 made-up rows, in a separate copy, against answers worked out separately. Revenue, GP, job count, days to payment and all three exception counts matched. It has not seen SAR's real file, so read the report it prints first. No made-up shipment data is in this repo or the live app.

## Run it

```bash
npm install
npm run dev        # http://localhost:5173
npm test           # dashboard and enquiry logic
npm run build      # static site in dist/
```

The cleaned data is committed, so Python is needed only to re-run the cleaning:

```bash
pip install -r pipeline/requirements.txt
python pipeline/clean.py
pytest pipeline
```

The live site is on GitHub Pages, served from the `gh-pages` branch, which holds only the built files. To update it, run `npm run deploy`. A push to `main` alone does not change the live site.

## Data quality in short

The full report, with example rows, is on the Data quality page.

| | Revenue | GP | GP % |
|---|---|---|---|
| As received (SUM of each column) | ₹8,42,59,034.88 | ₹2,77,75,889.99 | 33.0% |
| Read 8 revenues stored as text | +₹39,89,557.13 | | |
| Fill 4 blank GP values | | +₹5,17,044.25 | |
| Remove 2 duplicate rows | −₹7,56,316.85 | −₹1,99,031.23 | |
| **After cleaning, 198 jobs** | **₹8,74,92,275.16** | **₹2,80,93,903.01** | **32.1%** |

Two job numbers, SHP1005 and SHP1180, are missing, and each duplicate sits exactly where one of them should be. Two real jobs were probably overwritten, so true revenue may be higher. Only the branch can fix that.

## Key decisions

- **Cleaning is a separate script, not part of the app.** It never changes the raw file, and it stops with an error on anything new, such as a USD amount or one job number with two sets of details.
- **GP is always calculated** as revenue minus cost. GP % is total GP over total revenue, not an average of job percentages.
- **Unclear rows stay in the totals and are flagged.** Missing salespeople are shown as Unassigned, outside the ranking.
- **Text dates** follow the style that the clear rows prove: dashes are day first, slashes are month first. Three can still be read two ways, and are flagged.
- **Comparison tables ignore their own filter**, so a selected branch is still seen against the others.
- **No backend.** The data is a fixed file, so a static site is simpler. The trade-off is that new data needs a script run and a redeploy, and anyone with the URL can read all of it.
- **The 22% margin flag is my choice.** No job lost money and the lowest margin is 20.1%, so a negative margin check alone would be empty. The user can change the level.
- **Branch margins differ by about as much as chance would give.** Dealing the same jobs to branches at random gives an equal or wider spread about 4 times in 10. The page says so.

## Enquiry tracker

Enquiries are saved in the browser's local storage, so they survive a reload but are not shared between people or devices. That is enough to show the flow, not to run a sales team.

**In production** I would use Supabase (Postgres). Only `load` and `save` in `src/lib/enquiries.ts` touch storage, though they would become async calls per enquiry instead of saving the whole list.

### Login, so each salesperson sees only their own

1. Sign in with the company Google or Microsoft account through Supabase Auth. No new passwords, and access ends when HR closes the account.
2. A `profiles` table holds each user's role (`sales`, `zonal_head`, `admin`) and zone. Only an admin can change it.
3. Each enquiry has an `owner_id`, set by the database from the signed-in user, never sent by the form.
4. Row-level security in Postgres enforces the rule. Hiding rows in the interface is not enough, because anyone can call the API directly.

```sql
alter table enquiries enable row level security;
alter table enquiries alter column owner_id set default auth.uid();

create policy "read own" on enquiries for select using (owner_id = auth.uid());
create policy "add own"  on enquiries for insert with check (owner_id = auth.uid());
create policy "edit own" on enquiries for update
  using (owner_id = auth.uid()) with check (owner_id = auth.uid());
```

Zonal heads would get one more read policy, for enquiries in their zone. I would test it by signing in as two salespeople and checking that neither can read the other's rows through the API.

## With another week

1. Get the full file, or confirm this one is right, then run the second cleaner on it.
2. Put the dashboard behind login. It shows customer names and margins.
3. Let branches upload a file and see its errors before it is accepted.
4. Move enquiries to Supabase with the policies above, and link won enquiries to jobs.
5. Compare months with targets and last year, once that data exists.

## Where things are

| Path | What it does |
|---|---|
| `pipeline/clean.py` | Cleans the sheet we were sent, and works out the before and after figures |
| `pipeline/clean_csv.py` | Cleans the file the brief describes, if it arrives |
| `TESTING.md` | Edge cases tried, what broke and how it was fixed |
| `src/lib/metrics.ts` | All dashboard calculations and exception rules |
| `src/lib/enquiries.ts` | Stages, due dates, form checks, storage |
| `src/components/` | The three pages |
