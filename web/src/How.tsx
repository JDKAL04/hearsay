import type { CSSProperties } from 'react'
import { ZoomFrame } from './Zoom.tsx'
import { byu, dec, int, METHODS, METHOD_LINES, METHOD_NAMES, own, ownNetwork, sample, type Interval, type Method, type Metric, type Scores } from './results.ts'

const M = byu.methods
const live = byu.live_method
const EXPLAINABLE: Method[] = ['course_formula', 'playtime_weighted', 'personalized_pagerank']
const METRIC_NAMES: Record<Metric, string> = { 'hit@10': 'Hit rate@10', 'recall@10': 'Recall@10', 'ndcg@10': 'NDCG@10' }
const span = (i: Interval) => `${dec(i.mean)} (${dec(i.low)}–${dec(i.high)})`

type Row = { key: string; label: string; scores: Scores; live?: boolean }

const methodRows: Row[] = METHODS.map((m) => ({ key: m, label: METHOD_NAMES[m], scores: M[m], live: m === live }))
const ablationRows: Row[] = [
  { key: 'full', label: 'All signals', scores: M.playtime_weighted },
  { key: 'no_recency', label: 'Without recent play', scores: byu.ablations.no_recency },
  { key: 'no_overlap', label: 'Without taste overlap', scores: byu.ablations.no_overlap },
  { key: 'no_position', label: 'Without network position', scores: byu.ablations.no_position },
]

/** Tick step giving four to six ticks over the span. */
function ticks(lo: number, hi: number) {
  const step = [0.0002, 0.0005, 0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1].find((s) => (hi - lo) / s <= 6) ?? 0.2
  const values = []
  for (let t = Math.ceil(lo / step) * step; t <= hi + 1e-9; t += step) values.push(+t.toFixed(4))
  return { values, digits: step < 0.001 ? 4 : step < 0.01 ? 3 : 2 }
}

/** Dot-and-interval plot: one row per method, a dot at the mean and a line across the 95% interval.
 *  Zooms along the score axis; the ticks are recomputed for whatever range is on screen. */
function DotPlot({ rows, metric, caption }: { rows: Row[]; metric: Metric; caption: string }) {
  const lows = rows.map((r) => r.scores[metric].low)
  const highs = rows.map((r) => r.scores[metric].high)
  const pad = (Math.max(...highs) - Math.min(...lows)) * 0.08
  const base = ticks(Math.min(...lows) - pad, Math.max(...highs) + pad).values
  const [lo0, hi0] = [Math.min(...base, Math.min(...lows) - pad), Math.max(...base, Math.max(...highs) + pad)] // also fine when there are no ticks
  return (
    <figure className="dotplot" data-reveal>
      <figcaption>{caption}</figcaption>
      <ZoomFrame label={`${caption} Chart`} xOnly className="dp-frame">
        {(view, live) => {
          const lo = lo0 + (hi0 - lo0) * (-view.tx / view.k)
          const hi = lo0 + (hi0 - lo0) * ((1 - view.tx) / view.k)
          const { values: t, digits } = ticks(lo, hi)
          const x = (v: number) => `${((v - lo) / (hi - lo)) * 100}%`
          return (
            <div role="img" className={live ? 'live-drag' : undefined} aria-label={`${caption} Dot plot with 95% intervals; the same numbers are in the table below.`}>
              {rows.map((r, i) => {
                const s = r.scores[metric]
                return (
                  <div key={r.key} className={`dp-row${r.live ? ' live' : ''}`} style={{ '--i': i } as CSSProperties}>
                    <span className="dp-label">{r.label}{r.live && <span className="tag">live</span>}</span>
                    <span className="dp-track">
                      {t.map((v) => <span key={v} className="dp-grid" style={{ left: x(v) }} />)}
                      <span className="dp-ci" style={{ left: x(s.low), width: `calc(${x(s.high)} - ${x(s.low)})` }} />
                      <span className="dp-dot" style={{ left: x(s.mean) }} />
                    </span>
                    <span className="dp-val">{dec(s.mean)}</span>
                  </div>
                )
              })}
              <div className="dp-row dp-axis" aria-hidden="true">
                <span />
                <span className="dp-track">
                  {t.map((v) => <span key={v} className="dp-tick" style={{ left: x(v) }}>{v.toFixed(digits)}</span>)}
                </span>
                <span />
              </div>
            </div>
          )
        }}
      </ZoomFrame>
    </figure>
  )
}

