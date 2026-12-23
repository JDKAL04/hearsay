import { useEffect, useRef, type CSSProperties } from 'react'

const NAME = 'Hearsay'

/** The masthead name, one span per letter so the letters can rise in on load. */
export function Wordmark() {
  return (
    <a className="wordmark" href="#" aria-label="Hearsay, home">
      {[...NAME].map((c, i) => (
        <span key={i} aria-hidden="true" style={{ '--i': i } as CSSProperties}>{c}</span>
      ))}
    </a>
  )
}

// A small made-up friend network for the landing masthead. Fixed seed: the same picture every visit.
const VW = 640
const VH = 320
function rng(seed: number) {
  return () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296
    return seed / 4294967296
  }
}
const graph = (() => {
  const r = rng(7)
  const centres = [[150, 170], [330, 95], [360, 235], [530, 160]]
  const nodes = [{ x: 60, y: 180 }] // you
  centres.forEach(([cx, cy]) => {
    for (let i = 0; i < 6; i++) {
      const a = r() * Math.PI * 2
      const d = 22 + r() * 48
      nodes.push({ x: cx + Math.cos(a) * d * 1.3, y: cy + Math.sin(a) * d })
    }
  })
  const dist = (a: number, b: number) => Math.hypot(nodes[a].x - nodes[b].x, nodes[a].y - nodes[b].y)
  const key = (a: number, b: number) => (a < b ? `${a}-${b}` : `${b}-${a}`)
  const edges = new Map<string, [number, number]>()
  nodes.forEach((_, a) => {
    const near = nodes.map((_, b) => b).filter((b) => b !== a).sort((p, q) => dist(a, p) - dist(a, q))
    near.slice(0, a === 0 ? 4 : 2).forEach((b) => edges.set(key(a, b), [a, b]))
  })
  // a few bridges so the groups connect, the way friend groups do through one or two people
  ;[[3, 9], [8, 15], [12, 20], [17, 22], [5, 14]].forEach(([a, b]) => edges.set(key(a, b), [a, b]))
  // breadth-first from you: the order word of a game would reach each friend
  const adj = nodes.map(() => [] as number[])
  for (const [a, b] of edges.values()) { adj[a].push(b); adj[b].push(a) }
  const depth = nodes.map(() => -1)
  const parent = nodes.map(() => -1)
  depth[0] = 0
  const queue = [0]
  while (queue.length) {
    const a = queue.shift()!
    for (const b of adj[a].sort((p, q) => p - q)) if (depth[b] < 0) { depth[b] = depth[a] + 1; parent[b] = a; queue.push(b) }
  }
  return { nodes, edges: [...edges.values()], depth, parent }
})()

/** Word spreading through a friend network: the drawing assembles once, then a ripple of "have you
 *  played this?" travels out from you along the friendships, friend by friend. The loop pauses when the
 *  masthead is off screen or the tab is hidden. */
export function HeroGraph() {
  const ref = useRef<SVGSVGElement>(null)
  useEffect(() => {
    const el = ref.current!
    let onScreen = true
    const apply = () => el.classList.toggle('paused', !onScreen || document.hidden)
    const io = new IntersectionObserver(([e]) => { onScreen = e.isIntersecting; apply() })
    io.observe(el)
    document.addEventListener('visibilitychange', apply)
    return () => { io.disconnect(); document.removeEventListener('visibilitychange', apply) }
  }, [])
  const { nodes, edges, depth, parent } = graph
  return (
    <svg ref={ref} className="hero-graph" viewBox={`0 0 ${VW} ${VH}`} preserveAspectRatio="xMaxYMid meet" aria-hidden="true" focusable="false">
      <g className="hg-edges">
        {edges.map(([a, b], i) => (
          <line key={i} x1={nodes[a].x} y1={nodes[a].y} x2={nodes[b].x} y2={nodes[b].y} pathLength={1}
            style={{ '--d': `${300 + Math.min(depth[a], depth[b]) * 90 + (i % 5) * 20}ms` } as CSSProperties} />
        ))}
      </g>
      <g className="hg-word">
        {nodes.map((n, b) => {
          const a = parent[b]
          if (a < 0) return null
          const p = nodes[a]
          return <circle key={b} r={3.5} style={{ offsetPath: `path("M ${p.x} ${p.y} L ${n.x} ${n.y}")`, '--h': depth[a] } as CSSProperties} />
        })}
      </g>
      <g className="hg-nodes">
        {nodes.map((n, i) => (
          <circle key={i} cx={n.x} cy={n.y} r={i === 0 ? 9 : 5.5} className={i === 0 ? 'you' : undefined}
            style={{ '--d': `${200 + depth[i] * 90 + (i % 4) * 25}ms`, '--h': depth[i] } as CSSProperties} />
        ))}
      </g>
      <text className="hg-you" x={nodes[0].x} y={nodes[0].y + 26} textAnchor="middle">you</text>
    </svg>
  )
}
