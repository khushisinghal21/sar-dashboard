import { useEffect, useState, type ReactNode } from 'react'
import jobs from '../data/shipments.json'
import { dayName, today } from '../lib/format'
import { dueState, goodFollowUp, isOpen, load, moveTo, newId, NEXT, plusDays, save, STAGES, validate, type Draft, type Enquiry, type Stage } from '../lib/enquiries'

const REPS = [...new Set(jobs.flatMap((j) => (j.rep ? [j.rep] : [])))].sort()
const blank = (owner: string): Draft => ({ owner, customer: '', contact: '', mode: 'Sea', origin: '', destination: '', volume: 0, unit: 'TEU', followUp: '' })
const shift = (days: number) => { const d = new Date(); d.setDate(d.getDate() + days); return today(d) }

const samples = (): Enquiry[] =>
  ([['Sample Textiles', 'Purchase desk', 'Sea', 'INNSA', 'AEJEA', 4, 'TEU', -3, 'Quoted'], ['Sample Pharma', 'Logistics head', 'Air', 'BOM', 'FRA', 850, 'kg', 0, 'New'],
    ['Sample Auto Parts', 'Export team', 'Sea', 'INMAA', 'DEHAM', 12, 'CBM', 5, 'New']] as const)
    .map(([customer, contact, mode, origin, destination, volume, unit, days, stage], i) => ({
      id: newId(), owner: REPS[i], customer, contact, mode, origin, destination, volume, unit, followUp: shift(days), stage,
      history: [{ stage: 'New' as Stage, at: shift(-5) }, ...(stage === 'Quoted' ? [{ stage: 'Quoted' as Stage, at: shift(-4) }] : [])], sample: true,
    }))

