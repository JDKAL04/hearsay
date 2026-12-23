# Hearsay: methodology

This report describes how Hearsay turns a Steam friend network into game suggestions: the data, the network view each method works on, the five ranking methods, and how the live site runs a lookup. How the methods were compared and which one won is in [evaluation.md](evaluation.md). Sources are listed in [references.md](references.md) and cited here as [n].

## 1. Problem

Given one Steam player, rank games they have not played, using only:

- who their friends are, and which of those friends know each other;
- which games each friend has played, for how long overall and in the last two weeks;
- the player's own library, which rules games out and measures how alike their taste is to each friend's.

Each suggestion has to be explainable as "these friends play it, this much". That rules out methods whose scores cannot be traced back to particular friends.

## 2. Data

### 2.1 BYU Steam sample

The offline data is a sample of the public Steam crawl published with O'Neill et al. [1]. The dump is a 172 GB MySQL file (gzipped). `analysis/byu_extract.py` streams it several times without loading it whole:

1. **Seeds.** The playtime table (`Games_2`) is not grouped by player, so counting each player's played games would mean holding every player in memory. The extractor instead keeps a hashed 1-in-N subset of player IDs, counts their played games exactly (playtime over zero), and draws 3,000 seeds at random (random seed 1) from those with at least 10 played games.
2. **Friends.** Every friend of a seed joins the sample.
3. **Edges.** All friendships among the kept players are kept, including friend-to-friend links.
4. **Plays.** Every kept player's games, with total minutes and minutes in the last two weeks.
5. **Titles.** Game names, used only to label output while testing.

The result has 57,441 players (46,733 with public game details), 191,725 friendships, 1,905,693 player–game pairs with playtime and 4,160 different games. The median player has 4 friends in the sample, and the median public player has 22 played games (`results/byu_sample_stats.json`).

Sampling outward from seeds is biased: friends are in the sample because they know a seed, and their own friend lists stop at the sample's edge. The evaluation only scores players with at least 5 friends who have public game details, which filters out most of the thinly connected edge players (see [evaluation.md](evaluation.md), section 2).

### 2.2 Owner's network

`analysis/own_network.py` crawls the owner's account two friend-steps out through the Steam Web API [14], with a resumable checkpoint. It found 9 players (5 with public game details), 11 friendships and 202 different games. None of its players meet the evaluation bar, so it is reported only as counts (`results/own_network_stats.json`).

### 2.3 What is kept

Raw data lives in `data/`, which is git-ignored. The repository holds only aggregate counts and scores. `tools/privacy_scan.py` loads both datasets and checks every tracked file and the built site for any of their Steam IDs and for the API key.

## 3. The network view

Every method sees the same view, built by `ego_view` in `hearsay/network.py`. For a target player it contains:

- **Friends**: up to 100 of the target's friends. Offline, these are the 100 with the most total playtime. Live, they are the first 100 in Steam's list (section 6).
- **Social graph**: friends as nodes, with an edge wherever two friends are friends with each other. The target is left out, since they would connect to everyone.
- **Mixed graph**: the target, the friends and their played games as nodes. Edges are target–friend and friend–friend (weight 1) and player–game, weighted by log(1 + minutes played). In the evaluation, the target's hidden games are removed from this graph.

On the social graph, using NetworkX [12]:

- **Degree centrality**: the share of other friends a friend is linked to.
- **Closeness centrality** [5]: how few steps a friend needs to reach the others.
- **Betweenness centrality** [4, 5]: how often a friend lies on the shortest path between two others, computed with Brandes' algorithm [6]. Offline it is exact. Live, it is estimated from 100 sampled source nodes [7] so a lookup stays within its time budget.
- **Friend groups**: Louvain community detection [3], random seed 1. Friend links are added in sorted order, because Louvain's result depends on the order it visits nodes.

Two more signals come from playtime (`hearsay/signals.py`):