function ScoreTable({ rows, caption, first }: { rows: Row[]; caption: string; first: string }) {
  return (
    <div className="table-wrap">
      <table>
        <caption>{caption}</caption>
        <thead>
          <tr>
            <th scope="col">{first}</th>
            {(Object.keys(METRIC_NAMES) as Metric[]).map((m) => <th key={m} scope="col" className="num">{METRIC_NAMES[m]}</th>)}
            <th scope="col" className="num">Games suggested</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.key} className={r.live ? 'live' : undefined}>
              <th scope="row">{r.label}{r.live && <span className="tag">live</span>}</th>
              {(Object.keys(METRIC_NAMES) as Metric[]).map((m) => <td key={m} className="num">{span(r.scores[m])}</td>)}
              <td className="num">{int(r.scores.coverage.value)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

const SECTIONS = [
  ['how-question', 'The question'],
  ['how-data', 'The data'],
  ['how-network', 'Network measures'],
  ['how-methods', 'Five methods'],
  ['how-test', 'The test'],
  ['how-results', 'Results'],
  ['how-live', 'Which method is live'],
  ['how-ablations', 'What each signal adds'],
  ['how-own', 'My own network'],
  ['how-limits', 'Limits'],
] as const

export default function How() {
  const val = byu['validation_ndcg@10']
  return (
    <article className="writeup">
      <header className="intro">
        <h1>How Hearsay works, and how well.</h1>
        <p className="lede">
          The method, the test and the results, with every number read from the evaluation's output files.
        </p>
      </header>

      <nav className="toc" aria-label="On this page" data-reveal>
        <ol>
          {SECTIONS.map(([id, label]) => <li key={id}><a href={`#${id}`}>{label}</a></li>)}
        </ol>
      </nav>

      <section data-reveal id="how-question" aria-labelledby="how-question-h">
        <h2 id="how-question-h">The question</h2>
        <p>
          Can you suggest a good next game to someone from nothing but their friends: which friends play
          what, how much and how recently, and where those friends sit in the friend network? And does
          knowing the network shape do better than simply counting how many friends play a game?
        </p>
      </section>

      <section data-reveal id="how-data" aria-labelledby="how-data-h">
        <h2 id="how-data-h">The data</h2>
        <p>
          The main dataset is a sample of a public Steam crawl from 2016 (O'Neill et al., “Condensing
          Steam: Distilling the Diversity of Gamer Behavior”, ACM Internet Measurement Conference 2016).
          I drew {int(sample.seed_users)} random players with at least {byu.min_played} played games as
          seeds and added all their friends:
        </p>
        <dl className="facts">
          <div><dt>Players</dt><dd>{int(sample.players)}</dd></div>
          <div><dt>With public game details</dt><dd>{int(sample.public_players)}</dd></div>
          <div><dt>Friendships</dt><dd>{int(sample.friendship_edges)}</dd></div>
          <div><dt>Player–game pairs with playtime</dt><dd>{int(sample.played_plays)}</dd></div>
          <div><dt>Different games</dt><dd>{int(sample.distinct_games)}</dd></div>
          <div><dt>Median friends per player</dt><dd>{int(sample.median_friends)}</dd></div>
          <div><dt>Median played games (public players)</dt><dd>{int(sample.median_played_games_public)}</dd></div>
        </dl>
        <p>
          Sampling outward from seeds has a bias worth stating: the friends were included because they
          know a seed, not at random, and their own friend lists are cut off at the sample's edge. A
          non‑seed player therefore looks less connected than they really are, which makes recommending
          for them harder, so the scores below are on the conservative side.
        </p>
        <p>
          The second dataset is my own Steam network, crawled from my account two friend‑steps out.
          Both are used only as aggregates: no player IDs, names or game titles from either appear on
          this site or in the repository.
        </p>
      </section>

      <section data-reveal id="how-network" aria-labelledby="how-network-h">
        <h2 id="how-network-h">Network measures</h2>
        <p>
          Every method sees the same view a visitor's lookup gives: the person, their friends, the
          friendships among those friends, the friends' libraries, and the person's own library minus
          any hidden games (used for taste overlap and in PageRank's graph). On that view:
        </p>
        <dl className="measures">
          <div><dt>Degree</dt><dd>How many of the others in the view a friend is directly connected to.</dd></div>
          <div><dt>Closeness</dt><dd>How few steps a friend needs to reach everyone else.</dd></div>
          <div><dt>Betweenness</dt><dd>How often a friend lies on the shortest path between two others: the bridges between groups.</dd></div>
          <div><dt>Friend groups</dt><dd>Clusters of friends who mostly know each other, found by Louvain community detection.</dd></div>
          <div><dt>Taste overlap</dt><dd>How alike two players' playtime is over the games they share (cosine similarity of log playtime).</dd></div>
        </dl>
      </section>

      <section data-reveal id="how-methods" aria-labelledby="how-methods-h">
        <h2 id="how-methods-h">Five methods</h2>
        <p>Games the person already owns are never suggested. Each method ranks the rest by:</p>
        <ol className="methods">
          {METHODS.map((m) => (
            <li key={m}><strong>{METHOD_NAMES[m]}</strong>: {METHOD_LINES[m]}.</li>
          ))}
        </ol>
        <p>
          The first two are baselines: they can't explain a suggestion through particular friends, so
          they are never used live. The course formula, from the course project this grew out of, gives
          each friend, measured on the graph of friends and games together, 1·closeness + 0.7·degree + 1·betweenness + 1 if they're in the person's friend
          group. Playtime‑weighted friends multiplies a friend's relative playtime by a recent‑play term,
          by (a + taste overlap) and by (b + network position). Personalized PageRank walks over friends
          and games, game links weighted by playtime, jumping back to the person with probability{' '}
          {byu.params.restart} at each step.
        </p>
      </section>

      <section data-reveal id="how-test" aria-labelledby="how-test-h">
        <h2 id="how-test-h">The test</h2>
        <p>
          A player counts if they have at least {byu.min_played} played games and at least{' '}
          {byu.min_public_friends} friends with public game details in the sample:{' '}
          {int(byu.eligible)} players, split into {int(byu.validation_size)} for tuning and{' '}
          {int(byu.test_size)} for the results. For each, about {byu.hidden_share * 100}% of their played
          games are hidden, picked with more weight on games they played longer, and each method suggests{' '}
          {byu.k} games from what is left.
        </p>
        <ul className="defs">
          <li><strong>Hit rate@10</strong>: the share of players with at least one hidden game in their 10.</li>
          <li><strong>Recall@10</strong>: hidden games found, divided by 10 or the number hidden, whichever is smaller, so a perfect list scores 1.</li>
          <li><strong>NDCG@10</strong>: like recall, but a hit near the top of the list counts more than one near the bottom.</li>
          <li><strong>Games suggested</strong>: how many different games a method suggests across all test players (a plain count, no interval).</li>
        </ul>
        <p>
          The ranges are 95% bootstrap intervals over players. Players in the sample share friends, so
          they aren't fully independent, and the true uncertainty is probably somewhat wider than shown.
          Both popularity baselines leave the player's own hidden plays out of their counts, so a hidden
          game can't help find itself.
        </p>
      </section>

      <section data-reveal id="how-results" aria-labelledby="how-results-h">
        <h2 id="how-results-h">Results</h2>
        <p>
          Test players, {int(byu.test_size)} of them. Personalized PageRank scores highest on all three
          measures. On NDCG@10 and recall@10 its interval sits clear of friend popularity's; on hit
          rate@10 the two overlap. The course formula and playtime‑weighted friends do not beat friend
          popularity: their intervals overlap it on every measure.
        </p>
        <div className="charts">
          {(['ndcg@10', 'recall@10', 'hit@10'] as Metric[]).map((m) => (
            <DotPlot key={m} rows={methodRows} metric={m} caption={`${METRIC_NAMES[m]}, test players.`} />
          ))}
        </div>
        <ScoreTable rows={methodRows} first="Method" caption="All methods on the test players: mean and 95% interval." />
      </section>

      <section data-reveal id="how-live" aria-labelledby="how-live-h">
        <h2 id="how-live-h">Which method is live</h2>
        <p>
          The rule was fixed before any results: the explainable method with the best NDCG@10 on the
          tuning players goes live. That was {METHOD_NAMES[live]}. The tuning settings were searched on
          the tuning players only; the test players were used once, for the table above.
        </p>
        <div className="table-wrap">
          <table className="narrow">
            <caption>NDCG@10 on the {int(byu.validation_size)} tuning players.</caption>
            <thead><tr><th scope="col">Method</th><th scope="col" className="num">NDCG@10</th></tr></thead>
            <tbody>
              {EXPLAINABLE.map((m) => (
                <tr key={m} className={m === live ? 'live' : undefined}>
                  <th scope="row">{METHOD_NAMES[m]}{m === live && <span className="tag">live</span>}</th>
                  <td className="num">{dec(val[m])}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          Only the restart probability changes PageRank; the search picked {byu.params.restart} from{' '}
          {byu.grid.restart.join(', ')}. The weights a and b only change playtime‑weighted friends, which
          took a = {byu.params.a} and b = {byu.params.b}. That a sits at the low edge of its range{' '}
          ({byu.grid.a.join(', ')}), so a still lower value might do slightly better, but only for that method.
        </p>
      </section>

      <section data-reveal id="how-ablations" aria-labelledby="how-ablations-h">
        <h2 id="how-ablations-h">What each signal adds</h2>
        <p>
          Playtime‑weighted friends was rerun with one signal switched off at a time. Without recent play
          the scores are slightly higher, but within the interval ({dec(byu.ablations.no_recency['ndcg@10'].mean)} against{' '}
          {dec(M.playtime_weighted['ndcg@10'].mean)}). Without taste overlap they are slightly lower, and that holds for recall and NDCG (the hit-rate intervals overlap)
          ({dec(byu.ablations.no_overlap['ndcg@10'].mean)}). Without network position it scores the same
          at b = {byu.params.b}, where b is large next to the position term (which runs from 0 to 1);
          that says nothing about position at smaller b.
        </p>
        <DotPlot rows={ablationRows} metric="ndcg@10" caption="Playtime‑weighted friends with one signal off, NDCG@10, test players." />
        <ScoreTable rows={ablationRows} first="Variant" caption="Playtime‑weighted friends with one signal off: mean and 95% interval." />
      </section>

      <section data-reveal id="how-own" aria-labelledby="how-own-h">
        <h2 id="how-own-h">My own network</h2>
        <p>
          Crawled two friend‑steps out from my account, my network reached {int(ownNetwork.players)} players
          ({int(ownNetwork.public_players)} with public game details), {int(ownNetwork.friendship_edges)}{' '}
          friendships and {int(ownNetwork.distinct_games)} different games. Not one player in it meets
          the test's bar of {own.min_played} played games and {own.min_public_friends} friends with public
          details ({int(own.eligible)} eligible), so there is nothing to tune or score, and no table for it.
          It is reported here only as a size.
        </p>
      </section>

      <section data-reveal id="how-limits" aria-labelledby="how-limits-h">
        <h2 id="how-limits-h">Limits</h2>
        <ul className="defs">
          <li>The sample is a 2016 snapshot; games, players and friend lists have all changed since.</li>
          <li>Private profiles are missing from the data and from every live lookup, and the people who hide their games may play differently.</li>
          <li>Sampling outward from seeds over‑represents well‑connected players and cuts friend lists at the edge.</li>
          <li>Finding hidden games is not the same as asking people whether they liked a suggestion; a game someone already played is easier to predict than one they would enjoy next.</li>
        </ul>
      </section>
    </article>
  )
}
