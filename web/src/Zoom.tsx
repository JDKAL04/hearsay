import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'

/** View in normalised units: content point p (0..1) shows at p·k + t. k = 1, t = 0 is the whole picture. */
export type View = { k: number; tx: number; ty: number }
const HOME: View = { k: 1, tx: 0, ty: 0 }
const MAX_K = 10

function clamp(v: View, xOnly: boolean): View {
  const k = Math.min(MAX_K, Math.max(1, v.k))
  const lim = (t: number) => Math.min(0, Math.max(1 - k, t)) // never pan the picture out of its frame
  return { k, tx: lim(v.tx), ty: xOnly ? 0 : lim(v.ty) }
}

/** Zoom by `f` keeping the normalised frame point (cx, cy) still. */
const zoomAt = (v: View, f: number, cx: number, cy: number): View => {
  const k = Math.min(MAX_K, Math.max(1, v.k * f))
  const r = k / v.k
  return { k, tx: cx - (cx - v.tx) * r, ty: cy - (cy - v.ty) * r }
}

/**
 * A frame around a chart that can be zoomed, panned and opened full screen.
 * Drag to pan, pinch or Ctrl+scroll to zoom (plain scroll in full screen), double-click to zoom in,
 * and +, −, 0, arrow keys and F when the frame has focus. `xOnly` zooms only along the horizontal axis.
 */
