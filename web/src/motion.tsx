import { useEffect, useRef, useState } from 'react'

export const reducedMotion = () => matchMedia('(prefers-reduced-motion: reduce)').matches

/** Scroll reveals: any element with data-reveal gets .is-in once it enters the viewport.
 *  Content is visible by default; the hidden start state only applies under html.js (see style.css),
 *  so a page whose script fails still shows everything. */
export function startReveals() {
  document.documentElement.classList.add('js')
  const io = new IntersectionObserver(
    (entries) => {
      for (const e of entries) {
        if (!e.isIntersecting) continue
        e.target.classList.add('is-in')
        io.unobserve(e.target)
      }
    },
    { rootMargin: '0px 0px -8% 0px', threshold: 0.12 },
  )
  const seen = new WeakSet<Element>()
  const scan = () => {
    document.querySelectorAll('[data-reveal]:not(.is-in)').forEach((el) => {
      if (seen.has(el)) return
      seen.add(el)
      io.observe(el)
    })
  }
  scan()
  new MutationObserver(scan).observe(document.body, { childList: true, subtree: true })
}

/** True once the element has been on screen. */
export function useSeen<T extends Element>() {
  const ref = useRef<T>(null)
  const [seen, setSeen] = useState(false)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting) { setSeen(true); io.disconnect() }
    }, { threshold: 0.3 })
    io.observe(el)
    return () => io.disconnect()
  }, [])
  return [ref, seen] as const
}

/** A number that counts up from zero the first time it scrolls into view. The final text is
 *  rendered from the start for screen readers and as the no-script fallback. */
export function CountUp({ value, format }: { value: number; format: (n: number) => string }) {
  const [ref, seen] = useSeen<HTMLSpanElement>()
  const [shown, setShown] = useState(value)
  useEffect(() => {
    if (!seen || reducedMotion()) { setShown(value); return }
    const start = performance.now()
    const dur = 1100
    let raf = 0
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / dur)
      setShown(value * (1 - Math.pow(2, -10 * t))) // exponential ease-out
      if (t < 1) raf = requestAnimationFrame(tick)
      else setShown(value)
    }
    setShown(0)
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [seen, value])
  return (
    <span ref={ref}>
      <span aria-hidden="true">{format(shown)}</span>
      <span className="sr-only">{format(value)}</span>
    </span>
  )
}
