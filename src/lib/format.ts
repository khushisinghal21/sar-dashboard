/** Indian short form: ₹8.75 Cr, ₹43.7 L */
export function inr(v: number): string {
  const a = Math.abs(v)
  const s = v < 0 && Math.round(a) > 0 ? '-' : ''
  if (a >= 99.95e5) return `${s}₹${(a / 1e7).toFixed(2)} Cr`
  if (a >= 1e5) return `${s}₹${(a / 1e5).toFixed(1)} L`
  return `${s}₹${Math.round(a).toLocaleString('en-IN')}`
}
export const inrFull = (v: number) => `₹${v.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
export const pct = (v: number | null) => (v === null || !Number.isFinite(v) ? '–' : `${v.toFixed(1)}%`)

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
export const monthName = (m: string) => `${MONTHS[Number(m.slice(5, 7)) - 1]} ${m.slice(0, 4)}`
export const dayName = (d: string) => `${Number(d.slice(8, 10))} ${MONTHS[Number(d.slice(5, 7)) - 1]} ${d.slice(0, 4)}`

/** Signed change to one decimal. null when it rounds to nothing, so "+0.0" or "−0.0" is never shown. */
export const signed = (n: number) => (Math.abs(n) < 0.05 ? null : `${n > 0 ? '+' : '−'}${Math.abs(n).toFixed(1)}`)

/** Today in the user's own time zone. toISOString() would give yesterday before 5:30 am in India. */
export function today(now = new Date()): string {
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
}
