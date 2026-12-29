import q from '../data/quality.json'
import { dayName, inr, inrFull, pct } from '../lib/format'

type Issue = { id: string; title: string; count: number; action: string; send_back: boolean; impact: string; why: string; ask: string; examples: Record<string, string | number>[] }
const issues = q.issues as unknown as Issue[]
const { before, after, steps } = q.bridge
const share = (x: { revenue: number; gp: number }) => (x.gp / x.revenue) * 100
const moved = (name: string, v: number) => `${name === 'GP' ? 'GP' : 'Revenue'} ${v < 0 ? 'fell' : 'rose'} by ${inr(Math.abs(v))}`
const gpFromTotals = (q.bridge as { before_gp_from_totals?: number }).before_gp_from_totals
const delta = (v: number) => (v === 0 ? '–' : `${v > 0 ? '+' : '−'}${inrFull(Math.abs(v))}`)

export default function Quality() {
  return (
    <>
      <h1>{moved('revenue', after.revenue - before.revenue)} and {moved('GP', after.gp - before.gp)} after cleaning</h1>
      <p className="lead">
        The sheet had {q.rows_received} rows covering {dayName(q.period[0])} to {dayName(q.period[1])}. {after.jobs} jobs remain after removing duplicates.
        {q.source === 'sheet' && ' Every amount is in INR, so no currency conversion was needed.'}
      </p>

      <section>
        <h2>Headline numbers before and after</h2>
        <div className="scroll"><table>
          <thead><tr><th>Step</th><th className="n">Revenue</th><th className="n">GP</th><th className="n">GP %</th></tr></thead>
          <tbody>
            <tr><td><b>As received</b></td><td className="n">{inrFull(before.revenue)}</td><td className="n">{inrFull(before.gp)}</td><td className="n">{pct(share(before))}</td></tr>
            {steps.map((s) => <tr key={s.label}><td>{s.label}</td><td className="n">{delta(s.revenue)}</td><td className="n">{delta(s.gp)}</td><td /></tr>)}
            <tr className="on"><td><b>After cleaning</b></td><td className="n"><b>{inrFull(after.revenue)}</b></td><td className="n"><b>{inrFull(after.gp)}</b></td><td className="n"><b>{pct(share(after))}</b></td></tr>
          </tbody>
        </table></div>
        <p className="note">
          As received means a plain SUM of each column, which skips text and blank cells without warning.
          {gpFromTotals !== undefined && <> Someone who instead subtracts total cost from total revenue
          gets a GP of {inr(gpFromTotals)}, which is {inr(after.gp - gpFromTotals)} too low, because the skipped revenue still has its cost counted.</>}
        </p>
      </section>

      {q.source === 'sheet' && <Mismatch />}

      <section>
        <h2>What to send back to the branches</h2>
        <ol>{issues.filter((i) => i.send_back).map((i) => <li key={i.id}><b>{i.title}:</b> {i.ask}</li>)}</ol>
      </section>

      <section>
        <h2>Every issue found</h2>
        {issues.map((i) => (
          <article key={i.id}>
            <h3>{i.title} <span className={`tag ${i.action === 'Flagged' ? '' : 'ok'}`}>{i.action}</span></h3>
            <p><b>{i.count} found. Effect: {i.impact[0].toLowerCase() + i.impact.slice(1)}.</b> {i.why}</p>
            <div className="scroll"><table>
              <thead><tr>{Object.keys(i.examples[0]).map((k) => <th key={k}>{k}</th>)}</tr></thead>
              <tbody>{i.examples.map((e, n) => <tr key={n}>{Object.values(e).map((x, m) => <td key={m}>{x}</td>)}</tr>)}</tbody>
            </table></div>
          </article>
        ))}
        <p className="note">Row is the row number in the Excel sheet. Up to five examples are shown for each issue.</p>
      </section>
    </>
  )
}

// True only of the sheet we were sent, so it hides when the brief's file is loaded.
function Mismatch() {
  return (
      <section>
        <h2>The file does not match the brief</h2>
        <p>
          The brief describes shipments.csv with about 1,500 jobs over 3 months, 4 zones and 12 branches. The file shared had 200 rows over 12 months and 9 branch codes.
          It has no invoice date, payment date, status, currency, mode or direction. Its READ ME tab is titled “AI Dashboard Analyst — Assignment Dataset”,
          a different role, so it may be the wrong file.
        </p>
        <ul>
          <li><b>Left out, not estimated:</b> days from invoice to payment, invoices unpaid over 60 days, delivered jobs with no invoice.</li>
          <li><b>Assumed:</b> zones. The Zone column holds a branch code and city, so I grouped Delhi as North, Mumbai and Gandhidham as West, Bangalore and Chennai as South. No branch falls in East.</li>
          <li><b>Worked out:</b> mode and direction. FCL and LCL are sea terms, and every route starts at an Indian port, so all jobs are sea exports.</li>
        </ul>
      </section>
  )
}
