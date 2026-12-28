import { expect, it, vi } from 'vitest'
import { dueState, goodFollowUp, load, moveTo, validate, type Draft, type Enquiry } from './enquiries'

const draft: Draft = { owner: 'Priya Nair', customer: 'Acme', contact: 'Ravi', mode: 'Sea', origin: 'INNSA', destination: 'AEJEA', volume: 2, unit: 'TEU', followUp: '2026-01-10' }
const e: Enquiry = { ...draft, id: '1', stage: 'New', history: [{ stage: 'New', at: '2026-01-01' }] }

it('sorts follow-ups into overdue, today and later', () => {
  expect(dueState(e, '2026-01-11')).toBe('overdue')
  expect(dueState(e, '2026-01-10')).toBe('today')
  expect(dueState(e, '2026-01-09')).toBe('later')
})
it('closed enquiries are never overdue', () => expect(dueState({ ...e, stage: 'Won' }, '2027-01-01')).toBe('closed'))
it('moves only along allowed stages and keeps history', () => {
  expect(moveTo(e, 'Quoted', '2026-01-02').history).toHaveLength(2)
  expect(() => moveTo(e, 'Won', '2026-01-02')).toThrow()
})
it('checks the form', () => {
  expect(validate(draft, '2026-01-10')).toEqual({})
  expect(Object.keys(validate({ ...draft, customer: ' ', destination: 'INNSA', volume: 0, followUp: '2026-01-09' }, '2026-01-10')).sort()).toEqual(['customer', 'destination', 'followUp', 'volume'])
})
it('refuses endless volumes and mistyped years', () => {
  expect(validate({ ...draft, volume: Infinity }, '2026-01-10').volume).toBeTruthy()
  expect(goodFollowUp('2062-01-01', '2026-01-10')).toBe(false)
  expect(goodFollowUp('20266-01-01', '2026-01-10')).toBe(false)
  expect(goodFollowUp('2027-01-10', '2026-01-10')).toBe(true)
})
it('skips saved enquiries with damaged parts and keeps the good one', () => {
  const bad = [null, { ...e, volume: { a: 1 } }, { ...e, followUp: 'soon' }, { ...e, history: [null] }, { ...e, mode: null }, { ...e, stage: 'Maybe' }]
  vi.stubGlobal('localStorage', { getItem: () => JSON.stringify([...bad, e]) })
  expect(load()).toEqual([e])
  vi.unstubAllGlobals()
})
