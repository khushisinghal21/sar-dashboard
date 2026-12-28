import { describe, expect, it } from 'vitest'
import data from '../data/shipments.json'
import quality from '../data/quality.json'
import { inr, pct, signed, today } from './format'
import { applyFilters, avgDaysToPay, exceptions, groupBy, NO_FILTERS, previousMonth, totals, type Job } from './metrics'

const jobs = data as Job[]
// Fixed made-up job, so these tests hold whichever file is loaded.
const BASE: Job = {
  id: 'T1', date: '2026-01-01', zone: 'West', branch: 'Test', customer: 'Test Co', rep: 'Test Rep', mode: 'Sea', direction: 'Export',
  type: 'FCL', origin: 'INNSA', destination: 'AEJEA', revenue: 100, cost: 60, gp: 40, flags: [],
}
const job = (o: Partial<Job>): Job => ({ ...BASE, ...o })

describe('totals', () => {
  it('match the cleaning report', () => {
    const t = totals(jobs)
    expect(t.revenue).toBeCloseTo(quality.bridge.after.revenue, 2)
    expect(t.gp).toBeCloseTo(quality.bridge.after.gp, 2)
    expect(t.jobs).toBe(quality.bridge.after.jobs)
  })
  it('weights GP % by revenue', () => {
    expect(totals([job({ revenue: 100, gp: 50 }), job({ revenue: 900, gp: 90 })]).gpPct).toBeCloseTo(14)
  })
  it('has no GP % when there are no jobs', () => expect(totals([]).gpPct).toBeNull())
  it('groups add up to the whole for every filter', () => {
    for (const k of ['month', 'zone', 'branch', 'rep', 'type'] as const)
      expect(groupBy(jobs, k).reduce((s, g) => s + g.revenue, 0)).toBeCloseTo(totals(jobs).revenue, 2)
  })
})

it('filters combine', () => {
  const list = [job({ id: 'a' }), job({ id: 'b', zone: 'North' }), job({ id: 'c', type: 'LCL' })]
  expect(applyFilters(list, { ...NO_FILTERS, zone: 'West', type: 'FCL' }).map((j) => j.id)).toEqual(['a'])
})

describe('invoice and payment rules, ready for when the columns arrive', () => {
  it('averages paid jobs only', () => {
    expect(avgDaysToPay([job({ invoice_date: '2026-01-01', payment_date: '2026-01-31' }), job({ invoice_date: '2026-01-01' })])).toBe(30)
    expect(avgDaysToPay([BASE])).toBeNull()
  })
  it('unpaid counts only after day 60', () => {
    const j = job({ invoice_date: '2026-01-01', payment_date: null })
    expect(exceptions([j], 0, '2026-03-02')).toHaveLength(0) // day 60
    expect(exceptions([j], 0, '2026-03-03')[0].reasons).toEqual(['Unpaid over 60 days'])
  })
  it('delivered without invoice', () => expect(exceptions([job({ status: 'Delivered' })], 0, '2026-01-01')[0].reasons).toEqual(['Delivered, no invoice']))
})

it('negative margin is named as such, and ranked by rupees lost', () => {
  const e = exceptions([job({ id: 'a', gp: 10 }), job({ id: 'b', gp: -5 })], 20, '2026-01-01')
  expect(e.map((x) => [x.job.id, x.reasons[0], x.shortfall])).toEqual([['b', 'Negative margin', 25], ['a', 'Margin under 20%', 10]])
})

it('previous month crosses the year', () => expect(previousMonth('2026-01')).toBe('2025-12'))
it('today is the local date', () => expect(today(new Date(2026, 0, 5, 0, 30))).toBe('2026-01-05'))

describe('edge cases', () => {
  it('a job with no revenue prints a dash, not NaN', () => {
    expect(pct((-60 / 0) * 100)).toBe('–')
    expect(exceptions([job({ revenue: 0, gp: -60 })], 22, '2026-01-01')[0].reasons[0]).toBe('Negative margin')
  })
  it('rounds small changes to nothing, without a stray sign', () => {
    expect(signed(-0.04)).toBeNull()
    expect(inr(-0.3)).toBe('₹0')
  })
  it('skips a payment dated before its invoice', () =>
    expect(avgDaysToPay([job({ invoice_date: '2026-02-01', payment_date: '2026-01-01' }), job({ invoice_date: '2026-01-01', payment_date: '2026-01-11' })])).toBe(10))
  it('does not chase cancelled jobs', () => expect(exceptions([job({ status: 'Cancelled', invoice_date: '2025-01-01' })], 0, '2026-01-01')).toHaveLength(0))
})