export function ZoomFrame({ label, xOnly = false, children, footer, className = '' }: {
  label: string
  xOnly?: boolean
  children: (view: View, live: boolean) => ReactNode
  footer?: ReactNode
  className?: string
}) {
  const frame = useRef<HTMLDivElement>(null)
  const stage = useRef<HTMLDivElement>(null)
  const [view, setView] = useState<View>(HOME)
  const [full, setFull] = useState(false)
  const [dragging, setDragging] = useState(false)
  const pointers = useRef(new Map<number, { x: number; y: number }>())
  const start = useRef(new Map<number, { x: number; y: number }>())
  const last = useRef<{ x: number; y: number; d: number } | null>(null)

  const set = useCallback((f: (v: View) => View) => setView((v) => clamp(f(v), xOnly)), [xOnly])
  const rel = (x: number, y: number) => {
    const r = stage.current!.getBoundingClientRect()
    return { x: (x - r.left) / r.width, y: (y - r.top) / r.height, w: r.width, h: r.height }
  }

  // Full screen: the real Fullscreen API where there is one, otherwise a fixed overlay.
  const toggleFull = useCallback(async () => {
    const el = frame.current!
    if (document.fullscreenElement === el) { await document.exitFullscreen(); return }
    if (full) { setFull(false); return }
    if (el.requestFullscreen) {
      try { await el.requestFullscreen(); return } catch { /* fall back to the overlay */ }
    }
    setFull(true)
  }, [full])
  useEffect(() => {
    const onChange = () => setFull(document.fullscreenElement === frame.current)
    document.addEventListener('fullscreenchange', onChange)
    return () => document.removeEventListener('fullscreenchange', onChange)
  }, [])
  useEffect(() => {
    if (!full) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      if (document.fullscreenElement) void document.exitFullscreen()
      else setFull(false)
    }
    document.addEventListener('keydown', onKey)
    const overlay = !document.fullscreenElement
    if (overlay) document.body.style.overflow = 'hidden'
    return () => { document.removeEventListener('keydown', onKey); if (overlay) document.body.style.overflow = '' }
  }, [full])

  // Wheel needs a non-passive listener to stop the page scrolling while zooming.
  useEffect(() => {
    const el = stage.current!
    const onWheel = (e: WheelEvent) => {
      if (!full && !e.ctrlKey && !e.metaKey) return
      e.preventDefault()
      const p = rel(e.clientX, e.clientY)
      set((v) => zoomAt(v, Math.exp(-e.deltaY * 0.0022), p.x, p.y))
    }
    el.addEventListener('wheel', onWheel, { passive: false })
    return () => el.removeEventListener('wheel', onWheel)
  }, [full, set])

  const onPointerDown = (e: React.PointerEvent) => {
    if ((e.target as Element).closest('button, a, input')) return
    pointers.current.set(e.pointerId, { x: e.clientX, y: e.clientY })
    start.current.set(e.pointerId, { x: e.clientX, y: e.clientY })
    last.current = null
  }
  const onPointerMove = (e: React.PointerEvent) => {
    const ps = pointers.current
    if (!ps.has(e.pointerId)) return
    ps.set(e.pointerId, { x: e.clientX, y: e.clientY })
    // a press only becomes a drag after 4 px, so clicks on what is inside still reach it
    if (!dragging) {
      const s0 = start.current.get(e.pointerId)!
      if (ps.size < 2 && Math.hypot(e.clientX - s0.x, e.clientY - s0.y) < 4) return
      stage.current!.setPointerCapture(e.pointerId)
      setDragging(true)
    }
    const pts = [...ps.values()]
    const cx = pts.reduce((s, p) => s + p.x, 0) / pts.length
    const cy = pts.reduce((s, p) => s + p.y, 0) / pts.length
    const d = pts.length > 1 ? Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y) : 0
    const prev = last.current
    last.current = { x: cx, y: cy, d }
    if (!prev) return
    const p = rel(cx, cy)
    set((v) => {
      let n = { ...v, tx: v.tx + (cx - prev.x) / p.w, ty: v.ty + (cy - prev.y) / p.h }
      if (d && prev.d) n = zoomAt(n, d / prev.d, p.x, p.y)
      return n
    })
  }
  const onPointerUp = (e: React.PointerEvent) => {
    pointers.current.delete(e.pointerId)
    start.current.delete(e.pointerId)
    last.current = null
    if (!pointers.current.size) setDragging(false)
  }

  const onKeyDown = (e: React.KeyboardEvent) => {
    const step = 0.08
    const moves: Record<string, (v: View) => View> = {
      '+': (v) => zoomAt(v, 1.4, 0.5, 0.5), '=': (v) => zoomAt(v, 1.4, 0.5, 0.5),
      '-': (v) => zoomAt(v, 1 / 1.4, 0.5, 0.5), '_': (v) => zoomAt(v, 1 / 1.4, 0.5, 0.5),
      '0': () => HOME,
      ArrowLeft: (v) => ({ ...v, tx: v.tx + step }), ArrowRight: (v) => ({ ...v, tx: v.tx - step }),
      ArrowUp: (v) => ({ ...v, ty: v.ty + step }), ArrowDown: (v) => ({ ...v, ty: v.ty - step }),
    }
    if (e.key === 'f' || e.key === 'F') { e.preventDefault(); void toggleFull(); return }
    const m = moves[e.key]
    if (!m || (xOnly && (e.key === 'ArrowUp' || e.key === 'ArrowDown'))) return
    e.preventDefault()
    set(m)
  }

  const zoomed = view.k > 1.001
  return (
    <div ref={frame} className={`zoom-frame${full ? ' is-full' : ''} ${className}`}>
      <div className="zoom-bar" role="toolbar" aria-label={`${label} controls`}>
        <button type="button" className="icon" onClick={() => set((v) => zoomAt(v, 1.5, 0.5, 0.5))} disabled={view.k >= MAX_K} aria-label="Zoom in" title="Zoom in (+)">
          <Icon d="M8 3v10M3 8h10" />
        </button>
        <button type="button" className="icon" onClick={() => set((v) => zoomAt(v, 1 / 1.5, 0.5, 0.5))} disabled={!zoomed} aria-label="Zoom out" title="Zoom out (−)">
          <Icon d="M3 8h10" />
        </button>
        <button type="button" className="icon" onClick={() => setView(HOME)} disabled={!zoomed} aria-label="Reset view" title="Reset view (0)">
          <Icon d="M3.5 8a4.5 4.5 0 1 0 1.4-3.3M3.5 2.5v2.6h2.6" />
        </button>
        <span className="zoom-level" aria-live="polite">{Math.round(view.k * 100)}%</span>
        <button type="button" className="icon full-toggle" onClick={() => void toggleFull()} aria-pressed={full} aria-label={full ? 'Exit full screen' : 'Full screen'} title={full ? 'Exit full screen (F or Esc)' : 'Full screen (F)'}>
          {full ? <Icon d="M6 2v4H2M10 2v4h4M6 14v-4H2M10 14v-4h4" /> : <Icon d="M2 6V2h4M14 6V2h-4M2 10v4h4M14 10v4h-4" />}
        </button>
      </div>
      <div
        ref={stage}
        className={`zoom-stage${dragging ? ' is-dragging' : ''}${zoomed ? ' is-zoomed' : ''}`}
        tabIndex={0}
        aria-label={`${label}. Drag to move, ${full ? 'scroll' : 'Ctrl and scroll'} or pinch to zoom, double-click to zoom in. Keys: plus, minus, 0 to reset, arrows to move, F for full screen.`}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerUp}
        onDoubleClick={(e) => { const p = rel(e.clientX, e.clientY); set((v) => zoomAt(v, 2, p.x, p.y)) }}
        onKeyDown={onKeyDown}
      >
        {children(view, dragging)}
      </div>
      {footer}
      <p className="zoom-hint" aria-hidden="true">
        {full ? 'Scroll or pinch to zoom · drag to move · Esc to close' : 'Ctrl + scroll or pinch to zoom · drag to move · double-click to zoom in'}
      </p>
    </div>
  )
}

function Icon({ d }: { d: string }) {
  return (
    <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">
      <path d={d} fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="square" />
    </svg>
  )
}
