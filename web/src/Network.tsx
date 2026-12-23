import { useEffect, useMemo, useState } from 'react'
import type { Node, Result } from './api.ts'
import { reducedMotion } from './motion.tsx'
import { ZoomFrame } from './Zoom.tsx'

type Measure = 'degree' | 'closeness' | 'betweenness'
const MEASURES: { key: Measure; label: string; says: string }[] = [
  { key: 'degree', label: 'Degree', says: 'How many of your other friends this friend knows.' },
  { key: 'closeness', label: 'Closeness', says: 'How few steps it takes this friend to reach everyone else in your network.' },
  { key: 'betweenness', label: 'Betweenness', says: 'How often this friend is the link on the shortest path between two others, joining groups that would otherwise be apart.' },
]

const W = 600
const H = 480
const PAD = 24

/** Deterministic force layout, run once: same data, same picture. The drawing then eases from the
 *  starting spokes to this result, so friend groups visibly pull together.
 *  Friends who know none of the others sit in a row along the bottom instead of drifting off. */
function layout(nodes: Node[], edges: [string, string][]) {
  const linked = new Set(edges.flat())
  const inner = nodes.filter((d) => linked.has(d.id))
  const alone = nodes.filter((d) => !linked.has(d.id))
  const n = inner.length
  const idx = new Map(inner.map((d, i) => [d.id, i]))
  const comms = [...new Set(inner.map((d) => d.community))]
  const x = new Float64Array(n)
  const y = new Float64Array(n)
  inner.forEach((d, i) => {
    // start each friend group on its own spoke so groups separate cleanly
    const a = (comms.indexOf(d.community) / comms.length) * 2 * Math.PI
    const j = ((i * 2654435761) % 1000) / 1000
    x[i] = Math.cos(a) * 120 + Math.cos(j * 6.283) * 30
    y[i] = Math.sin(a) * 120 + Math.sin(j * 6.283) * 30
  })
  const x0 = Float64Array.from(x)
  const y0 = Float64Array.from(y)
  const links = edges.map(([a, b]) => [idx.get(a)!, idx.get(b)!]).filter(([a, b]) => a !== undefined && b !== undefined)
  const k = Math.sqrt((W * H) / Math.max(n, 1)) * 0.55
  let t = 40
  for (let it = 0; it < 300; it++) {
    const dx = new Float64Array(n)
    const dy = new Float64Array(n)
    for (let i = 0; i < n; i++)
      for (let j = i + 1; j < n; j++) {
        let ex = x[i] - x[j]
        let ey = y[i] - y[j]
        const d2 = Math.max(ex * ex + ey * ey, 0.01)
        const f = (k * k) / d2
        ex *= f; ey *= f
        dx[i] += ex; dy[i] += ey; dx[j] -= ex; dy[j] -= ey
      }
    for (const [a, b] of links) {
      const ex = x[a] - x[b]
      const ey = y[a] - y[b]
      const d = Math.sqrt(ex * ex + ey * ey) || 0.01
      const f = d / k
      dx[a] -= ex * f; dy[a] -= ey * f; dx[b] += ex * f; dy[b] += ey * f
    }
    for (let i = 0; i < n; i++) {
      dx[i] -= x[i] * 0.15 // gravity holds separate clusters near each other
      dy[i] -= y[i] * 0.15
      const m = Math.sqrt(dx[i] * dx[i] + dy[i] * dy[i]) || 1
      x[i] += (dx[i] / m) * Math.min(m, t)
      y[i] += (dy[i] / m) * Math.min(m, t)
    }
    t = Math.max(t * 0.985, 0.5)
  }
  const rowH = alone.length ? 48 : 0
  const [minX, maxX, minY, maxY] = n ? [Math.min(...x), Math.max(...x), Math.min(...y), Math.max(...y)] : [0, 0, 0, 0]
  const s = Math.min((W - 2 * PAD) / (maxX - minX || 1), (H - rowH - 2 * PAD) / (maxY - minY || 1))
  const ox = (W - (maxX - minX) * s) / 2
  const oy = (H - rowH - (maxY - minY) * s) / 2
  const at = new Map<string, { x: number; y: number }>()
  const from = new Map<string, { x: number; y: number }>()
  inner.forEach((d, i) => {
    at.set(d.id, { x: ox + (x[i] - minX) * s, y: oy + (y[i] - minY) * s })
    from.set(d.id, { x: W / 2 + x0[i] * 0.6, y: (H - rowH) / 2 + y0[i] * 0.6 })
  })
  const gap = Math.min(32, (W - 2 * PAD) / Math.max(alone.length, 1))
  alone.forEach((d, i) => {
    const p = { x: W / 2 + (i - (alone.length - 1) / 2) * gap, y: H - PAD }
    at.set(d.id, p)
    from.set(d.id, { x: W / 2, y: H - PAD })
  })
  return { end: nodes.map((d) => at.get(d.id)!), start: nodes.map((d) => from.get(d.id)!) }
}

