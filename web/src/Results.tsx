import { useMemo, type CSSProperties } from 'react'
import type { Counts, FriendPlay, Node, Result, Suggestion } from './api.ts'
import Network from './Network.tsx'

export const GROUP_HUES = 5 // groups beyond the five largest share the neutral "smaller groups" colour

/** Friend-group colour index per community: largest group first, null for the rest. */
export function groupColours(nodes: Node[]): Map<number, number | null> {
  const size = new Map<number, number>()
  for (const n of nodes) size.set(n.community, (size.get(n.community) ?? 0) + 1)
  const order = [...size.keys()].sort((a, b) => size.get(b)! - size.get(a)! || a - b)
  return new Map(order.map((c, i) => [c, i < GROUP_HUES && size.get(c)! > 1 ? i : null]))
}

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`

function hours(h: number) {
  if (h < 0.1) return 'under 0.1 h'
  return `${h < 10 ? +h.toFixed(1) : Math.round(h)} h`
}

function playLine(f: FriendPlay) {
  const recent = f.recent_hours > 0 ? `, ${hours(f.recent_hours)} in the last two weeks` : ''
  return `${f.name} plays it ${hours(f.hours)}${recent}`
}

function CountsLine({ counts }: { counts: Counts }) {
  const parts = [`Based on ${plural(counts.friends_used, 'friend', 'friends')}`]
  if (counts.friends_private) parts.push(`${counts.friends_private} ${counts.friends_private === 1 ? 'keeps their' : 'keep their'} games private`)
  let text = parts.join('; ') + '.'
  if (counts.friends_not_fetched) text += ` ${counts.friends_not_fetched} more weren't read, since a lookup reads up to 100 friends.`
  return (
    <div className="counts">
      <p>{text}</p>
      {counts.target_library === 'private' && (
        <p>Your own game details are private, so a game you already own could still show up here.</p>
      )}
    </div>
  )
}

function Swatch({ colour }: { colour: number | null | undefined }) {
  if (colour === undefined) return <span className="swatch swatch-none" aria-hidden="true" />
  return <span className={`swatch g${colour ?? 'x'}`} aria-hidden="true" />
}

function Friends({ friends, colourOf }: { friends: FriendPlay[]; colourOf: (name: string) => number | null | undefined }) {
  const line = (f: FriendPlay, i: number) => (
    <li key={i}><Swatch colour={colourOf(f.name)} />{playLine(f)}</li>
  )
  const shown = friends.slice(0, 3)
  const rest = friends.slice(3)
  return (
    <>
      <ul className="plays">{shown.map(line)}</ul>
      {rest.length > 0 && (
        <details className="more">
          <summary>{plural(rest.length, 'more friend', 'more friends')}</summary>
          <ul className="plays">{rest.map(line)}</ul>
        </details>
      )}
    </>
  )
}

function Suggestions({ items, colourOf }: { items: Suggestion[]; colourOf: (name: string) => number | null | undefined }) {
  const top = Math.max(...items.map((s) => s.score), Number.MIN_VALUE)
  return (
    <ol className="suggestions">
      {items.map((s, i) => {
        const pct = Math.max(2, Math.round((s.score / top) * 100))
        return (
          <li key={s.appid} className="suggestion" style={{ '--i': i } as CSSProperties}>
            <span className="rank" aria-hidden="true">{i + 1}</span>
            <div className="suggestion-body">
              <h3>
                {s.url ? (
                  <a href={s.url} target="_blank" rel="noreferrer">
                    {s.name}<span className="sr-only"> (opens the Steam store)</span>
                  </a>
                ) : s.name}
              </h3>
              <div className="bar" aria-hidden="true"><span style={{ width: `${pct}%` }} /></div>
              <p className="sr-only">Score {pct} out of 100, relative to the top suggestion.</p>
              <Friends friends={s.friends} colourOf={colourOf} />
            </div>
          </li>
        )
      })}
    </ol>
  )
}

export default function Results({ result }: { result: Result }) {
  const { nodes } = result.network
  const colours = useMemo(() => groupColours(nodes), [nodes])
  const colourOf = useMemo(() => {
    const seen = new Map<string, number>()
    for (const n of nodes) seen.set(n.name, (seen.get(n.name) ?? 0) + 1)
    const byName = new Map(nodes.filter((n) => seen.get(n.name) === 1).map((n) => [n.name, colours.get(n.community)]))
    return (name: string) => byName.get(name) // undefined when the name is shared or unknown
  }, [nodes, colours])

  return (
    <div className="results">
      <section className="col-suggestions" aria-labelledby="sugg-title">
        <h2 id="sugg-title">Suggestions</h2>
        <CountsLine counts={result.counts} />
        {result.suggestions.length ? (
          <Suggestions items={result.suggestions} colourOf={colourOf} />
        ) : (
          <p className="empty">Every game your friends play in public is one you already own, so there is nothing new to suggest yet.</p>
        )}
      </section>
      <section className="col-network" aria-labelledby="net-title">
        <h2 id="net-title">Your friend network</h2>
        <Network network={result.network} colours={colours} />
      </section>
    </div>
  )
}

export function Pending({ text }: { text: string }) {
  return (
    <div className="pending" aria-busy="true">
      <p role="status">{text}</p>
      <div className="skeleton" aria-hidden="true">
        {[90, 74, 62, 48].map((w) => <span key={w} style={{ width: `${w}%` }} />)}
      </div>
    </div>
  )
}
