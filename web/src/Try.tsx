import { useEffect, useRef, useState, type FormEvent } from 'react'
import { recommend, ApiError, type Result } from './api.ts'
import Results, { Pending } from './Results.tsx'

type State =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'error'; message: string }
  | { kind: 'done'; result: Result }

export default function Try() {
  const [profile, setProfile] = useState('')
  const [state, setState] = useState<State>({ kind: 'idle' })
  const inflight = useRef<AbortController | null>(null)
  const errorRef = useRef<HTMLParagraphElement>(null)

  useEffect(() => () => inflight.current?.abort(), [])
  useEffect(() => {
    if (state.kind === 'error') errorRef.current?.focus()
  }, [state])

  async function submit(e: FormEvent) {
    e.preventDefault()
    const value = profile.trim()
    if (!value) {
      setState({ kind: 'error', message: 'Paste your Steam profile link first.' })
      return
    }
    inflight.current?.abort()
    const ctl = new AbortController()
    inflight.current = ctl
    setState({ kind: 'loading' })
    try {
      setState({ kind: 'done', result: await recommend(value, ctl.signal) })
    } catch (err) {
      if (ctl.signal.aborted) return
      setState({ kind: 'error', message: err instanceof ApiError ? err.message : 'Something went wrong. Try again.' })
    }
  }

  const loading = state.kind === 'loading'
  return (
    <>
      <section className="intro" aria-labelledby="try-title">
        <h1 id="try-title">Games your friends play that you don't, yet.</h1>
        <form className="lookup" method="post" onSubmit={submit} noValidate>
          <label htmlFor="profile" className="field-label">Steam profile</label>
          <div className="lookup-row">
            <input
              id="profile"
              type="text"
              inputMode="url"
              autoComplete="off"
              spellCheck={false}
              placeholder="Your Steam profile link"
              value={profile}
              onChange={(e) => setProfile(e.target.value)}
              aria-describedby="profile-help"
              aria-invalid={state.kind === 'error' || undefined}
              maxLength={300}
            />
            <button type="submit" disabled={loading}>{loading ? 'Looking…' : 'Find games'}</button>
          </div>
          <p id="profile-help" className="help">
            Works when your friend list and your friends' game details are public. A profile link,
            custom URL name or 17-digit SteamID all work.
          </p>
        </form>
        {state.kind === 'error' && (
          <p className="error" role="alert" tabIndex={-1} ref={errorRef}>{state.message}</p>
        )}
      </section>
      {loading && <Pending text="Asking Steam about your friends. This can take up to a minute." />}
      {state.kind === 'done' && <Results result={state.result} />}
      {state.kind === 'idle' && (
        <p className="aside">No Steam account handy? <a href="#demo">See the demo</a> on a made-up friend network.</p>
      )}
    </>
  )
}
