import { useMemo, useState } from 'react'
import quality from '../data/quality.json'
import data from '../data/shipments.json'
import { dayName, inr, inrFull, monthName, pct, signed, today } from '../lib/format'
import {
  applyFilters, avgDaysToPay, exceptions, FILTERS, groupBy, NO_FILTERS, previousMonth, totals, UNASSIGNED, valueOf,
  type FilterKey, type Group, type Job,
} from '../lib/metrics'

const JOBS = data as Job[]
const LABEL: Record<FilterKey, string> = { month: 'Month', zone: 'Zone', branch: 'Branch', rep: 'Salesperson', mode: 'Mode', direction: 'Direction', type: 'Load type' }
const optionsFor = (k: FilterKey) => [...new Set(JOBS.map((j) => valueOf(j, k)))].sort()
// Load type is only in the sheet we were sent, so it hides when a file has no such column.
const SHOWN = FILTERS.filter((k) => k !== 'type' || optionsFor(k).length > 1)
const only = (k: FilterKey) => (optionsFor(k).length === 1 ? optionsFor(k)[0] : null)
const HAS_INVOICES = JOBS.some((j) => j.invoice_date !== undefined)
const HAS_STATUS = JOBS.some((j) => j.status !== undefined)
const PAGE = 10

export default function Dashboard() {
  const [f, setF] = useState(NO_FILTERS)
  const [rank, setRank] = useState<'revenue' | 'gp'>('revenue')
  const [target, setTarget] = useState(22)
  const [all, setAll] = useState(false)
  const set = (k: FilterKey, v: string) => setF((o) => ({ ...o, [k]: v, ...(k === 'zone' ? { branch: '' } : {}) }))

  const v = useMemo(() => {
    const jobs = applyFilters(JOBS, f)
    return {
      t: totals(jobs),
      days: avgDaysToPay(jobs),
      prev: f.month && f.month > optionsFor('month')[0] ? totals(applyFilters(JOBS, { ...f, month: previousMonth(f.month) })) : null,
      // Comparison tables ignore their own filter, so the others stay visible.
      zones: groupBy(applyFilters(JOBS, f, ['zone', 'branch']), 'zone'),
      branches: groupBy(applyFilters(JOBS, f, ['branch']), 'branch'),
      reps: groupBy(applyFilters(JOBS, f, ['rep']), 'rep'),
      months: groupBy(applyFilters(JOBS, f, ['month']), 'month').sort((a, b) => a.name.localeCompare(b.name)),
      ex: exceptions(jobs, target, today()),
    }
  }, [f, target])

  const { t, prev, ex } = v
  const lost = ex.reduce((s, e) => s + e.shortfall, 0)
  const low = ex.filter((e) => e.shortfall > 0).length
  const ranked = v.reps.filter((r) => r.name !== UNASSIGNED).sort((a, b) => b[rank] - a[rank])
  const nobody = v.reps.find((r) => r.name === UNASSIGNED)
  const branchOptions = [...new Set(JOBS.filter((j) => !f.zone || j.zone === f.zone).map((j) => j.branch))].sort()
  const filtered = FILTERS.some((k) => f[k])

  return (
    <>
      <h1>{headline(v.branches, t.gpPct, f.branch)}</h1>
      <div className="filters" role="group" aria-label="Filters">
        {SHOWN.map((k) => (
          <label key={k}>
            {LABEL[k]}
            <select id={`f-${k}`} value={f[k]} onChange={(e) => set(k, e.target.value)}>
              <option value="">All</option>
              {(k === 'branch' ? branchOptions : optionsFor(k)).map((o) => <option key={o} value={o}>{k === 'month' ? monthName(o) : o}</option>)}
            </select>
          </label>
        ))}
        <button onClick={() => setF(NO_FILTERS)} disabled={!filtered}>Clear</button>
      </div>
      {only('mode') && only('direction') && <p className="note">Every job in this file is {only('mode')} {only('direction')}, so those two filters have one choice each.</p>}

      <section className="kpis" aria-label="Key figures">
        <Kpi name="Revenue" value={inr(t.revenue)} sub={change(t.revenue, prev?.revenue)} />
        <Kpi name="Gross profit" value={inr(t.gp)} sub={change(t.gp, prev?.gp)} />
        <Kpi name="GP %" value={pct(t.gpPct)} sub={points(t.gpPct, prev?.gpPct)} />
        <Kpi name="Jobs" value={String(t.jobs)} sub={change(t.jobs, prev?.jobs)} />
        {v.days === null
          ? <Kpi name="Days to payment" value="No data" muted sub={HAS_INVOICES ? 'No paid jobs in this selection' : 'The file has no invoice or payment dates'} />
          : <Kpi name="Days to payment" value={v.days.toFixed(0)} sub="Average, paid jobs only" />}
      </section>
      {ex.length > 0 && <p><a href="#exceptions">{ex.length} {ex.length === 1 ? 'job needs' : 'jobs need'} attention</a></p>}

      <section>
        <h2>Zones and branches</h2>
        <p className="note">Select a row to filter the page. The gap compares GP % with the average of the rows in that table.</p>
        <Compare groups={v.zones} name="Zone" selected={f.zone} onPick={(z) => set('zone', f.zone === z ? '' : z)} />
        <Compare groups={v.branches} name="Branch" selected={f.branch} onPick={(b) => set('branch', f.branch === b ? '' : b)} />
        <p className="note">Treat branch GP % as a prompt for a question, not a verdict. {quality.source === 'sheet' && 'Branches have only 14 to 30 jobs each for the year, one job can move a branch by up to 1.2 points, and dealing the same jobs out at random gives a spread this wide about 4 times in 10.'}</p>
      </section>

      <div className="two">
        <section>
          <div className="head">
            <h2>Salespeople</h2>
            <div className="toggle" role="group" aria-label="Rank by">
              <button aria-pressed={rank === 'revenue'} onClick={() => setRank('revenue')}>By revenue</button>
              <button aria-pressed={rank === 'gp'} onClick={() => setRank('gp')}>By GP</button>
            </div>
          </div>
          <div className="scroll"><table>
            <thead><tr><th className="n">#</th><th>Name</th><th className="n">Revenue</th><th className="n">GP</th><th className="n">GP %</th><th className="n">Jobs</th></tr></thead>
            <tbody>
              {ranked.map((r, i) => (
                <tr key={r.name} className={f.rep === r.name ? 'on' : ''}>
                  <td className="n">{i + 1}</td>
                  <td><button className="link" onClick={() => set('rep', f.rep === r.name ? '' : r.name)}>{r.name}</button></td>
                  <td className="n" title={inrFull(r.revenue)}>{inr(r.revenue)}</td><td className="n" title={inrFull(r.gp)}>{inr(r.gp)}</td><td className="n">{pct(r.gpPct)}</td><td className="n">{r.jobs}</td>
                </tr>
              ))}
              {nobody && <tr className="muted"><td className="n">–</td><td>{UNASSIGNED}</td><td className="n">{inr(nobody.revenue)}</td><td className="n">{inr(nobody.gp)}</td><td className="n">{pct(nobody.gpPct)}</td><td className="n">{nobody.jobs}</td></tr>}
            </tbody>
          </table></div>
        </section>
        <Months groups={v.months} selected={f.month} onPick={(m) => set('month', f.month === m ? '' : m)} />
      </div>

      <section id="exceptions">
        <div className="head">
          <h2>{ex.length} {ex.length === 1 ? 'job needs' : 'jobs need'} attention</h2>
          <label className="inline">Flag margins under
            <select id="target" value={target} onChange={(e) => setTarget(Number(e.target.value))}>
              {[20, 22, 25, 30].map((n) => <option key={n} value={n}>{n}%</option>)}
            </select>
          </label>
        </div>
        <p className="note">
          {low ? `${low} ${low === 1 ? 'job is' : 'jobs are'} under ${target}% margin. Reaching ${target}% would have added ${inr(lost)} of GP. ` : `No job is under ${target}% margin. `}
          {JOBS.every((j) => j.gp >= 0) && 'No job in the file lost money. '}
          {!HAS_INVOICES && !HAS_STATUS && 'Unpaid invoices and delivered jobs without an invoice cannot be checked, because the file has no invoice, payment or status columns.'}
        </p>
        {ex.length > 0 && <div className="scroll"><table>
          <thead><tr><th>Job</th><th>Why</th><th>Booked</th><th>Branch</th><th>Customer</th><th>Salesperson</th><th className="n">Revenue</th><th className="n">GP %</th><th className="n">Short of target</th></tr></thead>
          <tbody>
            {(all ? ex : ex.slice(0, PAGE)).map(({ job: j, reasons, shortfall }) => (
              <tr key={j.id}>
                <td>{j.id}</td><td>{reasons.map((r) => <span key={r} className={`tag ${/argin|revenue|Unpaid|Delivered|Paid/.test(r) ? 'bad' : ''}`}>{r}</span>)}</td>
                <td className="nowrap">{dayName(j.date)}</td><td>{j.branch}</td><td>{j.customer ?? 'Unknown'}</td><td>{j.rep ?? UNASSIGNED}</td>
                <td className="n">{inr(j.revenue)}</td><td className="n">{pct((j.gp / j.revenue) * 100)}</td><td className="n">{shortfall ? inr(shortfall) : '–'}</td>
              </tr>
            ))}
          </tbody>
        </table></div>}
        {ex.length > PAGE && <button onClick={() => setAll(!all)}>{all ? 'Show fewer' : `Show all ${ex.length}`}</button>}
      </section>
    </>
  )
}

