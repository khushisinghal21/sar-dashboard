import { useEffect, useState } from 'react'
import Dashboard from './components/Dashboard'
import Enquiries from './components/Enquiries'
import Quality from './components/Quality'

const PAGES = { dashboard: 'Dashboard', 'data-quality': 'Data quality', enquiries: 'Enquiries' }
type Page = keyof typeof PAGES
const current = (): Page => {
  const h = location.hash.slice(1)
  return h in PAGES ? (h as Page) : 'dashboard'
}

export default function App() {
  const [page, setPage] = useState<Page>(current)
  useEffect(() => {
    const on = () => setPage(current())
    addEventListener('hashchange', on)
    return () => removeEventListener('hashchange', on)
  }, [])
  return (
    <>
      <header>
        <div className="wrap bar">
          <strong>SAR sales and operations</strong>
          <nav aria-label="Pages">
            {Object.entries(PAGES).map(([id, name]) => (
              <a key={id} href={`#${id}`} aria-current={page === id ? 'page' : undefined}>{name}</a>
            ))}
          </nav>
        </div>
      </header>
      <main className="wrap">
        {page === 'dashboard' && <Dashboard />}
        {page === 'data-quality' && <Quality />}
        {page === 'enquiries' && <Enquiries />}
      </main>
    </>
  )
}
