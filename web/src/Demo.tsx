import { useEffect, useState } from 'react'
import { demo, ApiError, type DemoResult } from './api.ts'
import Results, { Pending } from './Results.tsx'

export default function Demo() {
  const [player, setPlayer] = useState<string | null>(null) // null: the server's default player
  const [data, setData] = useState<DemoResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const ctl = new AbortController()
    setLoading(true)
    setError(null)
    demo(player, ctl.signal)
      .then((d) => setData(d))
      .catch((e) => {
        if (!ctl.signal.aborted) setError(e instanceof ApiError ? e.message : 'Something went wrong. Try again.')
      })
      .finally(() => {
        if (!ctl.signal.aborted) setLoading(false)
      })
    return () => ctl.abort()
  }, [player])

  return (
    <>
      <section className="intro" aria-labelledby="demo-title">
        <h1 id="demo-title">See it work on a made‑up friend network.</h1>
        <p className="help">Every player and game here is invented. Pick a player to see what their friends would suggest to them.</p>
        {data && (
          <div className="picker">
            <label htmlFor="player" className="field-label">Demo player</label>
            <select id="player" value={player ?? data.player} onChange={(e) => setPlayer(e.target.value)}>
              {data.players.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </div>
        )}
        {error && <p className="error" role="alert">{error}</p>}
      </section>
      {loading && !data && <Pending text="Loading the demo network." />}
      {data && (
        <div aria-busy={loading}>
          <Results key={data.player} result={data} />
        </div>
      )}
    </>
  )
}
