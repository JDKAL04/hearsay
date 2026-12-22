import { useEffect, useState } from 'react'
import { demo, ApiError, type DemoResult } from './api.ts'
import Results, { Pending } from './Results.tsx'

export default function Demo() {
  const [player, setPlayer] = useState<string | null>(null) // null: the server's default player
  const [attempt, setAttempt] = useState(0) // bumped by "Try again" to refetch the same player
  const [data, setData] = useState<DemoResult | null>(null)
  const [players, setPlayers] = useState<DemoResult['players']>([])
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const ctl = new AbortController()
    setLoading(true)
    setError(null)
    demo(player, ctl.signal)
      .then((d) => {
        setData(d)
        setPlayers(d.players)
      })
      .catch((e) => {
        if (ctl.signal.aborted) return
        setData(null) // never leave the previous player's results under the newly picked name
        setError(e instanceof ApiError ? e.message : 'Something went wrong. Try again.')
      })
      .finally(() => {
        if (!ctl.signal.aborted) setLoading(false)
      })
    return () => ctl.abort()
  }, [player, attempt])

  return (
    <>
      <section className="intro" aria-labelledby="demo-title">
        <h1 id="demo-title">See it work on a made‑up friend network.</h1>
        <p className="help">Every player and game here is invented. Pick a player to see what their friends would suggest to them.</p>
        {players.length > 0 && (
          <div className="picker">
            <label htmlFor="player" className="field-label">Demo player</label>
            <select id="player" value={player ?? data?.player ?? players[0].id} onChange={(e) => setPlayer(e.target.value)}>
              {players.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </div>
        )}
        {error && (
          <div className="error" role="alert">
            <p>{error}</p>
            <button type="button" className="retry" onClick={() => setAttempt((n) => n + 1)}>Try again</button>
          </div>
        )}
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
