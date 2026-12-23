# Hearsay

Hearsay suggests Steam games from how a person's friends play them. You paste a Steam profile link. It reads your friends' libraries and which of those friends know each other, then ranks games you haven't played. Each suggestion names the friends behind it and how long they've played.

**Try it:** [hearsay-steam.vercel.app](https://hearsay-steam.vercel.app). Your profile and game details must be public on Steam. Lookups aren't stored or logged.

It is a small social and information networks project: a Python recommender, a FastAPI API and a Vite + React site. Every number below comes from the files in [`results/`](results/).

Full reports: [methodology](docs/methodology.md), [evaluation](docs/evaluation.md) and [references](docs/references.md).

![Landing page](docs/screenshots/landing-desktop.png)

## The question

Can you suggest a good next game to someone using only their friends: which friends play what, how much and how recently, and where those friends sit in the friend network? And does knowing the shape of the network beat simply counting how many friends play a game?

## The data

**BYU Steam sample.** A sample of a public Steam crawl from 2016: O'Neill, M., Vaziripour, E., Wu, J. and Zappala, D., "Condensing Steam: Distilling the Diversity of Gamer Behavior", *ACM Internet Measurement Conference (IMC)* 2016, pp. 81–95. I drew 3,000 random players with at least 10 played games as seeds and added all their friends ([`results/byu_sample_stats.json`](results/byu_sample_stats.json)):

| | |
|---|---:|
| Players | 57,441 |
| With public game details | 46,733 |
| Friendships | 191,725 |
| Player–game pairs with playtime | 1,905,693 |
| Different games | 4,160 |
| Median friends per player | 4 |
| Median played games (public players) | 22 |

Sampling outward from seeds has a bias worth stating. The friends are in the sample because they know a seed, not at random, and their own friend lists are cut off at the sample's edge. A non-seed player therefore looks less connected than they really are. That makes recommending for them harder, so the scores below are on the conservative side.

**My own network.** My Steam account crawled two friend-steps out ([`results/own_network_stats.json`](results/own_network_stats.json)): 9 players (5 with public game details), 11 friendships and 202 different games.

Both datasets are used only as aggregates. No player IDs, names or game titles from either appear in this repository or on the site.

## Network measures

Every method sees what a visitor's lookup sees: the person, their friends, the friendships among those friends, the friends' libraries, and the person's own library minus any hidden games. On that view:

- **Degree**: how many of the others in the view a friend is directly connected to.
- **Closeness**: how few steps a friend needs to reach everyone else.
- **Betweenness**: how often a friend lies on the shortest path between two others. These are the bridges between groups.
- **Friend groups**: clusters of friends who mostly know each other, found by Louvain community detection.
- **Taste overlap**: how alike two players' playtime is over the games they share (cosine similarity of log playtime).

## Five methods

Games the person already owns are never suggested. "Played" means more than zero minutes. Each method ranks the remaining games by:

1. **Global popularity**: the games most played across the whole sample.
2. **Friend popularity**: how many of your friends play each game.
3. **Course formula**: a fixed sum of each friend's network position, over the friends who play a game. Each friend scores 1·closeness + 0.7·degree + 1·betweenness, measured on the graph of friends and games together, plus 1 if they are in the person's friend group.
4. **Playtime-weighted friends**: a friend's playtime on the game relative to their other games, times a recent-play term, times (a + taste overlap), times (b + network position).
5. **Personalized PageRank**: a random walk over friends and games, with game links weighted by playtime, that jumps back to the person with probability 0.3 at each step.

The first two are baselines. They can't explain a suggestion through particular friends, so they are never used live. No trained or AI models are involved.

## Evaluation

A player counts if they have at least 10 played games and at least 5 friends with public game details in the sample. That gives 14,032 players, split into 4,210 for tuning and 9,822 for the results. For each player, about 20% of their played games are hidden, picked with more weight on games they played longer. Each method then suggests 10 games from what is left.

- **Hit rate@10**: the share of players with at least one hidden game in their 10.
- **Recall@10**: hidden games found, divided by 10 or the number hidden, whichever is smaller, so a perfect list scores 1.
- **NDCG@10**: like recall, but a hit near the top of the list counts more than one near the bottom.
- **Games suggested**: how many different games a method suggests across all test players (a plain count, no interval).

The ranges are 95% bootstrap intervals over players. Players in the sample share friends, so they aren't fully independent, and the true uncertainty is probably somewhat wider than shown. Both popularity baselines leave the player's own hidden plays out of their counts, so a hidden game can't help find itself.

## Results

9,822 test players, mean and 95% interval ([`results/byu.json`](results/byu.json)):

| Method | Hit rate@10 | Recall@10 | NDCG@10 | Games suggested |
|---|---:|---:|---:|---:|
| Global popularity | 0.846 (0.839–0.853) | 0.316 (0.312–0.321) | 0.342 (0.337–0.346) | 61 |
| Friend popularity | 0.920 (0.914–0.925) | 0.405 (0.400–0.410) | 0.440 (0.435–0.445) | 977 |
| Course formula | 0.916 (0.911–0.922) | 0.400 (0.395–0.405) | 0.437 (0.432–0.441) | 1,129 |
| Playtime-weighted friends | 0.922 (0.916–0.927) | 0.413 (0.408–0.417) | 0.444 (0.439–0.449) | 1,105 |
| **Personalized PageRank** (live) | **0.926 (0.920–0.931)** | **0.421 (0.416–0.425)** | **0.456 (0.451–0.461)** | 1,040 |

Personalized PageRank scores highest on all three measures. On NDCG@10 and recall@10 its interval sits clear of friend popularity's; on hit rate@10 the two overlap. The course formula and playtime-weighted friends do not beat friend popularity: their intervals overlap it on every measure. Counting friends already gets most of the way; using the network's shape adds a small but real gain.

## Which method is live

The rule was fixed before any results: the explainable method with the best NDCG@10 on the tuning players goes live. The settings were searched on the tuning players only, and the test players were used once, for the table above.

| Method | NDCG@10, 4,210 tuning players |
|---|---:|
| Course formula | 0.447 |
| Playtime-weighted friends | 0.452 |
| **Personalized PageRank** (live) | **0.464** |

Only the restart probability changes PageRank; the search picked 0.3 from 0.1, 0.15, 0.3 and 0.5. The weights a and b only change playtime-weighted friends, which took a = 0.02 and b = 4. That a sits at the low edge of its range (0.02, 0.1, 0.5, 1, 2), so a still lower value might do slightly better, but only for that method.

## What each signal adds

Playtime-weighted friends rerun with one signal switched off at a time, on the test players:

| Variant | Hit rate@10 | Recall@10 | NDCG@10 | Games suggested |
|---|---:|---:|---:|---:|
| All signals | 0.922 (0.916–0.927) | 0.413 (0.408–0.417) | 0.444 (0.439–0.449) | 1,105 |
| Without recent play | 0.925 (0.919–0.930) | 0.418 (0.413–0.422) | 0.453 (0.448–0.457) | 1,032 |
| Without taste overlap | 0.918 (0.913–0.924) | 0.402 (0.398–0.407) | 0.434 (0.429–0.439) | 1,032 |
| Without network position | 0.922 (0.916–0.927) | 0.412 (0.408–0.417) | 0.444 (0.439–0.449) | 1,092 |

Without recent play the scores are slightly higher, but within the interval. Without taste overlap they are slightly lower, and that holds for recall and NDCG (the hit-rate intervals overlap). Without network position it scores the same at b = 4, where b is large next to the position term (which runs from 0 to 1); that says nothing about position at smaller b.

My own network is not scored: not one of its players meets the bar of 10 played games and 5 friends with public details, so there is nothing to tune or test. It is reported only as a size.

## Limits

- The sample is a 2016 snapshot; games, players and friend lists have all changed since.
- Private profiles are missing from the data and from every live lookup, and people who hide their games may play differently.
- Sampling outward from seeds over-represents well-connected players and cuts friend lists at the edge.
- Finding hidden games is not the same as asking people whether they liked a suggestion. A game someone already played is easier to predict than one they would enjoy next.
- A live lookup reads up to 100 of your direct friends and each friend's friend list, but no friends-of-friends libraries.

## Privacy

- The site never asks for an API key. The server reads `STEAM_API_KEY` from its environment and keeps it out of logs and error messages.
- A lookup is sent by POST, so the profile stays out of URLs. Nothing from a lookup is stored or logged.
- The raw datasets live in `data/`, which is git-ignored. Only aggregate results are committed.
- [`tools/privacy_scan.py`](tools/privacy_scan.py) loads both datasets and searches every tracked file and the built site for any of their Steam IDs, and for the API key. The datasets store IDs only, no names. It reports clean, and fails if the built site is missing.

## Screenshots

These use the demo's made-up network: invented players and invented game titles.

| Demo | Write-up | Phone |
|---|---|---|
| ![Demo](docs/screenshots/demo-desktop.png) | ![Write-up](docs/screenshots/how-desktop.png) | ![Demo on a phone](docs/screenshots/demo-phone.png) |

## Run it locally

You need Python 3.13 and Node 22.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt   # includes uvicorn; requirements.txt alone does not

cd web && npm ci && npm run build && cd ..

cp .env.example .env               # then put your Steam Web API key after STEAM_API_KEY=
uvicorn app:app --env-file .env
```

Open http://127.0.0.1:8000. The demo works without a key; looking up a real profile needs one (get it at https://steamcommunity.com/dev/apikey). If you only installed `requirements.txt`, also run `pip install uvicorn python-dotenv`.

Tests: `python -m pytest -q`. To reproduce the analysis, get the BYU dump, then:

```bash
python -m analysis.byu_extract steam.sql.gz data/byu_sample.json --seeds 3000 --seed 1
python -m analysis.evaluate data/byu_sample.json results/byu.json
python -m analysis.own_network     # needs STEAM_API_KEY and OWNER_STEAMID in .env
python tools/privacy_scan.py       # after npm run build
```

## Licence

MIT, see [LICENSE](LICENSE).
