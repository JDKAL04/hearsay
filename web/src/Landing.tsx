import { byu, dec, int, METHOD_LINES, METHOD_NAMES, pct } from './results.ts'
import { CountUp } from './motion.tsx'

const live = byu.methods[byu.live_method]
const friends = byu.methods.friend_popularity

export default function Landing() {
  return (
    <>
      <section className="hero" aria-labelledby="home-title" data-reveal>
        <h1 id="home-title">Games your friends play, ranked by how they play them.</h1>
        <p className="lede">
          Paste a Steam profile link. Hearsay reads your friends' libraries and which of them know each
          other, then suggests games you haven't played. Every suggestion names the friends behind it
          and how long they've played.
        </p>
        <div className="actions">
          <a className="button" href="#try">Try it with your profile</a>
          <a href="#demo">Or see the demo on a made‑up network</a>
        </div>
      </section>

      <section className="block" aria-labelledby="steps-title" data-reveal>
        <h2 id="steps-title">How a suggestion is made</h2>
        <ol className="steps">
          <li>
            <span className="rank" aria-hidden="true">1</span>
            <div>
              <h3>Your friends</h3>
              <p>Up to 100 of your Steam friends, their games and playtime, and which of them are friends with each other.</p>
            </div>
          </li>
          <li>
            <span className="rank" aria-hidden="true">2</span>
            <div>
              <h3>Where they sit</h3>
              <p>Who is central in your friend network and which friend groups it splits into, from degree, closeness, betweenness and community detection.</p>
            </div>
          </li>
          <li>
            <span className="rank" aria-hidden="true">3</span>
            <div>
              <h3>What they play</h3>
              <p>
                Games you don't own, ranked by {METHOD_NAMES[byu.live_method]}: {METHOD_LINES[byu.live_method]}.
              </p>
            </div>
          </li>
        </ol>
      </section>

      <section className="block" aria-labelledby="tested-title" data-reveal>
        <h2 id="tested-title">Tested before it went live</h2>
        <dl className="stats">
          <div><dt>players in the test</dt><dd><CountUp value={byu.test_size} format={(n) => int(Math.round(n))} /></dd></div>
          <div><dt>got a hidden game back in their top 10</dt><dd><CountUp value={live['hit@10'].mean} format={pct} /></dd></div>
          <div><dt>different games suggested across them</dt><dd><CountUp value={live.coverage.value} format={(n) => int(Math.round(n))} /></dd></div>
        </dl>
        <p className="prose">
          For each player in a 2016 sample of Steam, about a fifth of the games they had played were hidden,
          and the method had to find them from friends alone. Simply counting how many friends play a
          game does nearly as well on that measure ({pct(friends['hit@10'].mean)}); the live method's
          lead shows in how many hidden games it finds and how high it ranks them (recall@10{' '}
          {dec(live['recall@10'].mean)} against {dec(friends['recall@10'].mean)}, NDCG@10 {dec(live['ndcg@10'].mean)}{' '}
          against {dec(friends['ndcg@10'].mean)}).{' '}
          <a href="#how">How it was tested, and its limits</a>
        </p>
      </section>
    </>
  )
}
