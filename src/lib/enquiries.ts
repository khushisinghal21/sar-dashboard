export const STAGES = ['New', 'Quoted', 'Won', 'Lost'] as const
export type Stage = (typeof STAGES)[number]

export type Enquiry = {
  id: string
  owner: string
  customer: string
  contact: string
  mode: 'Air' | 'Sea'
  origin: string
  destination: string
  volume: number
  unit: string
  followUp: string // YYYY-MM-DD
  stage: Stage
  history: { stage: Stage; at: string }[]
  sample?: boolean
}
export type Draft = Omit<Enquiry, 'id' | 'stage' | 'history' | 'sample'>

/** Which stages you can move to. Closed enquiries can be reopened as Quoted. */
export const NEXT: Record<Stage, Stage[]> = {
  New: ['Quoted', 'Lost'],
  Quoted: ['Won', 'Lost'],
  Won: ['Quoted'],
  Lost: ['Quoted'],
}
export const isOpen = (e: Enquiry) => e.stage === 'New' || e.stage === 'Quoted'

export function moveTo(e: Enquiry, stage: Stage, at: string): Enquiry {
  if (!NEXT[e.stage].includes(stage)) throw new Error(`Cannot move ${e.stage} to ${stage}`)
  return { ...e, stage, history: [...e.history, { stage, at }] }
}

export const plusDays = (iso: string, days: number) => new Date(Date.parse(iso + 'T00:00:00Z') + days * 86_400_000).toISOString().slice(0, 10)
/** Today up to a year ahead. A later date is nearly always a mistyped year. */
export const goodFollowUp = (d: string, today: string) => /^\d{4}-\d\d-\d\d$/.test(d) && d >= today && d <= plusDays(today, 366)
/** crypto.randomUUID is missing on plain http pages, so do not depend on it. */
export const newId = () => `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`

export type Due = 'overdue' | 'today' | 'later' | 'closed'
/** ISO dates sort as text, so plain comparison is safe. */
export const dueState = (e: Enquiry, today: string): Due =>
  !isOpen(e) ? 'closed' : e.followUp < today ? 'overdue' : e.followUp === today ? 'today' : 'later'

export function validate(d: Draft, today: string): Partial<Record<keyof Draft, string>> {
  const err: Partial<Record<keyof Draft, string>> = {}
  if (!d.owner) err.owner = 'Choose a salesperson'
  if (!d.customer.trim()) err.customer = 'Enter the customer'
  if (!d.contact.trim()) err.contact = 'Enter a name, phone or email'
  const code = /^[A-Z]{3}([A-Z]{2})?$/
  if (!code.test(d.origin)) err.origin = 'Use a 3 or 5 letter code, like BOM or INNSA'
  if (!code.test(d.destination)) err.destination = 'Use a 3 or 5 letter code, like DXB or AEJEA'
  else if (d.destination === d.origin) err.destination = 'Must differ from origin'
  if (!(d.volume > 0 && Number.isFinite(d.volume))) err.volume = 'Enter a number above 0'
  if (!d.followUp) err.followUp = 'Pick a date'
  else if (!goodFollowUp(d.followUp, today)) err.followUp = 'Pick a date from today up to a year ahead'
  return err
}

// ---- Storage. The only part to replace when moving to Supabase. ----
const KEY = 'sar-enquiries-v1'
const isDate = (d: unknown) => typeof d === 'string' && /^\d{4}-\d\d-\d\d$/.test(d)
/** One damaged entry must not take the whole page down. */
const readable = (e: Partial<Enquiry> | null): e is Enquiry =>
  !!e && ['id', 'owner', 'customer', 'contact', 'origin', 'destination', 'unit'].every((k) => typeof e[k as keyof Enquiry] === 'string') &&
  STAGES.includes(e.stage as Stage) && (e.mode === 'Air' || e.mode === 'Sea') && Number.isFinite(e.volume) && isDate(e.followUp) &&
  Array.isArray(e.history) && e.history.length > 0 && e.history.every((h) => !!h && isDate(h.at))
export function load(): Enquiry[] {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) ?? '[]')
    return Array.isArray(v) ? v.filter(readable) : []
  } catch {
    return []
  }
}
/** Returns false when the browser refuses to save, so the UI can say so. */
export function save(list: Enquiry[]): boolean {
  try {
    localStorage.setItem(KEY, JSON.stringify(list))
    return true
  } catch {
    return false
  }
}
