import { useEffect, useState } from 'react'
import Try from './Try.tsx'
import Demo from './Demo.tsx'

const PAGES = {
  try: { label: 'Try it', title: 'Hearsay: Steam games your friends play' },
  demo: { label: 'Demo', title: 'Demo · Hearsay' },
} as const
type Page = keyof typeof PAGES

const current = (): Page => (location.hash === '#demo' ? 'demo' : 'try')

export default function App() {
  const [page, setPage] = useState<Page>(current)

  useEffect(() => {
    const onHash = () => setPage(current())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  useEffect(() => {
    document.title = PAGES[page].title
  }, [page])

  return (
    <>
      <a className="skip" href="#main">Skip to content</a>
      <header className="band">
        <div className="wrap band-row">
          <a className="brand" href="#try">Hearsay</a>
          <nav aria-label="Pages">
            <ul className="tabs">
              {(Object.keys(PAGES) as Page[]).map((p) => (
                <li key={p}>
                  <a href={`#${p}`} aria-current={p === page ? 'page' : undefined}>{PAGES[p].label}</a>
                </li>
              ))}
            </ul>
          </nav>
        </div>
      </header>
      <main id="main" tabIndex={-1} className="wrap">
        {page === 'demo' ? <Demo /> : <Try />}
      </main>
      <footer className="wrap foot">
        <p>Hearsay keeps nothing you look up. Game links go to the Steam store.</p>
      </footer>
    </>
  )
}
