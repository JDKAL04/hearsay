import { useMemo, useState } from 'react'
import type { Node, Result } from './api.ts'

type Measure = 'degree' | 'closeness' | 'betweenness'
const MEASURES: { key: Measure; label: string; says: string }[] = [
  { key: 'degree', label: 'Degree', says: 'How many of your other friends this friend knows.' },
  { key: 'closeness', label: 'Closeness', says: 'How few steps it takes this friend to reach everyone else in your network.' },
  { key: 'betweenness', label: 'Betweenness', says: 'How often this friend is the link on the shortest path between two others, joining groups that would otherwise be apart.' },
]

const W = 600
const H = 480
const PAD = 24

/** Deterministic force layout, run once: same data, same picture, no animation.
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
  inner.forEach((d, i) => at.set(d.id, { x: ox + (x[i] - minX) * s, y: oy + (y[i] - minY) * s }))
  const gap = Math.min(32, (W - 2 * PAD) / Math.max(alone.length, 1))
  alone.forEach((d, i) => at.set(d.id, { x: W / 2 + (i - (alone.length - 1) / 2) * gap, y: H - PAD }))
  return nodes.map((d) => at.get(d.id)!)
}

const colourClass = (c: number | null | undefined) => `g${c ?? 'x'}`

export default function Network({ network, colours }: { network: Result['network']; colours: Map<number, number | null> }) {
  const { nodes, edges } = network
  const [measure, setMeasure] = useState<Measure>('degree')
  const pos = useMemo(() => layout(nodes, edges), [nodes, edges])
  const at = useMemo(() => new Map(nodes.map((d, i) => [d.id, pos[i]])), [nodes, pos])
  const neighbours = useMemo(() => {
    const name = new Map(nodes.map((d) => [d.id, d.name]))
    const nb = new Map<string, string[]>(nodes.map((d) => [d.id, []]))
    for (const [a, b] of edges) {
      if (name.has(a) && name.has(b)) { nb.get(a)!.push(name.get(b)!); nb.get(b)!.push(name.get(a)!) }
    }
    for (const list of nb.values()) list.sort((x, y) => x.localeCompare(y))
    return nb
  }, [nodes, edges])

  if (!nodes.length) return <p className="empty">No friends to draw.</p>

  const max = Math.max(...nodes.map((d) => d[measure]), Number.MIN_VALUE)
  const radius = (d: Node) => 4 + 10 * Math.sqrt(d[measure] / max) // fixed ramp: area tracks the measure
  const ranked = nodes.map((d, i) => ({ d, i })).sort((a, b) => b.d[measure] - a.d[measure] || a.d.name.localeCompare(b.d.name))
  // label the five most central friends, skipping any label that would sit on one already placed
  const labelled: number[] = []
  for (const { i } of ranked) {
    if (labelled.length === 5) break
    if (labelled.every((j) => Math.abs(pos[i].x - pos[j].x) > 90 || Math.abs(pos[i].y - pos[j].y) > 28)) labelled.push(i)
  }
  const alone = nodes.filter((d) => d.degree === 0).length
  const knows = (d: Node) => Math.round(d.degree * (nodes.length - 1))

  const groups = [...colours.entries()].filter(([, c]) => c !== null).sort((a, b) => a[1]! - b[1]!)
  const sizeOf = (c: number) => nodes.filter((d) => d.community === c).length
  const smaller = nodes.filter((d) => colours.get(d.community) === null).length
  const privateCount = nodes.filter((d) => !d.public).length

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

      <svg
        viewBox={`0 0 ${W} ${H}`}
        role="img"
        aria-label={`Drawing of ${plural(nodes.length, 'friend')} and who knows whom, in ${plural(groups.length, 'friend group')}. The same data is in the table below.`}
      >
        <g className="edges">
          {edges.map(([a, b]) => {
            const p = at.get(a)
            const q = at.get(b)
            return p && q ? <line key={`${a}-${b}`} x1={p.x} y1={p.y} x2={q.x} y2={q.y} /> : null
          })}
        </g>
        <g className="nodes">
          {nodes.map((d, i) => (
            <circle key={d.id} cx={pos[i].x} cy={pos[i].y} r={radius(d)}
              className={`${colourClass(colours.get(d.community))}${d.public ? '' : ' private'}`}>
              <title>{d.name}</title>
            </circle>
          ))}
        </g>
        <g className="labels" aria-hidden="true">
          {labelled.map((i) => (
            <text key={nodes[i].id} x={pos[i].x} y={pos[i].y - radius(nodes[i]) - 5} textAnchor="middle">{nodes[i].name}</text>
          ))}
          {alone > 0 && <text className="note" x={W / 2} y={H - 4} textAnchor="middle">Know none of your other friends</text>}
        </g>
      </svg>

      <ul className="legend" aria-label="Friend groups">
        {groups.map(([c, col]) => (
          <li key={c}><span className={`swatch ${colourClass(col)}`} aria-hidden="true" />Group {col! + 1} · {sizeOf(c)}</li>
        ))}
        {smaller > 0 && <li><span className="swatch gx" aria-hidden="true" />Smaller groups · {smaller}</li>}
        {privateCount > 0 && <li><span className="swatch private" aria-hidden="true" />Games private · {privateCount}</li>}
      </ul>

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
