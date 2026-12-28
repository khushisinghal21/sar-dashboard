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
  if (!(d.volume > 0)) err.volume = 'Enter a number above 0'
  if (!d.followUp) err.followUp = 'Pick a date'
  else if (d.followUp < today) err.followUp = 'Pick today or later'
  return err
}

// ---- Storage. The only part to replace when moving to Supabase. ----
const KEY = 'sar-enquiries-v1'
export function load(): Enquiry[] {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) ?? '[]')
    return Array.isArray(v) ? v : []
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
