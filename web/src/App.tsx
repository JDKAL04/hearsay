import { useEffect, useState } from 'react'
import { flushSync } from 'react-dom'
import { reducedMotion } from './motion.tsx'
import { HeroGraph, Wordmark } from './Wordmark.tsx'
import Try from './Try.tsx'
import Demo from './Demo.tsx'
import Landing from './Landing.tsx'
import How from './How.tsx'

const PAGES = {
  try: { label: 'Try it', title: 'Try it · Hearsay' },
  demo: { label: 'Demo', title: 'Demo · Hearsay' },
  how: { label: 'How it works', title: 'How it works · Hearsay' },
} as const
type Page = keyof typeof PAGES | 'home'
const HOME_TITLE = 'Hearsay: Steam games your friends play'

// The landing page is the empty hash (and any unknown one); write-up sections are #how-….
const route = (): Page => {
  const h = location.hash.slice(1)
  if (Object.hasOwn(PAGES, h)) return h as Page
  return h.startsWith('how-') ? 'how' : 'home'
}
const PAGE_VIEWS = { home: Landing, try: Try, demo: Demo, how: How }

export default function App() {
  const [page, setPage] = useState<Page>(route)

  useEffect(() => {
    // tab changes cross-fade through a view transition where the browser has one
    const onHash = () => {
      const next = route()
      const doc = document as Document & { startViewTransition?: (cb: () => void) => unknown }
      if (!doc.startViewTransition || reducedMotion()) { setPage(next); return }
      doc.startViewTransition(() => flushSync(() => setPage(next)))
    }
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  useEffect(() => {
    document.title = page === 'home' ? HOME_TITLE : PAGES[page].title
    // a new page starts at its top; a write-up section link (also on first load) goes to that section
    const section = location.hash.startsWith('#how-') ? document.getElementById(location.hash.slice(1)) : null
    if (section) section.scrollIntoView()
    else window.scrollTo(0, 0)
  }, [page])

  const View = PAGE_VIEWS[page]

  return (
    <>
      {/* focus main without touching the hash, so Back never lands on #main */}
      <a className="skip" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById('main')?.focus() }}>Skip to content</a>
      <header className={`band${page === 'home' ? ' band-home' : ''}`}>
        <div className="wrap band-row">
          <nav aria-label="Pages">
            <ul className="tabs">
              {(Object.keys(PAGES) as (keyof typeof PAGES)[]).map((p) => (
                <li key={p}>
                  <a href={`#${p}`} aria-current={p === page ? 'page' : undefined}>{PAGES[p].label}</a>
                </li>
              ))}
            </ul>
          </nav>
        </div>
        <div className="wrap mast">
          <Wordmark />
          {page === 'home' && <HeroGraph />}
        </div>
      </header>
      <main id="main" tabIndex={-1} className="wrap">
        <View />
      </main>
      <footer className="wrap foot">
        <p>Hearsay keeps nothing you look up. Game links go to the Steam store.</p>
        <p>Open source under the <a href="https://github.com/JDKAL04/hearsay/blob/main/LICENSE">MIT licence</a>. <a href="https://github.com/JDKAL04/hearsay">Source code on GitHub</a>.</p>
      </footer>
    </>
  )
}
