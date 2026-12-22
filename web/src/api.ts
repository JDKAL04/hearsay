// Shapes from hearsay/lookup.py result_json and app.py.
export type FriendPlay = { name: string; hours: number; recent_hours: number }
export type Suggestion = { appid: number; name: string; score: number; url: string | null; friends: FriendPlay[] }
export type Node = {
  id: string; name: string; public: boolean
  degree: number; closeness: number; betweenness: number; community: number
}
export type Counts = {
  friends_total: number; friends_not_fetched: number; friends_used: number; friends_private: number
  target_library?: 'private'
}
export type Result = {
  suggestions: Suggestion[]
  network: { nodes: Node[]; edges: [string, string][] }
  counts: Counts
  method: string
}
export type DemoResult = Result & { player: string; players: { id: string; name: string }[] }

// Used when the server's own sentence is missing (a proxy error page, a timeout).
const FALLBACK: Record<number, string> = {
  400: "Paste a Steam profile link, a custom URL name or a 17-digit SteamID.",
  404: "No Steam profile matches that.",
  422: "That profile doesn't share enough to work from.",
  429: "That's a lot of lookups. Try again in a few minutes.",
  503: "Steam isn't answering right now. Try again in a moment.",
  504: "The lookup took too long. Try again in a moment.",
}

export class ApiError extends Error {}

async function call<T>(url: string, init: RequestInit): Promise<T> {
  let resp: Response
  try {
    resp = await fetch(url, init)
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw e
    throw new ApiError("Couldn't reach Hearsay. Check your connection and try again.")
  }
  const body = await resp.json().catch(() => null)
  if (!resp.ok) {
    const said = body && typeof body.error === 'string' ? body.error : null
    throw new ApiError(said ?? FALLBACK[resp.status] ?? 'Something went wrong on our side. Try again in a moment.')
  }
  if (!body) throw new ApiError('Something went wrong on our side. Try again in a moment.')
  return body as T
}

// POST so the profile never lands in a URL or a request log.
export const recommend = (profile: string, signal: AbortSignal) =>
  call<Result>('/api/recommend', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ profile }),
    signal,
  })

export const demo = (player: string | null, signal: AbortSignal) =>
  call<DemoResult>(player ? `/api/demo?player=${encodeURIComponent(player)}` : '/api/demo', { signal })