export default function Enquiries() {
  const [list, setList] = useState<Enquiry[]>(load)
  const [saved, setSaved] = useState(true)
  const [owner, setOwner] = useState('')
  const [draft, setDraft] = useState<Draft>(blank(''))
  const [tried, setTried] = useState(false)
  const [now, setNow] = useState(today)

  const commit = (next: Enquiry[]) => { setList(next); setSaved(save(next)) }
  // Pick up changes from another tab, and roll the date over if the page stays open past midnight.
  useEffect(() => {
    const sync = () => { setList(load()); setNow(today()) }
    addEventListener('storage', sync)
    addEventListener('focus', sync)
    const clock = setInterval(() => setNow(today()), 30_000)
    return () => { clearInterval(clock); removeEventListener('storage', sync); removeEventListener('focus', sync) }
  }, [])

  const errors = tried ? validate(draft, now) : {}
  const put = (p: Partial<Draft>) => setDraft((d) => ({ ...d, ...p }))
  const update = (id: string, fn: (e: Enquiry) => Enquiry) => commit(list.map((e) => (e.id === id ? fn(e) : e)))
  const submit = () => {
    setTried(true)
    if (Object.keys(validate(draft, now)).length) return
    commit([{ ...draft, customer: draft.customer.trim(), contact: draft.contact.trim(), id: newId(), stage: 'New', history: [{ stage: 'New', at: now }] }, ...list])
    if (owner && owner !== draft.owner) setOwner('') // otherwise the new enquiry would be hidden
    setDraft(blank(draft.owner))
    setTried(false)
  }

  const mine = list.filter((e) => !owner || e.owner === owner).sort((a, b) => a.followUp.localeCompare(b.followUp))
  const due = (s: string) => mine.filter((e) => dueState(e, now) === s)
  const overdue = due('overdue'), dueToday = due('today')
  const card = (e: Enquiry) => <Card key={e.id} e={e} now={now} onMove={(s) => update(e.id, (x) => moveTo(x, s, now))} onDate={(d) => update(e.id, (x) => ({ ...x, followUp: d }))} />
  const field = (k: keyof Draft, label: string, input: ReactNode) => (
    <label>{label}{input}{errors[k] && <em role="alert">{errors[k]}</em>}</label>
  )

  return (
    <>
      <h1>{overdue.length || dueToday.length ? `${overdue.length} overdue, ${dueToday.length} due today` : 'No follow-ups due today'}</h1>
      {!saved && <p className="warn" role="alert">This browser is not letting the page save. Your changes will be lost when you close it.</p>}
      <div className="filters">
        <label>Show enquiries for
          <select id="e-show" value={owner} onChange={(e) => setOwner(e.target.value)}><option value="">Everyone</option>{REPS.map((r) => <option key={r}>{r}</option>)}</select>
        </label>
        {!list.length && <button onClick={() => commit(samples())}>Load 3 sample enquiries</button>}
        {list.some((e) => e.sample) && <button onClick={() => commit(list.filter((e) => !e.sample))}>Remove samples</button>}
      </div>

      <div className="two due">
        <section><h2>Overdue</h2>{overdue.length ? overdue.map(card) : <p className="note">Nothing overdue.</p>}</section>
        <section><h2>Due today</h2>{dueToday.length ? dueToday.map(card) : <p className="note">Nothing due today.</p>}</section>
      </div>

      <section>
        <h2>Add an enquiry</h2>
        <form noValidate onSubmit={(e) => { e.preventDefault(); submit() }}>
          {field('owner', 'Salesperson', <select id="d-owner" value={draft.owner} onChange={(e) => put({ owner: e.target.value })}><option value="">Choose</option>{REPS.map((r) => <option key={r}>{r}</option>)}</select>)}
          {field('customer', 'Customer', <input id="d-customer" value={draft.customer} onChange={(e) => put({ customer: e.target.value })} />)}
          {field('contact', 'Contact', <input id="d-contact" placeholder="Name, phone or email" value={draft.contact} onChange={(e) => put({ contact: e.target.value })} />)}
          {field('mode', 'Mode', <select id="d-mode" value={draft.mode} onChange={(e) => put({ mode: e.target.value as Draft['mode'], unit: e.target.value === 'Air' ? 'kg' : 'TEU' })}><option>Sea</option><option>Air</option></select>)}
          {field('origin', 'Origin', <input id="d-origin" maxLength={5} placeholder="INNSA" value={draft.origin} onChange={(e) => put({ origin: e.target.value.toUpperCase().trim() })} />)}
          {field('destination', 'Destination', <input id="d-destination" maxLength={5} placeholder="AEJEA" value={draft.destination} onChange={(e) => put({ destination: e.target.value.toUpperCase().trim() })} />)}
          {field('volume', 'Expected volume', <span className="pair">
            <input id="d-volume" type="number" min="0" step="any" value={draft.volume || ''} onChange={(e) => put({ volume: Number(e.target.value) })} />
            <select id="d-unit" aria-label="Unit" value={draft.unit} onChange={(e) => put({ unit: e.target.value })}>{(draft.mode === 'Air' ? ['kg'] : ['TEU', 'CBM']).map((u) => <option key={u}>{u}</option>)}</select>
          </span>)}
          {field('followUp', 'Follow up on', <input id="d-follow" type="date" min={now} max={plusDays(now, 366)} value={draft.followUp} onChange={(e) => put({ followUp: e.target.value })} />)}
          <button className="primary">Add enquiry</button>
        </form>
      </section>

      <section>
        <h2>All enquiries by stage</h2>
        <div className="board">
          {STAGES.map((s) => { const c = mine.filter((e) => e.stage === s); return <div key={s}><h3>{s} <small>{c.length}</small></h3>{c.map(card)}</div> })}
        </div>
        <p className="note">Enquiries are saved in this browser only. Other people and other devices will not see them. The README covers what production would use.</p>
      </section>
    </>
  )
}

function Card({ e, now, onMove, onDate }: { e: Enquiry; now: string; onMove: (s: Stage) => void; onDate: (d: string) => void }) {
  const state = dueState(e, now)
  // Saved on a click, not on every keystroke: half-typed dates used to be saved and moved the card.
  const [date, setDate] = useState(e.followUp)
  useEffect(() => setDate(e.followUp), [e.followUp])
  const changed = date !== e.followUp
  const ok = goodFollowUp(date, now)
  return (
    <article className="card">
      <b>{e.customer}</b> {e.sample && <span className="tag">Sample</span>} {state === 'overdue' && <span className="tag bad">Overdue</span>}{state === 'today' && <span className="tag">Due today</span>}
      <p>{e.mode}, {e.origin} to {e.destination}, {e.volume} {e.unit}<br />{e.contact}<br />{e.owner}</p>
      {isOpen(e)
        ? <label className="inline">Follow up <input type="date" aria-label={`Follow up date for ${e.customer}`} value={date} onChange={(x) => setDate(x.target.value)} />{changed && <button disabled={!ok} onClick={() => onDate(date)}>Save date</button>}{changed && !ok && <small>Today up to a year ahead</small>}</label>
        : <p>{e.stage} on {dayName(e.history[e.history.length - 1].at)}</p>}
      <div className="moves">{NEXT[e.stage].map((s) => <button key={s} onClick={() => onMove(s)}>{isOpen(e) ? `Mark ${s.toLowerCase()}` : 'Reopen'}</button>)}</div>
    </article>
  )
}