const colourClass = (c: number | null | undefined) => `g${c ?? 'x'}`

/** Eases 0 → 1 once per new network, so the drawing settles into place instead of appearing whole. */
function useSettle(key: unknown) {
  const [t, setT] = useState(reducedMotion() ? 1 : 0)
  useEffect(() => {
    if (reducedMotion()) { setT(1); return }
    setT(0)
    const begin = performance.now()
    let raf = 0
    const tick = (now: number) => {
      const u = Math.min(1, (now - begin) / 1400)
      setT(1 - Math.pow(2, -10 * u))
      if (u < 1) raf = requestAnimationFrame(tick)
      else setT(1)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [key])
  return t
}

export default function Network({ network, colours }: { network: Result['network']; colours: Map<number, number | null> }) {
  const { nodes, edges } = network
  const [measure, setMeasure] = useState<Measure>('degree')
  const [hover, setHover] = useState<string | null>(null)
  const [picked, setPicked] = useState<string | null>(null)
  const lay = useMemo(() => layout(nodes, edges), [nodes, edges])
  const t = useSettle(lay)
  const pos = useMemo(
    () => lay.end.map((e, i) => ({ x: lay.start[i].x + (e.x - lay.start[i].x) * t, y: lay.start[i].y + (e.y - lay.start[i].y) * t })),
    [lay, t],
  )
  const at = useMemo(() => new Map(nodes.map((d, i) => [d.id, pos[i]])), [nodes, pos])
  const links = useMemo(() => {
    const nb = new Map<string, Set<string>>(nodes.map((d) => [d.id, new Set()]))
    for (const [a, b] of edges) { nb.get(a)?.add(b); nb.get(b)?.add(a) }
    return nb
  }, [nodes, edges])
  const neighbours = useMemo(() => {
    const name = new Map(nodes.map((d) => [d.id, d.name]))
    const out = new Map<string, string[]>()
    for (const [id, set] of links) out.set(id, [...set].map((o) => name.get(o)!).filter(Boolean).sort((x, y) => x.localeCompare(y)))
    return out
  }, [nodes, links])

  if (!nodes.length) return <p className="empty">No friends to draw.</p>

  const max = Math.max(...nodes.map((d) => d[measure]), Number.MIN_VALUE)
  const radius = (d: Node) => 4 + 10 * Math.sqrt(d[measure] / max) // fixed ramp: area tracks the measure
  const ranked = nodes.map((d, i) => ({ d, i })).sort((a, b) => b.d[measure] - a.d[measure] || a.d.name.localeCompare(b.d.name))
  const final = lay.end
  // label the five most central friends, skipping any label that would sit on one already placed
  const labelled: number[] = []
  for (const { i } of ranked) {
    if (labelled.length === 5) break
    if (labelled.every((j) => Math.abs(final[i].x - final[j].x) > 90 || Math.abs(final[i].y - final[j].y) > 28)) labelled.push(i)
  }
  const alone = nodes.filter((d) => d.degree === 0).length
  const knows = (d: Node) => Math.round(d.degree * (nodes.length - 1))

  const groups = [...colours.entries()].filter(([, c]) => c !== null).sort((a, b) => a[1]! - b[1]!)
  const sizeOf = (c: number) => nodes.filter((d) => d.community === c).length
  const smaller = nodes.filter((d) => colours.get(d.community) === null).length
  const privateCount = nodes.filter((d) => !d.public).length

  const focus = hover ?? picked
  const near = focus ? links.get(focus) ?? new Set<string>() : null
  const lit = (id: string) => !near || id === focus || near.has(id)
  const pickedNode = picked ? nodes.find((d) => d.id === picked) : undefined

  const legend = (
    <ul className="legend" aria-label="Friend groups">
      {groups.map(([c, col]) => (
        <li key={c}><span className={`swatch ${colourClass(col)}`} aria-hidden="true" />Group {col! + 1} · {sizeOf(c)}</li>
      ))}
      {smaller > 0 && <li><span className="swatch gx" aria-hidden="true" />Smaller groups · {smaller}</li>}
      {privateCount > 0 && <li><span className="swatch private" aria-hidden="true" />Games private · {privateCount}</li>}
    </ul>
  )

  return (
    <div className="network">
      <fieldset className="measure">
        <legend>Size friends by</legend>
        {MEASURES.map((m) => (
          <label key={m.key}>
            <input type="radio" name="measure" value={m.key} checked={measure === m.key} onChange={() => setMeasure(m.key)} />
            {m.label}
          </label>
        ))}
      </fieldset>

      <ZoomFrame label="Friend network drawing" footer={legend} className="net-frame">
        {(view, live) => {
          const showAll = view.k >= 2.2
          const fs = 13 / view.k
          const r = (d: Node) => radius(d) / Math.sqrt(view.k)
          return (
            <>
              <svg
                viewBox={`0 0 ${W} ${H}`}
                role="img"
                aria-label={`Drawing of ${plural(nodes.length, 'friend')} and who knows whom, in ${plural(groups.length, 'friend group')}. The same data is in the table below.`}
                className={near ? 'is-focused' : undefined}
                onClick={(e) => { if (e.target === e.currentTarget) setPicked(null) }}
              >
                <g className={`view${live ? ' live' : ''}`} style={{ transform: `translate(${view.tx * W}px, ${view.ty * H}px) scale(${view.k})` }}>
                  <g className="edges">
                    {edges.map(([a, b]) => {
                      const p = at.get(a)
                      const q = at.get(b)
                      const on = focus !== null && (a === focus || b === focus)
                      return p && q ? <line key={`${a}-${b}`} x1={p.x} y1={p.y} x2={q.x} y2={q.y} className={on ? 'on' : near ? 'off' : undefined} /> : null
                    })}
                  </g>
                  <g className="nodes">
                    {nodes.map((d, i) => (
                      <circle key={d.id} cx={pos[i].x} cy={pos[i].y} r={r(d)}
                        className={`${colourClass(colours.get(d.community))}${d.public ? '' : ' private'}${lit(d.id) ? '' : ' off'}${d.id === picked ? ' picked' : ''}`}
                        onPointerEnter={() => setHover(d.id)}
                        onPointerLeave={() => setHover((h) => (h === d.id ? null : h))}
                        onClick={() => setPicked((p) => (p === d.id ? null : d.id))}>
                        <title>{d.name}</title>
                      </circle>
                    ))}
                  </g>
                  <g className="labels" aria-hidden="true" style={{ fontSize: fs }}>
                    {nodes.map((d, i) => {
                      const named = focus ? lit(d.id) : showAll || labelled.includes(i)
                      if (!named) return null
                      return (
                        <text key={d.id} x={pos[i].x} y={pos[i].y - r(d) - 5 / view.k} textAnchor="middle"
                          className={d.id === focus ? 'main' : undefined} style={{ strokeWidth: 4 / view.k }}>{d.name}</text>
                      )
                    })}
                    {alone > 0 && <text className="note" x={W / 2} y={H - 4} textAnchor="middle" style={{ strokeWidth: 4 / view.k }}>Know none of your other friends</text>}
                  </g>
                </g>
              </svg>
              {pickedNode && (
                <div className="node-card" role="status">
                  <p className="node-name"><span className={`swatch ${colourClass(colours.get(pickedNode.community))}`} aria-hidden="true" />{pickedNode.name}</p>
                  <dl>
                    <div><dt>Knows</dt><dd>{knows(pickedNode)} of your friends</dd></div>
                    <div><dt>Closeness</dt><dd>{pickedNode.closeness.toFixed(2)}</dd></div>
                    <div><dt>Betweenness</dt><dd>{pickedNode.betweenness.toFixed(2)}</dd></div>
                  </dl>
                  <button type="button" className="text-button" onClick={() => setPicked(null)}>Close</button>
                </div>
              )}
            </>
          )
        }}
      </ZoomFrame>

      <dl className="measures">
        <div><dt>Friend groups</dt><dd>Friends who know each other more than they know the rest, found by community detection (Louvain).</dd></div>
        {MEASURES.map((m) => (
          <div key={m.key}><dt>{m.label}</dt><dd>{m.says}</dd></div>
        ))}
      </dl>

      <details className="table-wrap">
        <summary>The same network as a table</summary>
        <table>
          <caption className="sr-only">Your friends, ranked by {measure}</caption>
          <thead>
            <tr>
              <th scope="col">Friend</th>
              <th scope="col">Group</th>
              <th scope="col" className="num">Knows</th>
              <th scope="col">Who they know</th>
              <th scope="col" className="num">Closeness</th>
              <th scope="col" className="num">Betweenness</th>
            </tr>
          </thead>
          <tbody>
            {ranked.map(({ d }) => {
              const col = colours.get(d.community)
              return (
                <tr key={d.id}>
                  <th scope="row">{d.name}{d.public ? '' : ' (games private)'}</th>
                  <td><span className={`swatch ${colourClass(col)}`} aria-hidden="true" />{col === null || col === undefined ? 'Smaller group' : `Group ${col + 1}`}</td>
                  <td className="num">{knows(d)}</td>
                  <td className="who"><KnownList names={neighbours.get(d.id) ?? []} /></td>
                  <td className="num">{d.closeness.toFixed(2)}</td>
                  <td className="num">{d.betweenness.toFixed(2)}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </details>
    </div>
  )
}

function KnownList({ names }: { names: string[] }) {
  if (!names.length) return <>No one else here</>
  if (names.length <= 4) return <>{names.join(', ')}</>
  return (
    <details>
      <summary>{names.slice(0, 3).join(', ')} and {names.length - 3} more</summary>
      {names.slice(3).join(', ')}
    </details>
  )
}

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`