- **Relative playtime**: log(1 + minutes on this game) divided by the friend's mean log(1 + minutes) over their played games. A value above 1 means the game takes more of that friend's time than their typical game.
- **Recent play**: 1 + log(1 + minutes in the last two weeks) / log(1 + total minutes). It is 1 for a game not played lately and approaches 2 for a game played mostly in the last two weeks.
- **Taste overlap**: cosine similarity between the target's and the friend's log-playtime vectors [9]. The target's hidden games are left out.

## 4. Five ranking methods

Games the target already played are never suggested. Each method returns 10 games.

1. **Global popularity.** Games ranked by how many players in the whole sample have played them. This is a common, strong baseline for top-N suggestion [10].
2. **Friend popularity.** Games ranked by how many of the target's friends have played them.
3. **Course formula.** The score from the original course project. Each friend who plays a game adds 1·closeness + 0.7·degree + 1·betweenness, plus 1 if the friend is in the same Louvain community as the target. All four are measured on the mixed friends-and-games graph, not the social graph.
4. **Playtime-weighted friends.** Each friend who plays a game adds

   relative playtime × recent play × (a + taste overlap) × (b + position),

   where position is the mean of the friend's closeness and betweenness on the social graph. The constants a and b set how much taste and position can change a friend's vote: with a large a or b the term is close to constant. Both were tuned (evaluation, section 4). Taste overlap borrows from social recommendation, where a friend's opinion is weighted by how alike the two people are [11, 15].
5. **Personalized PageRank.** A random walk on the mixed graph [2, 8]. At each step the walker follows an edge with probability proportional to its weight, or with probability `restart` jumps back to the target. A node's score is the share of time the walk spends there. Games score highly when they are close to the target through many well-played paths. `hearsay/recommend.py` runs this as its own NumPy power iteration [13]: up to 200 steps, stopping once the total change is below 1e-10. Walkers at nodes with no edges return to the target.

Methods 1 and 2 are baselines. They cannot say which friends a suggestion comes from in a meaningful way, so they are never used live. Methods 3 to 5 are explainable. For each suggestion they list the friends who play it, sorted by that friend's contribution. For PageRank, a friend's contribution is their own PageRank score.

No trained or AI models are used. Everything is counting, graph measures and one random walk.

## 5. Choosing the live method

The rule was fixed before any results: among the explainable methods, the one with the best NDCG@10 on the tuning players goes live, with the settings that tuning chose. Personalized PageRank won with restart = 0.3. `hearsay/config.py` records the choice, and a test checks that it matches the results file.

## 6. Live lookup

`POST /api/recommend` takes a profile link, a custom URL name or a 17-digit SteamID (`hearsay/lookup.py`):

1. Resolve the profile (`ResolveVanityURL`), then read the visitor's friend list (`GetFriendList`) and library (`GetOwnedGames`, including free games).
2. Take the first 100 friends in Steam's list. Ranking by playtime would need every friend's library first, which a lookup cannot afford. Read each one's library and friend list, 16 at a time.
3. Build the network view, run personalized PageRank and look up display names (`GetPlayerSummaries`).

Each phase has a time budget (25 s, 70 s and 10 s), so a lookup finishes inside Vercel's 120 s function limit. Friends whose details are private or fail to load are skipped and counted, and the counts are shown with the result. If every friend fails, the API returns 503 instead of an empty list. The profile travels in the request body, not the URL, so it stays out of request logs. Nothing from a lookup is stored.

To protect the shared API key, each IP gets 5 lookups per 10 minutes, and each server instance stops after 300 lookups per UTC day. One lookup makes about 200 Steam calls, and Steam allows about 100,000 calls a day per key.

## 7. Software

Python 3.13, NetworkX [12] and NumPy [13] for the recommender, FastAPI and httpx for the API, and Vite with React for the site. The same code runs the evaluation and the live site, so the published scores describe what visitors get. 116 tests cover the signals, the methods, the evaluation steps, the Steam client and the API.