const wording = (n: number, unit: string) => (signed(n) ? `${signed(n)}${unit} on last month` : 'Same as last month')
// A percent change from zero or from a loss means nothing, so none is shown.
const change = (now: number, before?: number) => (before && before > 0 ? wording((now / before - 1) * 100, '%') : '')
const points = (now: number | null, before?: number | null) => (now !== null && before != null ? wording(now - before, ' pts') : '')

function headline(branches: Group[], avg: number | null, one: string): string {
  if (avg === null) return 'No jobs match these filters'
  const rows = branches.filter((b) => b.gpPct !== null).sort((a, b) => a.gpPct! - b.gpPct!)
  if (one || rows.length < 2) return `GP is ${pct(avg)} for this selection`
  const lo = rows[0], hi = rows[rows.length - 1]
  return `GP is ${pct(avg)}. Highest is ${hi.name} at ${pct(hi.gpPct)}, lowest is ${lo.name} at ${pct(lo.gpPct)}`
}

function Kpi({ name, value, sub, muted }: { name: string; value: string; sub: string; muted?: boolean }) {
  return <div className={muted ? 'kpi muted' : 'kpi'}><span>{name}</span><b>{value}</b><small>{sub}</small></div>
}

function Compare({ groups, name, selected, onPick }: { groups: Group[]; name: string; selected: string; onPick: (n: string) => void }) {
  const avg = averagePct(groups)
  const max = Math.max(...groups.map((g) => g.revenue), 1)
  return (
    <div className="scroll"><table className="compare">
      <thead><tr><th>{name}</th><th className="barcol">Revenue</th><th className="n">GP</th><th className="n">GP %</th><th className="n">Gap to average</th><th className="n">Jobs</th></tr></thead>
      <tbody>
        {groups.map((g) => {
          const gap = (g.gpPct ?? 0) - (avg ?? 0)
          const flat = Math.abs(gap) < 0.05
          return (
            <tr key={g.name} className={selected === g.name ? 'on' : ''}>
              <td><button className="link" aria-pressed={selected === g.name} onClick={() => onPick(g.name)}>{g.name}</button></td>
              <td className="barcol" title={inrFull(g.revenue)}><i style={{ width: `${(g.revenue / max) * 65}%` }} /><span>{inr(g.revenue)}</span></td>
              <td className="n" title={inrFull(g.gp)}>{inr(g.gp)}</td><td className="n">{pct(g.gpPct)}</td>
              <td className={`n ${flat ? '' : gap > 0 ? 'up' : 'down'}`}>{flat ? '0.0' : `${gap > 0 ? '▲' : '▼'} ${Math.abs(gap).toFixed(1)}`} pts</td>
              <td className="n">{g.jobs}</td>
            </tr>
          )
        })}
      </tbody>
    </table></div>
  )
}
const averagePct = (g: Group[]) => {
  const r = g.reduce((s, x) => s + x.revenue, 0)
  return r ? (g.reduce((s, x) => s + x.gp, 0) / r) * 100 : null
}

function Months({ groups, selected, onPick }: { groups: Group[]; selected: string; onPick: (m: string) => void }) {
  const max = Math.max(...groups.map((g) => g.revenue), 1)
  return (
    <section>
      <h2>Revenue by month</h2>
      <p className="key"><i className="gp" /> Gross profit <i className="cost" /> Cost</p>
      <div className="months">
        {groups.map((g) => (
          <button key={g.name} aria-pressed={selected === g.name} onClick={() => onPick(g.name)}
            title={`${monthName(g.name)}: revenue ${inr(g.revenue)}, GP ${inr(g.gp)} (${pct(g.gpPct)}), ${g.jobs} jobs`}>
            <span>{monthName(g.name)}</span>
            <span className="stack"><i className="gp" style={{ width: `${(Math.max(g.gp, 0) / max) * 100}%` }} /><i className="cost" style={{ width: `${((g.revenue - Math.max(g.gp, 0)) / max) * 100}%` }} /></span>
            <span className="n">{inr(g.revenue)}</span><span className="n">{pct(g.gpPct)}</span>
          </button>
        ))}
      </div>
    </section>
  )
}
