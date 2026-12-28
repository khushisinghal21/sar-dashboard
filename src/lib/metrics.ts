// All dashboard arithmetic lives here, away from the UI, so it can be tested.

export type Job = {
  id: string
  date: string // YYYY-MM-DD
  zone: string
  branch: string
  customer: string | null
  rep: string | null
  mode: string
  direction: string
  type: string
  origin: string
  destination: string
  revenue: number
  cost: number
  gp: number
  flags: string[]
  // In the brief but not in the file we were sent. Filled by pipeline/clean_csv.py.
  status?: string
  invoice_date?: string | null
  payment_date?: string | null
}

export const FILTERS = ['month', 'zone', 'branch', 'rep', 'mode', 'direction', 'type'] as const
export type FilterKey = (typeof FILTERS)[number]
export type Filters = Record<FilterKey, string> // '' means all
export const NO_FILTERS: Filters = { month: '', zone: '', branch: '', rep: '', mode: '', direction: '', type: '' }
export const UNASSIGNED = 'Unassigned'

export const valueOf = (j: Job, k: FilterKey): string =>
  k === 'month' ? j.date.slice(0, 7) : k === 'rep' ? (j.rep ?? UNASSIGNED) : j[k]

export const applyFilters = (jobs: Job[], f: Filters, ignore: FilterKey[] = []) =>
  jobs.filter((j) => FILTERS.every((k) => ignore.includes(k) || !f[k] || valueOf(j, k) === f[k]))

export type Totals = { revenue: number; gp: number; jobs: number; gpPct: number | null }

/** GP % is total GP over total revenue, never an average of each job's percent. */
export function totals(jobs: Job[]): Totals {
  const revenue = jobs.reduce((s, j) => s + j.revenue, 0)
  const gp = jobs.reduce((s, j) => s + j.gp, 0)
  return { revenue, gp, jobs: jobs.length, gpPct: revenue ? (gp / revenue) * 100 : null }
}

export type Group = Totals & { name: string }

export function groupBy(jobs: Job[], key: FilterKey): Group[] {
  const map = new Map<string, Job[]>()
  for (const j of jobs) {
    const k = valueOf(j, key)
    map.set(k, [...(map.get(k) ?? []), j])
  }
  return [...map].map(([name, js]) => ({ name, ...totals(js) })).sort((a, b) => b.revenue - a.revenue)
}

const dayNumber = (iso: string) => Date.parse(iso + 'T00:00:00Z') / 86_400_000
export const daysBetween = (from: string, to: string) => dayNumber(to) - dayNumber(from)

/** Average days from invoice to payment over paid jobs. A payment before its invoice is a typing error, so it is skipped. null when nothing can be measured. */
export function avgDaysToPay(jobs: Job[]): number | null {
  const days = jobs.flatMap((j) => (j.invoice_date && j.payment_date && j.payment_date >= j.invoice_date ? [daysBetween(j.invoice_date, j.payment_date)] : []))
  return days.length ? days.reduce((a, b) => a + b, 0) / days.length : null
}

export type Exception = { job: Job; reasons: string[]; shortfall: number }

/** Jobs needing attention, biggest rupee shortfall against the target margin first. */
export function exceptions(jobs: Job[], targetPct: number, asOf: string): Exception[] {
  return jobs
    .filter((j) => j.status !== 'Cancelled')
    .map((job) => {
      const reasons: string[] = []
      const pct = job.revenue ? (job.gp / job.revenue) * 100 : null
      const low = pct === null || pct < targetPct
      if (job.gp < 0) reasons.push('Negative margin')
      else if (low) reasons.push(pct === null ? 'No revenue' : `Margin under ${targetPct}%`)
      if (job.invoice_date && !job.payment_date && daysBetween(job.invoice_date, asOf) > 60) reasons.push('Unpaid over 60 days')
      if (job.status === 'Delivered' && !job.invoice_date) reasons.push('Delivered, no invoice')
      if (job.flags.includes('no_rep')) reasons.push('No salesperson')
      if (job.flags.includes('no_customer')) reasons.push('No customer')
      if (job.flags.includes('date_unsure')) reasons.push('Date unclear')
      if (job.flags.includes('pay_before_invoice')) reasons.push('Paid before invoiced')
      return { job, reasons, shortfall: low ? Math.max(0, (job.revenue * targetPct) / 100 - job.gp) : 0 }
    })
    .filter((e) => e.reasons.length)
    .sort((a, b) => b.shortfall - a.shortfall || b.job.revenue - a.job.revenue)
}

export const previousMonth = (m: string) => {
  const [y, mo] = m.split('-').map(Number)
  return mo === 1 ? `${y - 1}-12` : `${y}-${String(mo - 1).padStart(2, '0')}`
}
