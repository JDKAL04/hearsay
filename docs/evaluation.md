# Hearsay: evaluation

This report describes how the five ranking methods in [methodology.md](methodology.md) were compared offline, what they scored and what the scores do and do not show. Every number comes from `results/byu.json`, produced by `python -m analysis.evaluate data/byu_sample.json results/byu.json` (random seed 1, about 9 minutes on 4 worker processes). Sources are listed in [references.md](references.md) and cited as [n].

## 1. Question

Can a player's friends predict which games the player plays? And does the network's shape (who knows whom, who sits between groups, how alike two players' taste is) add anything beyond counting how many friends play a game?

## 2. Who is scored

A player is scored if they have public game details, at least 10 played games and at least 5 friends with public game details in the sample. That gives 14,032 players. The bar keeps out players whose friend lists were cut off at the sample's edge (methodology, section 2.1). Below 5 public friends there is too little to rank from, and a score for such players would mostly measure the sampling.

The 14,032 players were shuffled (seed 1) and split once:

| Split | Players | Used for |
|---|---:|---|
| Tuning | 4,210 (30%) | choosing settings and the live method |
| Test | 9,822 (70%) | the results below, run once |

## 3. Hidden-game test

For each scored player, 20% of their played games are hidden, at least one. Games are drawn without replacement, with probability proportional to log(1 + minutes played), so games the player spent more time on are more likely to be hidden. Every player gets their own reproducible draw. The hidden games are treated as unplayed: they are left out of the network view and of the player's taste overlap with friends, and they can be suggested. Each method then suggests 10 games from what is left. This follows the usual offline protocol for top-N suggestion: hide part of what people did, then check whether a ranked list finds it [10, 18].

One leak needed closing. A popularity count over the whole sample includes the player's own plays, so a hidden game would count towards its own rank. Global popularity therefore subtracts the player's own plays of their hidden games before ranking. Friend popularity counts only friends, so the player's own plays never enter it.

### Measures

With k = 10:

- **Hit rate@10**: 1 if at least one hidden game is in the 10, else 0.
- **Recall@10**: hidden games found, divided by min(10, number hidden). A perfect list scores 1 even when more than 10 games are hidden.
- **NDCG@10** [16]: each hit at rank r is worth 1 / log2(r + 1), and the total is divided by the best score possible, so a hit near the top counts more.
- **Games suggested**: the number of different games a method suggests across all test players. This is a check on variety, not on accuracy.

The first three are averaged over players. The ranges are 95% percentile bootstrap intervals [17]: players are resampled with replacement 1,000 times and the 2.5th and 97.5th percentiles of the mean are taken. Games suggested is a plain count with no interval. Resampling players would drop about a third of them and push the count down.

## 4. Tuning

Settings were searched on the tuning players only:

| Setting | Values tried | Chosen | Affects |
|---|---|---:|---|
| a (taste term) | 0.02, 0.1, 0.5, 1, 2 | 0.02 | playtime-weighted friends |
| b (position term) | 0.1, 0.5, 1, 2, 4, 8 | 4 | playtime-weighted friends |
| restart | 0.1, 0.15, 0.3, 0.5 | 0.3 | personalized PageRank |

The value chosen for a sits at the low edge of its range, so a still lower value might do slightly better. That would only change playtime-weighted friends, which is not the live method.

Best NDCG@10 on the tuning players, with the chosen settings:

| Method | NDCG@10 (4,210 tuning players) |
|---|---:|
| Course formula | 0.447 |
| Playtime-weighted friends | 0.452 |
| **Personalized PageRank** | **0.464** |

By the rule fixed before any results, personalized PageRank went live with restart = 0.3.

## 5. Results

9,822 test players, mean and 95% interval:

| Method | Hit rate@10 | Recall@10 | NDCG@10 | Games suggested |
|---|---:|---:|---:|---:|
| Global popularity | 0.846 (0.839–0.853) | 0.316 (0.312–0.321) | 0.342 (0.337–0.346) | 61 |
| Friend popularity | 0.920 (0.914–0.925) | 0.405 (0.400–0.410) | 0.440 (0.435–0.445) | 977 |
| Course formula | 0.916 (0.911–0.922) | 0.400 (0.395–0.405) | 0.437 (0.432–0.441) | 1,129 |
| Playtime-weighted friends | 0.922 (0.916–0.927) | 0.413 (0.408–0.417) | 0.444 (0.439–0.449) | 1,105 |
| **Personalized PageRank** (live) | **0.926 (0.920–0.931)** | **0.421 (0.416–0.425)** | **0.456 (0.451–0.461)** | 1,040 |

What the table shows:

- **Friends carry most of the signal.** Moving from global popularity to friend popularity raises NDCG@10 from 0.342 to 0.440. Global popularity also suggests only 61 different games in total, so almost everyone gets the same list.
- **PageRank is the only method that clearly beats counting friends.** Its NDCG@10 and recall@10 intervals sit above friend popularity's. On hit rate@10 the two intervals overlap. The gain over friend popularity is about 0.016 NDCG, about 4% relative.
- **The hand-built scores do not.** The course formula and playtime-weighted friends overlap friend popularity on every measure. Adding centrality to a friend's vote, as the course formula does, does not help here.
- **Variety stays high.** All three explainable methods suggest over 1,000 different games, more than friend popularity.

## 6. What each signal adds

Playtime-weighted friends rerun on the test players with one signal switched off at a time:

| Variant | Hit rate@10 | Recall@10 | NDCG@10 | Games suggested |
|---|---:|---:|---:|---:|
| All signals | 0.922 (0.916–0.927) | 0.413 (0.408–0.417) | 0.444 (0.439–0.449) | 1,105 |
| Without recent play | 0.925 (0.919–0.930) | 0.418 (0.413–0.422) | 0.453 (0.448–0.457) | 1,032 |
| Without taste overlap | 0.918 (0.913–0.924) | 0.402 (0.398–0.407) | 0.434 (0.429–0.439) | 1,032 |
| Without network position | 0.922 (0.916–0.927) | 0.412 (0.408–0.417) | 0.444 (0.439–0.449) | 1,092 |

- **Taste overlap helps.** Removing it lowers recall@10 and NDCG@10, with intervals that do not overlap the full method's. The hit-rate intervals overlap.
- **Recent play does not help.** Without it, all three measures are slightly higher, though inside the intervals. One likely reason is that the hidden games are drawn by total playtime, which recent play does not track. So the test may undervalue it.
- **Network position makes no difference at b = 4.** The position term runs from 0 to 1, so with b = 4 the factor (b + position) varies only from 4 to 5. This result says nothing about position at smaller b.

## 7. Owner's network

The owner's crawl is not scored. None of its 9 players meets the bar of 10 played games and 5 friends with public details, so there is no one to tune or test on. It appears only as counts in `results/own_network_stats.json`.

## 8. Limits

- **Players are not independent.** Scored players share friends, and some are each other's friends. The bootstrap treats them as independent, so the true intervals are probably somewhat wider than shown. The PageRank-over-friend-popularity gap on NDCG@10 is larger than both half-widths together, but by a small margin.
- **Finding a hidden game is not the same as a good suggestion.** The test checks whether a method finds games a player already played. It cannot tell whether they would enjoy a game they have not found yet, which is what a visitor wants. A user study would be needed for that.
- **2016 snapshot.** Games, players and friend lists have changed since the crawl.
- **Private profiles are missing**, both from the data and from live lookups. People who hide their games may play differently from those who don't.
- **Offline and live views differ.** Offline, a player's 100 friends with the most playtime are used and betweenness is exact. Live, the first 100 friends in Steam's list are used and betweenness is sampled. For a player with 100 friends or fewer the friends are the same either way, and the live method, PageRank, does not use betweenness.
- **One sample, one seed.** The sample, the split and the hidden games each come from a single random seed. A second sample would show how much the ranking of the close methods moves.

## 9. Reproducing

```bash
python -m analysis.byu_extract steam.sql.gz data/byu_sample.json --seeds 3000 --seed 1
python -m analysis.evaluate data/byu_sample.json results/byu.json
```

The BYU dump is not redistributed here. It is available from the dataset's site, linked in [1].
